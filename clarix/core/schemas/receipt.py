"""Stage 2 Customer Intent Receipt lifecycle schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field, field_validator

from clarix.core.enums import (
    ActionType,
    AmbiguityFlag,
    EnvironmentType,
    ReceiptStatus,
)
from clarix.core.schemas.common import ClariXBaseModel, ensure_utc
from clarix.core.schemas.intent import ActionSpec, IntentReceipt, RejectedAction


class ReceiptDeadlineConstraint(ClariXBaseModel):
    """Optional deadline or time-window constraint captured in an intent receipt."""

    not_before: datetime | None = None
    not_after: datetime | None = None
    deadline_description: str | None = Field(default=None, max_length=256)
    timezone_label: str = Field(default="UTC", max_length=64)

    @field_validator("not_before", "not_after")
    @classmethod
    def _validate_optional_utc(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value) if value is not None else None


class ReceiptRecord(ClariXBaseModel):
    """Full Stage 2 Customer Intent Receipt with lifecycle, audit, and concurrency metadata."""

    receipt_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    client_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    receipt_version: int = Field(..., ge=1)
    original_instruction_ref: str = Field(..., min_length=1, max_length=128)
    original_instruction_text: str | None = Field(default=None, max_length=10_000)
    requested_actions: list[ActionSpec] = Field(default_factory=list)
    explicitly_rejected_actions: list[RejectedAction] = Field(default_factory=list)
    permitted_entities: dict[str, Any] = Field(default_factory=dict)
    restricted_entities: dict[str, Any] = Field(default_factory=dict)
    allowed_scope: list[str] = Field(default_factory=list)
    target_environment: EnvironmentType = EnvironmentType.UNSPECIFIED
    allowed_environments: list[EnvironmentType] = Field(default_factory=list)
    project_id: str | None = Field(default=None, max_length=64)
    deadlines_or_constraints: list[ReceiptDeadlineConstraint] = Field(default_factory=list)
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        allow_inf_nan=False,
        description="Validated AI adapter confidence score, or null when no AI model ran.",
    )
    language: str = Field(default="en", min_length=2, max_length=16)
    ambiguity_flags: list[AmbiguityFlag] = Field(default_factory=list)
    conflicting_instructions: bool = False
    evidence_references: list[str] = Field(default_factory=list)
    source_model_version: str = Field(..., min_length=1, max_length=64)
    ai_is_mock: bool = Field(
        default=True,
        description="True when intent extraction came from the labelled mock AI adapter.",
    )
    confirmation_status: ReceiptStatus = ReceiptStatus.AWAITING_CONFIRMATION
    is_active: bool = True
    confirmed_by: str | None = Field(default=None, max_length=64)
    confirmed_at: datetime | None = None
    created_at: datetime
    expires_at: datetime | None = None
    superseded_receipt_id: str | None = Field(default=None, max_length=64)
    superseded_by_receipt_id: str | None = Field(default=None, max_length=64)
    cancellation_reason: str | None = Field(default=None, max_length=500)
    row_version: int = Field(default=1, ge=1)

    @field_validator("created_at")
    @classmethod
    def _validate_created_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)

    @field_validator("confirmed_at", "expires_at")
    @classmethod
    def _validate_opt_utc(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value) if value is not None else None

    @property
    def primary_requested_action(self) -> ActionSpec | None:
        return self.requested_actions[0] if self.requested_actions else None

    @property
    def client_confirmed(self) -> bool:
        return self.confirmation_status == ReceiptStatus.CONFIRMED and self.confirmed_at is not None

    def to_legacy_intent_receipt(self) -> IntentReceipt:
        """Project into Stage 1 ``IntentReceipt`` for backwards-compatible snapshots/replay."""
        entities = dict(self.permitted_entities)
        if self.project_id:
            entities.setdefault("project_id", self.project_id)
        if self.restricted_entities:
            entities.setdefault("restricted_entities", dict(self.restricted_entities))
        return IntentReceipt(
            receipt_id=self.receipt_id,
            receipt_version=self.receipt_version,
            company_id=self.company_id,
            case_id=self.case_id,
            conversation_id=self.conversation_id,
            is_active=self.is_active and self.confirmation_status != ReceiptStatus.SUPERSEDED,
            superseded_by_receipt_id=self.superseded_by_receipt_id,
            client_confirmed=self.client_confirmed,
            requested_action=self.primary_requested_action,
            rejected_actions=list(self.explicitly_rejected_actions),
            allowed_environments=list(self.allowed_environments),
            allowed_scope=list(self.allowed_scope),
            entities=entities,
            ambiguity_flags=list(self.ambiguity_flags),
            conflicting_instructions=self.conflicting_instructions,
            confidence=self.confidence if self.confidence is not None else 0.0,
            source_model_version=self.source_model_version,
            timestamp=self.created_at,
        )


class ReceiptCreateRequest(ClariXBaseModel):
    """Create a new Customer Intent Receipt (company_id/role derived server-side).

    Never accepts untrusted confidence scores, model outputs, or confirmation flags.
    When ``use_ai_adapter`` is True (default), intent extraction is performed via
    the server-side ``AIExtractorProtocol`` adapter; callers may also supply explicit
    client-authored structured instructions (``source_model_version='client-structured-v1'``).
    """

    case_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    client_id: str | None = Field(
        default=None,
        max_length=64,
        description="Required when a Support Agent creates a receipt on behalf of a client case.",
    )
    original_instruction_ref: str = Field(..., min_length=1, max_length=128)
    instruction_text: str = Field(..., min_length=1, max_length=10_000)
    language: str = Field(default="en", min_length=2, max_length=16)
    channel: str = Field(default="portal", min_length=1, max_length=32)
    project_id: str | None = Field(default=None, max_length=64)
    title: str | None = Field(default=None, max_length=200)
    use_ai_adapter: bool = Field(
        default=True,
        description="Run trusted server-side AIExtractorProtocol when True.",
    )
    structured_intent: StructuredClientInstruction | None = Field(
        default=None,
        description=(
            "Optional structured client instruction (allowed ONLY when the authenticated "
            "caller is the CLIENT owner; cannot include confidence or confirmation flags)."
        ),
    )
    deadlines_or_constraints: list[ReceiptDeadlineConstraint] = Field(default_factory=list)
    initial_status: ReceiptStatus = Field(
        default=ReceiptStatus.AWAITING_CONFIRMATION,
        description="Must be DRAFT or AWAITING_CONFIRMATION (never pre-confirmed).",
    )
    expires_in_seconds: int | None = Field(default=None, ge=60, le=2_592_000)

    @field_validator("initial_status")
    @classmethod
    def _validate_initial_status(cls, value: ReceiptStatus) -> ReceiptStatus:
        if value not in {ReceiptStatus.DRAFT, ReceiptStatus.AWAITING_CONFIRMATION}:
            raise ValueError("New receipts may only start as DRAFT or AWAITING_CONFIRMATION.")
        return value


class StructuredClientInstruction(ClariXBaseModel):
    """Structured intent details submitted directly by an authenticated client."""

    requested_actions: list[ActionSpec] = Field(default_factory=list)
    explicitly_rejected_actions: list[RejectedAction] = Field(default_factory=list)
    allowed_scope: list[str] = Field(default_factory=list)
    allowed_environments: list[EnvironmentType] = Field(default_factory=list)
    target_environment: EnvironmentType = EnvironmentType.UNSPECIFIED
    permitted_entities: dict[str, Any] = Field(default_factory=dict)
    restricted_entities: dict[str, Any] = Field(default_factory=dict)
    deadlines_or_constraints: list[ReceiptDeadlineConstraint] = Field(default_factory=list)
    project_id: str | None = Field(default=None, max_length=64)
    allowed_action_types: list[ActionType] = Field(default_factory=list)
    required_access_level: str | None = Field(default=None, max_length=32)


ReceiptCreateRequest.model_rebuild()


class ReceiptConfirmRequest(ClariXBaseModel):
    """Client confirmation payload for POST /api/v1/receipts/{receipt_id}/confirm."""

    expected_row_version: int | None = Field(
        default=None,
        ge=1,
        description="Optional optimistic concurrency guard matching receipt.row_version.",
    )
    confirmation_note: str | None = Field(default=None, max_length=500)


class ReceiptCancelRequest(ClariXBaseModel):
    """Client cancellation payload for POST /api/v1/receipts/{receipt_id}/cancel."""

    expected_row_version: int | None = Field(default=None, ge=1)
    reason: str = Field(..., min_length=1, max_length=500)


class ReceiptCorrectRequest(ClariXBaseModel):
    """Client material correction superseding an existing receipt version."""

    expected_row_version: int | None = Field(
        default=None,
        ge=1,
        description="Optional optimistic concurrency guard matching current receipt.row_version.",
    )
    original_instruction_ref: str = Field(..., min_length=1, max_length=128)
    instruction_text: str = Field(..., min_length=1, max_length=10_000)
    language: str = Field(default="en", min_length=2, max_length=16)
    requested_actions: list[ActionSpec] = Field(default_factory=list)
    explicitly_rejected_actions: list[RejectedAction] = Field(default_factory=list)
    allowed_scope: list[str] = Field(default_factory=list)
    allowed_environments: list[EnvironmentType] = Field(default_factory=list)
    target_environment: EnvironmentType = EnvironmentType.UNSPECIFIED
    permitted_entities: dict[str, Any] = Field(default_factory=dict)
    restricted_entities: dict[str, Any] = Field(default_factory=dict)
    project_id: str | None = Field(default=None, max_length=64)
    deadlines_or_constraints: list[ReceiptDeadlineConstraint] = Field(default_factory=list)
    reason: str = Field(..., min_length=1, max_length=500)
    expires_in_seconds: int | None = Field(default=None, ge=60, le=2_592_000)


class ReceiptResponse(ClariXBaseModel):
    """Envelope returned for single receipt operations."""

    receipt: ReceiptRecord
    invalidated_approval_ids: list[str] = Field(default_factory=list)
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class ReceiptHistoryResponse(ClariXBaseModel):
    """Ordered version history for a case's Customer Intent Receipts."""

    case_id: str
    company_id: str
    active_receipt_id: str | None = None
    active_receipt_version: int | None = None
    total: int = Field(..., ge=0)
    history: list[ReceiptRecord]
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)
