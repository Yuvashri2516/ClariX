"""Schemas representing client input, trusted internal AI results, and intent receipts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field, field_validator

from clarix.core.enums import ActionType, AmbiguityFlag, EnvironmentType
from clarix.core.schemas.common import ClariXBaseModel, ensure_utc


class ClientMessage(ClariXBaseModel):
    """External client communication payload.

    Intentionally excludes privileged fields such as role, confidence, confirmed
    status, or approval tokens so untrusted callers cannot self-authorize.
    """

    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    message_id: str = Field(..., min_length=1, max_length=64)
    sender_id: str = Field(..., min_length=1, max_length=64)
    language: str = Field(default="en", min_length=2, max_length=16)
    channel: str = Field(default="email", min_length=1, max_length=32)
    text: str = Field(..., min_length=1, max_length=10_000)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class ActionSpec(ClariXBaseModel):
    """Structured action intent extracted from client text or policy records."""

    action_type: ActionType
    target_service: str | None = Field(default=None, max_length=128)
    project_id: str | None = Field(default=None, max_length=64)
    build_version: str | None = Field(default=None, max_length=64)
    environment: EnvironmentType = EnvironmentType.UNSPECIFIED
    scope: list[str] = Field(default_factory=list)
    access_level: str | None = Field(default=None, max_length=32)
    summary: str = Field(..., min_length=1, max_length=500)


class RejectedAction(ClariXBaseModel):
    """Explicit client prohibition extracted from communication."""

    action_type: ActionType | None = None
    target_service: str | None = Field(default=None, max_length=128)
    project_id: str | None = Field(default=None, max_length=64)
    environment: EnvironmentType | None = None
    scope_item: str | None = Field(default=None, max_length=64)
    access_level: str | None = Field(default=None, max_length=32)
    build_version: str | None = Field(default=None, max_length=64)
    source_quote: str = Field(..., min_length=1, max_length=500)
    reason: str = Field(..., min_length=1, max_length=500)


class AIIntentResult(ClariXBaseModel):
    """Trusted internal contract expected from Yuvashri N's AI/NLP module.

    Must never be accepted directly from unauthenticated external clients as
    authoritative truth.
    """

    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    source_message_ids: list[str] = Field(..., min_length=1)
    detected_language: str = Field(..., min_length=2, max_length=16)
    translated_text: str | None = Field(default=None, max_length=10_000)
    requested_action: ActionSpec | None = None
    rejected_actions: list[RejectedAction] = Field(default_factory=list)
    entities: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(..., ge=0.0, le=1.0, allow_inf_nan=False)
    ambiguity_flags: list[AmbiguityFlag] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    conflicting_instructions: bool = False
    model_version: str = Field(..., min_length=1, max_length=64)
    is_mock: bool = Field(
        default=False,
        description="Must be True for Stage 1 fixture-backed mock extractions.",
    )
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class IntentReceipt(ClariXBaseModel):
    """Versioned Customer Intent Receipt representing server-stored client intent."""

    receipt_id: str = Field(..., min_length=1, max_length=64)
    receipt_version: int = Field(..., ge=1)
    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    is_active: bool = True
    superseded_by_receipt_id: str | None = Field(default=None, max_length=64)
    client_confirmed: bool = False
    requested_action: ActionSpec | None = None
    rejected_actions: list[RejectedAction] = Field(default_factory=list)
    allowed_environments: list[EnvironmentType] = Field(default_factory=list)
    allowed_scope: list[str] = Field(default_factory=list)
    entities: dict[str, Any] = Field(default_factory=dict)
    ambiguity_flags: list[AmbiguityFlag] = Field(default_factory=list)
    conflicting_instructions: bool = False
    confidence: float = Field(..., ge=0.0, le=1.0, allow_inf_nan=False)
    source_model_version: str = Field(..., min_length=1, max_length=64)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)
