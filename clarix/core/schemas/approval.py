"""Schemas for approvals, revocation, isolated sandbox execution, and audit events."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator

from clarix.core.enums import (
    ActionType,
    ApprovalStatus,
    ExecutionMode,
    ResolutionStatus,
    SimulationExecutionStatus,
)
from clarix.core.schemas.common import ClariXBaseModel, ensure_utc
from clarix.core.schemas.decision import ProposedAction


class ApprovalCreateRequest(ClariXBaseModel):
    """Request payload for POST /api/v1/approvals (simulator-only signed approvals)."""

    decision_id: str = Field(..., min_length=1, max_length=64)
    ttl_seconds: int | None = Field(
        default=None,
        ge=10,
        le=3600,
        description="Optional shorter TTL bounded by company policy approval_ttl_seconds.",
    )
    intended_audience: str = Field(
        default="clarix-local-simulator",
        min_length=1,
        max_length=64,
        description="Only 'clarix-local-simulator' is accepted in Stage 2.",
    )


class ApprovalRevokeRequest(ClariXBaseModel):
    """Request payload for POST /api/v1/approvals/{approval_id}/revoke."""

    reason: str = Field(..., min_length=1, max_length=500)


class ApprovalRecord(ClariXBaseModel):
    """Non-secret server-side approval record (never contains the raw signed token)."""

    approval_id: str = Field(..., min_length=1, max_length=64)
    decision_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    receipt_id: str = Field(..., min_length=1, max_length=64)
    receipt_version: int = Field(..., ge=1)
    action_type: ActionType
    target_service: str = Field(..., min_length=1, max_length=128)
    params_hash: str = Field(..., min_length=64, max_length=64)
    authorized_actor_id: str = Field(..., min_length=1, max_length=64)
    policy_version: str = Field(..., min_length=1, max_length=64)
    audience: str = Field(..., min_length=1, max_length=64)
    status: ApprovalStatus
    single_use: bool = True
    simulation_only: Literal[True] = True
    executable_live: Literal[False] = False
    token_fingerprint: str = Field(..., min_length=8, max_length=64)
    issued_at: datetime
    expires_at: datetime
    consumed_at: datetime | None = None
    revoked_at: datetime | None = None
    revoked_by: str | None = None
    revocation_reason: str | None = None
    execution_id: str | None = None

    @field_validator("issued_at", "expires_at")
    @classmethod
    def _validate_req_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)

    @field_validator("consumed_at", "revoked_at")
    @classmethod
    def _validate_opt_utc(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value) if value is not None else None


class ApprovalIssueResponse(ClariXBaseModel):
    """Returned ONCE when issuing a simulator-only signed approval token."""

    approval: ApprovalRecord
    approval_token: str = Field(
        ...,
        min_length=1,
        description=(
            "Short-lived signed token valid ONLY for POST /api/v1/sandbox/actions/execute. "
            "Returned once at issuance; never logged or stored raw."
        ),
    )
    mode: ExecutionMode = ExecutionMode.SIMULATION
    disclaimer: str = (
        "SIMULATOR-ONLY authorization token. Cannot authorize any live external company system."
    )
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class ApprovalDetailResponse(ClariXBaseModel):
    """Read-only envelope returning approval metadata without the raw signed token."""

    approval: ApprovalRecord
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class SandboxExecuteRequest(ClariXBaseModel):
    """Request payload for POST /api/v1/sandbox/actions/execute (local simulator only)."""

    approval_id: str = Field(..., min_length=1, max_length=64)
    approval_token: str = Field(..., min_length=1, max_length=4096)
    case_id: str = Field(..., min_length=1, max_length=64)
    proposed_action: ProposedAction
    expected_audience: str = Field(default="clarix-local-simulator", min_length=1, max_length=64)
    attach_synthetic_evidence: bool = Field(
        default=False,
        description=(
            "If True, the isolated simulator attaches a labelled synthetic verification artifact; "
            "if False, resolution_status strictly remains PENDING_VERIFICATION."
        ),
    )
    synthetic_evidence_summary: str | None = Field(default=None, max_length=500)


class SandboxExecuteResponse(ClariXBaseModel):
    """Outcome of a single isolated local simulation execution."""

    execution_id: str = Field(..., min_length=1, max_length=64)
    approval_id: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    case_id: str = Field(..., min_length=1, max_length=64)
    receipt_id: str = Field(..., min_length=1, max_length=64)
    receipt_version: int = Field(..., ge=1)
    idempotency_key: str = Field(..., min_length=1, max_length=128)
    idempotent_replay: bool = False
    mode: ExecutionMode = ExecutionMode.SIMULATION
    simulation_only: Literal[True] = True
    live_execution_performed: Literal[False] = False
    status: SimulationExecutionStatus
    resolution_status: ResolutionStatus
    evidence_id: str | None = None
    evidence_verified: bool = False
    result_summary: str
    executed_by: str
    executed_at: datetime
    disclaimer: str = (
        "Executed strictly inside the isolated local development simulator. "
        "No real company system was contacted or mutated."
    )
    request_id: str

    @field_validator("executed_at")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class AuditEventRecord(ClariXBaseModel):
    """Immutable append-only audit event emitted on state-changing operations."""

    event_id: str
    correlation_id: str
    company_id: str | None = None
    case_id: str | None = None
    actor_id: str | None = None
    actor_role: str | None = None
    event_type: str
    resource_type: str
    resource_id: str
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class AuditEventListResponse(ClariXBaseModel):
    """Paged/filtered list of audit events visible to authorized Company Admins."""

    total: int = Field(..., ge=0)
    events: list[AuditEventRecord]
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)
