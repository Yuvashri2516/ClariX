"""Schemas for proposed company actions, verification requests, and decisions."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator

from clarix.core.enums import (
    ActionType,
    DecisionOutcome,
    EnvironmentType,
    ExecutionMode,
    ReasonCode,
    ResolutionStatus,
    RiskLevel,
)
from clarix.core.schemas.common import ClariXBaseModel, ensure_utc


class ProposedAction(ClariXBaseModel):
    """Structured representation of a proposed company or AI-agent action."""

    action_type: ActionType = Field(..., description="Supported service action type.")
    target_service: str = Field(..., min_length=1, max_length=128)
    project_id: str | None = Field(default=None, max_length=64)
    build_version: str | None = Field(default=None, max_length=64)
    environment: EnvironmentType = Field(..., description="Target deployment or execution env.")
    scope: list[str] = Field(
        default_factory=list,
        description="Components affected by this action, e.g. ['ui'] or ['ui', 'database'].",
    )
    access_level: str | None = Field(default=None, max_length=32)
    summary: str = Field(..., min_length=1, max_length=500)
    referenced_receipt_id: str | None = Field(default=None, max_length=64)
    referenced_receipt_version: int | None = Field(default=None, ge=1)
    scheduled_time: str | None = Field(default=None, max_length=64)
    claimed_resolved: bool = Field(
        default=False,
        description="Whether an agent asserts resolution (requires execution evidence).",
    )
    parameters: dict[str, Any] = Field(default_factory=dict)

    @field_validator("scope")
    @classmethod
    def _normalize_scope(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip().lower() for item in value if item and item.strip()]
        return list(dict.fromkeys(cleaned))


class DecisionRequest(ClariXBaseModel):
    """Planned Stage 2 production verification request contract.

    Callers supply identifiers and proposed action only. Internal AI results,
    verified receipts, and policy records are loaded server-side.
    """

    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    receipt_id: str | None = Field(default=None, max_length=64)
    receipt_version: int | None = Field(default=None, ge=1)
    proposed_action: ProposedAction
    request_id: str | None = Field(default=None, max_length=64)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class DecisionResponse(ClariXBaseModel):
    """Structured decision contract shared across Stage 1 preview and Stage 2 engine."""

    decision_id: str = Field(..., min_length=1, max_length=64)
    request_id: str = Field(..., min_length=1, max_length=64)
    mode: ExecutionMode
    executable: bool = False
    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    receipt_id: str | None = Field(default=None, max_length=64)
    receipt_version: int | None = Field(default=None, ge=1)
    active_receipt_id: str | None = Field(default=None, max_length=64)
    active_receipt_version: int | None = Field(default=None, ge=1)
    proposed_action: ProposedAction
    decision: DecisionOutcome
    risk_level: RiskLevel
    reason_codes: list[ReasonCode] = Field(..., min_length=1)
    explanation: str = Field(..., min_length=1)
    evidence: list[str] = Field(default_factory=list)
    violated_rules: list[str] = Field(default_factory=list)
    recommended_action: str = Field(..., min_length=1)
    resolution_status: ResolutionStatus = Field(
        ...,
        description="Strictly independent from action approval; requires execution evidence.",
    )
    confidence: float | None = Field(default=None, ge=0.0, le=1.0, allow_inf_nan=False)
    ambiguity_flags: list[str] = Field(default_factory=list)
    policy_version: str = Field(..., min_length=1, max_length=64)
    model_version: str = Field(..., min_length=1, max_length=64)
    decision_engine_version: str = Field(..., min_length=1, max_length=64)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class DecisionPreviewRequest(ClariXBaseModel):
    """Request payload for Stage 1 POST /api/v1/demo/decision-preview.

    Rejects unknown fields so callers cannot inject fake confidence scores,
    roles, receipt contents, or approval flags.
    """

    case_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        examples=["CASE-001"],
        description="Server-side fixture case identifier returned by GET /api/v1/demo/cases.",
    )
    proposed_action: ProposedAction
    receipt_id: str | None = Field(
        default=None,
        max_length=64,
        description="Optional receipt ID asserted by the caller (checked against active receipt).",
    )
    receipt_version: int | None = Field(
        default=None,
        ge=1,
        description="Optional receipt version asserted by the caller.",
    )


class DecisionPreviewResponse(DecisionResponse):
    """Stage 1 preview response guaranteed to remain non-executing demo output."""

    mode: Literal[ExecutionMode.DEMO] = ExecutionMode.DEMO
    executable: Literal[False] = False
    ai_model_used: Literal[False] = False
    disclaimer: str = Field(
        default=(
            "Deterministic Stage 1 demo preview using server-side mock fixtures. "
            "No real AI model was invoked, no authorization token was issued, and "
            "no company action was executed."
        )
    )
