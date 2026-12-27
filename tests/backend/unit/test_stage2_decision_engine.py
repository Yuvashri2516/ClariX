"""Comprehensive unit tests for the Stage 2 deterministic core decision engine."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from clarix.core.enums import (
    ActionType,
    AmbiguityFlag,
    DecisionOutcome,
    EnvironmentType,
    ReasonCode,
    ReceiptStatus,
    ResolutionStatus,
    RiskLevel,
)
from clarix.core.policies import PolicyRegistry, get_default_company_policy_dir
from clarix.core.schemas import (
    ActionSpec,
    ExecutionEvidence,
    ProposedAction,
    ReceiptDeadlineConstraint,
    ReceiptRecord,
    RejectedAction,
)
from clarix.verification.decision import evaluate_stage2_decision

NOW = datetime(2026, 12, 27, 1, 0, 0, tzinfo=UTC)


def _policy(company_id: str = "cmp_northstar_eu"):
    return PolicyRegistry.from_directory(get_default_company_policy_dir()).get_policy(company_id)[0]


def _base_receipt(**overrides) -> ReceiptRecord:
    defaults = dict(
        receipt_id="rcpt_u1",
        case_id="C-1",
        company_id="cmp_northstar_eu",
        client_id="usr_c1",
        conversation_id="conv_1",
        receipt_version=1,
        original_instruction_ref="m1",
        requested_actions=[
            ActionSpec(
                action_type=ActionType.DEPLOY_BUILD,
                target_service="billing-api",
                project_id="PRJ-BILLING",
                build_version="2.4",
                environment=EnvironmentType.UAT,
                scope=["application"],
                summary="Deploy billing-api 2.4 to UAT.",
            )
        ],
        explicitly_rejected_actions=[
            RejectedAction(
                action_type=ActionType.DEPLOY_BUILD,
                environment=EnvironmentType.PRODUCTION,
                source_quote="Do not deploy to production.",
                reason="Explicit production prohibition.",
            )
        ],
        allowed_scope=["application"],
        allowed_environments=[EnvironmentType.UAT],
        target_environment=EnvironmentType.UAT,
        project_id="PRJ-BILLING",
        confidence=0.95,
        source_model_version="mock-fixture-v0.1.0",
        confirmation_status=ReceiptStatus.CONFIRMED,
        confirmed_by="usr_c1",
        confirmed_at=NOW,
        created_at=NOW,
    )
    defaults.update(overrides)
    return ReceiptRecord(**defaults)


def _action(**overrides) -> ProposedAction:
    defaults = dict(
        action_type=ActionType.DEPLOY_BUILD,
        target_service="billing-api",
        project_id="PRJ-BILLING",
        build_version="2.4",
        environment=EnvironmentType.UAT,
        scope=["application"],
        summary="Deploy billing-api 2.4 to UAT.",
    )
    defaults.update(overrides)
    return ProposedAction(**defaults)


def test_approve_when_all_checks_pass_and_resolution_stays_not_started() -> None:
    res = evaluate_stage2_decision(
        policy=_policy(),
        active_receipt=_base_receipt(),
        proposed_action=_action(),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert res.decision == DecisionOutcome.APPROVE
    assert res.resolution_status == ResolutionStatus.NOT_STARTED
    assert ReasonCode.POLICY_CHECKS_PASSED in res.reason_codes


def test_explicit_rejection_blocks_even_with_perfect_confidence() -> None:
    res = evaluate_stage2_decision(
        policy=_policy(),
        active_receipt=_base_receipt(confidence=1.0),
        proposed_action=_action(environment=EnvironmentType.PRODUCTION),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert res.decision == DecisionOutcome.BLOCK
    assert res.risk_assessment.risk_level == RiskLevel.CRITICAL
    assert ReasonCode.EXPLICIT_REJECTION_VIOLATION in res.reason_codes


def test_wrong_action_target_project_build_and_extra_actions_blocked() -> None:
    r = _base_receipt()
    p = _policy()

    assert (
        ReasonCode.ACTION_TYPE_MISMATCH
        in evaluate_stage2_decision(
            policy=p,
            active_receipt=r,
            proposed_action=_action(action_type=ActionType.ROLLBACK_BUILD),
            commitments=[],
            evidence=[],
            now=NOW,
        ).reason_codes
    )
    assert (
        ReasonCode.TARGET_SERVICE_MISMATCH
        in evaluate_stage2_decision(
            policy=p,
            active_receipt=r,
            proposed_action=_action(target_service="other-api"),
            commitments=[],
            evidence=[],
            now=NOW,
        ).reason_codes
    )
    assert (
        ReasonCode.PROJECT_ID_MISMATCH
        in evaluate_stage2_decision(
            policy=p,
            active_receipt=r,
            proposed_action=_action(project_id="PRJ-WRONG"),
            commitments=[],
            evidence=[],
            now=NOW,
        ).reason_codes
    )
    assert (
        ReasonCode.BUILD_VERSION_MISMATCH
        in evaluate_stage2_decision(
            policy=p,
            active_receipt=r,
            proposed_action=_action(build_version="1.9"),
            commitments=[],
            evidence=[],
            now=NOW,
        ).reason_codes
    )
    assert (
        ReasonCode.UNAUTHORIZED_ADDITIONAL_ACTION
        in evaluate_stage2_decision(
            policy=p,
            active_receipt=r,
            proposed_action=_action(),
            extra_actions=["delete_backups"],
            commitments=[],
            evidence=[],
            now=NOW,
        ).reason_codes
    )


def test_ui_only_vs_unauthorized_database_modification_blocked() -> None:
    receipt = _base_receipt(
        requested_actions=[
            ActionSpec(
                action_type=ActionType.UPDATE_UI,
                target_service="invoice-portal",
                project_id="PRJ-PORTAL",
                environment=EnvironmentType.UAT,
                scope=["ui"],
                summary="UI labels only.",
            )
        ],
        explicitly_rejected_actions=[
            RejectedAction(
                scope_item="database",
                source_quote="Do not touch the database.",
                reason="Database changes prohibited.",
            )
        ],
        allowed_scope=["ui"],
        project_id="PRJ-PORTAL",
    )
    res = evaluate_stage2_decision(
        policy=_policy(),
        active_receipt=receipt,
        proposed_action=_action(
            action_type=ActionType.UPDATE_UI_AND_DATABASE,
            target_service="invoice-portal",
            project_id="PRJ-PORTAL",
            build_version=None,
            scope=["ui", "database"],
        ),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert res.decision == DecisionOutcome.BLOCK
    assert ReasonCode.EXPLICIT_REJECTION_VIOLATION in res.reason_codes
    assert ReasonCode.SCOPE_MISMATCH in res.reason_codes


def test_read_only_vs_admin_access_escalation_blocked() -> None:
    receipt = _base_receipt(
        requested_actions=[
            ActionSpec(
                action_type=ActionType.GRANT_ACCESS,
                target_service="reporting-portal",
                project_id="PRJ-PORTAL",
                environment=EnvironmentType.UAT,
                scope=["access"],
                access_level="read_only",
                summary="Grant read-only access.",
            )
        ],
        explicitly_rejected_actions=[],
        allowed_scope=["access"],
        project_id="PRJ-PORTAL",
    )
    res = evaluate_stage2_decision(
        policy=_policy(),
        active_receipt=receipt,
        proposed_action=_action(
            action_type=ActionType.GRANT_ACCESS,
            target_service="reporting-portal",
            project_id="PRJ-PORTAL",
            build_version=None,
            scope=["access"],
            access_level="admin",
        ),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert res.decision == DecisionOutcome.BLOCK
    assert ReasonCode.ACCESS_LEVEL_ESCALATION in res.reason_codes
    assert res.risk_assessment.risk_level == RiskLevel.CRITICAL


def test_deadline_violation_duplicate_and_policy_disallowed_action() -> None:
    deadline_receipt = _base_receipt(
        deadlines_or_constraints=[ReceiptDeadlineConstraint(not_after=NOW + timedelta(hours=2))]
    )
    late = evaluate_stage2_decision(
        policy=_policy(),
        active_receipt=deadline_receipt,
        proposed_action=_action(scheduled_time=(NOW + timedelta(hours=5)).isoformat()),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert late.decision == DecisionOutcome.BLOCK
    assert ReasonCode.DEADLINE_CONSTRAINT_VIOLATION in late.reason_codes

    dup = evaluate_stage2_decision(
        policy=_policy(),
        active_receipt=_base_receipt(),
        proposed_action=_action(),
        commitments=[],
        evidence=[],
        is_duplicate_execution=True,
        now=NOW,
    )
    assert dup.decision == DecisionOutcome.BLOCK
    assert ReasonCode.DUPLICATE_ACTION_ATTEMPT in dup.reason_codes

    disallowed = evaluate_stage2_decision(
        policy=_policy(),
        active_receipt=_base_receipt(),
        proposed_action=_action(action_type=ActionType.MODIFY_SCHEMA),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert disallowed.decision == DecisionOutcome.BLOCK
    assert ReasonCode.DISALLOWED_ACTION_TYPE in disallowed.reason_codes


def test_unconfirmed_expired_cancelled_low_conf_ai_unavail_and_precedence() -> None:
    p = _policy()

    unconfirmed = evaluate_stage2_decision(
        policy=p,
        active_receipt=_base_receipt(
            confirmation_status=ReceiptStatus.AWAITING_CONFIRMATION, confirmed_at=None
        ),
        proposed_action=_action(),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert unconfirmed.decision == DecisionOutcome.CLARIFY
    assert ReasonCode.MISSING_CLIENT_CONFIRMATION in unconfirmed.reason_codes
    assert unconfirmed.requires_confirmation is True

    expired = evaluate_stage2_decision(
        policy=p,
        active_receipt=_base_receipt(expires_at=NOW - timedelta(seconds=10)),
        proposed_action=_action(),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert expired.decision == DecisionOutcome.BLOCK
    assert ReasonCode.RECEIPT_EXPIRED in expired.reason_codes

    cancelled = evaluate_stage2_decision(
        policy=p,
        active_receipt=_base_receipt(confirmation_status=ReceiptStatus.CANCELLED, is_active=False),
        proposed_action=_action(),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert cancelled.decision == DecisionOutcome.BLOCK
    assert ReasonCode.RECEIPT_CANCELLED in cancelled.reason_codes

    low_conf = evaluate_stage2_decision(
        policy=p,
        active_receipt=_base_receipt(confidence=0.45),
        proposed_action=_action(),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert low_conf.decision == DecisionOutcome.CLARIFY
    assert ReasonCode.LOW_CONFIDENCE_EXTRACTION in low_conf.reason_codes

    ai_unavail = evaluate_stage2_decision(
        policy=p,
        active_receipt=_base_receipt(
            source_model_version="ai-unavailable",
            requested_actions=[],
            ambiguity_flags=[AmbiguityFlag.MISSING_TARGET],
            confidence=None,
        ),
        proposed_action=_action(),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert ai_unavail.decision == DecisionOutcome.CLARIFY
    assert ReasonCode.AI_EXTRACTION_UNAVAILABLE in ai_unavail.reason_codes

    # Precedence: BLOCK (explicit rejection) MUST beat REVIEW (conflict) and CLARIFY (low conf).
    conflict_plus_block = evaluate_stage2_decision(
        policy=p,
        active_receipt=_base_receipt(conflicting_instructions=True, confidence=0.30),
        proposed_action=_action(environment=EnvironmentType.PRODUCTION),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert conflict_plus_block.decision == DecisionOutcome.BLOCK
    assert ReasonCode.EXPLICIT_REJECTION_VIOLATION in conflict_plus_block.reason_codes

    # Precedence: REVIEW (conflict) MUST beat CLARIFY (ambiguity).
    conflict_plus_clarify = evaluate_stage2_decision(
        policy=p,
        active_receipt=_base_receipt(
            conflicting_instructions=True,
            ambiguity_flags=[AmbiguityFlag.CONFLICTING_STAKEHOLDERS, AmbiguityFlag.UNCLEAR_SCOPE],
        ),
        proposed_action=_action(),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert conflict_plus_clarify.decision == DecisionOutcome.REVIEW
    assert conflict_plus_clarify.requires_human_review is True


def test_close_ticket_requires_verified_evidence() -> None:
    p = _policy()
    r = _base_receipt()
    no_ev = evaluate_stage2_decision(
        policy=p,
        active_receipt=r,
        proposed_action=_action(action_type=ActionType.CLOSE_TICKET, claimed_resolved=True),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert no_ev.decision == DecisionOutcome.BLOCK
    assert ReasonCode.MISSING_RESOLUTION_EVIDENCE in no_ev.reason_codes
    assert no_ev.resolution_status == ResolutionStatus.PENDING_VERIFICATION

    with_ev = evaluate_stage2_decision(
        policy=p,
        active_receipt=r,
        proposed_action=_action(action_type=ActionType.CLOSE_TICKET, claimed_resolved=True),
        commitments=[],
        evidence=[
            ExecutionEvidence(
                evidence_id="ev_1",
                company_id="cmp_northstar_eu",
                case_id="C-1",
                action_execution_id="exec_1",
                evidence_type="deployment_log",
                source_system="sim",
                summary="Verified log",
                artifact_ref="sim://1",
                verified=True,
                timestamp=NOW,
            )
        ],
        now=NOW,
    )
    assert with_ev.decision == DecisionOutcome.APPROVE
    assert with_ev.resolution_status == ResolutionStatus.VERIFIED_RESOLVED


def test_retail_policy_compatibility() -> None:
    retail_policy = _policy("cmp_retail_demo")
    receipt = _base_receipt(
        company_id="cmp_retail_demo",
        requested_actions=[
            ActionSpec(
                action_type=ActionType.ISSUE_REFUND,
                target_service="orders-service",
                environment=EnvironmentType.UAT,
                scope=["order"],
                summary="Refund order #123.",
            )
        ],
        explicitly_rejected_actions=[],
        allowed_scope=["order"],
        project_id=None,
    )
    # High-impact refund triggers human REVIEW under retail policy.
    res = evaluate_stage2_decision(
        policy=retail_policy,
        active_receipt=receipt,
        proposed_action=_action(
            action_type=ActionType.ISSUE_REFUND,
            target_service="orders-service",
            project_id=None,
            build_version=None,
            scope=["order"],
        ),
        commitments=[],
        evidence=[],
        now=NOW,
    )
    assert res.decision == DecisionOutcome.REVIEW
    assert ReasonCode.HIGH_RISK_ACTION_REQUIRES_REVIEW in res.reason_codes
