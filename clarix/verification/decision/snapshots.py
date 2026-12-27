"""Immutable Decision Snapshot builder preparing Stage 3 Replay, Report, and What-If."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from clarix.core.policies import CompanyPolicyConfig
from clarix.core.schemas import (
    CommitmentRecord,
    DecisionSnapshot,
    ProposedAction,
    ReceiptRecord,
)
from clarix.utils import generate_id, mask_sensitive_data
from clarix.verification.decision.engine import DecisionEvaluationResult


def build_decision_snapshot(
    *,
    decision_id: str,
    request_id: str,
    company_id: str,
    case_id: str,
    conversation_id: str,
    proposed_action: ProposedAction,
    original_request_payload: dict[str, Any],
    active_receipt: ReceiptRecord | None,
    commitments: list[CommitmentRecord],
    policy: CompanyPolicyConfig,
    evaluation: DecisionEvaluationResult,
    model_version: str,
    evaluated_at: datetime,
) -> DecisionSnapshot:
    """Capture a secret-sanitized immutable snapshot for future deterministic Replay."""
    snapshot_id = generate_id("snap")
    safe_request = mask_sensitive_data(original_request_payload)
    safe_policy = mask_sensitive_data(policy.model_dump(mode="json"))
    safe_action = proposed_action.model_copy(
        update={"parameters": mask_sensitive_data(proposed_action.parameters)}
    )

    return DecisionSnapshot(
        snapshot_id=snapshot_id,
        decision_id=decision_id,
        request_id=request_id,
        company_id=company_id,
        case_id=case_id,
        conversation_id=conversation_id,
        original_request_snapshot=safe_request,
        confirmed_receipt=(
            active_receipt.to_legacy_intent_receipt() if active_receipt is not None else None
        ),
        original_proposed_action=safe_action,
        ai_intent_output=None,
        policy_version=policy.policy_version,
        decision_engine_version=policy.decision_engine_version,
        original_decision=evaluation.decision,
        original_reason_codes=list(evaluation.reason_codes),
        timestamp=evaluated_at,
        receipt_id=active_receipt.receipt_id if active_receipt is not None else None,
        receipt_version=active_receipt.receipt_version if active_receipt is not None else None,
        requested_actions=(
            [a.model_dump(mode="json") for a in active_receipt.requested_actions]
            if active_receipt is not None
            else []
        ),
        rejected_actions=(
            [r.model_dump(mode="json") for r in active_receipt.explicitly_rejected_actions]
            if active_receipt is not None
            else []
        ),
        evidence_references=list(evaluation.evidence_references),
        confidence=active_receipt.confidence if active_receipt is not None else None,
        ambiguity_flags=(
            [f.value for f in active_receipt.ambiguity_flags] if active_receipt is not None else []
        ),
        commitments_snapshot=[c.model_dump(mode="json") for c in commitments],
        policy_snapshot=safe_policy,
        action_constraints=dict(evaluation.action_constraints),
        risk_level=evaluation.risk_assessment.risk_level,
        risk_assessment=evaluation.risk_assessment.model_dump(mode="json"),
        triggered_rule_ids=list(evaluation.triggered_rule_ids),
        explanation=evaluation.explanation,
        recommended_correction=evaluation.recommended_correction,
        model_version=model_version,
    )
