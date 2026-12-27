"""Conversation memory module for storing and retrieving ClariX messages."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from clarix.database.models import Conversation, ConversationMessage, utc_now

VALID_SENDER_TYPES: frozenset[str] = frozenset({"customer", "agent", "system", "bot"})
VALID_CONTENT_TYPES: frozenset[str] = frozenset(
    {"text/plain", "text/html", "transcript"}
)


class ConversationMemoryError(Exception):
    """Base exception for conversation memory operations."""


class ConversationNotFoundError(ConversationMemoryError):
    """Raised when a target conversation does not exist or its ID is invalid."""


class CompanyMismatchError(ConversationMemoryError):
    """Raised when a conversation does not belong to the specified company."""


class DuplicateSequenceError(ConversationMemoryError):
    """Raised when an explicit sequence_number already exists in a conversation."""


def _validate_positive_int(value: int, field_name: str) -> None:
    """Ensure an integer parameter is strictly positive (and not a bool)."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer, got {value!r}.")


def _normalize_utc(dt: datetime) -> datetime:
    """Normalize naive or aware datetimes to timezone-aware UTC for comparisons."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_validated_conversation(
    session: Session,
    conversation_id: int,
    company_id: int | None = None,
) -> Conversation:
    """Fetch a conversation and validate its existence and optional company scope.

    Args:
        session: Active SQLAlchemy 2.x ORM session.
        conversation_id: Primary key of the conversation.
        company_id: Optional company ID to enforce tenant isolation.

    Returns:
        The matching ``Conversation`` ORM instance.

    Raises:
        ConversationNotFoundError: If ``conversation_id`` is invalid or missing.
        CompanyMismatchError: If ``company_id`` does not match the conversation.
        ConversationMemoryError: If a database error occurs during lookup.
    """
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
        raise ConversationMemoryError(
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


def _find_by_external_id(
    session: Session,
    conversation_id: int,
    external_message_id: str,
) -> ConversationMessage | None:
    """Look up a message by (conversation_id, external_message_id)."""
    stmt = select(ConversationMessage).where(
        ConversationMessage.conversation_id == conversation_id,
        ConversationMessage.external_message_id == external_message_id,
    )
    return session.execute(stmt).scalar_one_or_none()


def _next_sequence_number(session: Session, conversation_id: int) -> int:
    """Return the next 1-based sequence_number for a conversation."""
    stmt = select(func.max(ConversationMessage.sequence_number)).where(
        ConversationMessage.conversation_id == conversation_id
    )
    current_max = session.execute(stmt).scalar_one_or_none()
    return 1 if current_max is None else int(current_max) + 1


def get_message_by_external_id(
    session: Session,
    conversation_id: int,
    external_message_id: str,
    *,
    company_id: int | None = None,
) -> ConversationMessage | None:
    """Retrieve a single message by its external ID within a conversation.

    Args:
        session: Active SQLAlchemy 2.x ORM session.
        conversation_id: Target conversation primary key.
        external_message_id: Source-system message identifier.
        company_id: Optional company ID to verify tenant ownership.

    Returns:
        The matching ``ConversationMessage`` if present, otherwise ``None``.

    Raises:
        ValueError: If ``external_message_id`` is empty or whitespace.
        ConversationNotFoundError: If ``conversation_id`` is invalid or missing.
        CompanyMismatchError: If ``company_id`` does not match the conversation.
        ConversationMemoryError: If a database error occurs.
    """
    if not isinstance(external_message_id, str) or not external_message_id.strip():
        raise ValueError("external_message_id must be a non-empty string.")

    _get_validated_conversation(session, conversation_id, company_id=company_id)

    try:
        return _find_by_external_id(session, conversation_id, external_message_id)
    except SQLAlchemyError as exc:
        raise ConversationMemoryError(
            f"Database error while querying external_message_id="
            f"{external_message_id!r} in conversation {conversation_id}: {exc}"
        ) from exc


def store_message(
    session: Session,
    conversation_id: int,
    body: str,
    sender_type: str = "customer",
    *,
    company_id: int | None = None,
    external_message_id: str | None = None,
    sender_name: str | None = None,
    sequence_number: int | None = None,
    content_type: str = "text/plain",
    metadata_json: dict[str, Any] | None = None,
    sent_at: datetime | None = None,
) -> ConversationMessage:
    """Persist a message in a conversation with idempotent duplicate protection.

    If ``external_message_id`` is provided and already exists within the same
    conversation, the existing ``ConversationMessage`` record is returned
    unchanged without inserting a duplicate. Concurrent duplicate inserts are
    handled safely using a SAVEPOINT (``session.begin_nested()``).

    This function flushes changes to the active transaction but does not call
    ``session.commit()``, allowing callers to compose larger transactions.

    Args:
        session: Active SQLAlchemy 2.x ORM session.
        conversation_id: Target conversation primary key.
        body: Raw or normalized message text/transcript.
        sender_type: Role of the sender (``'customer'``, ``'agent'``,
            ``'system'``, or ``'bot'``). Defaults to ``'customer'``.
        company_id: Optional company ID to enforce tenant ownership before writing.
        external_message_id: Optional source-system message ID for deduplication.
        sender_name: Optional display name or handle of the sender.
        sequence_number: Optional explicit 1-based position. Auto-assigned as
            ``max(sequence_number) + 1`` when omitted.
        content_type: Format of ``body`` (``'text/plain'``, ``'text/html'``, or
            ``'transcript'``). Defaults to ``'text/plain'``.
        metadata_json: Optional structured metadata dictionary.
        sent_at: Optional message send timestamp (defaults to current UTC time).

    Returns:
        The newly created or existing (deduplicated) ``ConversationMessage``.

    Raises:
        ValueError: If message fields fail validation.
        ConversationNotFoundError: If ``conversation_id`` is invalid or missing.
        CompanyMismatchError: If ``company_id`` does not match the conversation.
        DuplicateSequenceError: If an explicit ``sequence_number`` conflicts with
            an existing message in the same conversation.
        ConversationMemoryError: If a database error prevents persistence.
    """
    if not isinstance(body, str) or not body.strip():
        raise ValueError("body must be a non-empty string.")
    if sender_type not in VALID_SENDER_TYPES:
        raise ValueError(
            f"Invalid sender_type {sender_type!r}. "
            f"Expected one of {sorted(VALID_SENDER_TYPES)}."
        )
    if content_type not in VALID_CONTENT_TYPES:
        raise ValueError(
            f"Invalid content_type {content_type!r}. "
            f"Expected one of {sorted(VALID_CONTENT_TYPES)}."
        )
    if external_message_id is not None and (
        not isinstance(external_message_id, str) or not external_message_id.strip()
    ):
        raise ValueError("external_message_id must be a non-empty string when provided.")
    if sequence_number is not None:
        _validate_positive_int(sequence_number, "sequence_number")

    conversation = _get_validated_conversation(
        session, conversation_id, company_id=company_id
    )

    message_sent_at = utc_now() if sent_at is None else _normalize_utc(sent_at)

    try:
        # Fast-path idempotency check before allocating a sequence number.
        if external_message_id is not None:
            existing = _find_by_external_id(
                session, conversation.id, external_message_id
            )
            if existing is not None:
                return existing

        resolved_seq = (
            _next_sequence_number(session, conversation.id)
            if sequence_number is None
            else sequence_number
        )

        message = ConversationMessage(
            conversation_id=conversation.id,
            external_message_id=external_message_id,
            sender_type=sender_type,
            sender_name=sender_name,
            sequence_number=resolved_seq,
            body=body,
            content_type=content_type,
            metadata_json=metadata_json,
            sent_at=message_sent_at,
        )

        try:
            with session.begin_nested():
                session.add(message)
                session.flush()
        except IntegrityError as exc:
            # Handle race condition on (conversation_id, external_message_id).
            if external_message_id is not None:
                existing = _find_by_external_id(
                    session, conversation.id, external_message_id
                )
                if existing is not None:
                    return existing
            if sequence_number is not None and "sequence_number" in str(exc.orig):
                raise DuplicateSequenceError(
                    f"sequence_number={sequence_number} already exists in "
                    f"conversation id={conversation.id}."
                ) from exc
            raise ConversationMemoryError(
                f"Integrity error storing message in conversation "
                f"id={conversation.id}: {exc}"
            ) from exc

        # Keep an already-loaded relationship collection consistent.
        if "messages" not in inspect(conversation).unloaded:
            session.expire(conversation, ["messages"])

        # Keep conversation.last_message_at synchronized with the newest message.
        if conversation.last_message_at is None or message_sent_at > _normalize_utc(
            conversation.last_message_at
        ):
            conversation.last_message_at = message_sent_at
            session.flush()

        return message
    except ConversationMemoryError:
        raise
    except SQLAlchemyError as exc:
        raise ConversationMemoryError(
            f"Database error while storing message in conversation "
            f"id={conversation.id}: {exc}"
        ) from exc


def get_conversation_messages(
    session: Session,
    conversation_id: int,
    *,
    company_id: int | None = None,
) -> list[ConversationMessage]:
    """Retrieve all messages in a conversation ordered by ``sequence_number``.

    Args:
        session: Active SQLAlchemy 2.x ORM session.
        conversation_id: Target conversation primary key.
        company_id: Optional company ID to enforce tenant isolation.

    Returns:
        Ordered list of ``ConversationMessage`` objects (ascending sequence).

    Raises:
        ConversationNotFoundError: If ``conversation_id`` is invalid or missing.
        CompanyMismatchError: If ``company_id`` does not match the conversation.
        ConversationMemoryError: If a database error occurs.
    """
    _get_validated_conversation(session, conversation_id, company_id=company_id)

    try:
        stmt = (
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conversation_id)
            .order_by(ConversationMessage.sequence_number.asc())
        )
        return list(session.execute(stmt).scalars().all())
    except SQLAlchemyError as exc:
        raise ConversationMemoryError(
            f"Database error while retrieving messages for conversation "
            f"{conversation_id}: {exc}"
        ) from exc


def get_recent_history(
    session: Session,
    conversation_id: int,
    limit: int = 20,
    *,
    company_id: int | None = None,
) -> list[ConversationMessage]:
    """Retrieve the most recent ``limit`` messages in chronological order.

    Fetches the latest messages using descending ``sequence_number`` order and
    returns them reversed (ascending ``sequence_number``) so callers receive
    natural conversation reading order.

    Args:
        session: Active SQLAlchemy 2.x ORM session.
        conversation_id: Target conversation primary key.
        limit: Maximum number of recent messages to return (must be > 0).
        company_id: Optional company ID to enforce tenant isolation.

    Returns:
        Up to ``limit`` most recent ``ConversationMessage`` objects ordered
        from oldest to newest.

    Raises:
        ValueError: If ``limit`` is not a positive integer.
        ConversationNotFoundError: If ``conversation_id`` is invalid or missing.
        CompanyMismatchError: If ``company_id`` does not match the conversation.
        ConversationMemoryError: If a database error occurs.
    """
    _validate_positive_int(limit, "limit")
    _get_validated_conversation(session, conversation_id, company_id=company_id)

    try:
        stmt = (
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conversation_id)
            .order_by(ConversationMessage.sequence_number.desc())
            .limit(limit)
        )
        recent_desc = list(session.execute(stmt).scalars().all())
        recent_desc.reverse()
        return recent_desc
    except SQLAlchemyError as exc:
        raise ConversationMemoryError(
            f"Database error while retrieving recent history for conversation "
            f"{conversation_id}: {exc}"
        ) from exc


__all__ = [
    "ConversationMemoryError",
    "ConversationNotFoundError",
    "CompanyMismatchError",
    "DuplicateSequenceError",
    "VALID_SENDER_TYPES",
    "VALID_CONTENT_TYPES",
    "store_message",
    "get_conversation_messages",
    "get_recent_history",
    "get_message_by_external_id",
]
