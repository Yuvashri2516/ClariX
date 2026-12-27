"""Runnable Stage 2 IT company end-to-end demonstration using ClariXClient SDK.

Uses strictly synthetic accounts, ephemeral in-memory SQLite storage, and the
isolated local simulator (ZERO live systems touched, ZERO hardcoded secrets).

Run locally inside .venv:
    .\\.venv\\Scripts\\python.exe examples\\backend\\stage2_it_demo.py
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta

from clarix.core.enums import (
    ActionType,
    EnvironmentType,
    UserRole,
)
from clarix.core.schemas import (
    ActionSpec,
    ApprovalCreateRequest,
    DecisionVerifyRequest,
    ProposedAction,
    ReceiptConfirmRequest,
    ReceiptCorrectRequest,
    ReceiptCreateRequest,
    ReceiptDeadlineConstraint,
    RejectedAction,
    SandboxExecuteRequest,
    StructuredClientInstruction,
)
from clarix.sdk import ClariXClient


def _print_step(title: str, data: object) -> None:
    print(f"\n=== {title} ===")
    print(data)


def main() -> None:
    sdk = ClariXClient(database_url="sqlite:///:memory:")
    auth = sdk.service.auth

    # Generate ephemeral local-only demo passwords at runtime (never hardcoded).
    client_pw = secrets.token_urlsafe(12)
    agent_pw = secrets.token_urlsafe(12)
    auth.register_user(
        user_id="usr_demo_client",
        email="demo.client@acme.local",
        display_name="Acme Client (Synthetic)",
        company_id="cmp_acme_global",
        role=UserRole.CLIENT,
        plain_password=client_pw,
    )
    auth.register_user(
        user_id="usr_demo_agent",
        email="demo.agent@acme.local",
        display_name="Acme Support Agent (Synthetic)",
        company_id="cmp_acme_global",
        role=UserRole.SUPPORT_AGENT,
        plain_password=agent_pw,
    )

    client_tok = sdk.login("demo.client@acme.local", client_pw).access_token
    agent_tok = sdk.login("demo.agent@acme.local", agent_pw).access_token

    # Step 1: Create Customer Intent Receipt v1 (UAT only; production explicitly rejected).
    deadline = datetime.now(UTC) + timedelta(days=2)
    rcpt_v1 = sdk.create_receipt(
        ReceiptCreateRequest(
            case_id="IT-DEMO-001",
            conversation_id="conv_it_001",
            original_instruction_ref="email_msg_1001",
            instruction_text="Deploy build 2.4 to UAT only. Do not deploy to production.",
            language="en",
            project_id="PRJ-BILLING",
            structured_intent=StructuredClientInstruction(
                requested_actions=[
                    ActionSpec(
                        action_type=ActionType.DEPLOY_BUILD,
                        target_service="billing-api",
                        project_id="PRJ-BILLING",
                        build_version="2.4",
                        environment=EnvironmentType.UAT,
                        scope=["application"],
                        summary="Deploy billing-api build 2.4 to UAT only.",
                    )
                ],
                explicitly_rejected_actions=[
                    RejectedAction(
                        action_type=ActionType.DEPLOY_BUILD,
                        environment=EnvironmentType.PRODUCTION,
                        source_quote="Do not deploy to production.",
                        reason="Client explicitly prohibited production deployment.",
                    )
                ],
                allowed_scope=["application"],
                allowed_environments=[EnvironmentType.UAT],
                target_environment=EnvironmentType.UAT,
                project_id="PRJ-BILLING",
                deadlines_or_constraints=[
                    ReceiptDeadlineConstraint(
                        not_after=deadline,
                        deadline_description="Complete UAT deployment within 48 hours.",
                    )
                ],
            ),
        ),
        session_token=client_tok,
    ).receipt
    _print_step(
        "Step 1: Receipt Created (v1)",
        f"{rcpt_v1.receipt_id} status={rcpt_v1.confirmation_status.value}",
    )

    # Step 2: Client confirms receipt v1.
    rcpt_v1 = sdk.confirm_receipt(
        rcpt_v1.receipt_id,
        ReceiptConfirmRequest(expected_row_version=rcpt_v1.row_version),
        session_token=client_tok,
    ).receipt
    _print_step("Step 2: Client Confirmed (v1)", f"status={rcpt_v1.confirmation_status.value}")

    # Step 3: Agent proposes PRODUCTION -> expect BLOCK, CRITICAL risk.
    prod_dec = sdk.verify_decision(
        DecisionVerifyRequest(
            case_id="IT-DEMO-001",
            project_id="PRJ-BILLING",
            proposed_action=ProposedAction(
                action_type=ActionType.DEPLOY_BUILD,
                target_service="billing-api",
                project_id="PRJ-BILLING",
                build_version="2.4",
                environment=EnvironmentType.PRODUCTION,
                scope=["application"],
                summary="Deploy build 2.4 to production.",
            ),
        ),
        session_token=agent_tok,
    )
    _print_step(
        "Step 3: Production Proposal",
        f"decision={prod_dec.decision.value} risk={prod_dec.risk_level.value} "
        f"score={prod_dec.risk_assessment.risk_score} "
        f"reasons={[c.value for c in prod_dec.reason_codes]}",
    )

    # Step 4: Agent corrects proposal to UAT -> expect APPROVE.
    uat_action = ProposedAction(
        action_type=ActionType.DEPLOY_BUILD,
        target_service="billing-api",
        project_id="PRJ-BILLING",
        build_version="2.4",
        environment=EnvironmentType.UAT,
        scope=["application"],
        summary="Deploy build 2.4 to UAT.",
    )
    uat_dec = sdk.verify_decision(
        DecisionVerifyRequest(
            case_id="IT-DEMO-001",
            project_id="PRJ-BILLING",
            proposed_action=uat_action,
        ),
        session_token=agent_tok,
    )
    _print_step(
        "Step 4: Corrected UAT Proposal",
        f"decision={uat_dec.decision.value} risk={uat_dec.risk_level.value} "
        f"auth_state={uat_dec.authorization_state.value}",
    )

    # Step 5: Issue simulator-only short-lived approval.
    appr_resp = sdk.issue_approval(
        ApprovalCreateRequest(decision_id=uat_dec.decision_id),
        session_token=agent_tok,
    )
    _print_step(
        "Step 5: Simulator Approval Issued",
        f"approval_id={appr_resp.approval.approval_id} audience={appr_resp.approval.audience} "
        f"executable_live={appr_resp.approval.executable_live}",
    )

    # Step 6: Execute in local simulator (no evidence attached -> PENDING_VERIFICATION).
    exec1 = sdk.execute_sandbox_action(
        SandboxExecuteRequest(
            approval_id=appr_resp.approval.approval_id,
            approval_token=appr_resp.approval_token,
            case_id="IT-DEMO-001",
            proposed_action=uat_action,
            attach_synthetic_evidence=False,
        ),
        idempotency_key="demo-exec-key-001",
        session_token=agent_tok,
    )
    _print_step(
        "Step 6: First Simulated Execution",
        f"execution_id={exec1.execution_id} replay={exec1.idempotent_replay} "
        f"resolution_status={exec1.resolution_status.value}",
    )

    # Step 7: Retry same request with same Idempotency-Key -> no duplicate execution!
    exec2 = sdk.execute_sandbox_action(
        SandboxExecuteRequest(
            approval_id=appr_resp.approval.approval_id,
            approval_token=appr_resp.approval_token,
            case_id="IT-DEMO-001",
            proposed_action=uat_action,
            attach_synthetic_evidence=False,
        ),
        idempotency_key="demo-exec-key-001",
        session_token=agent_tok,
    )
    _print_step(
        "Step 7: Idempotent Retry",
        f"execution_id={exec2.execution_id} same_id={exec1.execution_id == exec2.execution_id} "
        f"replay={exec2.idempotent_replay}",
    )

    # Step 8: Outcome verification with trusted synthetic evidence (separate approval).
    ev_appr = sdk.issue_approval(
        ApprovalCreateRequest(decision_id=uat_dec.decision_id),
        session_token=agent_tok,
    )
    exec_ev = sdk.execute_sandbox_action(
        SandboxExecuteRequest(
            approval_id=ev_appr.approval.approval_id,
            approval_token=ev_appr.approval_token,
            case_id="IT-DEMO-001",
            proposed_action=uat_action,
            attach_synthetic_evidence=True,
            synthetic_evidence_summary="Synthetic UAT smoke test passed (200 OK).",
        ),
        idempotency_key="demo-exec-key-002-with-ev",
        session_token=agent_tok,
    )
    _print_step(
        "Step 8: Outcome Verification With Synthetic Evidence",
        f"evidence_id={exec_ev.evidence_id} verified={exec_ev.evidence_verified} "
        f"resolution_status={exec_ev.resolution_status.value}",
    )

    # Step 9: Issue fresh approval on a new case and show amendment invalidating it.
    rcpt_amend_v1 = sdk.create_receipt(
        ReceiptCreateRequest(
            case_id="IT-DEMO-002",
            conversation_id="conv_it_002",
            original_instruction_ref="email_2001",
            instruction_text="Deploy build 2.4 to staging.",
            project_id="PRJ-BILLING",
            structured_intent=StructuredClientInstruction(
                requested_actions=[
                    ActionSpec(
                        action_type=ActionType.DEPLOY_BUILD,
                        target_service="billing-api",
                        project_id="PRJ-BILLING",
                        build_version="2.4",
                        environment=EnvironmentType.STAGING,
                        scope=["application"],
                        summary="Deploy billing-api build 2.4 to staging.",
                    )
                ],
                allowed_scope=["application"],
                allowed_environments=[EnvironmentType.STAGING],
                project_id="PRJ-BILLING",
            ),
        ),
        session_token=client_tok,
    ).receipt
    rcpt_amend_v1 = sdk.confirm_receipt(rcpt_amend_v1.receipt_id, session_token=client_tok).receipt
    staging_dec = sdk.verify_decision(
        DecisionVerifyRequest(
            case_id="IT-DEMO-002",
            project_id="PRJ-BILLING",
            proposed_action=ProposedAction(
                action_type=ActionType.DEPLOY_BUILD,
                target_service="billing-api",
                project_id="PRJ-BILLING",
                build_version="2.4",
                environment=EnvironmentType.STAGING,
                scope=["application"],
                summary="Deploy build 2.4 to staging.",
            ),
        ),
        session_token=agent_tok,
    )
    stale_appr = sdk.issue_approval(
        ApprovalCreateRequest(decision_id=staging_dec.decision_id),
        session_token=agent_tok,
    ).approval

    corrected = sdk.correct_receipt(
        rcpt_amend_v1.receipt_id,
        ReceiptCorrectRequest(
            original_instruction_ref="email_2002",
            instruction_text="Deploy build 2.4 to UAT only. Cancel staging deployment.",
            reason="Client narrowed rollout to UAT before execution.",
            project_id="PRJ-BILLING",
            requested_actions=[
                ActionSpec(
                    action_type=ActionType.DEPLOY_BUILD,
                    target_service="billing-api",
                    project_id="PRJ-BILLING",
                    build_version="2.4",
                    environment=EnvironmentType.UAT,
                    scope=["application"],
                    summary="Deploy billing-api build 2.4 to UAT only.",
                )
            ],
            explicitly_rejected_actions=[
                RejectedAction(
                    action_type=ActionType.DEPLOY_BUILD,
                    environment=EnvironmentType.STAGING,
                    source_quote="Cancel staging deployment.",
                    reason="Staging revoked by amended receipt v2.",
                )
            ],
            allowed_scope=["application"],
            allowed_environments=[EnvironmentType.UAT],
        ),
        session_token=client_tok,
    )
    refreshed_appr = sdk.get_approval(stale_appr.approval_id, session_token=agent_tok).approval
    _print_step(
        "Step 9: Instruction Amendment Invalidates Old Approval",
        f"new_receipt={corrected.receipt.receipt_id} (v{corrected.receipt.receipt_version}, "
        f"status={corrected.receipt.confirmation_status.value}) | "
        f"old_approval_status={refreshed_appr.status.value} | "
        f"invalidated_ids={corrected.invalidated_approval_ids}",
    )


if __name__ == "__main__":
    main()
