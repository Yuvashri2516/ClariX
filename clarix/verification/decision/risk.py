"""Explainable, configurable rule-based risk assessment engine (NOT an ML probability)."""

from __future__ import annotations

from clarix.core.enums import RiskLevel
from clarix.core.policies import CompanyPolicyConfig
from clarix.core.schemas import RiskAssessment, RiskFactor

_RISK_ORDER: dict[RiskLevel, int] = {
    RiskLevel.LOW: 0,
    RiskLevel.MEDIUM: 1,
    RiskLevel.HIGH: 2,
    RiskLevel.CRITICAL: 3,
}


def max_risk(current: RiskLevel, candidate: RiskLevel) -> RiskLevel:
    return candidate if _RISK_ORDER[candidate] > _RISK_ORDER[current] else current


def assess_risk(
    *,
    policy: CompanyPolicyConfig,
    factors: list[RiskFactor],
    critical_override: bool = False,
) -> RiskAssessment:
    """Compute a deterministic rule-based risk level and score from triggered factors.

    Critical explicit restriction violations always force ``CRITICAL`` risk regardless
    of aggregate score.
    """
    scoring = policy.risk_scoring
    total_score = min(100, sum(factor.points for factor in factors))

    if total_score >= scoring.critical_min:
        computed = RiskLevel.CRITICAL
    elif total_score >= scoring.high_min:
        computed = RiskLevel.HIGH
    elif total_score >= scoring.medium_min:
        computed = RiskLevel.MEDIUM
    else:
        computed = RiskLevel.LOW

    for factor in factors:
        computed = max_risk(computed, factor.severity)

    override_applied = False
    if critical_override and computed != RiskLevel.CRITICAL:
        computed = RiskLevel.CRITICAL
        override_applied = True
    elif critical_override:
        override_applied = True

    if factors:
        top_names = ", ".join(dict.fromkeys(f.factor_code for f in factors))
        summary = (
            f"Rule-based risk level {computed.value} (score {total_score}/100, "
            f"configurable rule-based score — not an ML probability). Factors: {top_names}."
        )
    else:
        summary = (
            f"Rule-based risk level {computed.value} (score 0/100, "
            "no risk-elevating policy or intent factors triggered)."
        )

    return RiskAssessment(
        risk_level=computed,
        risk_score=total_score,
        risk_score_type="rule_based_configurable",
        critical_override_applied=override_applied,
        factors=factors,
        summary=summary,
    )
