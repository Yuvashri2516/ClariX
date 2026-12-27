"""Append-only audit log management module for ClariX."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
import json
from typing import Any

from sqlalchemy import and_, exists, literal, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from clarix.database.models import (
    AuditLog,
    Commitment,
    Company,
    Conversation,
    ConversationMessage,
    Customer,
    IntentRecord,
    Outcome,
    utc_now,
)

VALID_ENTITY_TYPES: frozenset[str] = frozenset(
    {
        "company",
        "customer",
        "conversation",
        "message",
        "intent_record",
        "commitment",
        "outcome",
    }
)
VALID_ACTOR_TYPES: frozenset[str] = frozenset(
    {"system", "automation", "agent", "admin", "customer", "api"}
)

DEFAULT_PAGE_LIMIT: int = 100
MAX_PAGE_LIMIT: int = 500


class AuditLogError(Exception):
    """Base exception for audit log management operations."""


class AuditLogNotFoundError(AuditLogError):
    """Raised when an audit log entry ID is invalid or does not exist."""


class AuditLogConflictError(AuditLogError):
    """Raised when an audit log insert violates a database uniqueness constraint."""


class CompanyMismatchError(AuditLogError):
    """Raised when an entity or audit log entry belongs to another company."""


def _validate_positive_int(value: int, field_name: str) -> None:
    """Ensure an integer parameter is strictly positive (and not a bool)."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer, got {value!r}.")


def _validate_non_negative_int(value: int, field_name: str) -> None:
    """Ensure an integer parameter is non-negative (and not a bool)."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer, got {value!r}.")


def _validate_non_empty_str(value: str, field_name: str, max_length: int) -> str:
    """Ensure a string is non-empty and within max_length."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")
    if len(value) > max_length:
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


def _validate_pagination(limit: int, offset: int) -> tuple[int, int]:
    """Validate pagination bounds safely."""
    _validate_positive_int(limit, "limit")
    if limit > MAX_PAGE_LIMIT:
        raise ValueError(
            f"limit must not exceed {MAX_PAGE_LIMIT}, got {limit}."
        )
    _validate_non_negative_int(offset, "offset")
    return limit, offset


def _validate_json_state(
    state: Mapping[str, Any] | None, field_name: str
) -> dict[str, Any] | None:
    """Validate state payload is a JSON-serializable mapping and return a copy."""
    if state is None:
        return None
    if not isinstance(state, Mapping):
        raise ValueError(f"{field_name} must be a mapping or None.")
    try:
        detached: dict[str, Any] = json.loads(json.dumps(dict(state)))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be JSON-serializable: {exc}") from exc
    return detached


def _resolve_entity_company_id(
    session: Session, entity_type: str, entity_id: int
) -> tuple[bool, int | None]:
    """Resolve authoritative company_id from the domain table for a live entity.

    Returns ``(entity_exists, company_id)``.
    """
    if entity_type == "company":
        found = session.get(Company, entity_id)
        return (found is not None, found.id if found is not None else None)
    if entity_type == "customer":
        stmt = select(Customer.company_id).where(Customer.id == entity_id)
    elif entity_type == "conversation":
        stmt = select(Conversation.company_id).where(Conversation.id == entity_id)
    elif entity_type == "message":
        stmt = (
            select(Conversation.company_id)
            .join(ConversationMessage, ConversationMessage.conversation_id == Conversation.id)
            .where(ConversationMessage.id == entity_id)
        )
    elif entity_type == "intent_record":
        stmt = (
            select(Conversation.company_id)
            .join(IntentRecord, IntentRecord.conversation_id == Conversation.id)
            .where(IntentRecord.id == entity_id)
        )
    elif entity_type == "commitment":
        stmt = (
            select(Conversation.company_id)
            .join(Commitment, Commitment.conversation_id == Conversation.id)
            .where(Commitment.id == entity_id)
        )
    elif entity_type == "outcome":
        stmt = (
            select(Conversation.company_id)
            .join(Commitment, Commitment.conversation_id == Conversation.id)
            .join(Outcome, Outcome.commitment_id == Commitment.id)
            .where(Outcome.id == entity_id)
        )
    else:
        return (False, None)

    resolved = session.execute(stmt).scalar_one_or_none()
    return (resolved is not None, resolved)


def _json_company_id(entry: AuditLog) -> int | None:
    """Extract optional integer company_id from preserved JSON state snapshots."""
    for state in (entry.new_state_json, entry.previous_state_json):
        if isinstance(state, dict):
            raw = state.get("company_id")
            if isinstance(raw, int) and not isinstance(raw, bool):
                return raw
    return None


def _entity_company_filter(company_id: int) -> Any:
    """Build a SQLAlchemy predicate scoping AuditLog rows to ``company_id``.

    Authoritative ownership is checked via domain-table joins when the target
    entity exists. If the entity was archived/deleted (no live row), falls back
    to ``company_id`` stored inside ``new_state_json`` or ``previous_state_json``.
    """
    branches = [
        and_(AuditLog.entity_type == "company", AuditLog.entity_id == company_id),
        and_(
            AuditLog.entity_type == "customer",
            exists(
                select(literal(1)).where(
                    Customer.id == AuditLog.entity_id,
                    Customer.company_id == company_id,
                )
            ),
        ),
        and_(
            AuditLog.entity_type == "conversation",
            exists(
                select(literal(1)).where(
                    Conversation.id == AuditLog.entity_id,
                    Conversation.company_id == company_id,
                )
            ),
        ),
        and_(
            AuditLog.entity_type == "message",
            exists(
                select(literal(1))
                .select_from(ConversationMessage)
                .join(Conversation, ConversationMessage.conversation_id == Conversation.id)
                .where(
                    ConversationMessage.id == AuditLog.entity_id,
                    Conversation.company_id == company_id,
                )
            ),
        ),
        and_(
            AuditLog.entity_type == "intent_record",
            exists(
                select(literal(1))
                .select_from(IntentRecord)
                .join(Conversation, IntentRecord.conversation_id == Conversation.id)
                .where(
                    IntentRecord.id == AuditLog.entity_id,
                    Conversation.company_id == company_id,
                )
            ),
        ),
        and_(
            AuditLog.entity_type == "commitment",
            exists(
                select(literal(1))
                .select_from(Commitment)
                .join(Conversation, Commitment.conversation_id == Conversation.id)
                .where(
                    Commitment.id == AuditLog.entity_id,
                    Conversation.company_id == company_id,
                )
            ),
        ),
        and_(
            AuditLog.entity_type == "outcome",
            exists(
                select(literal(1))
                .select_from(Outcome)
                .join(Commitment, Outcome.commitment_id == Commitment.id)
                .join(Conversation, Commitment.conversation_id == Conversation.id)
                .where(
                    Outcome.id == AuditLog.entity_id,
                    Conversation.company_id == company_id,
                )
            ),
        ),
    ]

    # Live-row existence check so archived/deleted rows alone use JSON fallback.
    live_exists = or_(
        and_(
            AuditLog.entity_type == "company",
            exists(select(literal(1)).where(Company.id == AuditLog.entity_id)),
        ),
        and_(
            AuditLog.entity_type == "customer",
            exists(select(literal(1)).where(Customer.id == AuditLog.entity_id)),
        ),
        and_(
            AuditLog.entity_type == "conversation",
            exists(select(literal(1)).where(Conversation.id == AuditLog.entity_id)),
        ),
        and_(
            AuditLog.entity_type == "message",
            exists(select(literal(1)).where(ConversationMessage.id == AuditLog.entity_id)),
        ),
        and_(
            AuditLog.entity_type == "intent_record",
            exists(select(literal(1)).where(IntentRecord.id == AuditLog.entity_id)),
        ),
        and_(
            AuditLog.entity_type == "commitment",
            exists(select(literal(1)).where(Commitment.id == AuditLog.entity_id)),
        ),
        and_(
            AuditLog.entity_type == "outcome",
            exists(select(literal(1)).where(Outcome.id == AuditLog.entity_id)),
        ),
    )

    json_fallback = and_(
        ~live_exists,
        or_(
            AuditLog.new_state_json["company_id"].as_integer() == company_id,
            AuditLog.previous_state_json["company_id"].as_integer() == company_id,
        ),
    )
    return or_(*branches, json_fallback)


def create_audit_log(
    session: Session,
    entity_type: str,
    entity_id: int,
    action: str,
    actor_type: str,
    *,
    company_id: int | None = None,
    actor_id: str | None = None,
    correlation_id: str | None = None,
    before_state: Mapping[str, Any] | None = None,
    after_state: Mapping[str, Any] | None = None,
    reason: str | None = None,
    created_at: datetime | None = None,
) -> AuditLog:
    """Create an append-only ``AuditLog`` entry preserving before/after JSON states.

    Flushes inside a SAVEPOINT (``session.begin_nested()``) and leaves
    ``session.commit()`` to the caller. This module intentionally exposes no
    update or delete functions so existing audit entries remain immutable.

    Raises:
        ValueError: If any field, datetime, or JSON state payload is invalid.
        CompanyMismatchError: If ``company_id`` is provided and conflicts with
            the target entity's authoritative company ownership.
        AuditLogConflictError: If a database uniqueness constraint rejects the entry
            (for example, duplicate automated ``overdue_deadline_alert``).
        AuditLogError: If another database error prevents persistence.
    """
    if entity_type not in VALID_ENTITY_TYPES:
        raise ValueError(
            f"Invalid entity_type {entity_type!r}. "
            f"Expected one of {sorted(VALID_ENTITY_TYPES)}."
        )
    _validate_positive_int(entity_id, "entity_id")
    _validate_non_empty_str(action, "action", 50)
    if actor_type not in VALID_ACTOR_TYPES:
        raise ValueError(
            f"Invalid actor_type {actor_type!r}. "
            f"Expected one of {sorted(VALID_ACTOR_TYPES)}."
        )
    if actor_id is not None:
        _validate_non_empty_str(actor_id, "actor_id", 120)
    if correlation_id is not None:
        _validate_non_empty_str(correlation_id, "correlation_id", 100)
    if reason is not None and not isinstance(reason, str):
        raise ValueError("reason must be a string or None.")
    if company_id is not None:
        _validate_positive_int(company_id, "company_id")

    prev_json = _validate_json_state(before_state, "before_state")
    new_json = _validate_json_state(after_state, "after_state")
    ts = utc_now() if created_at is None else _require_aware_utc(created_at, "created_at")

    if company_id is not None:
        try:
            exists_in_db, actual_company_id = _resolve_entity_company_id(
                session, entity_type, entity_id
            )
        except SQLAlchemyError as exc:
            raise AuditLogError(
                f"Database error validating company ownership for "
                f"{entity_type}:{entity_id}: {exc}"
            ) from exc
        if exists_in_db and actual_company_id != company_id:
            raise CompanyMismatchError(
                f"{entity_type} id={entity_id} belongs to company_id="
                f"{actual_company_id}, not company_id={company_id}."
            )

    entry = AuditLog(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        actor_type=actor_type,
        actor_id=actor_id,
        correlation_id=correlation_id,
        previous_state_json=prev_json,
        new_state_json=new_json,
        reason=reason,
        created_at=ts,
    )

    try:
        with session.begin_nested():
            session.add(entry)
            session.flush()
    except IntegrityError as exc:
        raise AuditLogConflictError(
            f"Audit log uniqueness/integrity conflict for "
            f"{entity_type}:{entity_id} action={action!r}: {exc}"
        ) from exc
    except SQLAlchemyError as exc:
        raise AuditLogError(
            f"Database error creating audit log for {entity_type}:{entity_id}: {exc}"
        ) from exc

    return entry


def get_audit_log_by_id(
    session: Session,
    audit_log_id: int,
    *,
    company_id: int | None = None,
) -> AuditLog:
    """Fetch a single audit log entry with optional company isolation."""
    if (
        isinstance(audit_log_id, bool)
        or not isinstance(audit_log_id, int)
        or audit_log_id <= 0
    ):
        raise AuditLogNotFoundError(
            f"Invalid audit_log_id: {audit_log_id!r}. Must be a positive integer."
        )
    if company_id is not None:
        _validate_positive_int(company_id, "company_id")

    try:
        entry = session.get(AuditLog, audit_log_id)
    except SQLAlchemyError as exc:
        raise AuditLogError(
            f"Database error fetching audit log {audit_log_id}: {exc}"
        ) from exc

    if entry is None:
        raise AuditLogNotFoundError(
            f"AuditLog entry with id={audit_log_id} was not found."
        )

    if company_id is not None:
        try:
            exists_in_db, actual_company_id = _resolve_entity_company_id(
                session, entry.entity_type, entry.entity_id
            )
        except SQLAlchemyError as exc:
            raise AuditLogError(
                f"Database error verifying company isolation for audit log "
                f"{audit_log_id}: {exc}"
            ) from exc

        effective_company_id = (
            actual_company_id if exists_in_db else _json_company_id(entry)
        )
        if effective_company_id != company_id:
            raise CompanyMismatchError(
                f"AuditLog id={audit_log_id} does not belong to company_id={company_id}."
            )

    return entry


def query_audit_logs(
    session: Session,
    *,
    company_id: int | None = None,
    entity_type: str | None = None,
    entity_id: int | None = None,
    actor_type: str | None = None,
    action: str | None = None,
    correlation_id: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    descending: bool = False,
    limit: int = DEFAULT_PAGE_LIMIT,
    offset: int = 0,
) -> list[AuditLog]:
    """Query audit logs chronologically with filtering and safe pagination."""
    if company_id is not None:
        _validate_positive_int(company_id, "company_id")
    if entity_type is not None and entity_type not in VALID_ENTITY_TYPES:
        raise ValueError(
            f"Invalid entity_type {entity_type!r}. "
            f"Expected one of {sorted(VALID_ENTITY_TYPES)}."
        )
    if entity_id is not None:
        _validate_positive_int(entity_id, "entity_id")
    if actor_type is not None and actor_type not in VALID_ACTOR_TYPES:
        raise ValueError(
            f"Invalid actor_type {actor_type!r}. "
            f"Expected one of {sorted(VALID_ACTOR_TYPES)}."
        )
    if action is not None:
        _validate_non_empty_str(action, "action", 50)
    if correlation_id is not None:
        _validate_non_empty_str(correlation_id, "correlation_id", 100)
    if not isinstance(descending, bool):
        raise ValueError(f"descending must be a bool, got {descending!r}.")

    safe_limit, safe_offset = _validate_pagination(limit, offset)
    start_utc = (
        None if start_time is None else _require_aware_utc(start_time, "start_time")
    )
    end_utc = None if end_time is None else _require_aware_utc(end_time, "end_time")
    if start_utc is not None and end_utc is not None and end_utc < start_utc:
        raise ValueError("end_time cannot be earlier than start_time.")

    stmt = select(AuditLog)
    if company_id is not None:
        stmt = stmt.where(_entity_company_filter(company_id))
    if entity_type is not None:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if actor_type is not None:
        stmt = stmt.where(AuditLog.actor_type == actor_type)
    if action is not None:
        stmt = stmt.where(AuditLog.action == action)
    if correlation_id is not None:
        stmt = stmt.where(AuditLog.correlation_id == correlation_id)
    if start_utc is not None:
        stmt = stmt.where(AuditLog.created_at >= start_utc)
    if end_utc is not None:
        stmt = stmt.where(AuditLog.created_at <= end_utc)

    order_cols = (
        (AuditLog.created_at.desc(), AuditLog.id.desc())
        if descending
        else (AuditLog.created_at.asc(), AuditLog.id.asc())
    )
    stmt = stmt.order_by(*order_cols).limit(safe_limit).offset(safe_offset)

    try:
        return list(session.execute(stmt).scalars().all())
    except SQLAlchemyError as exc:
        raise AuditLogError(f"Database error querying audit logs: {exc}") from exc


def get_entity_audit_history(
    session: Session,
    entity_type: str,
    entity_id: int,
    *,
    company_id: int | None = None,
    actor_type: str | None = None,
    action: str | None = None,
    correlation_id: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    descending: bool = False,
    limit: int = DEFAULT_PAGE_LIMIT,
    offset: int = 0,
) -> list[AuditLog]:
    """Retrieve chronological audit history for a specific ``(entity_type, entity_id)``.

    Raises ``CompanyMismatchError`` if ``company_id`` is provided and the live
    entity belongs to a different company.
    """
    if entity_type not in VALID_ENTITY_TYPES:
        raise ValueError(
            f"Invalid entity_type {entity_type!r}. "
            f"Expected one of {sorted(VALID_ENTITY_TYPES)}."
        )
    _validate_positive_int(entity_id, "entity_id")
    if company_id is not None:
        _validate_positive_int(company_id, "company_id")
        try:
            exists_in_db, actual_company_id = _resolve_entity_company_id(
                session, entity_type, entity_id
            )
        except SQLAlchemyError as exc:
            raise AuditLogError(
                f"Database error checking company ownership for "
                f"{entity_type}:{entity_id}: {exc}"
            ) from exc
        if exists_in_db and actual_company_id != company_id:
            raise CompanyMismatchError(
                f"{entity_type} id={entity_id} belongs to company_id="
                f"{actual_company_id}, not company_id={company_id}."
            )

    return query_audit_logs(
        session,
        company_id=company_id,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_type=actor_type,
        action=action,
        correlation_id=correlation_id,
        start_time=start_time,
        end_time=end_time,
        descending=descending,
        limit=limit,
        offset=offset,
    )


def get_correlation_trail(
    session: Session,
    correlation_id: str,
    *,
    company_id: int | None = None,
    descending: bool = False,
    limit: int = DEFAULT_PAGE_LIMIT,
    offset: int = 0,
) -> list[AuditLog]:
    """Retrieve chronological audit entries grouped by ``correlation_id``."""
    _validate_non_empty_str(correlation_id, "correlation_id", 100)
    return query_audit_logs(
        session,
        company_id=company_id,
        correlation_id=correlation_id,
        descending=descending,
        limit=limit,
        offset=offset,
    )


__all__ = [
    "VALID_ENTITY_TYPES",
    "VALID_ACTOR_TYPES",
    "DEFAULT_PAGE_LIMIT",
    "MAX_PAGE_LIMIT",
    "AuditLogError",
    "AuditLogNotFoundError",
    "AuditLogConflictError",
    "CompanyMismatchError",
    "create_audit_log",
    "get_audit_log_by_id",
    "query_audit_logs",
    "get_entity_audit_history",
    "get_correlation_trail",
]
