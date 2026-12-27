"""Outcome verification module for ClariX with injectable evidence providers."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import math
from typing import Any, Protocol, runtime_checkable

from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from clarix.database.models import (
    AuditLog,
    Commitment,
    Conversation,
    ConversationMessage,
    Outcome,
    utc_now,
)

# Maps ClariX domain verdicts to existing outcomes.outcome_status CHECK values.
VERDICT_TO_OUTCOME_STATUS: dict[str, str] = {
    "matches": "verified_fulfilled",
    "mismatch": "unfulfilled",
    "pending": "pending_verification",
    "late": "breached",
    "unverified": "inconclusive",
}
VALID_VERDICTS: frozenset[str] = frozenset(VERDICT_TO_OUTCOME_STATUS.keys())

VALID_VERIFICATION_METHODS: frozenset[str] = frozenset(
    {
        "automated_check",
        "customer_confirmation",
        "external_webhook",
        "manual_review",
        "sla_timeout",
    }
)
VALID_ACTOR_TYPES: frozenset[str] = frozenset(
    {"system", "automation", "agent", "admin", "customer", "api"}
)

_MATCH_STATUSES: frozenset[str] = frozenset(
    {"completed", "fulfilled", "succeeded", "confirmed", "resolved", "paid", "delivered"}
)
_MISMATCH_STATUSES: frozenset[str] = frozenset(
    {"mismatch", "failed", "rejected", "cancelled", "contradicted", "wrong_amount"}
)
_PENDING_STATUSES: frozenset[str] = frozenset(
    {"pending", "in_progress", "processing", "queued", "scheduled"}
)
_UNVERIFIED_STATUSES: frozenset[str] = frozenset(
    {"not_found", "missing", "unavailable", "unknown", "unverified"}
)


class OutcomeVerifierError(Exception):
    """Base exception for outcome verification operations."""


class CommitmentNotFoundError(OutcomeVerifierError):
    """Raised when a commitment ID is invalid or does not exist."""


class CompanyMismatchError(OutcomeVerifierError):
    """Raised when a commitment does not belong to the specified company."""


class EvidenceMessageMismatchError(OutcomeVerifierError):
    """Raised when evidence_message_id is missing or belongs to another conversation."""


class FinalOutcomeAlreadyExistsError(OutcomeVerifierError):
    """Raised when a commitment already has a finalized (is_final=True) outcome."""


class EvidenceProviderError(OutcomeVerifierError):
    """Raised when an injected evidence provider raises an unexpected error."""


def _validate_positive_int(value: int, field_name: str) -> None:
    """Ensure an integer parameter is strictly positive (and not a bool)."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer, got {value!r}.")


def _validate_non_empty_str(
    value: str, field_name: str, max_length: int | None = None
) -> str:
    """Ensure a string is non-empty and within an optional max_length."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")
    if max_length is not None and len(value) > max_length:
        raise ValueError(
            f"{field_name} must be at most {max_length} characters, got {len(value)}."
        )
    return value


def _require_aware_utc(dt: datetime, field_name: str) -> datetime:
    """Validate that a datetime is timezone-aware and convert it to UTC."""
    if not isinstance(dt, datetime):
        raise ValueError(f"{field_name} must be a datetime object, got {dt!r}.")
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(
            f"{field_name} must be timezone-aware (UTC recommended), got naive {dt!r}."
        )
    return dt.astimezone(timezone.utc)


def _normalize_utc_readback(dt: datetime) -> datetime:
    """Normalize SQLite naive UTC readback to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _format_utc(dt: datetime | None) -> str | None:
    """Format a datetime as ISO-8601 UTC string."""
    if dt is None:
        return None
    return _normalize_utc_readback(dt).isoformat().replace("+00:00", "Z")


def _validate_confidence(value: float | None) -> float | None:
    """Validate optional confidence score in finite [0.0, 1.0]."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"confidence_score must be a number in [0.0, 1.0], got {value!r}."
        )
    score = float(value)
    if not math.isfinite(score) or score < 0.0 or score > 1.0:
        raise ValueError(
            f"confidence_score must be between 0.0 and 1.0, got {value!r}."
        )
    return score


def _ensure_json_safe(payload: dict[str, Any], field_name: str) -> dict[str, Any]:
    """Validate payload is JSON-serializable and return a detached copy."""
    try:
        return json.loads(json.dumps(payload))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be JSON-serializable: {exc}") from exc


@dataclass(frozen=True, slots=True)
class BusinessEvidence:
    """Structured business evidence supplied directly or by an evidence provider."""

    source: str
    observed_status: str
    completed_at: datetime | None = None
    expected_value: Any = None
    actual_value: Any = None
    reference_id: str | None = None
    details: dict[str, Any] = field(default_factory=dict)
    evidence_message_id: int | None = None
    verification_method: str = "automated_check"
    confidence_score: float | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert evidence into a JSON-serializable dictionary."""
        completed_utc = (
            None
            if self.completed_at is None
            else _require_aware_utc(self.completed_at, "completed_at")
        )
        raw: dict[str, Any] = {
            "source": self.source,
            "observed_status": self.observed_status,
            "completed_at": _format_utc(completed_utc),
            "expected_value": self.expected_value,
            "actual_value": self.actual_value,
            "reference_id": self.reference_id,
            "details": dict(self.details) if self.details else {},
        }
        return _ensure_json_safe(raw, "evidence")


@runtime_checkable
class EvidenceProvider(Protocol):
    """Injectable interface for fetching business evidence for a commitment."""

    def fetch_evidence(
        self,
        commitment: Commitment,
        *,
        company_id: int,
        as_of: datetime,
    ) -> BusinessEvidence | None:
        """Fetch external/mock business evidence for ``commitment``."""


def _coerce_evidence(
    evidence: BusinessEvidence | Mapping[str, Any] | None,
) -> BusinessEvidence | None:
    """Normalize a ``BusinessEvidence`` instance or mapping into ``BusinessEvidence``."""
    if evidence is None:
        return None
    if isinstance(evidence, BusinessEvidence):
        _validate_non_empty_str(evidence.source, "evidence.source")
        _validate_non_empty_str(evidence.observed_status, "evidence.observed_status")
        if evidence.verification_method not in VALID_VERIFICATION_METHODS:
            raise ValueError(
                f"Invalid evidence.verification_method {evidence.verification_method!r}. "
                f"Expected one of {sorted(VALID_VERIFICATION_METHODS)}."
            )
        _validate_confidence(evidence.confidence_score)
        if evidence.completed_at is not None:
            _require_aware_utc(evidence.completed_at, "evidence.completed_at")
        if not isinstance(evidence.details, Mapping):
            raise ValueError("evidence.details must be a mapping.")
        return evidence

    if not isinstance(evidence, Mapping):
        raise ValueError(
            "evidence must be a BusinessEvidence instance, a mapping, or None."
        )
    source = evidence.get("source")
    observed_status = evidence.get("observed_status")
    _validate_non_empty_str(source, "evidence.source")  # type: ignore[arg-type]
    _validate_non_empty_str(observed_status, "evidence.observed_status")  # type: ignore[arg-type]

    completed_raw = evidence.get("completed_at")
    completed_at: datetime | None = None
    if completed_raw is not None:
        if isinstance(completed_raw, datetime):
            completed_at = _require_aware_utc(completed_raw, "evidence.completed_at")
        else:
            raise ValueError("evidence.completed_at must be a timezone-aware datetime.")

    method = evidence.get("verification_method", "automated_check")
    if method not in VALID_VERIFICATION_METHODS:
        raise ValueError(
            f"Invalid evidence.verification_method {method!r}. "
            f"Expected one of {sorted(VALID_VERIFICATION_METHODS)}."
        )
    confidence = _validate_confidence(evidence.get("confidence_score"))
    details = evidence.get("details") or {}
    if not isinstance(details, Mapping):
        raise ValueError("evidence.details must be a mapping.")

    return BusinessEvidence(
        source=source,  # type: ignore[arg-type]
        observed_status=observed_status,  # type: ignore[arg-type]
        completed_at=completed_at,
        expected_value=evidence.get("expected_value"),
        actual_value=evidence.get("actual_value"),
        reference_id=evidence.get("reference_id"),
        details=dict(details),
        evidence_message_id=evidence.get("evidence_message_id"),
        verification_method=method,
        confidence_score=confidence,
    )


def evaluate_evidence(
    commitment: Commitment,
    evidence: BusinessEvidence | None,
    *,
    as_of: datetime | None = None,
) -> tuple[str, str, float | None]:
    """Deterministically evaluate business evidence against a commitment.

    Returns:
        Tuple of ``(verdict, default_summary, default_confidence)``.
    """
    checked_at = utc_now() if as_of is None else _require_aware_utc(as_of, "as_of")
    due_utc = (
        None if commitment.due_at is None else _normalize_utc_readback(commitment.due_at)
    )

    if evidence is None:
        return (
            "unverified",
            "No business evidence was available to verify this commitment.",
            0.0,
        )

    observed = evidence.observed_status.strip().lower()

    if observed in _UNVERIFIED_STATUSES:
        return (
            "unverified",
            f"Evidence from {evidence.source!r} is inconclusive/unavailable ({evidence.observed_status!r}).",
            evidence.confidence_score if evidence.confidence_score is not None else 0.2,
        )

    if observed in _MISMATCH_STATUSES:
        return (
            "mismatch",
            f"Evidence from {evidence.source!r} contradicts the commitment ({evidence.observed_status!r}).",
            evidence.confidence_score if evidence.confidence_score is not None else 0.9,
        )

    if (
        evidence.expected_value is not None
        and evidence.actual_value is not None
        and evidence.actual_value != evidence.expected_value
    ):
        return (
            "mismatch",
            (
                f"Evidence value mismatch from {evidence.source!r}: "
                f"expected {evidence.expected_value!r}, got {evidence.actual_value!r}."
            ),
            evidence.confidence_score if evidence.confidence_score is not None else 0.95,
        )

    if observed in _PENDING_STATUSES:
        if due_utc is not None and checked_at > due_utc:
            return (
                "late",
                f"Commitment is still {evidence.observed_status!r} past its deadline {_format_utc(due_utc)}.",
                evidence.confidence_score if evidence.confidence_score is not None else 0.85,
            )
        return (
            "pending",
            f"Evidence from {evidence.source!r} shows the action is still {evidence.observed_status!r}.",
            evidence.confidence_score if evidence.confidence_score is not None else 0.6,
        )

    if observed in _MATCH_STATUSES:
        completed_utc = (
            None
            if evidence.completed_at is None
            else _require_aware_utc(evidence.completed_at, "completed_at")
        )
        if due_utc is not None and completed_utc is not None and completed_utc > due_utc:
            return (
                "late",
                (
                    f"Action completed at {_format_utc(completed_utc)}, "
                    f"after promised deadline {_format_utc(due_utc)}."
                ),
                evidence.confidence_score if evidence.confidence_score is not None else 0.95,
            )
        return (
            "matches",
            f"Evidence from {evidence.source!r} confirms the commitment was fulfilled.",
            evidence.confidence_score if evidence.confidence_score is not None else 0.95,
        )

    return (
        "unverified",
        f"Unrecognized observed_status {evidence.observed_status!r} from {evidence.source!r}.",
        evidence.confidence_score if evidence.confidence_score is not None else 0.2,
    )


def _get_validated_commitment(
    session: Session,
    commitment_id: int,
    company_id: int | None = None,
) -> tuple[Commitment, Conversation]:
    """Fetch a commitment and verify its existence and optional company ownership."""
    if (
        isinstance(commitment_id, bool)
        or not isinstance(commitment_id, int)
        or commitment_id <= 0
    ):
        raise CommitmentNotFoundError(
            f"Invalid commitment_id: {commitment_id!r}. Must be a positive integer."
        )
    if company_id is not None:
        _validate_positive_int(company_id, "company_id")

    try:
        commitment = session.get(Commitment, commitment_id)
    except SQLAlchemyError as exc:
        raise OutcomeVerifierError(
            f"Database error fetching commitment {commitment_id}: {exc}"
        ) from exc

    if commitment is None:
        raise CommitmentNotFoundError(
            f"Commitment with id={commitment_id} was not found."
        )

    try:
        conversation = session.get(Conversation, commitment.conversation_id)
    except SQLAlchemyError as exc:
        raise OutcomeVerifierError(
            f"Database error fetching conversation {commitment.conversation_id}: {exc}"
        ) from exc

    if conversation is None:
        raise OutcomeVerifierError(
            f"Parent conversation id={commitment.conversation_id} not found for "
            f"commitment id={commitment_id}."
        )
    if company_id is not None and conversation.company_id != company_id:
        raise CompanyMismatchError(
            f"Commitment id={commitment_id} belongs to company_id="
            f"{conversation.company_id}, not company_id={company_id}."
        )

    return commitment, conversation


def _validate_evidence_message(
    session: Session,
    conversation_id: int,
    evidence_message_id: int | None,
) -> ConversationMessage | None:
    """Validate optional evidence_message_id exists and belongs to conversation_id."""
    if evidence_message_id is None:
        return None
    _validate_positive_int(evidence_message_id, "evidence_message_id")

    try:
        message = session.get(ConversationMessage, evidence_message_id)
    except SQLAlchemyError as exc:
        raise OutcomeVerifierError(
            f"Database error validating evidence_message_id={evidence_message_id}: {exc}"
        ) from exc

    if message is None:
        raise EvidenceMessageMismatchError(
            f"ConversationMessage with id={evidence_message_id} was not found."
        )
    if message.conversation_id != conversation_id:
        raise EvidenceMessageMismatchError(
            f"ConversationMessage id={evidence_message_id} belongs to "
            f"conversation_id={message.conversation_id}, not "
            f"conversation_id={conversation_id}."
        )
    return message


def _find_final_outcome(session: Session, commitment_id: int) -> Outcome | None:
    """Return the existing finalized outcome for commitment_id, if any."""
    stmt = select(Outcome).where(
        Outcome.commitment_id == commitment_id,
        Outcome.is_final.is_(True),
    )
    return session.execute(stmt).scalar_one_or_none()


def verify_commitment(
    session: Session,
    commitment_id: int,
    *,
    company_id: int | None = None,
    evidence: BusinessEvidence | Mapping[str, Any] | None = None,
    evidence_provider: EvidenceProvider | None = None,
    verdict: str | None = None,
    is_final: bool = False,
    verification_method: str | None = None,
    verified_by: str | None = None,
    confidence_score: float | None = None,
    summary: str | None = None,
    evidence_message_id: int | None = None,
    verified_at: datetime | None = None,
    actor_type: str = "automation",
    actor_id: str | None = None,
    correlation_id: str | None = None,
    reason: str | None = None,
) -> Outcome:
    """Verify a commitment against supplied or provider-fetched business evidence.

    Stores the verification attempt in ``outcomes`` (with full structured proof
    in ``evidence_json``) and appends an ``AuditLog`` entry
    (``entity_type='outcome'``, ``action='verified'``) inside a SAVEPOINT.
    Leaves ``session.commit()`` to the caller and never mutates the commitment
    row itself.

    Raises:
        ValueError: If arguments, verdict, evidence, or datetimes are invalid.
        CommitmentNotFoundError: If ``commitment_id`` is invalid or missing.
        CompanyMismatchError: If ``company_id`` does not match the commitment.
        EvidenceMessageMismatchError: If ``evidence_message_id`` is missing or
            belongs to another conversation.
        EvidenceProviderError: If ``evidence_provider.fetch_evidence()`` fails.
        FinalOutcomeAlreadyExistsError: If ``is_final=True`` and a finalized
            outcome already exists for the commitment.
        OutcomeVerifierError: If a database error prevents persistence.
    """
    if evidence is not None and evidence_provider is not None:
        raise ValueError("Provide either evidence or evidence_provider, not both.")
    if not isinstance(is_final, bool):
        raise ValueError(f"is_final must be a bool, got {is_final!r}.")
    if actor_type not in VALID_ACTOR_TYPES:
        raise ValueError(
            f"Invalid actor_type {actor_type!r}. "
            f"Expected one of {sorted(VALID_ACTOR_TYPES)}."
        )
    if verified_by is not None:
        _validate_non_empty_str(verified_by, "verified_by", 120)
    if actor_id is not None:
        _validate_non_empty_str(actor_id, "actor_id", 120)
    if correlation_id is not None:
        _validate_non_empty_str(correlation_id, "correlation_id", 100)
    if verdict is not None and verdict not in VALID_VERDICTS:
        raise ValueError(
            f"Invalid verdict {verdict!r}. Expected one of {sorted(VALID_VERDICTS)}."
        )

    checked_at = (
        utc_now()
        if verified_at is None
        else _require_aware_utc(verified_at, "verified_at")
    )
    explicit_confidence = _validate_confidence(confidence_score)

    commitment, conversation = _get_validated_commitment(
        session, commitment_id, company_id=company_id
    )

    provider_used: str | None = None
    if evidence_provider is not None:
        if not callable(getattr(evidence_provider, "fetch_evidence", None)):
            raise ValueError(
                "evidence_provider must implement fetch_evidence(commitment, *, company_id, as_of)."
            )
        provider_used = type(evidence_provider).__name__
        try:
            raw_evidence = evidence_provider.fetch_evidence(
                commitment,
                company_id=conversation.company_id,
                as_of=checked_at,
            )
        except Exception as exc:
            raise EvidenceProviderError(
                f"Evidence provider {provider_used} failed for commitment "
                f"id={commitment.id}: {exc}"
            ) from exc
        resolved_evidence = _coerce_evidence(raw_evidence)
    else:
        resolved_evidence = _coerce_evidence(evidence)

    resolved_msg_id = (
        evidence_message_id
        if evidence_message_id is not None
        else (
            resolved_evidence.evidence_message_id
            if resolved_evidence is not None
            else None
        )
    )
    evidence_message = _validate_evidence_message(
        session, conversation.id, resolved_msg_id
    )

    eval_verdict, eval_summary, eval_confidence = evaluate_evidence(
        commitment, resolved_evidence, as_of=checked_at
    )
    final_verdict = eval_verdict if verdict is None else verdict
    mapped_status = VERDICT_TO_OUTCOME_STATUS[final_verdict]

    resolved_method = (
        verification_method
        if verification_method is not None
        else (
            resolved_evidence.verification_method
            if resolved_evidence is not None
            else "automated_check"
        )
    )
    if resolved_method not in VALID_VERIFICATION_METHODS:
        raise ValueError(
            f"Invalid verification_method {resolved_method!r}. "
            f"Expected one of {sorted(VALID_VERIFICATION_METHODS)}."
        )

    final_confidence = (
        explicit_confidence if explicit_confidence is not None else eval_confidence
    )
    final_summary = summary if summary is not None else eval_summary

    evidence_payload: dict[str, Any] = {
        "verdict": final_verdict,
        "mapped_outcome_status": mapped_status,
        "company_id": conversation.company_id,
        "conversation_id": conversation.id,
        "commitment_due_at": _format_utc(commitment.due_at),
        "verified_at": _format_utc(checked_at),
        "is_late": final_verdict == "late",
        "provider_used": provider_used,
        "evidence": resolved_evidence.to_dict() if resolved_evidence is not None else None,
    }
    evidence_payload = _ensure_json_safe(evidence_payload, "evidence_json")

    try:
        if is_final and _find_final_outcome(session, commitment.id) is not None:
            raise FinalOutcomeAlreadyExistsError(
                f"Commitment id={commitment.id} already has a finalized outcome."
            )

        outcome = Outcome(
            commitment_id=commitment.id,
            evidence_message_id=resolved_msg_id,
            outcome_status=mapped_status,
            verification_method=resolved_method,
            verified_by=verified_by or actor_id or provider_used,
            confidence_score=final_confidence,
            summary=final_summary,
            evidence_json=evidence_payload,
            is_final=is_final,
            verified_at=checked_at,
        )

        with session.begin_nested():
            session.add(outcome)
            session.flush()

            session.add(
                AuditLog(
                    entity_type="outcome",
                    entity_id=outcome.id,
                    action="verified",
                    actor_type=actor_type,
                    actor_id=actor_id or verified_by or provider_used,
                    correlation_id=correlation_id,
                    previous_state_json=None,
                    new_state_json={
                        "commitment_id": commitment.id,
                        "company_id": conversation.company_id,
                        "verdict": final_verdict,
                        "outcome_status": mapped_status,
                        "verification_method": resolved_method,
                        "confidence_score": final_confidence,
                        "is_final": is_final,
                        "evidence_message_id": resolved_msg_id,
                        "evidence_source": (
                            resolved_evidence.source
                            if resolved_evidence is not None
                            else None
                        ),
                    },
                    reason=reason or final_summary,
                )
            )
            session.flush()
    except FinalOutcomeAlreadyExistsError:
        raise
    except IntegrityError as exc:
        if is_final and _find_final_outcome(session, commitment.id) is not None:
            raise FinalOutcomeAlreadyExistsError(
                f"Commitment id={commitment.id} already has a finalized outcome."
            ) from exc
        raise OutcomeVerifierError(
            f"Integrity error storing outcome for commitment id={commitment.id}: {exc}"
        ) from exc
    except SQLAlchemyError as exc:
        raise OutcomeVerifierError(
            f"Database error storing outcome for commitment id={commitment.id}: {exc}"
        ) from exc

    if "outcomes" not in inspect(commitment).unloaded:
        session.expire(commitment, ["outcomes"])
    if (
        evidence_message is not None
        and "evidence_outcomes" not in inspect(evidence_message).unloaded
    ):
        session.expire(evidence_message, ["evidence_outcomes"])

    return outcome


def get_outcomes_for_commitment(
    session: Session,
    commitment_id: int,
    *,
    company_id: int | None = None,
    descending: bool = False,
) -> list[Outcome]:
    """Retrieve all verification attempts for a commitment ordered by ``verified_at``."""
    commitment, _ = _get_validated_commitment(
        session, commitment_id, company_id=company_id
    )
    order_cols = (
        (Outcome.verified_at.desc(), Outcome.id.desc())
        if descending
        else (Outcome.verified_at.asc(), Outcome.id.asc())
    )
    try:
        stmt = (
            select(Outcome)
            .where(Outcome.commitment_id == commitment.id)
            .order_by(*order_cols)
        )
        return list(session.execute(stmt).scalars().all())
    except SQLAlchemyError as exc:
        raise OutcomeVerifierError(
            f"Database error retrieving outcomes for commitment {commitment.id}: {exc}"
        ) from exc


def get_final_outcome(
    session: Session,
    commitment_id: int,
    *,
    company_id: int | None = None,
) -> Outcome | None:
    """Return the finalized (``is_final=True``) outcome for a commitment, or ``None``."""
    commitment, _ = _get_validated_commitment(
        session, commitment_id, company_id=company_id
    )
    try:
        return _find_final_outcome(session, commitment.id)
    except SQLAlchemyError as exc:
        raise OutcomeVerifierError(
            f"Database error retrieving final outcome for commitment {commitment.id}: {exc}"
        ) from exc


__all__ = [
    "VERDICT_TO_OUTCOME_STATUS",
    "VALID_VERDICTS",
    "VALID_VERIFICATION_METHODS",
    "VALID_ACTOR_TYPES",
    "OutcomeVerifierError",
    "CommitmentNotFoundError",
    "CompanyMismatchError",
    "EvidenceMessageMismatchError",
    "FinalOutcomeAlreadyExistsError",
    "EvidenceProviderError",
    "BusinessEvidence",
    "EvidenceProvider",
    "evaluate_evidence",
    "verify_commitment",
    "get_outcomes_for_commitment",
    "get_final_outcome",
]
