"""Commitment tracking module for ClariX monitoring workflows."""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime, timezone
import math
from typing import Any

from sqlalchemy import case, inspect, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from clarix.database.models import (
    AuditLog,
    Commitment,
    Conversation,
    ConversationMessage,
    IntentRecord,
    utc_now,
)

VALID_PRIORITIES: frozenset[str] = frozenset({"low", "medium", "high", "critical"})
VALID_COMMITMENT_STATUSES: frozenset[str] = frozenset(
    {"open", "in_progress", "fulfilled", "breached", "cancelled", "disputed"}
)
DEFAULT_OVERDUE_STATUSES: frozenset[str] = frozenset(
    {"open", "in_progress", "disputed"}
)
VALID_ACTOR_TYPES: frozenset[str] = frozenset(
    {"system", "automation", "agent", "admin", "customer", "api"}
)


class CommitmentTrackerError(Exception):
    """Base exception for commitment tracking operations."""


class ConversationNotFoundError(CommitmentTrackerError):
    """Raised when a conversation ID is invalid or does not exist."""


class CompanyMismatchError(CommitmentTrackerError):
    """Raised when a conversation or commitment belongs to another company."""


class CommitmentNotFoundError(CommitmentTrackerError):
    """Raised when a commitment ID is invalid or does not exist."""


class LinkedRecordMismatchError(CommitmentTrackerError):
    """Raised when intent_record_id or source_message_id mismatches conversation."""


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
    """Validate a datetime is timezone-aware and convert it to UTC."""
    if not isinstance(dt, datetime):
        raise ValueError(f"{field_name} must be a datetime object, got {dt!r}.")
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(
            f"{field_name} must be timezone-aware (UTC recommended), got naive {dt!r}."
        )
    return dt.astimezone(timezone.utc)


def _format_utc(dt: datetime | None) -> str | None:
    """Format a datetime (handling SQLite naive readback) as ISO-8601 UTC."""
    if dt is None:
        return None
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    return aware.isoformat().replace("+00:00", "Z")


def _validate_confidence(value: float | None) -> float | None:
    """Validate optional verification_confidence in finite [0.0, 1.0]."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"verification_confidence must be a number in [0.0, 1.0], got {value!r}."
        )
    score = float(value)
    if not math.isfinite(score) or score < 0.0 or score > 1.0:
        raise ValueError(
            f"verification_confidence must be between 0.0 and 1.0, got {value!r}."
        )
    return score


def _validate_actor_type(actor_type: str) -> None:
    """Validate audit actor_type against the schema whitelist."""
    if actor_type not in VALID_ACTOR_TYPES:
        raise ValueError(
            f"Invalid actor_type {actor_type!r}. "
            f"Expected one of {sorted(VALID_ACTOR_TYPES)}."
        )


def _snapshot_commitment(commitment: Commitment) -> dict[str, Any]:
    """Build a JSON-serializable state snapshot for audit logging."""
    return {
        "conversation_id": commitment.conversation_id,
        "intent_record_id": commitment.intent_record_id,
        "source_message_id": commitment.source_message_id,
        "commitment_type": commitment.commitment_type,
        "description": commitment.description,
        "owner": commitment.owner,
        "priority": commitment.priority,
        "status": commitment.status,
        "promised_at": _format_utc(commitment.promised_at),
        "due_at": _format_utc(commitment.due_at),
        "fulfilled_at": _format_utc(commitment.fulfilled_at),
        "verification_confidence": commitment.verification_confidence,
    }


def _get_validated_conversation(
    session: Session,
    conversation_id: int,
    company_id: int | None = None,
) -> Conversation:
    """Fetch and validate conversation existence and optional company scope."""
    if (
        isinstance(conversation_id, bool)
        or not isinstance(conversation_id, int)
        or conversation_id <= 0
    ):
        raise ConversationNotFoundError(
            f"Invalid conversation_id: {conversation_id!r}. Must be a positive integer."
        )
    if company_id is not None:
        _validate_positive_int(company_id, "company_id")

    try:
        conversation = session.get(Conversation, conversation_id)
    except SQLAlchemyError as exc:
        raise CommitmentTrackerError(
            f"Database error while fetching conversation {conversation_id}: {exc}"
        ) from exc

    if conversation is None:
        raise ConversationNotFoundError(
            f"Conversation with id={conversation_id} was not found."
        )
    if company_id is not None and conversation.company_id != company_id:
        raise CompanyMismatchError(
            f"Conversation id={conversation_id} belongs to company_id="
            f"{conversation.company_id}, not company_id={company_id}."
        )
    return conversation


def _validate_optional_links(
    session: Session,
    conversation_id: int,
    intent_record_id: int | None,
    source_message_id: int | None,
) -> tuple[IntentRecord | None, ConversationMessage | None]:
    """Verify optional intent_record_id and source_message_id match conversation_id."""
    intent_record: IntentRecord | None = None
    source_message: ConversationMessage | None = None

    try:
        if intent_record_id is not None:
            _validate_positive_int(intent_record_id, "intent_record_id")
            intent_record = session.get(IntentRecord, intent_record_id)
            if intent_record is None:
                raise LinkedRecordMismatchError(
                    f"IntentRecord with id={intent_record_id} was not found."
                )
            if intent_record.conversation_id != conversation_id:
                raise LinkedRecordMismatchError(
                    f"IntentRecord id={intent_record_id} belongs to conversation_id="
                    f"{intent_record.conversation_id}, not conversation_id={conversation_id}."
                )

        if source_message_id is not None:
            _validate_positive_int(source_message_id, "source_message_id")
            source_message = session.get(ConversationMessage, source_message_id)
            if source_message is None:
                raise LinkedRecordMismatchError(
                    f"ConversationMessage with id={source_message_id} was not found."
                )
            if source_message.conversation_id != conversation_id:
                raise LinkedRecordMismatchError(
                    f"ConversationMessage id={source_message_id} belongs to "
                    f"conversation_id={source_message.conversation_id}, not "
                    f"conversation_id={conversation_id}."
                )
    except LinkedRecordMismatchError:
        raise
    except SQLAlchemyError as exc:
        raise CommitmentTrackerError(
            f"Database error validating linked records for conversation "
            f"{conversation_id}: {exc}"
        ) from exc

    return intent_record, source_message


def create_commitment(
    session: Session,
    conversation_id: int,
    commitment_type: str,
    description: str,
    *,
    company_id: int | None = None,
    intent_record_id: int | None = None,
    source_message_id: int | None = None,
    owner: str | None = None,
    priority: str = "medium",
    status: str = "open",
    promised_at: datetime | None = None,
    due_at: datetime | None = None,
    actor_type: str = "system",
    actor_id: str | None = None,
    correlation_id: str | None = None,
    reason: str | None = None,
) -> Commitment:
    """Create a commitment linked to a conversation and log its creation.

    Uses a SAVEPOINT (``session.begin_nested()``) and does not call
    ``session.commit()`` so callers manage transaction boundaries.

    Raises:
        ValueError: If any field fails validation or a datetime is naive.
        ConversationNotFoundError: If ``conversation_id`` is invalid or missing.
        CompanyMismatchError: If ``company_id`` does not match the conversation.
        LinkedRecordMismatchError: If ``intent_record_id`` or
            ``source_message_id`` is missing or belongs to another conversation.
        CommitmentTrackerError: If a database error prevents persistence.
    """
    _validate_non_empty_str(commitment_type, "commitment_type", 50)
    _validate_non_empty_str(description, "description")
    if owner is not None:
        _validate_non_empty_str(owner, "owner", 120)
    if priority not in VALID_PRIORITIES:
        raise ValueError(
            f"Invalid priority {priority!r}. Expected one of {sorted(VALID_PRIORITIES)}."
        )
    if status not in VALID_COMMITMENT_STATUSES:
        raise ValueError(
            f"Invalid status {status!r}. "
            f"Expected one of {sorted(VALID_COMMITMENT_STATUSES)}."
        )
    _validate_actor_type(actor_type)
    if actor_id is not None:
        _validate_non_empty_str(actor_id, "actor_id", 120)
    if correlation_id is not None:
        _validate_non_empty_str(correlation_id, "correlation_id", 100)

    promised_utc = (
        utc_now()
        if promised_at is None
        else _require_aware_utc(promised_at, "promised_at")
    )
    due_utc = None if due_at is None else _require_aware_utc(due_at, "due_at")
    if due_utc is not None and due_utc < promised_utc:
        raise ValueError(
            f"due_at ({due_utc.isoformat()}) cannot be earlier than "
            f"promised_at ({promised_utc.isoformat()})."
        )

    conversation = _get_validated_conversation(
        session, conversation_id, company_id=company_id
    )
    intent_record, source_message = _validate_optional_links(
        session, conversation.id, intent_record_id, source_message_id
    )

    commitment = Commitment(
        conversation_id=conversation.id,
        intent_record_id=intent_record_id,
        source_message_id=source_message_id,
        commitment_type=commitment_type,
        description=description,
        owner=owner,
        priority=priority,
        status=status,
        promised_at=promised_utc,
        due_at=due_utc,
    )

    try:
        with session.begin_nested():
            session.add(commitment)
            session.flush()
            session.add(
                AuditLog(
                    entity_type="commitment",
                    entity_id=commitment.id,
                    action="created",
                    actor_type=actor_type,
                    actor_id=actor_id,
                    correlation_id=correlation_id,
                    previous_state_json=None,
                    new_state_json=_snapshot_commitment(commitment),
                    reason=reason,
                )
            )
            session.flush()
    except IntegrityError as exc:
        raise CommitmentTrackerError(
            f"Integrity error creating commitment in conversation "
            f"id={conversation.id}: {exc}"
        ) from exc
    except SQLAlchemyError as exc:
        raise CommitmentTrackerError(
            f"Database error creating commitment in conversation "
            f"id={conversation.id}: {exc}"
        ) from exc

    if "commitments" not in inspect(conversation).unloaded:
        session.expire(conversation, ["commitments"])
    if intent_record is not None and "commitments" not in inspect(intent_record).unloaded:
        session.expire(intent_record, ["commitments"])
    if (
        source_message is not None
        and "sourced_commitments" not in inspect(source_message).unloaded
    ):
        session.expire(source_message, ["sourced_commitments"])

    return commitment


def get_commitment(
    session: Session,
    commitment_id: int,
    *,
    company_id: int | None = None,
) -> Commitment:
    """Fetch a commitment by ID and optionally verify company ownership."""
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
        raise CommitmentTrackerError(
            f"Database error fetching commitment {commitment_id}: {exc}"
        ) from exc

    if commitment is None:
        raise CommitmentNotFoundError(
            f"Commitment with id={commitment_id} was not found."
        )

    if company_id is not None:
        conversation = session.get(Conversation, commitment.conversation_id)
        if conversation is None or conversation.company_id != company_id:
            actual = None if conversation is None else conversation.company_id
            raise CompanyMismatchError(
                f"Commitment id={commitment_id} belongs to company_id={actual}, "
                f"not company_id={company_id}."
            )

    return commitment


def update_commitment_status(
    session: Session,
    commitment_id: int,
    new_status: str,
    *,
    company_id: int | None = None,
    fulfilled_at: datetime | None = None,
    verification_confidence: float | None = None,
    actor_type: str = "system",
    actor_id: str | None = None,
    correlation_id: str | None = None,
    reason: str | None = None,
) -> Commitment:
    """Update a commitment's status without overwriting unrelated fields.

    Preserves history by writing an append-only ``AuditLog`` entry capturing
    the before/after state. Leaves ``commitment_type``, ``description``,
    ``owner``, ``priority``, ``promised_at``, ``due_at``, and provenance links
    untouched.

    Raises:
        ValueError: If ``new_status``, ``fulfilled_at``, or confidence is invalid.
        CommitmentNotFoundError: If ``commitment_id`` is invalid or missing.
        CompanyMismatchError: If ``company_id`` does not match the commitment.
        CommitmentTrackerError: If a database error prevents persistence.
    """
    if new_status not in VALID_COMMITMENT_STATUSES:
        raise ValueError(
            f"Invalid new_status {new_status!r}. "
            f"Expected one of {sorted(VALID_COMMITMENT_STATUSES)}."
        )
    _validate_actor_type(actor_type)
    if actor_id is not None:
        _validate_non_empty_str(actor_id, "actor_id", 120)
    if correlation_id is not None:
        _validate_non_empty_str(correlation_id, "correlation_id", 100)

    fulfilled_utc = (
        None
        if fulfilled_at is None
        else _require_aware_utc(fulfilled_at, "fulfilled_at")
    )
    confidence = _validate_confidence(verification_confidence)

    commitment = get_commitment(session, commitment_id, company_id=company_id)

    target_fulfilled_at = fulfilled_utc
    if (
        new_status == "fulfilled"
        and target_fulfilled_at is None
        and commitment.fulfilled_at is None
    ):
        target_fulfilled_at = utc_now()

    previous_state = _snapshot_commitment(commitment)

    changed = commitment.status != new_status
    if target_fulfilled_at is not None and _format_utc(target_fulfilled_at) != _format_utc(
        commitment.fulfilled_at
    ):
        changed = True
    if confidence is not None and confidence != commitment.verification_confidence:
        changed = True

    if not changed:
        return commitment

    try:
        with session.begin_nested():
            commitment.status = new_status
            if target_fulfilled_at is not None:
                commitment.fulfilled_at = target_fulfilled_at
            if confidence is not None:
                commitment.verification_confidence = confidence
            session.flush()

            session.add(
                AuditLog(
                    entity_type="commitment",
                    entity_id=commitment.id,
                    action="status_changed",
                    actor_type=actor_type,
                    actor_id=actor_id,
                    correlation_id=correlation_id,
                    previous_state_json=previous_state,
                    new_state_json=_snapshot_commitment(commitment),
                    reason=reason,
                )
            )
            session.flush()
    except SQLAlchemyError as exc:
        session.expire(commitment)
        raise CommitmentTrackerError(
            f"Database error updating status for commitment {commitment_id}: {exc}"
        ) from exc

    return commitment


def get_commitments_by_conversation(
    session: Session,
    conversation_id: int,
    *,
    company_id: int | None = None,
    status: str | None = None,
) -> list[Commitment]:
    """Retrieve commitments for a conversation, optionally filtered by status."""
    if status is not None and status not in VALID_COMMITMENT_STATUSES:
        raise ValueError(
            f"Invalid status {status!r}. "
            f"Expected one of {sorted(VALID_COMMITMENT_STATUSES)}."
        )
    conversation = _get_validated_conversation(
        session, conversation_id, company_id=company_id
    )

    try:
        stmt = select(Commitment).where(Commitment.conversation_id == conversation.id)
        if status is not None:
            stmt = stmt.where(Commitment.status == status)
        stmt = stmt.order_by(Commitment.promised_at.asc(), Commitment.id.asc())
        return list(session.execute(stmt).scalars().all())
    except SQLAlchemyError as exc:
        raise CommitmentTrackerError(
            f"Database error retrieving commitments for conversation "
            f"{conversation.id}: {exc}"
        ) from exc


def get_commitments_by_status(
    session: Session,
    status: str,
    *,
    company_id: int | None = None,
) -> list[Commitment]:
    """Retrieve commitments matching ``status``, optionally scoped to a company."""
    if status not in VALID_COMMITMENT_STATUSES:
        raise ValueError(
            f"Invalid status {status!r}. "
            f"Expected one of {sorted(VALID_COMMITMENT_STATUSES)}."
        )
    if company_id is not None:
        _validate_positive_int(company_id, "company_id")

    try:
        nulls_last = case((Commitment.due_at.is_(None), 1), else_=0)
        stmt = select(Commitment).where(Commitment.status == status)
        if company_id is not None:
            stmt = stmt.join(
                Conversation, Commitment.conversation_id == Conversation.id
            ).where(Conversation.company_id == company_id)
        stmt = stmt.order_by(nulls_last, Commitment.due_at.asc(), Commitment.id.asc())
        return list(session.execute(stmt).scalars().all())
    except SQLAlchemyError as exc:
        raise CommitmentTrackerError(
            f"Database error retrieving commitments with status={status!r}: {exc}"
        ) from exc


def get_overdue_commitments(
    session: Session,
    *,
    as_of: datetime | None = None,
    company_id: int | None = None,
    statuses: Collection[str] | None = None,
) -> list[Commitment]:
    """Retrieve unresolved commitments whose UTC ``due_at`` is strictly before ``as_of``.

    Args:
        session: Active SQLAlchemy 2.x ORM session.
        as_of: Reference timezone-aware timestamp (defaults to current UTC time).
        company_id: Optional company ID to enforce tenant isolation.
        statuses: Optional status subset to check; defaults to
            ``DEFAULT_OVERDUE_STATUSES`` (``open``, ``in_progress``, ``disputed``).
    """
    cutoff = utc_now() if as_of is None else _require_aware_utc(as_of, "as_of")
    if company_id is not None:
        _validate_positive_int(company_id, "company_id")

    target_statuses = (
        DEFAULT_OVERDUE_STATUSES if statuses is None else frozenset(statuses)
    )
    if not target_statuses:
        raise ValueError("statuses must contain at least one valid commitment status.")
    invalid = target_statuses - VALID_COMMITMENT_STATUSES
    if invalid:
        raise ValueError(
            f"Invalid status values {sorted(invalid)}. "
            f"Expected subset of {sorted(VALID_COMMITMENT_STATUSES)}."
        )

    try:
        stmt = select(Commitment).where(
            Commitment.due_at.is_not(None),
            Commitment.due_at < cutoff,
            Commitment.status.in_(target_statuses),
        )
        if company_id is not None:
            stmt = stmt.join(
                Conversation, Commitment.conversation_id == Conversation.id
            ).where(Conversation.company_id == company_id)
        stmt = stmt.order_by(Commitment.due_at.asc(), Commitment.id.asc())
        return list(session.execute(stmt).scalars().all())
    except SQLAlchemyError as exc:
        raise CommitmentTrackerError(
            f"Database error retrieving overdue commitments: {exc}"
        ) from exc


def get_commitment_history(
    session: Session,
    commitment_id: int,
    *,
    company_id: int | None = None,
) -> list[AuditLog]:
    """Return chronological append-only audit log entries for a commitment."""
    commitment = get_commitment(session, commitment_id, company_id=company_id)
    try:
        stmt = (
            select(AuditLog)
            .where(
                AuditLog.entity_type == "commitment",
                AuditLog.entity_id == commitment.id,
            )
            .order_by(AuditLog.created_at.asc(), AuditLog.id.asc())
        )
        return list(session.execute(stmt).scalars().all())
    except SQLAlchemyError as exc:
        raise CommitmentTrackerError(
            f"Database error retrieving history for commitment {commitment.id}: {exc}"
        ) from exc


__all__ = [
    "CommitmentTrackerError",
    "ConversationNotFoundError",
    "CompanyMismatchError",
    "CommitmentNotFoundError",
    "LinkedRecordMismatchError",
    "VALID_PRIORITIES",
    "VALID_COMMITMENT_STATUSES",
    "DEFAULT_OVERDUE_STATUSES",
    "VALID_ACTOR_TYPES",
    "create_commitment",
    "get_commitment",
    "update_commitment_status",
    "get_commitments_by_conversation",
    "get_commitments_by_status",
    "get_overdue_commitments",
    "get_commitment_history",
]
