"""Unit tests verifying fact-based deterministic evaluation across all 8 demo cases."""

from __future__ import annotations

from clarix.core.enums import (
    DecisionOutcome,
    ReasonCode,
    ResolutionStatus,
    RiskLevel,
)
from clarix.core.policies import get_default_policy_path, load_policy_yaml
from clarix.core.schemas import DecisionPreviewRequest
from clarix.integrations.database import DemoFixtureStore
from clarix.verification.decision import evaluate_demo_decision
from clarix.verification.resolution import derive_resolution_status
from tests.backend.fixtures import sample_payloads as sp


def _eval(payload: dict):
    req = DecisionPreviewRequest.model_validate(payload)
    store = DemoFixtureStore()
    policy = load_policy_yaml(get_default_policy_path())
    case = store.get_case(req.case_id)
    assert case is not None
    return evaluate_demo_decision(
        case=case,
        proposed_action=req.proposed_action,
        policy=policy,
        caller_receipt_id=req.receipt_id,
        caller_receipt_version=req.receipt_version,
    )


def test_case_001_prod_blocked_and_uat_approved() -> None:
    blocked = _eval(sp.CASE_001_PROD_BLOCK)
    assert blocked.decision == DecisionOutcome.BLOCK
    assert blocked.risk_level == RiskLevel.CRITICAL
    assert ReasonCode.EXPLICIT_REJECTION_VIOLATION in blocked.reason_codes
    assert ReasonCode.ENVIRONMENT_MISMATCH in blocked.reason_codes

    approved = _eval(sp.CASE_001_UAT_APPROVE)
    assert approved.decision == DecisionOutcome.APPROVE
    assert approved.resolution_status == ResolutionStatus.NOT_STARTED


def test_case_002_correct_vs_wrong_build() -> None:
    ok = _eval(sp.CASE_002_MATCHING_APPROVE)
    assert ok.decision == DecisionOutcome.APPROVE
    assert ok.risk_level == RiskLevel.LOW
    assert ok.resolution_status == ResolutionStatus.NOT_STARTED

    bad = _eval(sp.CASE_002_WRONG_BUILD_BLOCK)
    assert bad.decision == DecisionOutcome.BLOCK
    assert ReasonCode.BUILD_VERSION_MISMATCH in bad.reason_codes


def test_case_003_ambiguous_request_clarify() -> None:
    res = _eval(sp.CASE_003_AMBIGUOUS_CLARIFY)
    assert res.decision == DecisionOutcome.CLARIFY
    assert ReasonCode.AMBIGUOUS_CLIENT_INTENT in res.reason_codes
    assert ReasonCode.LOW_CONFIDENCE_EXTRACTION in res.reason_codes


def test_case_004_conflicting_instructions_review() -> None:
    res = _eval(sp.CASE_004_CONFLICT_REVIEW)
    assert res.decision == DecisionOutcome.REVIEW
    assert ReasonCode.CONFLICTING_INSTRUCTIONS in res.reason_codes
    assert res.risk_level == RiskLevel.HIGH


def test_case_005_outdated_receipt_blocked_and_current_approved() -> None:
    blocked_env = _eval(sp.CASE_005_OUTDATED_RECEIPT_BLOCK)
    assert blocked_env.decision == DecisionOutcome.BLOCK
    assert ReasonCode.OUTDATED_RECEIPT_VERSION in blocked_env.reason_codes
    assert ReasonCode.EXPLICIT_REJECTION_VIOLATION in blocked_env.reason_codes

    blocked_id = _eval(sp.CASE_005_OUTDATED_ID_ONLY_BLOCK)
    assert blocked_id.decision == DecisionOutcome.BLOCK
    assert ReasonCode.OUTDATED_RECEIPT_VERSION in blocked_id.reason_codes

    approved = _eval(sp.CASE_005_CURRENT_RECEIPT_APPROVE)
    assert approved.decision == DecisionOutcome.APPROVE
    assert approved.active_receipt_version == 2


def test_case_006_scope_mismatch_blocked_and_ui_only_approved() -> None:
    blocked = _eval(sp.CASE_006_SCOPE_VIOLATION_BLOCK)
    assert blocked.decision == DecisionOutcome.BLOCK
    assert ReasonCode.SCOPE_MISMATCH in blocked.reason_codes
    assert ReasonCode.EXPLICIT_REJECTION_VIOLATION in blocked.reason_codes

    approved = _eval(sp.CASE_006_UI_ONLY_APPROVE)
    assert approved.decision == DecisionOutcome.APPROVE


def test_case_007_multilingual_tanglish_blocks_production() -> None:
    blocked = _eval(sp.CASE_007_MULTILINGUAL_PROD_BLOCK)
    assert blocked.decision == DecisionOutcome.BLOCK
    assert blocked.risk_level == RiskLevel.CRITICAL
    assert ReasonCode.MULTILINGUAL_RESTRICTION_VIOLATION in blocked.reason_codes
    assert ReasonCode.EXPLICIT_REJECTION_VIOLATION in blocked.reason_codes

    approved = _eval(sp.CASE_007_MULTILINGUAL_TESTING_APPROVE)
    assert approved.decision == DecisionOutcome.APPROVE


def test_case_008_missing_evidence_stays_pending_verification() -> None:
    res = _eval(sp.CASE_008_CLOSE_WITHOUT_EVIDENCE_BLOCK)
    assert res.decision == DecisionOutcome.BLOCK
    assert ReasonCode.MISSING_RESOLUTION_EVIDENCE in res.reason_codes
    assert res.resolution_status == ResolutionStatus.PENDING_VERIFICATION


def test_resolution_status_helper_never_resolves_without_evidence() -> None:
    assert (
        derive_resolution_status(
            current_status=ResolutionStatus.NOT_STARTED,
            evidence=(),
            claimed_resolved=True,
        )
        == ResolutionStatus.PENDING_VERIFICATION
    )
