"""Stage 2 decision verification, risk assessment, and snapshot response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator

from clarix.core.enums import (
    AuthorizationState,
    DecisionOutcome,
    ExecutionMode,
    ReasonCode,
    ResolutionStatus,
    RiskLevel,
)
from clarix.core.schemas.common import ClariXBaseModel, ensure_utc
from clarix.core.schemas.decision import ProposedAction


class RiskFactor(ClariXBaseModel):
    """Single deterministic rule-based risk factor."""

    factor_code: str = Field(..., min_length=1, max_length=64)
    rule_id: str = Field(..., min_length=1, max_length=64)
    points: int = Field(..., ge=0, le=100)
    severity: RiskLevel
    explanation: str = Field(..., min_length=1, max_length=500)


class RiskAssessment(ClariXBaseModel):
    """Explainable rule-based risk assessment (explicitly NOT an ML probability)."""

    risk_level: RiskLevel
    risk_score: int = Field(..., ge=0, le=100)
    risk_score_type: Literal["rule_based_configurable"] = "rule_based_configurable"
    critical_override_applied: bool = False
    factors: list[RiskFactor] = Field(default_factory=list)
    summary: str = Field(..., min_length=1)


class DecisionVerifyRequest(ClariXBaseModel):
    """Request payload for POST /api/v1/decisions/verify.

    Callers supply case identifiers and proposed action only. Identity, company_id,
    receipt records, AI extraction output, and policies are loaded server-side.
    """

    case_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str | None = Field(default=None, max_length=64)
    receipt_id: str | None = Field(default=None, max_length=64)
    receipt_version: int | None = Field(default=None, ge=1)
    project_id: str | None = Field(default=None, max_length=64)
    proposed_action: ProposedAction
    extra_actions: list[str] = Field(
        default_factory=list,
        description="Optional list of additional action descriptors checked against scope/intent.",
    )
    access_level: str | None = Field(
        default=None,
        max_length=32,
        description="Optional access level requested for grant_access actions (e.g., read, admin).",
    )
    skip_ai_check: bool = Field(
        default=False,
        description="Ignored for authorization; decision always validates stored receipt facts.",
    )


class Stage2DecisionResponse(ClariXBaseModel):
    """Full structured Stage 2 decision response including snapshot reference."""

    decision_id: str = Field(..., min_length=1, max_length=64)
    snapshot_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str | None = Field(default=None, max_length=64)
    receipt_id: str | None = Field(default=None, max_length=64)
    receipt_version: int | None = Field(default=None, ge=1)
    active_receipt_id: str | None = Field(default=None, max_length=64)
    active_receipt_version: int | None = Field(default=None, ge=1)
    proposed_action: ProposedAction
    decision: DecisionOutcome
    risk_level: RiskLevel
    risk_assessment: RiskAssessment
    reason_codes: list[ReasonCode] = Field(..., min_length=1)
    triggered_rule_ids: list[str] = Field(default_factory=list)
    evidence_references: list[str] = Field(default_factory=list)
    explanation: str = Field(..., min_length=1)
    recommended_correction: str = Field(..., min_length=1)
    requires_confirmation: bool = False
    requires_human_review: bool = False
    authorization_state: AuthorizationState
    resolution_status: ResolutionStatus
    policy_version: str = Field(..., min_length=1, max_length=64)
    engine_version: str = Field(..., min_length=1, max_length=64)
    model_version: str = Field(..., min_length=1, max_length=64)
    evaluated_at: datetime
    request_id: str = Field(..., min_length=1, max_length=64)
    mode: ExecutionMode = ExecutionMode.SIMULATION
    executable: Literal[False] = False
    ai_is_mock: bool = True

    @field_validator("evaluated_at")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class DecisionSnapshotResponse(ClariXBaseModel):
    """Read-only envelope returning an immutable captured DecisionSnapshot."""

    snapshot_id: str
    decision_id: str
    company_id: str
    case_id: str
    snapshot: dict[str, Any]
    immutable: Literal[True] = True
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)
