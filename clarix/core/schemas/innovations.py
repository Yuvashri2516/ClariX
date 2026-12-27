"""Contracts for ClariX's three core innovations (Stage 1 & Stage 2 snapshot foundation).

1. Decision Replay
2. Explainable Decision Report
3. What-If Analysis
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator

from clarix.core.enums import (
    DecisionOutcome,
    ReasonCode,
    RiskLevel,
    SimulatedOutcome,
)
from clarix.core.schemas.common import ClariXBaseModel, ensure_utc
from clarix.core.schemas.decision import ProposedAction
from clarix.core.schemas.intent import AIIntentResult, IntentReceipt


class DecisionSnapshot(ClariXBaseModel):
    """Immutable append-only audit record retained for deterministic Decision Replay."""

    decision_id: str = Field(..., min_length=1, max_length=64)
    request_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    original_request_snapshot: dict[str, Any]
    confirmed_receipt: IntentReceipt | None = None
    original_proposed_action: ProposedAction
    ai_intent_output: AIIntentResult | None = None
    policy_version: str = Field(..., min_length=1, max_length=64)
    decision_engine_version: str = Field(..., min_length=1, max_length=64)
    original_decision: DecisionOutcome
    original_reason_codes: list[ReasonCode] = Field(..., min_length=1)
    timestamp: datetime

    # Stage 2 enrichment fields (all defaulted so Stage 1 callers stay fully compatible).
    snapshot_id: str | None = Field(default=None, max_length=64)
    receipt_id: str | None = Field(default=None, max_length=64)
    receipt_version: int | None = Field(default=None, ge=1)
    requested_actions: list[dict[str, Any]] = Field(default_factory=list)
    rejected_actions: list[dict[str, Any]] = Field(default_factory=list)
    evidence_references: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0, allow_inf_nan=False)
    ambiguity_flags: list[str] = Field(default_factory=list)
    commitments_snapshot: list[dict[str, Any]] = Field(default_factory=list)
    policy_snapshot: dict[str, Any] = Field(default_factory=dict)
    action_constraints: dict[str, Any] = Field(default_factory=dict)
    risk_level: RiskLevel | None = None
    risk_assessment: dict[str, Any] = Field(default_factory=dict)
    triggered_rule_ids: list[str] = Field(default_factory=list)
    explanation: str | None = None
    recommended_correction: str | None = None
    model_version: str | None = Field(default=None, max_length=64)

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class DecisionReplayRequest(ClariXBaseModel):
    """Input contract for replaying a recorded decision without side effects."""

    replay_id: str = Field(..., min_length=1, max_length=64)
    decision_id: str = Field(..., min_length=1, max_length=64)
    snapshot: DecisionSnapshot
    policy_version_override: str | None = Field(
        default=None,
        max_length=64,
        description="Optional override to compare historical vs. updated policy rules.",
    )
    requested_by: str = Field(..., min_length=1, max_length=64)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class DecisionReplayResult(ClariXBaseModel):
    """Output contract comparing an original decision against a non-executing replay."""

    replay_id: str = Field(..., min_length=1, max_length=64)
    decision_id: str = Field(..., min_length=1, max_length=64)
    executable: Literal[False] = False
    original_decision: DecisionOutcome
    replayed_decision: DecisionOutcome
    original_reason_codes: list[ReasonCode]
    replayed_reason_codes: list[ReasonCode]
    decision_matched: bool
    drift_detected: bool
    differences: list[str] = Field(default_factory=list)
    policy_version_used: str = Field(..., min_length=1, max_length=64)
    decision_engine_version_used: str = Field(..., min_length=1, max_length=64)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class ExplainableDecisionReport(ClariXBaseModel):
    """Factual, traceable explanation contract grounded strictly in recorded evidence."""

    report_id: str = Field(..., min_length=1, max_length=64)
    decision_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    client_requirement: str = Field(..., min_length=1)
    company_proposal: str = Field(..., min_length=1)
    detected_mismatch: str | None = None
    supporting_evidence: list[str] = Field(default_factory=list)
    violated_policies: list[str] = Field(default_factory=list)
    risk_level: RiskLevel
    decision: DecisionOutcome
    reason_codes: list[ReasonCode] = Field(..., min_length=1)
    decision_reason: str = Field(..., min_length=1)
    recommended_correction: str = Field(..., min_length=1)
    human_readable_explanation: str = Field(..., min_length=1)
    policy_version: str = Field(..., min_length=1, max_length=64)
    model_version: str = Field(..., min_length=1, max_length=64)
    receipt_version: int | None = Field(default=None, ge=1)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class WhatIfRequest(ClariXBaseModel):
    """Isolated simulation request comparing an alternative action before execution."""

    simulation_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    original_decision_id: str | None = Field(default=None, max_length=64)
    original_action: ProposedAction
    simulated_action: ProposedAction
    receipt_id: str | None = Field(default=None, max_length=64)
    receipt_version: int | None = Field(default=None, ge=1)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class WhatIfResponse(ClariXBaseModel):
    """Non-mutating simulation result contrasting original vs. alternative action."""

    simulation_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    executable: Literal[False] = False
    mutated_live_state: Literal[False] = False
    original_action: ProposedAction
    original_decision: DecisionOutcome
    simulated_action: ProposedAction
    simulated_decision: SimulatedOutcome
    simulated_reason_codes: list[ReasonCode] = Field(..., min_length=1)
    risk_level: RiskLevel
    assumptions: list[str] = Field(default_factory=list)
    explanation: str = Field(..., min_length=1)
    policy_version: str = Field(..., min_length=1, max_length=64)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)
