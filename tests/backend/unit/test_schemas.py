"""Unit tests for Stage 1 Pydantic v2 contracts and security invariants."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from clarix.core.enums import (
    ActionType,
    ApprovalStatus,
    DecisionOutcome,
    EnvironmentType,
    ReasonCode,
    ResolutionStatus,
    RiskLevel,
    SimulatedOutcome,
)
from clarix.core.schemas import (
    ActionApproval,
    AIIntentResult,
    ClientMessage,
    CommitmentRecord,
    DecisionPreviewRequest,
    DecisionReplayRequest,
    DecisionReplayResult,
    DecisionRequest,
    DecisionSnapshot,
    ExecutionEvidence,
    ExplainableDecisionReport,
    IntentReceipt,
    ProposedAction,
    ResolutionResult,
    StandardErrorResponse,
    WhatIfRequest,
    WhatIfResponse,
)

NOW = datetime(2026, 12, 26, 12, 0, 0, tzinfo=UTC)


def test_client_message_rejects_privileged_injected_fields() -> None:
    with pytest.raises(ValidationError):
        ClientMessage(
            company_id="cmp_1",
            case_id="CASE-001",
            conversation_id="conv_1",
            message_id="msg_1",
            sender_id="client_1",
            text="Deploy build 2.4 to UAT.",
            timestamp=NOW,
            role="admin",  # type: ignore[call-arg]
        )


def test_client_message_rejects_naive_timestamp() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        ClientMessage(
            company_id="cmp_1",
            case_id="CASE-001",
            conversation_id="conv_1",
            message_id="msg_1",
            sender_id="client_1",
            text="Hello",
            timestamp=datetime(2026, 12, 26, 12, 0, 0),
        )


def test_client_message_normalizes_offset_timestamp_to_utc() -> None:
    ist = timezone(timedelta(hours=5, minutes=30))
    msg = ClientMessage(
        company_id="cmp_1",
        case_id="CASE-001",
        conversation_id="conv_1",
        message_id="msg_1",
        sender_id="client_1",
        text="Hello",
        timestamp=datetime(2026, 12, 26, 17, 30, 0, tzinfo=ist),
    )
    assert msg.timestamp.tzinfo == UTC
    assert msg.timestamp.hour == 12


@pytest.mark.parametrize("bad_confidence", [-0.01, 1.01, float("nan"), float("inf")])
def test_ai_intent_result_rejects_invalid_confidence(bad_confidence: float) -> None:
    with pytest.raises(ValidationError):
        AIIntentResult(
            company_id="cmp_1",
            case_id="CASE-001",
            conversation_id="conv_1",
            source_message_ids=["msg_1"],
            detected_language="en",
            confidence=bad_confidence,
            model_version="mock-v1",
            is_mock=True,
            timestamp=NOW,
        )


def test_decision_preview_rejects_untrusted_authorization_fields() -> None:
    with pytest.raises(ValidationError):
        DecisionPreviewRequest(
            case_id="CASE-001",
            confidence=0.99,  # type: ignore[call-arg]
            proposed_action=ProposedAction(
                action_type=ActionType.DEPLOY_BUILD,
                target_service="billing-api",
                environment=EnvironmentType.UAT,
                summary="Deploy to UAT.",
            ),
        )


def test_all_contract_models_validate_cleanly() -> None:
    action = ProposedAction(
        action_type=ActionType.DEPLOY_BUILD,
        target_service="billing-api",
        build_version="2.4",
        environment=EnvironmentType.UAT,
        scope=[" Application ", "application"],
        summary="Deploy build 2.4 to UAT.",
    )
    assert action.scope == ["application"]

    receipt = IntentReceipt(
        receipt_id="rcpt_1",
        receipt_version=1,
        company_id="cmp_1",
        case_id="CASE-001",
        conversation_id="conv_1",
        confidence=0.95,
        source_model_version="mock-v1",
        timestamp=NOW,
    )
    req = DecisionRequest(
        company_id="cmp_1",
        case_id="CASE-001",
        conversation_id="conv_1",
        receipt_id="rcpt_1",
        receipt_version=1,
        proposed_action=action,
        timestamp=NOW,
    )
    approval = ActionApproval(
        approval_id="appr_1",
        decision_id="dec_1",
        company_id="cmp_1",
        case_id="CASE-001",
        receipt_id="rcpt_1",
        receipt_version=1,
        status=ApprovalStatus.SIMULATED_ONLY,
        issued_by="demo-preview",
        expires_at=NOW + timedelta(minutes=5),
        timestamp=NOW,
    )
    commitment = CommitmentRecord(
        commitment_id="com_1",
        company_id="cmp_1",
        case_id="CASE-001",
        conversation_id="conv_1",
        receipt_id="rcpt_1",
        receipt_version=1,
        description="Deploy to UAT only",
        owner_team="Release Ops",
        timestamp=NOW,
    )
    evidence = ExecutionEvidence(
        evidence_id="ev_1",
        company_id="cmp_1",
        case_id="CASE-001",
        action_execution_id="exec_1",
        evidence_type="deployment_log",
        source_system="ci-cd",
        summary="UAT pipeline succeeded.",
        artifact_ref="logs/uat-2.4.txt",
        verified=True,
        timestamp=NOW,
    )
    resolution = ResolutionResult(
        case_id="CASE-001",
        company_id="cmp_1",
        action_was_approved=True,
        resolution_status=ResolutionStatus.PENDING_VERIFICATION,
        evidence_count=0,
        verified_evidence_count=0,
        explanation="Approved action does not imply verified resolution.",
        timestamp=NOW,
    )
    snapshot = DecisionSnapshot(
        decision_id="dec_1",
        request_id="req_1",
        company_id="cmp_1",
        case_id="CASE-001",
        conversation_id="conv_1",
        original_request_snapshot=req.model_dump(mode="json"),
        confirmed_receipt=receipt,
        original_proposed_action=action,
        policy_version="demo-policy-v1.0.0",
        decision_engine_version="demo-engine-v0.1.0",
        original_decision=DecisionOutcome.BLOCK,
        original_reason_codes=[ReasonCode.ENVIRONMENT_MISMATCH],
        timestamp=NOW,
    )
    replay_req = DecisionReplayRequest(
        replay_id="rpl_1",
        decision_id="dec_1",
        snapshot=snapshot,
        requested_by="qa_engineer",
        timestamp=NOW,
    )
    replay_res = DecisionReplayResult(
        replay_id="rpl_1",
        decision_id="dec_1",
        original_decision=DecisionOutcome.BLOCK,
        replayed_decision=DecisionOutcome.BLOCK,
        original_reason_codes=[ReasonCode.ENVIRONMENT_MISMATCH],
        replayed_reason_codes=[ReasonCode.ENVIRONMENT_MISMATCH],
        decision_matched=True,
        drift_detected=False,
        policy_version_used="demo-policy-v1.0.0",
        decision_engine_version_used="demo-engine-v0.1.0",
        timestamp=NOW,
    )
    report = ExplainableDecisionReport(
        report_id="rpt_1",
        decision_id="dec_1",
        company_id="cmp_1",
        case_id="CASE-001",
        client_requirement="Deploy build 2.4 to UAT only.",
        company_proposal="Deploy build 2.4 to production.",
        detected_mismatch="Environment mismatch: production vs uat.",
        supporting_evidence=["Do not release it to production."],
        violated_policies=["block_on_explicit_rejection"],
        risk_level=RiskLevel.CRITICAL,
        decision=DecisionOutcome.BLOCK,
        reason_codes=[ReasonCode.ENVIRONMENT_MISMATCH],
        decision_reason="Client rejected production deployment.",
        recommended_correction="Deploy build 2.4 to UAT.",
        human_readable_explanation="Blocked due to explicit production prohibition.",
        policy_version="demo-policy-v1.0.0",
        model_version="mock-fixture-v0.1.0",
        receipt_version=1,
        timestamp=NOW,
    )
    what_if_req = WhatIfRequest(
        simulation_id="sim_1",
        company_id="cmp_1",
        case_id="CASE-001",
        original_action=action,
        simulated_action=action,
        timestamp=NOW,
    )
    what_if_res = WhatIfResponse(
        simulation_id="sim_1",
        company_id="cmp_1",
        case_id="CASE-001",
        original_action=action,
        original_decision=DecisionOutcome.BLOCK,
        simulated_action=action,
        simulated_decision=SimulatedOutcome.WOULD_APPROVE,
        simulated_reason_codes=[ReasonCode.POLICY_CHECKS_PASSED],
        risk_level=RiskLevel.LOW,
        explanation="UAT deployment would pass checks.",
        policy_version="demo-policy-v1.0.0",
        timestamp=NOW,
    )
    err = StandardErrorResponse(
        error_code="VALIDATION_ERROR",
        message="Invalid request.",
        status_code=422,
        request_id="req_1",
        timestamp=NOW,
    )

    assert approval.executable is False
    assert commitment.status == ResolutionStatus.NOT_STARTED
    assert evidence.verified is True
    assert resolution.resolution_status == ResolutionStatus.PENDING_VERIFICATION
    assert replay_req.decision_id == replay_res.decision_id
    assert replay_res.executable is False
    assert report.risk_level == RiskLevel.CRITICAL
    assert what_if_req.simulation_id == what_if_res.simulation_id
    assert what_if_res.mutated_live_state is False
    assert err.status_code == 422
