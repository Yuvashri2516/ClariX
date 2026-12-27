"""Schemas for approvals, commitments, execution evidence, and resolution verification."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field, field_validator

from clarix.core.enums import ApprovalStatus, ResolutionStatus
from clarix.core.schemas.common import ClariXBaseModel, ensure_utc


class ActionApproval(ClariXBaseModel):
    """Future signed, short-lived, single-use action authorization contract.

    Stage 1 never issues real executable approvals; status is SIMULATED_ONLY in demos.
    """

    approval_id: str = Field(..., min_length=1, max_length=64)
    decision_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    receipt_id: str = Field(..., min_length=1, max_length=64)
    receipt_version: int = Field(..., ge=1)
    status: ApprovalStatus = ApprovalStatus.SIMULATED_ONLY
    single_use: bool = True
    executable: bool = False
    issued_by: str = Field(..., min_length=1, max_length=64)
    token_signature_hint: str | None = Field(
        default=None,
        max_length=64,
        description="Non-secret signature reference only; never store raw tokens in logs.",
    )
    expires_at: datetime
    consumed_at: datetime | None = None
    timestamp: datetime

    @field_validator("expires_at", "timestamp")
    @classmethod
    def _validate_required_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)

    @field_validator("consumed_at")
    @classmethod
    def _validate_optional_utc(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value) if value is not None else None


class CommitmentRecord(ClariXBaseModel):
    """Tracks promises made to the client separately from internal action approvals."""

    commitment_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    conversation_id: str = Field(..., min_length=1, max_length=64)
    receipt_id: str = Field(..., min_length=1, max_length=64)
    receipt_version: int = Field(..., ge=1)
    description: str = Field(..., min_length=1, max_length=1000)
    owner_team: str = Field(..., min_length=1, max_length=128)
    due_at: datetime | None = None
    status: ResolutionStatus = ResolutionStatus.NOT_STARTED
    evidence_ids: list[str] = Field(default_factory=list)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)

    @field_validator("due_at")
    @classmethod
    def _validate_due_at(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value) if value is not None else None


class ExecutionEvidence(ClariXBaseModel):
    """Verifiable proof artifact attached after a company system executes an action."""

    evidence_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    action_execution_id: str = Field(..., min_length=1, max_length=64)
    evidence_type: str = Field(..., min_length=1, max_length=64)
    source_system: str = Field(..., min_length=1, max_length=128)
    summary: str = Field(..., min_length=1, max_length=1000)
    artifact_ref: str = Field(..., min_length=1, max_length=500)
    checksum_sha256: str | None = Field(default=None, min_length=64, max_length=64)
    verified: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class ResolutionResult(ClariXBaseModel):
    """Evidence-based resolution outcome, strictly decoupled from action approval."""

    case_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    decision_id: str | None = Field(default=None, max_length=64)
    action_was_approved: bool = Field(
        default=False,
        description="Informational only; True never automatically implies resolution.",
    )
    resolution_status: ResolutionStatus
    agent_claimed_resolved: bool = False
    evidence_count: int = Field(..., ge=0)
    verified_evidence_count: int = Field(..., ge=0)
    evidence_ids: list[str] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    explanation: str = Field(..., min_length=1)
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)
