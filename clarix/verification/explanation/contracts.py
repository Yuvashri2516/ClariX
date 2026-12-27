"""Traceable helper preparing ExplainableDecisionReport from factual decision outputs.

No explanations or evidence are fabricated; all fields are copied verbatim from
verified inputs and rule results.
"""

from __future__ import annotations

from clarix.core.schemas import DecisionResponse, ExplainableDecisionReport
from clarix.utils import generate_id, utc_now


def build_explainable_report_from_decision(
    *,
    client_requirement: str,
    decision: DecisionResponse,
    detected_mismatch: str | None = None,
) -> ExplainableDecisionReport:
    """Build a structured report strictly grounded in a ``DecisionResponse``."""
    return ExplainableDecisionReport(
        report_id=generate_id("rpt"),
        decision_id=decision.decision_id,
        company_id=decision.company_id,
        case_id=decision.case_id,
        client_requirement=client_requirement,
        company_proposal=decision.proposed_action.summary,
        detected_mismatch=detected_mismatch,
        supporting_evidence=list(decision.evidence),
        violated_policies=list(decision.violated_rules),
        risk_level=decision.risk_level,
        decision=decision.decision,
        reason_codes=list(decision.reason_codes),
        decision_reason=decision.explanation,
        recommended_correction=decision.recommended_action,
        human_readable_explanation=decision.explanation,
        policy_version=decision.policy_version,
        model_version=decision.model_version,
        receipt_version=decision.active_receipt_version,
        timestamp=utc_now(),
    )
