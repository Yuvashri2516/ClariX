"""Intent versioning module for ClariX (Option A: per-intent-series versioning)."""

from __future__ import annotations

from datetime import datetime, timezone
import math

from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from clarix.database.models import Conversation, ConversationMessage, IntentRecord, utc_now

VALID_URGENCY_LEVELS: frozenset[str] = frozenset({"low", "medium", "high", "critical"})
VALID_INTENT_STATUSES: frozenset[str] = frozenset(
    {"detected", "confirmed", "overridden", "resolved", "dismissed", "superseded"}
)
ACTIVE_INTENT_STATUSES: frozenset[str] = VALID_INTENT_STATUSES - {"superseded"}


class IntentVersioningError(Exception):
    """Base exception for intent versioning operations."""


class ConversationNotFoundError(IntentVersioningError):
    """Raised when a target conversation does not exist or its ID is invalid."""


class CompanyMismatchError(IntentVersioningError):
    """Raised when a conversation does not belong to the specified company."""


class MessageConversationMismatchError(IntentVersioningError):
    """Raised when message_id does not exist or belongs to another conversation."""


class IntentSeriesAlreadyExistsError(IntentVersioningError):
    """Raised when attempting to create a new series for an existing intent_key."""


class IntentSeriesNotFoundError(IntentVersioningError):
    """Raised when adding a version to a non-existent intent series."""


class DuplicateIntentVersionError(IntentVersioningError):
    """Raised when a version number or current-version constraint collides."""


def _validate_positive_int(value: int, field_name: str) -> None:
    """Ensure an integer parameter is strictly positive (and not a bool)."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer, got {value!r}.")


def _validate_non_empty_str(value: str, field_name: str, max_length: int) -> str:
    """Ensure a string is non-empty after stripping check and within max_length."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")
    if len(value) > max_length:
        raise ValueError(
            f"{field_name} must be at most {max_length} characters, got {len(value)}."
        )
    return value


def _validate_confidence(confidence_score: float) -> float:
    """Validate confidence_score is a finite float/int within [0.0, 1.0]."""
    if isinstance(confidence_score, bool) or not isinstance(
        confidence_score, (int, float)
    ):
        raise ValueError(
            f"confidence_score must be a number in [0.0, 1.0], got {confidence_score!r}."
        )
    score = float(confidence_score)
    if not math.isfinite(score) or score < 0.0 or score > 1.0:
        raise ValueError(
            f"confidence_score must be between 0.0 and 1.0, got {confidence_score!r}."
        )
    return score


def _normalize_utc(dt: datetime) -> datetime:
    """Normalize naive or aware datetimes to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _validate_intent_payload(
    *,
    intent_key: str,
    intent_label: str,
    confidence_score: float,
    detector_source: str,
    intent_category: str | None,
    urgency_level: str,
    status: str,
) -> float:
    """Validate fields shared by new series and new version creation."""
    _validate_non_empty_str(intent_key, "intent_key", 100)
    _validate_non_empty_str(intent_label, "intent_label", 100)
    _validate_non_empty_str(detector_source, "detector_source", 50)
    if intent_category is not None:
        _validate_non_empty_str(intent_category, "intent_category", 60)
    if urgency_level not in VALID_URGENCY_LEVELS:
        raise ValueError(
            f"Invalid urgency_level {urgency_level!r}. "
            f"Expected one of {sorted(VALID_URGENCY_LEVELS)}."
        )
    if status not in ACTIVE_INTENT_STATUSES:
        raise ValueError(
            f"Invalid status {status!r} for a current intent version. "
            f"Expected one of {sorted(ACTIVE_INTENT_STATUSES)}."
        )
    return _validate_confidence(confidence_score)


def _get_validated_conversation(
    session: Session,
    conversation_id: int,
    company_id: int | None = None,
) -> Conversation:
    """Fetch a conversation and validate existence and optional company ownership."""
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
        raise IntentVersioningError(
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


def _validate_message_in_conversation(
    session: Session,
    conversation_id: int,
    message_id: int | None,
) -> None:
    """Enforce application-layer rule that message_id belongs to conversation_id."""
    if message_id is None:
        return
    _validate_positive_int(message_id, "message_id")

    try:
        message = session.get(ConversationMessage, message_id)
    except SQLAlchemyError as exc:
        raise IntentVersioningError(
            f"Database error while validating message {message_id}: {exc}"
        ) from exc

    if message is None:
        raise MessageConversationMismatchError(
            f"Message with id={message_id} was not found."
        )
    if message.conversation_id != conversation_id:
        raise MessageConversationMismatchError(
            f"Message id={message_id} belongs to conversation_id="
            f"{message.conversation_id}, not conversation_id={conversation_id}."
        )


def _find_current_intent(
    session: Session,
    conversation_id: int,
    intent_key: str,
) -> IntentRecord | None:
    """Return the active (is_current=True) record for (conversation_id, intent_key)."""
    stmt = select(IntentRecord).where(
        IntentRecord.conversation_id == conversation_id,
        IntentRecord.intent_key == intent_key,
        IntentRecord.is_current.is_(True),
    )
    return session.execute(stmt).scalar_one_or_none()


def _max_version_number(
    session: Session,
    conversation_id: int,
    intent_key: str,
) -> int | None:
    """Return the highest version_number for (conversation_id, intent_key), if any."""
    stmt = select(func.max(IntentRecord.version_number)).where(
        IntentRecord.conversation_id == conversation_id,
        IntentRecord.intent_key == intent_key,
    )
    value = session.execute(stmt).scalar_one_or_none()
    return None if value is None else int(value)


def create_intent_series(
    session: Session,
    conversation_id: int,
    intent_key: str,
    intent_label: str,
    confidence_score: float,
    detector_source: str,
    *,
    company_id: int | None = None,
    message_id: int | None = None,
    intent_category: str | None = None,
    summary: str | None = None,
    urgency_level: str = "medium",
    status: str = "detected",
    change_reason: str | None = None,
    detected_at: datetime | None = None,
) -> IntentRecord:
    """Create version 1 of a new intent series inside a conversation.

    This function flushes inside a SAVEPOINT (``session.begin_nested()``) and
    does not commit, leaving transaction ownership with the caller.

    Raises:
        ValueError: If any field fails domain validation.
        ConversationNotFoundError: If ``conversation_id`` is invalid or missing.
        CompanyMismatchError: If ``company_id`` does not match the conversation.
        MessageConversationMismatchError: If ``message_id`` is missing or belongs
            to a different conversation.
        IntentSeriesAlreadyExistsError: If ``(conversation_id, intent_key)``
            already has one or more versions.
        IntentVersioningError: If a database error prevents persistence.
    """
    score = _validate_intent_payload(
        intent_key=intent_key,
        intent_label=intent_label,
        confidence_score=confidence_score,
        detector_source=detector_source,
        intent_category=intent_category,
        urgency_level=urgency_level,
        status=status,
    )
    conversation = _get_validated_conversation(
        session, conversation_id, company_id=company_id
    )
    _validate_message_in_conversation(session, conversation.id, message_id)

    ts = utc_now() if detected_at is None else _normalize_utc(detected_at)

    try:
        if _max_version_number(session, conversation.id, intent_key) is not None:
            raise IntentSeriesAlreadyExistsError(
                f"Intent series (conversation_id={conversation.id}, "
                f"intent_key={intent_key!r}) already exists. "
                "Use add_intent_version() to record a new revision."
            )

        record = IntentRecord(
            conversation_id=conversation.id,
            message_id=message_id,
            intent_key=intent_key,
            version_number=1,
            previous_intent_id=None,
            is_current=True,
            intent_label=intent_label,
            intent_category=intent_category,
            summary=summary,
            confidence_score=score,
            urgency_level=urgency_level,
            status=status,
            detector_source=detector_source,
            change_reason=change_reason,
            detected_at=ts,
        )

        try:
            with session.begin_nested():
                session.add(record)
                session.flush()
        except IntegrityError as exc:
            if _max_version_number(session, conversation.id, intent_key) is not None:
                raise IntentSeriesAlreadyExistsError(
                    f"Intent series (conversation_id={conversation.id}, "
                    f"intent_key={intent_key!r}) already exists."
                ) from exc
            raise DuplicateIntentVersionError(
                f"Integrity error creating intent series "
                f"(conversation_id={conversation.id}, intent_key={intent_key!r}): {exc}"
            ) from exc

        if "intent_records" not in inspect(conversation).unloaded:
            session.expire(conversation, ["intent_records"])

        return record
    except IntentVersioningError:
        raise
    except SQLAlchemyError as exc:
        raise IntentVersioningError(
            f"Database error creating intent series "
            f"(conversation_id={conversation.id}, intent_key={intent_key!r}): {exc}"
        ) from exc


def add_intent_version(
    session: Session,
    conversation_id: int,
    intent_key: str,
    intent_label: str,
    confidence_score: float,
    detector_source: str,
    *,
    company_id: int | None = None,
    message_id: int | None = None,
    intent_category: str | None = None,
    summary: str | None = None,
    urgency_level: str = "medium",
    status: str = "detected",
    change_reason: str | None = None,
    detected_at: datetime | None = None,
) -> IntentRecord:
    """Append a new version to an existing intent series without deleting history.

    Atomically (within a SAVEPOINT):
      1. Marks the current version ``is_current = False`` and ``status = 'superseded'``.
      2. Inserts the new version with ``version_number = max_version + 1``,
         ``previous_intent_id = previous.id``, and ``is_current = True``.

    Flushing the old row before inserting the new row guarantees SQLite's partial
    unique index ``ux_intents_conv_key_current`` is always satisfied. If the
    insert fails, the savepoint rolls back and the prior row is expired so its
    in-memory state matches the database.

    Raises:
        ValueError: If any field fails domain validation.
        ConversationNotFoundError: If ``conversation_id`` is invalid or missing.
        CompanyMismatchError: If ``company_id`` does not match the conversation.
        MessageConversationMismatchError: If ``message_id`` is missing or belongs
            to a different conversation.
        IntentSeriesNotFoundError: If ``(conversation_id, intent_key)`` does not exist.
        DuplicateIntentVersionError: If a version/current constraint collision occurs.
        IntentVersioningError: If no active version exists or a DB error occurs.
    """
    score = _validate_intent_payload(
        intent_key=intent_key,
        intent_label=intent_label,
        confidence_score=confidence_score,
        detector_source=detector_source,
        intent_category=intent_category,
        urgency_level=urgency_level,
        status=status,
    )
    conversation = _get_validated_conversation(
        session, conversation_id, company_id=company_id
    )
    _validate_message_in_conversation(session, conversation.id, message_id)

    ts = utc_now() if detected_at is None else _normalize_utc(detected_at)

    try:
        max_version = _max_version_number(session, conversation.id, intent_key)
        if max_version is None:
            raise IntentSeriesNotFoundError(
                f"Intent series (conversation_id={conversation.id}, "
                f"intent_key={intent_key!r}) does not exist. "
                "Use create_intent_series() first."
            )

        previous = _find_current_intent(session, conversation.id, intent_key)
        if previous is None:
            raise IntentVersioningError(
                f"Intent series (conversation_id={conversation.id}, "
                f"intent_key={intent_key!r}) has no current active version."
            )

        next_version = max_version + 1
        previous_id = previous.id

        new_record = IntentRecord(
            conversation_id=conversation.id,
            message_id=message_id,
            intent_key=intent_key,
            version_number=next_version,
            previous_intent_id=previous_id,
            is_current=True,
            intent_label=intent_label,
            intent_category=intent_category,
            summary=summary,
            confidence_score=score,
            urgency_level=urgency_level,
            status=status,
            detector_source=detector_source,
            change_reason=change_reason,
            detected_at=ts,
        )

        try:
            with session.begin_nested():
                # Release ux_intents_conv_key_current before inserting the new row.
                previous.is_current = False
                previous.status = "superseded"
                session.flush()

                session.add(new_record)
                session.flush()
        except IntegrityError as exc:
            session.expire(previous)
            raise DuplicateIntentVersionError(
                f"Failed to append version {next_version} for intent series "
                f"(conversation_id={conversation.id}, intent_key={intent_key!r}): {exc}"
            ) from exc
        except SQLAlchemyError as exc:
            session.expire(previous)
            raise IntentVersioningError(
                f"Database error appending version {next_version} for intent series "
                f"(conversation_id={conversation.id}, intent_key={intent_key!r}): {exc}"
            ) from exc

        if "intent_records" not in inspect(conversation).unloaded:
            session.expire(conversation, ["intent_records"])
        if "next_versions" not in inspect(previous).unloaded:
            session.expire(previous, ["next_versions"])

        return new_record
    except IntentVersioningError:
        raise
    except SQLAlchemyError as exc:
        raise IntentVersioningError(
            f"Database error revising intent series "
            f"(conversation_id={conversation.id}, intent_key={intent_key!r}): {exc}"
        ) from exc


def get_current_intent(
    session: Session,
    conversation_id: int,
    intent_key: str,
    *,
    company_id: int | None = None,
) -> IntentRecord | None:
    """Return the active (``is_current=True``) version of an intent series, or ``None``."""
    _validate_non_empty_str(intent_key, "intent_key", 100)
    conversation = _get_validated_conversation(
        session, conversation_id, company_id=company_id
    )
    try:
        return _find_current_intent(session, conversation.id, intent_key)
    except SQLAlchemyError as exc:
        raise IntentVersioningError(
            f"Database error retrieving current intent "
            f"(conversation_id={conversation.id}, intent_key={intent_key!r}): {exc}"
        ) from exc


def get_intent_history(
    session: Session,
    conversation_id: int,
    intent_key: str,
    *,
    company_id: int | None = None,
    descending: bool = False,
) -> list[IntentRecord]:
    """Retrieve all versions of an intent series ordered by ``version_number``.

    Args:
        session: Active SQLAlchemy 2.x ORM session.
        conversation_id: Target conversation primary key.
        intent_key: Logical intent-series identifier.
        company_id: Optional company ID to enforce tenant isolation.
        descending: Return newest-first when ``True``; chronological ascending
            (v1 -> v2 -> ...) when ``False``.
    """
    _validate_non_empty_str(intent_key, "intent_key", 100)
    conversation = _get_validated_conversation(
        session, conversation_id, company_id=company_id
    )
    order_col = (
        IntentRecord.version_number.desc()
        if descending
        else IntentRecord.version_number.asc()
    )
    try:
        stmt = (
            select(IntentRecord)
            .where(
                IntentRecord.conversation_id == conversation.id,
                IntentRecord.intent_key == intent_key,
            )
            .order_by(order_col)
        )
        return list(session.execute(stmt).scalars().all())
    except SQLAlchemyError as exc:
        raise IntentVersioningError(
            f"Database error retrieving intent history "
            f"(conversation_id={conversation.id}, intent_key={intent_key!r}): {exc}"
        ) from exc


def list_current_intents(
    session: Session,
    conversation_id: int,
    *,
    company_id: int | None = None,
) -> list[IntentRecord]:
    """Return the active (``is_current=True``) intent for every series in a conversation."""
    conversation = _get_validated_conversation(
        session, conversation_id, company_id=company_id
    )
    try:
        stmt = (
            select(IntentRecord)
            .where(
                IntentRecord.conversation_id == conversation.id,
                IntentRecord.is_current.is_(True),
            )
            .order_by(IntentRecord.intent_key.asc())
        )
        return list(session.execute(stmt).scalars().all())
    except SQLAlchemyError as exc:
        raise IntentVersioningError(
            f"Database error listing current intents for conversation "
            f"{conversation.id}: {exc}"
        ) from exc


__all__ = [
    "IntentVersioningError",
    "ConversationNotFoundError",
    "CompanyMismatchError",
    "MessageConversationMismatchError",
    "IntentSeriesAlreadyExistsError",
    "IntentSeriesNotFoundError",
    "DuplicateIntentVersionError",
    "VALID_URGENCY_LEVELS",
    "VALID_INTENT_STATUSES",
    "ACTIVE_INTENT_STATUSES",
    "create_intent_series",
    "add_intent_version",
    "get_current_intent",
    "get_intent_history",
    "list_current_intents",
]
