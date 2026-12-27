"""Human review and escalation workflow schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, field_validator

from clarix.core.enums import ReviewOutcome, ReviewStatus, RiskLevel
from clarix.core.schemas.common import ClariXBaseModel, ensure_utc


class ReviewComment(ClariXBaseModel):
    """Immutable auditable comment attached to a review record."""

    comment_id: str
    author_id: str
    author_role: str
    body: str = Field(..., min_length=1, max_length=2000)
    evidence_references: list[str] = Field(default_factory=list)
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class ReviewCreateRequest(ClariXBaseModel):
    """Create a human review / escalation request."""

    case_id: str = Field(..., min_length=1, max_length=64)
    decision_id: str | None = Field(default=None, max_length=64)
    receipt_id: str | None = Field(default=None, max_length=64)
    reason: str = Field(..., min_length=1, max_length=1000)
    priority: RiskLevel = RiskLevel.HIGH
    assigned_to: str | None = Field(default=None, max_length=64)


class ReviewResolveRequest(ClariXBaseModel):
    """Resolve a pending human review without silently overriding explicit client rejections."""

    outcome: ReviewOutcome
    notes: str = Field(..., min_length=1, max_length=2000)
    evidence_references: list[str] = Field(default_factory=list)
    request_client_confirmation: bool = False
    clear_ambiguity_summary: str | None = Field(default=None, max_length=1000)


class ReviewRecord(ClariXBaseModel):
    """Full human review record."""

    review_id: str
    company_id: str
    case_id: str
    decision_id: str | None = None
    receipt_id: str | None = None
    status: ReviewStatus
    priority: RiskLevel
    requested_by: str
    assigned_to: str | None = None
    reason: str
    comments: list[ReviewComment] = Field(default_factory=list)
    outcome: ReviewOutcome | None = None
    outcome_notes: str | None = None
    evidence_references: list[str] = Field(default_factory=list)
    preserves_explicit_rejections: bool = True
    requires_reevaluation: bool = True
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None
    resolved_by: str | None = None

    @field_validator("created_at", "updated_at")
    @classmethod
    def _validate_req_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)

    @field_validator("resolved_at")
    @classmethod
    def _validate_opt_utc(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value) if value is not None else None


class ReviewResponse(ClariXBaseModel):
    """Single review envelope."""

    review: ReviewRecord
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class ReviewListResponse(ClariXBaseModel):
    """List of authorized reviews."""

    total: int = Field(..., ge=0)
    reviews: list[ReviewRecord]
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)
