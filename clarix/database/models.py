"""SQLAlchemy 2.x ORM models and relationships for ClariX."""

from __future__ import annotations

from datetime import datetime, timezone
import sqlite3
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Engine,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    event,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection: Any, connection_record: Any) -> None:
    """Configure SQLite foreign keys and explicit transaction handling per connection."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        # Disable pysqlite's implicit transaction handling so SAVEPOINTs roll back cleanly.
        dbapi_connection.isolation_level = None
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys = ON")
        finally:
            cursor.close()


@event.listens_for(Engine, "begin")
def _emit_sqlite_begin(conn: Any) -> None:
    """Emit explicit BEGIN for SQLite when pysqlite implicit BEGIN is disabled."""
    if conn.dialect.name == "sqlite":
        conn.exec_driver_sql("BEGIN")


class Base(DeclarativeBase):
    """Declarative base class for all ClariX ORM models."""


class Company(Base):
    """Tenant or simulated client company with its own policy configuration."""

    __tablename__ = "companies"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'inactive', 'suspended')",
            name="ck_companies_status",
        ),
        Index("ux_companies_company_code", "company_code", unique=True),
        Index("ix_companies_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    industry: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", server_default="active"
    )
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, default="UTC", server_default="UTC"
    )
    policy_config_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    # Relationships (ON DELETE RESTRICT on children -> passive_deletes="all")
    customers: Mapped[list[Customer]] = relationship(
        back_populates="company",
        passive_deletes="all",
    )
    conversations: Mapped[list[Conversation]] = relationship(
        back_populates="company",
        passive_deletes="all",
        overlaps="conversations,customer",
    )


class Customer(Base):
    """Customer belonging to a single company monitored by ClariX."""

    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("id", "company_id", name="uq_customers_id_company_id"),
        CheckConstraint(
            "status IN ('active', 'inactive', 'blocked')",
            name="ck_customers_status",
        ),
        Index("ix_customers_company_id", "company_id"),
        Index(
            "ux_customers_company_ext_ref",
            "company_id",
            "external_ref",
            unique=True,
            sqlite_where=text("external_ref IS NOT NULL"),
            postgresql_where=text("external_ref IS NOT NULL"),
        ),
        Index(
            "ux_customers_company_email",
            "company_id",
            "email",
            unique=True,
            sqlite_where=text("email IS NOT NULL"),
            postgresql_where=text("email IS NOT NULL"),
        ),
        Index("ix_customers_company_status", "company_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("companies.id", ondelete="RESTRICT", name="fk_customers_company_id"),
        nullable=False,
    )
    external_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", server_default="active"
    )
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    # Relationships
    company: Mapped[Company] = relationship(back_populates="customers")
    conversations: Mapped[list[Conversation]] = relationship(
        back_populates="customer",
        passive_deletes="all",
        overlaps="company,conversations",
    )


class Conversation(Base):
    """Communication thread scoped to a company and one of its customers."""

    __tablename__ = "conversations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["customer_id", "company_id"],
            ["customers.id", "customers.company_id"],
            ondelete="RESTRICT",
            onupdate="RESTRICT",
            name="fk_conversations_customer_company",
        ),
        CheckConstraint(
            "channel IN ('email', 'chat', 'phone', 'sms', 'ticket', 'other')",
            name="ck_conversations_channel",
        ),
        CheckConstraint(
            "status IN ('open', 'monitoring', 'resolved', 'closed', 'escalated')",
            name="ck_conversations_status",
        ),
        CheckConstraint(
            "closed_at IS NULL OR closed_at >= started_at",
            name="ck_conversations_closed_after_started",
        ),
        Index(
            "ux_conversations_company_channel_ext_thread",
            "company_id",
            "channel",
            "external_thread_id",
            unique=True,
            sqlite_where=text("external_thread_id IS NOT NULL"),
            postgresql_where=text("external_thread_id IS NOT NULL"),
        ),
        Index(
            "ix_conversations_company_status_last_msg",
            "company_id",
            "status",
            text("last_message_at DESC"),
        ),
        Index("ix_conversations_customer_company", "customer_id", "company_id"),
        Index(
            "ix_conversations_status_last_msg",
            "status",
            text("last_message_at DESC"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "companies.id", ondelete="RESTRICT", name="fk_conversations_company_id"
        ),
        nullable=False,
    )
    customer_id: Mapped[int] = mapped_column(Integer, nullable=False)
    external_thread_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    channel: Mapped[str] = mapped_column(String(30), nullable=False)
    subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="open", server_default="open"
    )
    assigned_agent: Mapped[str | None] = mapped_column(String(120), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_message_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    # Relationships
    company: Mapped[Company] = relationship(
        back_populates="conversations",
        overlaps="conversations,customer",
    )
    customer: Mapped[Customer] = relationship(
        back_populates="conversations",
        overlaps="company,conversations",
    )
    messages: Mapped[list[ConversationMessage]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ConversationMessage.sequence_number",
    )
    intent_records: Mapped[list[IntentRecord]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    commitments: Mapped[list[Commitment]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ConversationMessage(Base):
    """Immutable, ordered message or transcript entry inside a conversation."""

    __tablename__ = "conversation_messages"
    __table_args__ = (
        UniqueConstraint(
            "conversation_id", "sequence_number", name="ux_messages_conv_seq"
        ),
        CheckConstraint(
            "sender_type IN ('customer', 'agent', 'system', 'bot')",
            name="ck_messages_sender_type",
        ),
        CheckConstraint(
            "sequence_number >= 1",
            name="ck_messages_sequence_positive",
        ),
        CheckConstraint(
            "content_type IN ('text/plain', 'text/html', 'transcript')",
            name="ck_messages_content_type",
        ),
        Index(
            "ux_messages_conv_ext_msg",
            "conversation_id",
            "external_message_id",
            unique=True,
            sqlite_where=text("external_message_id IS NOT NULL"),
            postgresql_where=text("external_message_id IS NOT NULL"),
        ),
        Index("ix_messages_conv_sent_at", "conversation_id", "sent_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "conversations.id",
            ondelete="CASCADE",
            name="fk_messages_conversation_id",
        ),
        nullable=False,
    )
    external_message_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    sender_type: Mapped[str] = mapped_column(String(20), nullable=False)
    sender_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    content_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="text/plain", server_default="text/plain"
    )
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    # Relationships
    conversation: Mapped[Conversation] = relationship(back_populates="messages")
    triggered_intents: Mapped[list[IntentRecord]] = relationship(
        back_populates="message",
        passive_deletes=True,
    )
    sourced_commitments: Mapped[list[Commitment]] = relationship(
        back_populates="source_message",
        passive_deletes=True,
    )
    evidence_outcomes: Mapped[list[Outcome]] = relationship(
        back_populates="evidence_message",
        passive_deletes=True,
    )


class IntentRecord(Base):
    """Versioned customer intent extracted from a conversation (per intent_key series)."""

    __tablename__ = "intent_records"
    __table_args__ = (
        UniqueConstraint(
            "conversation_id",
            "intent_key",
            "version_number",
            name="uq_intents_conv_key_version",
        ),
        CheckConstraint(
            "version_number >= 1",
            name="ck_intents_version_positive",
        ),
        CheckConstraint(
            "is_current IN (0, 1)",
            name="ck_intents_is_current_bool",
        ),
        CheckConstraint(
            "confidence_score >= 0.0 AND confidence_score <= 1.0",
            name="ck_intents_confidence_range",
        ),
        CheckConstraint(
            "urgency_level IN ('low', 'medium', 'high', 'critical')",
            name="ck_intents_urgency_level",
        ),
        CheckConstraint(
            "status IN ("
            "'detected', 'confirmed', 'overridden', "
            "'resolved', 'dismissed', 'superseded')",
            name="ck_intents_status",
        ),
        Index(
            "ux_intents_conv_key_current",
            "conversation_id",
            "intent_key",
            unique=True,
            sqlite_where=text("is_current = 1"),
            postgresql_where=text("is_current IS TRUE"),
        ),
        Index(
            "ix_intents_conv_key_version_desc",
            "conversation_id",
            "intent_key",
            text("version_number DESC"),
        ),
        Index("ix_intents_conversation_id", "conversation_id"),
        Index("ix_intents_label_status", "intent_label", "status"),
        Index("ix_intents_urgency_status", "urgency_level", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "conversations.id",
            ondelete="CASCADE",
            name="fk_intents_conversation_id",
        ),
        nullable=False,
    )
    message_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "conversation_messages.id",
            ondelete="SET NULL",
            name="fk_intents_message_id",
        ),
        nullable=True,
    )
    intent_key: Mapped[str] = mapped_column(String(100), nullable=False)
    version_number: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    previous_intent_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "intent_records.id",
            ondelete="SET NULL",
            name="fk_intents_previous_intent_id",
        ),
        nullable=True,
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("1")
    )
    intent_label: Mapped[str] = mapped_column(String(100), nullable=False)
    intent_category: Mapped[str | None] = mapped_column(String(60), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    urgency_level: Mapped[str] = mapped_column(
        String(20), nullable=False, default="medium", server_default="medium"
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="detected", server_default="detected"
    )
    detector_source: Mapped[str] = mapped_column(String(50), nullable=False)
    change_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    # Relationships
    conversation: Mapped[Conversation] = relationship(back_populates="intent_records")
    message: Mapped[ConversationMessage | None] = relationship(
        back_populates="triggered_intents"
    )
    previous_intent: Mapped[IntentRecord | None] = relationship(
        remote_side=[id],
        foreign_keys=[previous_intent_id],
        back_populates="next_versions",
    )
    next_versions: Mapped[list[IntentRecord]] = relationship(
        foreign_keys=[previous_intent_id],
        back_populates="previous_intent",
        passive_deletes=True,
    )
    commitments: Mapped[list[Commitment]] = relationship(
        back_populates="intent_record",
        passive_deletes=True,
    )


class Commitment(Base):
    """Trackable promise or action committed during a customer conversation."""

    __tablename__ = "commitments"
    __table_args__ = (
        CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'critical')",
            name="ck_commitments_priority",
        ),
        CheckConstraint(
            "status IN ('open', 'in_progress', 'fulfilled', 'breached', 'cancelled', 'disputed')",
            name="ck_commitments_status",
        ),
        CheckConstraint(
            "due_at IS NULL OR due_at >= promised_at",
            name="ck_commitments_due_after_promised",
        ),
        CheckConstraint(
            "verification_confidence IS NULL OR "
            "(verification_confidence >= 0.0 AND verification_confidence <= 1.0)",
            name="ck_commitments_verification_confidence_range",
        ),
        Index("ix_commitments_conversation_id", "conversation_id"),
        Index("ix_commitments_intent_record_id", "intent_record_id"),
        Index("ix_commitments_status_due_at", "status", "due_at"),
        Index("ix_commitments_owner_status", "owner", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "conversations.id",
            ondelete="CASCADE",
            name="fk_commitments_conversation_id",
        ),
        nullable=False,
    )
    intent_record_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "intent_records.id",
            ondelete="SET NULL",
            name="fk_commitments_intent_record_id",
        ),
        nullable=True,
    )
    source_message_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "conversation_messages.id",
            ondelete="SET NULL",
            name="fk_commitments_source_message_id",
        ),
        nullable=True,
    )
    commitment_type: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    priority: Mapped[str] = mapped_column(
        String(20), nullable=False, default="medium", server_default="medium"
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="open", server_default="open"
    )
    promised_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    fulfilled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verification_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    # Relationships
    conversation: Mapped[Conversation] = relationship(back_populates="commitments")
    intent_record: Mapped[IntentRecord | None] = relationship(
        back_populates="commitments"
    )
    source_message: Mapped[ConversationMessage | None] = relationship(
        back_populates="sourced_commitments"
    )
    outcomes: Mapped[list[Outcome]] = relationship(
        back_populates="commitment",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Outcome(Base):
    """Verification attempt or final verdict for a commitment."""

    __tablename__ = "outcomes"
    __table_args__ = (
        CheckConstraint(
            "outcome_status IN ("
            "'pending_verification', 'verified_fulfilled', 'partially_fulfilled', "
            "'unfulfilled', 'breached', 'inconclusive')",
            name="ck_outcomes_status",
        ),
        CheckConstraint(
            "verification_method IN ("
            "'automated_check', 'customer_confirmation', 'external_webhook', "
            "'manual_review', 'sla_timeout')",
            name="ck_outcomes_verification_method",
        ),
        CheckConstraint(
            "confidence_score IS NULL OR "
            "(confidence_score >= 0.0 AND confidence_score <= 1.0)",
            name="ck_outcomes_confidence_range",
        ),
        CheckConstraint("is_final IN (0, 1)", name="ck_outcomes_is_final_bool"),
        Index(
            "ux_outcomes_commitment_final",
            "commitment_id",
            unique=True,
            sqlite_where=text("is_final = 1"),
            postgresql_where=text("is_final IS TRUE"),
        ),
        Index(
            "ix_outcomes_commitment_verified_at",
            "commitment_id",
            text("verified_at DESC"),
        ),
        Index(
            "ix_outcomes_status_verified_at",
            "outcome_status",
            text("verified_at DESC"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    commitment_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "commitments.id",
            ondelete="CASCADE",
            name="fk_outcomes_commitment_id",
        ),
        nullable=False,
    )
    evidence_message_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "conversation_messages.id",
            ondelete="SET NULL",
            name="fk_outcomes_evidence_message_id",
        ),
        nullable=True,
    )
    outcome_status: Mapped[str] = mapped_column(String(30), nullable=False)
    verification_method: Mapped[str] = mapped_column(String(40), nullable=False)
    verified_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    is_final: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("0")
    )
    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    # Relationships
    commitment: Mapped[Commitment] = relationship(back_populates="outcomes")
    evidence_message: Mapped[ConversationMessage | None] = relationship(
        back_populates="evidence_outcomes"
    )


class AuditLog(Base):
    """Append-only polymorphic audit trail across ClariX domain entities."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint(
            "entity_type IN ("
            "'company', 'customer', 'conversation', 'message', "
            "'intent_record', 'commitment', 'outcome')",
            name="ck_audit_logs_entity_type",
        ),
        CheckConstraint(
            "actor_type IN ("
            "'system', 'automation', 'agent', 'admin', 'customer', 'api')",
            name="ck_audit_logs_actor_type",
        ),
        Index(
            "ix_audit_entity_created",
            "entity_type",
            "entity_id",
            text("created_at DESC"),
        ),
        Index(
            "ux_audit_commitment_overdue_alert",
            "entity_type",
            "entity_id",
            "action",
            "actor_type",
            unique=True,
            sqlite_where=text(
                "entity_type = 'commitment' AND action = 'overdue_deadline_alert' "
                "AND actor_type = 'automation'"
            ),
            postgresql_where=text(
                "entity_type = 'commitment' AND action = 'overdue_deadline_alert' "
                "AND actor_type = 'automation'"
            ),
        ),
        Index("ix_audit_correlation_id", "correlation_id"),
        Index(
            "ix_audit_actor_created",
            "actor_type",
            "actor_id",
            text("created_at DESC"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(30), nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    previous_state_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )
    new_state_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


__all__ = [
    "Base",
    "Company",
    "Customer",
    "Conversation",
    "ConversationMessage",
    "IntentRecord",
    "Commitment",
    "Outcome",
    "AuditLog",
    "utc_now",
]
