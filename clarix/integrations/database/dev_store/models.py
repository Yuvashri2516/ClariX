"""Isolated Stage 2 backend development SQLAlchemy ORM models.

IMPORTANT:
These tables are strictly an isolated, replaceable development adapter used while
Sivaranjani S's authoritative team database schema is not yet available on the
remote branch. All tables use the ``dev_`` prefix and default to an ignored local
SQLite file under ``instance/``.
"""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    text,
)
from sqlalchemy.orm import DeclarativeBase


class DevBase(DeclarativeBase):
    """Declarative base exclusively for ClariX's isolated dev SQLite adapter."""


class DevUserRow(DevBase):
    __tablename__ = "dev_users"

    user_id = Column(String(64), primary_key=True)
    email = Column(String(254), nullable=False, unique=True, index=True)
    display_name = Column(String(128), nullable=False)
    company_id = Column(String(64), nullable=False, index=True)
    role = Column(String(32), nullable=False)
    password_hash = Column(Text, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(String(64), nullable=False)


class DevSessionRow(DevBase):
    __tablename__ = "dev_sessions"

    session_id = Column(String(64), primary_key=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    user_id = Column(
        String(64), ForeignKey("dev_users.user_id", ondelete="CASCADE"), nullable=False
    )
    company_id = Column(String(64), nullable=False, index=True)
    role = Column(String(32), nullable=False)
    csrf_token_hash = Column(String(64), nullable=True)
    auth_method = Column(String(16), nullable=False, default="bearer")
    created_at = Column(String(64), nullable=False)
    expires_at = Column(String(64), nullable=False)
    revoked_at = Column(String(64), nullable=True)


class DevCaseRow(DevBase):
    __tablename__ = "dev_cases"

    case_id = Column(String(64), nullable=False, primary_key=True)
    company_id = Column(String(64), nullable=False, primary_key=True)
    client_id = Column(String(64), nullable=False, index=True)
    conversation_id = Column(String(64), nullable=False)
    title = Column(String(200), nullable=False)
    language = Column(String(16), nullable=False, default="en")
    resolution_status = Column(String(32), nullable=False, default="NOT_STARTED")
    created_at = Column(String(64), nullable=False)


class DevReceiptRow(DevBase):
    __tablename__ = "dev_receipts"
    __table_args__ = (
        UniqueConstraint("company_id", "case_id", "receipt_version", name="uq_dev_receipt_ver"),
        Index("ix_dev_receipts_company_case", "company_id", "case_id"),
    )

    receipt_id = Column(String(64), primary_key=True)
    company_id = Column(String(64), nullable=False, index=True)
    case_id = Column(String(64), nullable=False, index=True)
    client_id = Column(String(64), nullable=False, index=True)
    conversation_id = Column(String(64), nullable=False)
    receipt_version = Column(Integer, nullable=False)
    status = Column(String(32), nullable=False, index=True)
    is_active = Column(Boolean, nullable=False, default=True)
    row_version = Column(Integer, nullable=False, default=1)
    payload_json = Column(Text, nullable=False)
    created_at = Column(String(64), nullable=False)
    confirmed_at = Column(String(64), nullable=True)
    expires_at = Column(String(64), nullable=True)
    superseded_by_receipt_id = Column(String(64), nullable=True)


class DevCommitmentRow(DevBase):
    __tablename__ = "dev_commitments"

    commitment_id = Column(String(64), primary_key=True)
    company_id = Column(String(64), nullable=False, index=True)
    case_id = Column(String(64), nullable=False, index=True)
    payload_json = Column(Text, nullable=False)
    created_at = Column(String(64), nullable=False)


class DevEvidenceRow(DevBase):
    __tablename__ = "dev_evidence"

    evidence_id = Column(String(64), primary_key=True)
    company_id = Column(String(64), nullable=False, index=True)
    case_id = Column(String(64), nullable=False, index=True)
    action_execution_id = Column(String(64), nullable=False, index=True)
    verified = Column(Boolean, nullable=False, default=False)
    payload_json = Column(Text, nullable=False)
    created_at = Column(String(64), nullable=False)


class DevDecisionRow(DevBase):
    __tablename__ = "dev_decisions"

    decision_id = Column(String(64), primary_key=True)
    company_id = Column(String(64), nullable=False, index=True)
    case_id = Column(String(64), nullable=False, index=True)
    receipt_id = Column(String(64), nullable=True)
    receipt_version = Column(Integer, nullable=True)
    decision = Column(String(32), nullable=False)
    risk_level = Column(String(32), nullable=False)
    snapshot_id = Column(String(64), nullable=False)
    response_json = Column(Text, nullable=False)
    created_at = Column(String(64), nullable=False)


class DevDecisionSnapshotRow(DevBase):
    """Append-only table enforced by SQLite triggers so historical snapshots cannot mutate."""

    __tablename__ = "dev_decision_snapshots"

    snapshot_id = Column(String(64), primary_key=True)
    decision_id = Column(String(64), nullable=False, unique=True, index=True)
    company_id = Column(String(64), nullable=False, index=True)
    case_id = Column(String(64), nullable=False, index=True)
    receipt_id = Column(String(64), nullable=True)
    receipt_version = Column(Integer, nullable=True)
    policy_version = Column(String(64), nullable=False)
    engine_version = Column(String(64), nullable=False)
    snapshot_json = Column(Text, nullable=False)
    created_at = Column(String(64), nullable=False)


class DevApprovalRow(DevBase):
    __tablename__ = "dev_approvals"

    approval_id = Column(String(64), primary_key=True)
    decision_id = Column(String(64), nullable=False, index=True)
    company_id = Column(String(64), nullable=False, index=True)
    case_id = Column(String(64), nullable=False, index=True)
    receipt_id = Column(String(64), nullable=False, index=True)
    receipt_version = Column(Integer, nullable=False)
    action_type = Column(String(64), nullable=False)
    target_service = Column(String(128), nullable=False)
    params_hash = Column(String(64), nullable=False)
    authorized_actor_id = Column(String(64), nullable=False)
    policy_version = Column(String(64), nullable=False)
    audience = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False, index=True)
    single_use = Column(Boolean, nullable=False, default=True)
    token_fingerprint = Column(String(64), nullable=False)
    issued_at = Column(String(64), nullable=False)
    expires_at = Column(String(64), nullable=False)
    consumed_at = Column(String(64), nullable=True)
    revoked_at = Column(String(64), nullable=True)
    revoked_by = Column(String(64), nullable=True)
    revocation_reason = Column(Text, nullable=True)
    execution_id = Column(String(64), nullable=True)


class DevExecutionRow(DevBase):
    __tablename__ = "dev_executions"
    __table_args__ = (
        Index("ix_dev_executions_company_case_fp", "company_id", "case_id", "action_fingerprint"),
    )

    execution_id = Column(String(64), primary_key=True)
    approval_id = Column(String(64), nullable=False, unique=True)
    idempotency_key = Column(String(128), nullable=False)
    company_id = Column(String(64), nullable=False, index=True)
    case_id = Column(String(64), nullable=False, index=True)
    receipt_id = Column(String(64), nullable=False)
    receipt_version = Column(Integer, nullable=False)
    action_fingerprint = Column(String(64), nullable=False)
    action_type = Column(String(64), nullable=False)
    target_service = Column(String(128), nullable=False)
    status = Column(String(32), nullable=False)
    result_json = Column(Text, nullable=False)
    executed_by = Column(String(64), nullable=False)
    executed_at = Column(String(64), nullable=False)


class DevIdempotencyRow(DevBase):
    __tablename__ = "dev_idempotency_keys"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "actor_id",
            "operation",
            "idempotency_key",
            name="uq_dev_idempotency_scope",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(String(64), nullable=False, index=True)
    actor_id = Column(String(64), nullable=False)
    operation = Column(String(64), nullable=False)
    idempotency_key = Column(String(128), nullable=False)
    request_hash = Column(String(64), nullable=False)
    execution_id = Column(String(64), nullable=True)
    status_code = Column(Integer, nullable=False)
    response_json = Column(Text, nullable=False)
    created_at = Column(String(64), nullable=False)


class DevReviewRow(DevBase):
    __tablename__ = "dev_reviews"

    review_id = Column(String(64), primary_key=True)
    company_id = Column(String(64), nullable=False, index=True)
    case_id = Column(String(64), nullable=False, index=True)
    decision_id = Column(String(64), nullable=True)
    receipt_id = Column(String(64), nullable=True)
    status = Column(String(32), nullable=False, index=True)
    requested_by = Column(String(64), nullable=False)
    payload_json = Column(Text, nullable=False)
    created_at = Column(String(64), nullable=False)
    updated_at = Column(String(64), nullable=False)


class DevAuditEventRow(DevBase):
    """Append-only table enforced by SQLite triggers for tamper-evident local audit logs."""

    __tablename__ = "dev_audit_events"

    event_id = Column(String(64), primary_key=True)
    correlation_id = Column(String(64), nullable=False, index=True)
    company_id = Column(String(64), nullable=True, index=True)
    case_id = Column(String(64), nullable=True, index=True)
    actor_id = Column(String(64), nullable=True)
    actor_role = Column(String(32), nullable=True)
    event_type = Column(String(64), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(64), nullable=False)
    details_json = Column(Text, nullable=False)
    created_at = Column(String(64), nullable=False)


def install_append_only_triggers(connection) -> None:
    """Install SQLite triggers preventing UPDATE or DELETE on immutable tables."""
    if connection.dialect.name != "sqlite":
        return
    statements = [
        """
        CREATE TRIGGER IF NOT EXISTS trg_dev_snapshots_no_update
        BEFORE UPDATE ON dev_decision_snapshots
        BEGIN
            SELECT RAISE(ABORT, 'dev_decision_snapshots is append-only');
        END
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_dev_snapshots_no_delete
        BEFORE DELETE ON dev_decision_snapshots
        BEGIN
            SELECT RAISE(ABORT, 'dev_decision_snapshots is append-only');
        END
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_dev_audit_no_update
        BEFORE UPDATE ON dev_audit_events
        BEGIN
            SELECT RAISE(ABORT, 'dev_audit_events is append-only');
        END
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_dev_audit_no_delete
        BEFORE DELETE ON dev_audit_events
        BEGIN
            SELECT RAISE(ABORT, 'dev_audit_events is append-only');
        END
        """,
    ]
    for stmt in statements:
        connection.execute(text(stmt))


@event.listens_for(DevBase.metadata, "after_create")
def _on_after_create(_target, connection, **_kw) -> None:
    install_append_only_triggers(connection)
