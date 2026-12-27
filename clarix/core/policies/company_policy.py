"""Validated declarative company policy schemas (Stage 2)."""

from __future__ import annotations

from pydantic import Field, model_validator

from clarix.core.enums import ActionType, EnvironmentType, RiskLevel, UserRole
from clarix.core.schemas.common import ClariXBaseModel


class ExplicitPolicyRestriction(ClariXBaseModel):
    """Structured mandatory company restriction (cannot be bypassed by any role)."""

    rule_id: str = Field(..., min_length=1, max_length=64)
    action_type: ActionType | None = None
    environment: EnvironmentType | None = None
    scope_item: str | None = Field(default=None, max_length=64)
    access_level: str | None = Field(default=None, max_length=32)
    reason: str = Field(..., min_length=1, max_length=500)
    severity: RiskLevel = RiskLevel.CRITICAL


class PolicyConfidenceThresholds(ClariXBaseModel):
    """Confidence thresholds evaluated against trusted AI adapter outputs."""

    min_confidence_for_auto_approve: float = Field(
        default=0.75, ge=0.0, le=1.0, allow_inf_nan=False
    )
    min_confidence_for_high_impact: float = Field(default=0.85, ge=0.0, le=1.0, allow_inf_nan=False)


class RiskScoringConfig(ClariXBaseModel):
    """Configurable rule-based risk score weights (NOT an ML probability)."""

    medium_min: int = Field(default=25, ge=1, le=99)
    high_min: int = Field(default=55, ge=2, le=99)
    critical_min: int = Field(default=85, ge=3, le=100)
    weight_explicit_rejection: int = Field(default=90, ge=0, le=100)
    weight_restricted_environment: int = Field(default=45, ge=0, le=100)
    weight_production_environment: int = Field(default=30, ge=0, le=100)
    weight_scope_expansion: int = Field(default=40, ge=0, le=100)
    weight_access_escalation: int = Field(default=50, ge=0, le=100)
    weight_conflicting_instructions: int = Field(default=55, ge=0, le=100)
    weight_outdated_receipt: int = Field(default=55, ge=0, le=100)
    weight_ambiguity_or_low_confidence: int = Field(default=25, ge=0, le=100)
    weight_irreversible_action: int = Field(default=25, ge=0, le=100)
    weight_deadline_violation: int = Field(default=35, ge=0, le=100)
    weight_missing_evidence: int = Field(default=45, ge=0, le=100)
    weight_duplicate_action: int = Field(default=35, ge=0, le=100)

    @model_validator(mode="after")
    def _validate_order(self) -> RiskScoringConfig:
        if not (self.medium_min < self.high_min < self.critical_min):
            raise ValueError(
                "Risk score thresholds must satisfy medium_min < high_min < critical_min."
            )
        return self


class CompanyRuleToggles(ClariXBaseModel):
    """Deterministic toggles controlling Stage 2 decision engine rules."""

    block_on_outdated_receipt: bool = True
    block_on_explicit_rejection: bool = True
    block_on_environment_mismatch: bool = True
    block_on_scope_mismatch: bool = True
    block_on_target_service_mismatch: bool = True
    block_on_project_id_mismatch: bool = True
    block_on_build_version_mismatch: bool = True
    block_on_action_type_mismatch: bool = True
    block_on_unauthorized_additional_action: bool = True
    block_on_access_escalation: bool = True
    block_on_deadline_violation: bool = True
    block_on_duplicate_action: bool = True
    block_close_without_evidence: bool = True
    clarify_on_ambiguity_flags: bool = True
    clarify_on_low_confidence: bool = True
    clarify_on_unconfirmed_receipt: bool = True
    review_on_conflicting_instructions: bool = True
    review_on_high_impact_action: bool = True


class CompanyPolicyConfig(ClariXBaseModel):
    """Versioned company-specific policy definition loaded strictly via ``yaml.safe_load``."""

    policy_id: str = Field(..., min_length=1, max_length=64)
    policy_version: str = Field(..., min_length=1, max_length=64)
    company_id: str = Field(..., min_length=1, max_length=64)
    industry: str = Field(default="it_services", min_length=1, max_length=64)
    decision_engine_version: str = Field(
        default="clarix-engine-v2.0.0", min_length=1, max_length=64
    )
    environment_scope: str = Field(default="simulation", min_length=1, max_length=32)

    allowed_action_types: list[ActionType] = Field(default_factory=list)
    disallowed_action_types: list[ActionType] = Field(default_factory=list)
    allowed_environments: list[EnvironmentType] = Field(default_factory=list)
    restricted_environments: list[EnvironmentType] = Field(default_factory=list)
    high_risk_environments: list[EnvironmentType] = Field(
        default_factory=lambda: [EnvironmentType.PRODUCTION]
    )
    allowed_project_ids: list[str] = Field(default_factory=list)
    allowed_scopes: list[str] = Field(default_factory=list)
    high_impact_actions: list[ActionType] = Field(
        default_factory=lambda: [
            ActionType.UPDATE_DATABASE,
            ActionType.UPDATE_UI_AND_DATABASE,
            ActionType.MODIFY_SCHEMA,
            ActionType.GRANT_ACCESS,
        ]
    )
    irreversible_actions: list[ActionType] = Field(
        default_factory=lambda: [
            ActionType.MODIFY_SCHEMA,
            ActionType.UPDATE_DATABASE,
            ActionType.ISSUE_REFUND,
            ActionType.CANCEL_ORDER,
        ]
    )
    explicit_restrictions: list[ExplicitPolicyRestriction] = Field(default_factory=list)

    require_client_confirmation: bool = True
    require_evidence_to_close_ticket: bool = True
    required_outcome_evidence_types: list[str] = Field(default_factory=list)
    high_impact_review_required: bool = True
    enforce_deadline_constraints: bool = True
    enforce_commitments: bool = True

    required_approval_roles: list[UserRole] = Field(
        default_factory=lambda: [
            UserRole.SUPPORT_AGENT,
            UserRole.COMPANY_ADMIN,
        ]
    )
    approval_ttl_seconds: int = Field(default=300, ge=10, le=3600)
    receipt_ttl_seconds: int | None = Field(default=None, ge=60, le=2_592_000)

    confidence_thresholds: PolicyConfidenceThresholds = Field(
        default_factory=PolicyConfidenceThresholds
    )
    risk_scoring: RiskScoringConfig = Field(default_factory=RiskScoringConfig)
    rules: CompanyRuleToggles = Field(default_factory=CompanyRuleToggles)
    notes: str | None = None

    @model_validator(mode="after")
    def _validate_no_conflicting_action_lists(self) -> CompanyPolicyConfig:
        overlap = set(self.allowed_action_types) & set(self.disallowed_action_types)
        if overlap:
            names = ", ".join(sorted(a.value for a in overlap))
            raise ValueError(
                f"Policy lists action type(s) in both allowed and disallowed sets: {names}"
            )
        return self
