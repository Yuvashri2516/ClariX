"""Safe YAML policy loading and Pydantic v2 validation."""

from __future__ import annotations

from importlib import resources
from pathlib import Path

import yaml
from pydantic import Field

from clarix.core.enums import EnvironmentType
from clarix.core.schemas.common import ClariXBaseModel


def get_default_policy_path() -> Path:
    """Return the bundled ``demo_policy.yaml`` path for both editable and wheel installs."""
    resource = resources.files("clarix.core.policies").joinpath("demo_policy.yaml")
    return Path(str(resource))


class PolicyThresholds(ClariXBaseModel):
    """Numeric and environment thresholds controlling deterministic demo checks."""

    min_confidence_for_auto_approve: float = Field(
        default=0.75,
        ge=0.0,
        le=1.0,
        allow_inf_nan=False,
    )
    require_confirmed_receipt_for_approve: bool = True
    high_risk_environments: list[EnvironmentType] = Field(
        default_factory=lambda: [EnvironmentType.PRODUCTION]
    )
    require_evidence_to_close_ticket: bool = True


class PolicyRules(ClariXBaseModel):
    """Declarative toggle flags for Stage 1 verification rules."""

    block_on_outdated_receipt: bool = True
    block_on_explicit_rejection: bool = True
    block_on_environment_mismatch: bool = True
    block_on_scope_mismatch: bool = True
    block_on_build_version_mismatch: bool = True
    block_on_action_type_mismatch: bool = True
    clarify_on_ambiguity_flags: bool = True
    clarify_on_low_confidence: bool = True
    review_on_conflicting_instructions: bool = True
    block_close_without_evidence: bool = True


class DemoPolicyConfig(ClariXBaseModel):
    """Validated company policy definition loaded safely from YAML."""

    policy_version: str = Field(..., min_length=1, max_length=64)
    decision_engine_version: str = Field(..., min_length=1, max_length=64)
    environment_scope: str = Field(default="demo", min_length=1, max_length=32)
    thresholds: PolicyThresholds = Field(default_factory=PolicyThresholds)
    rules: PolicyRules = Field(default_factory=PolicyRules)
    notes: str | None = None


def load_policy_yaml(policy_path: str | Path) -> DemoPolicyConfig:
    """Safely load and validate a YAML policy file using ``yaml.safe_load``."""
    path = Path(policy_path)
    if not path.is_file():
        raise FileNotFoundError(f"Policy configuration file not found: {path}")

    raw_text = path.read_text(encoding="utf-8")
    parsed = yaml.safe_load(raw_text)
    if not isinstance(parsed, dict):
        raise ValueError(f"Policy file must contain a YAML mapping object: {path}")

    return DemoPolicyConfig.model_validate(parsed)
