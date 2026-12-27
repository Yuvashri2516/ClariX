"""Shared Pydantic v2 base classes, validators, metadata, and error schemas."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from clarix.core.enums import ExecutionMode, ResolutionStatus, RiskLevel


def ensure_utc(value: datetime) -> datetime:
    """Validate that a datetime is timezone-aware and normalize it to UTC."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must be timezone-aware (ISO 8601 with offset or 'Z').")
    return value.astimezone(UTC)


class ClariXBaseModel(BaseModel):
    """Strict base model rejecting unknown fields and validating assignments cleanly."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_default=True,
        populate_by_name=True,
    )


class ErrorDetailItem(ClariXBaseModel):
    """Single structured validation or domain error entry for frontend display."""

    field: str | None = Field(default=None, description="Input location or field path.")
    code: str = Field(..., min_length=1, description="Machine-readable detail code.")
    message: str = Field(..., min_length=1, description="Safe human-readable description.")


class StandardErrorResponse(ClariXBaseModel):
    """Uniform error response envelope returned by all ClariX API endpoints."""

    error_code: str = Field(..., min_length=1, description="Machine-readable error code.")
    message: str = Field(..., min_length=1, description="Safe summary without stack traces.")
    status_code: int = Field(..., ge=400, le=599)
    request_id: str = Field(..., min_length=1)
    timestamp: datetime
    details: list[ErrorDetailItem] = Field(default_factory=list)

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class HealthResponse(ClariXBaseModel):
    """Response payload for GET /api/v1/health."""

    status: str = Field(..., examples=["ok"])
    service: str = Field(..., examples=["ClariX Backend"])
    api_version: str = Field(..., examples=["v1"])
    environment: str = Field(..., examples=["development"])
    mode: ExecutionMode = ExecutionMode.DEMO
    demo_routes_enabled: bool
    policy_version: str
    policy_loaded: bool
    checks: dict[str, str] = Field(default_factory=dict)
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class VersionResponse(ClariXBaseModel):
    """Response payload for GET /api/v1/version."""

    application: str = Field(..., examples=["ClariX Backend"])
    package_version: str = Field(..., examples=["0.1.0"])
    api_version: str = Field(..., examples=["v1"])
    environment: str = Field(..., examples=["development"])
    stage: str = Field(default="stage-1-foundation")
    decision_engine_version: str
    policy_version: str
    demo_routes_enabled: bool
    docs_enabled: bool
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class DemoCaseSummary(ClariXBaseModel):
    """Public preview representation of a server-side IT service demo case."""

    case_id: str = Field(..., min_length=1)
    company_id: str = Field(..., min_length=1)
    conversation_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    language: str = Field(..., min_length=2, max_length=16)
    client_message_preview: str = Field(..., min_length=1)
    mock_source: bool = Field(
        default=True,
        description="True because Stage 1 cases use clearly labelled mock fixtures.",
    )
    active_receipt_id: str | None = None
    active_receipt_version: int | None = Field(default=None, ge=1)
    resolution_status: ResolutionStatus
    suggested_risk_hint: RiskLevel
    notes: str | None = None
    example_proposed_actions: list[dict[str, Any]] = Field(default_factory=list)


class DemoCasesResponse(ClariXBaseModel):
    """Response payload for GET /api/v1/demo/cases."""

    mode: ExecutionMode = ExecutionMode.DEMO
    executable: bool = False
    ai_model_used: bool = False
    disclaimer: str
    total: int = Field(..., ge=0)
    cases: list[DemoCaseSummary]
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_timestamp(cls, value: datetime) -> datetime:
        return ensure_utc(value)
