"""Repository protocols and SQLAlchemy engine helper for Sivaranjani S's persistence layer.

Defines the replaceable contract separating ClariX backend services from the team's
authoritative database schema. During Stage 2 development (while the remote database
branch has not yet published ORM implementations), backend services run against the
isolated ``DevSQLAlchemyStore`` adapter implementing these protocols.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from sqlalchemy import Engine, create_engine, event

from clarix.core.enums import ReviewStatus
from clarix.core.schemas import (
    ApprovalRecord,
    AuditEventRecord,
    CommitmentRecord,
    DecisionSnapshot,
    ExecutionEvidence,
    IntentReceipt,
    ReceiptRecord,
    ReviewRecord,
    Stage2DecisionResponse,
)


def create_sqlalchemy_engine(database_url: str, *, echo: bool = False) -> Engine:
    """Create a configured SQLAlchemy 2.x engine with SQLite safety pragmas."""
    is_sqlite = database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False, "timeout": 30} if is_sqlite else {}
    engine = create_engine(database_url, echo=echo, future=True, connect_args=connect_args)

    if is_sqlite:
        is_memory = ":memory:" in database_url

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            if not is_memory:
                cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return engine


@runtime_checkable
class ReceiptRepositoryProtocol(Protocol):
    """Expected persistence operations for versioned Customer Intent Receipts."""

    def get_active_receipt(self, company_id: str, case_id: str) -> IntentReceipt | None:
        """Return the currently active receipt for a case within a tenant."""
        ...

    def get_receipt_by_version(
        self,
        company_id: str,
        case_id: str,
        receipt_version: int,
    ) -> IntentReceipt | None:
        """Return a historical or active receipt by version number."""
        ...

    def save_receipt(self, receipt: IntentReceipt) -> None:
        """Persist a new receipt version and supersede prior active versions."""
        ...


@runtime_checkable
class Stage2ReceiptRepositoryProtocol(Protocol):
    """Full Stage 2 receipt lifecycle repository contract."""

    def get_receipt_record(self, company_id: str, receipt_id: str) -> ReceiptRecord | None: ...

    def get_active_receipt_record(self, company_id: str, case_id: str) -> ReceiptRecord | None: ...

    def list_receipt_history(self, company_id: str, case_id: str) -> list[ReceiptRecord]: ...

    def save_receipt_record(self, record: ReceiptRecord) -> None: ...


@runtime_checkable
class CaseRepositoryProtocol(Protocol):
    """Expected persistence operations for decision snapshots and audit records."""

    def save_decision_snapshot(self, snapshot: DecisionSnapshot) -> None:
        """Persist an immutable DecisionSnapshot for future Decision Replay."""
        ...

    def get_decision_snapshot(
        self,
        company_id: str,
        decision_id: str,
    ) -> DecisionSnapshot | None:
        """Retrieve a recorded decision snapshot scoped by company_id."""
        ...


@runtime_checkable
class DecisionRepositoryProtocol(Protocol):
    """Persistence contract for Stage 2 decision outputs."""

    def save_decision(self, response: Stage2DecisionResponse) -> None: ...

    def get_decision(
        self,
        company_id: str,
        decision_id: str,
    ) -> Stage2DecisionResponse | None: ...


@runtime_checkable
class CommitmentRepositoryProtocol(Protocol):
    """Expected persistence operations for client commitments."""

    def list_commitments(self, company_id: str, case_id: str) -> list[CommitmentRecord]:
        """Return all commitments associated with a company case."""
        ...


@runtime_checkable
class EvidenceRepositoryProtocol(Protocol):
    """Expected persistence operations for execution evidence records."""

    def list_evidence(self, company_id: str, case_id: str) -> list[ExecutionEvidence]:
        """Return all recorded execution evidence artifacts for a case."""
        ...

    def save_evidence(self, evidence: ExecutionEvidence) -> None: ...


@runtime_checkable
class ApprovalRepositoryProtocol(Protocol):
    """Atomic state repository contract for signed single-use approvals."""

    def save_approval(self, record: ApprovalRecord) -> None: ...

    def get_approval(self, company_id: str, approval_id: str) -> ApprovalRecord | None: ...

    def consume_approval_atomically(
        self,
        *,
        company_id: str,
        approval_id: str,
        execution_id: str,
        consumed_at: datetime,
    ) -> bool: ...

    def revoke_approval(
        self,
        *,
        company_id: str,
        approval_id: str,
        revoked_by: str,
        revocation_reason: str,
        revoked_at: datetime,
    ) -> ApprovalRecord | None: ...

    def invalidate_approvals_for_receipt(
        self,
        *,
        company_id: str,
        receipt_id: str,
        reason: str,
        invalidated_at: datetime,
    ) -> list[str]: ...


@runtime_checkable
class ReviewRepositoryProtocol(Protocol):
    """Persistence contract for human review and escalation workflows."""

    def save_review(self, review: ReviewRecord) -> None: ...

    def get_review(self, company_id: str, review_id: str) -> ReviewRecord | None: ...

    def list_reviews(
        self,
        company_id: str,
        *,
        status: ReviewStatus | None = None,
        case_id: str | None = None,
        requested_by: str | None = None,
    ) -> list[ReviewRecord]: ...


@runtime_checkable
class AuditEventRepositoryProtocol(Protocol):
    """Append-only audit trail contract."""

    def append_audit_event(self, event: AuditEventRecord) -> None: ...

    def list_audit_events(
        self,
        company_id: str,
        *,
        case_id: str | None = None,
        event_type: str | None = None,
        limit: int = 100,
    ) -> list[AuditEventRecord]: ...


@runtime_checkable
class EscalationHookProtocol(Protocol):
    """Integration hook for Sivaranjani S's future escalation automation (no external sends)."""

    def on_review_created(self, review: ReviewRecord) -> None: ...

    def on_review_resolved(self, review: ReviewRecord) -> None: ...


class NoOpEscalationHook:
    """Default local development hook recording escalations in memory without external sends."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def on_review_created(self, review: ReviewRecord) -> None:
        self.events.append({"event": "review_created", "review_id": review.review_id})

    def on_review_resolved(self, review: ReviewRecord) -> None:
        self.events.append(
            {
                "event": "review_resolved",
                "review_id": review.review_id,
                "outcome": review.outcome.value if review.outcome else None,
            }
        )
