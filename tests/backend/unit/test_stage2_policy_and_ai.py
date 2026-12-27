"""Unit tests for Stage 2 company policy engine, AI validation, language tags, and risk."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from clarix.core.enums import RiskLevel
from clarix.core.exceptions import PolicyConfigurationError
from clarix.core.policies import (
    CompanyPolicyConfig,
    PolicyRegistry,
    get_default_company_policy_dir,
    load_company_policy_yaml,
)
from clarix.core.schemas import AIIntentResult, RiskFactor
from clarix.integrations.ai import (
    InvalidAIOutputError,
    is_non_english,
    language_group,
    normalize_language_tag,
    validate_ai_output,
)
from clarix.verification.decision import assess_risk

NOW = datetime(2026, 12, 27, 1, 0, 0, tzinfo=UTC)


def test_registry_loads_bundled_company_policies() -> None:
    registry = PolicyRegistry.from_directory(get_default_company_policy_dir())
    acme, fallback = registry.get_policy("cmp_acme_global")
    assert fallback is False
    assert acme.policy_version == "acme-it-policy-v2.0.0"

    default_pol, used_fb = registry.get_policy("cmp_unknown_dev")
    assert used_fb is True
    assert default_pol.company_id == "*"

    retail, retail_fb = registry.get_policy("cmp_retail_demo")
    assert retail_fb is False
    assert retail.industry == "ecommerce"

    food, food_fb = registry.get_policy("cmp_food_demo")
    assert food_fb is False
    assert food.industry == "food_delivery"


def test_missing_mandatory_policy_fails_closed_when_fallback_disabled() -> None:
    registry = PolicyRegistry.from_directory(
        get_default_company_policy_dir(),
        allow_default_fallback=False,
    )
    with pytest.raises(PolicyConfigurationError) as exc_info:
        registry.get_policy("cmp_unconfigured_tenant")
    assert exc_info.value.error_code == "MISSING_COMPANY_POLICY"


def test_invalid_yaml_and_unsafe_tags_rejected(tmp_path: Path) -> None:
    unsafe = tmp_path / "unsafe.yaml"
    unsafe.write_text("!!python/object/apply:os.system ['echo pwn']\n", encoding="utf-8")
    with pytest.raises(PolicyConfigurationError) as exc_info:
        load_company_policy_yaml(unsafe)
    assert exc_info.value.error_code == "INVALID_COMPANY_POLICY"

    overlap = tmp_path / "overlap.yaml"
    overlap.write_text(
        "policy_id: p1\npolicy_version: v1\ncompany_id: c1\n"
        "allowed_action_types: [deploy_build]\n"
        "disallowed_action_types: [deploy_build]\n",
        encoding="utf-8",
    )
    with pytest.raises(PolicyConfigurationError) as exc_info2:
        load_company_policy_yaml(overlap)
    assert exc_info2.value.error_code == "INVALID_COMPANY_POLICY"


@pytest.mark.parametrize(
    ("raw", "expected_tag", "expected_group", "non_en"),
    [
        ("en", "en", "english", False),
        ("en-IN", "en", "english", False),
        ("English", "en", "english", False),
        ("ta", "ta", "tamil", True),
        ("ta-IN", "ta", "tamil", True),
        ("tamil", "ta", "tamil", True),
        ("tanglish", "ta-Latn-en", "tanglish", True),
        ("ta-Latn-en", "ta-Latn-en", "tanglish", True),
        ("ta_en", "ta-Latn-en", "tanglish", True),
    ],
)
def test_language_tag_normalization(raw: str, expected_tag: str, expected_group: str, non_en: bool):
    assert normalize_language_tag(raw) == expected_tag
    assert language_group(raw) == expected_group
    assert is_non_english(raw) is non_en


def test_validate_ai_output_enforces_schema_tenant_and_bounds() -> None:
    with pytest.raises(InvalidAIOutputError):
        validate_ai_output(
            None,
            expected_company_id="c1",
            expected_case_id="case1",
            expected_conversation_id="conv1",
        )

    valid = AIIntentResult(
        company_id="c1",
        case_id="case1",
        conversation_id="conv1",
        source_message_ids=["m1"],
        detected_language="tanglish",
        confidence=0.91,
        model_version="test-ai-v1",
        is_mock=True,
        timestamp=NOW,
    )
    out = validate_ai_output(
        valid,
        expected_company_id="c1",
        expected_case_id="case1",
        expected_conversation_id="conv1",
    )
    assert out.detected_language == "ta-Latn-en"

    with pytest.raises(InvalidAIOutputError) as exc_info:
        validate_ai_output(
            valid,
            expected_company_id="c_other",
            expected_case_id="case1",
            expected_conversation_id="conv1",
        )
    assert exc_info.value.error_code == "AI_TENANT_MISMATCH"


def test_risk_assessment_marks_rule_based_and_applies_critical_override() -> None:
    pol = CompanyPolicyConfig(policy_id="p", policy_version="v1", company_id="c1")
    low = assess_risk(policy=pol, factors=[], critical_override=False)
    assert low.risk_level == RiskLevel.LOW
    assert low.risk_score == 0
    assert low.risk_score_type == "rule_based_configurable"

    # Even a small 10-point factor MUST become CRITICAL when critical_override=True.
    forced = assess_risk(
        policy=pol,
        factors=[
            RiskFactor(
                factor_code="EXPLICIT_REJECTION",
                rule_id="RULE-1",
                points=10,
                severity=RiskLevel.LOW,
                explanation="Explicit restriction violated.",
            )
        ],
        critical_override=True,
    )
    assert forced.risk_level == RiskLevel.CRITICAL
    assert forced.critical_override_applied is True
