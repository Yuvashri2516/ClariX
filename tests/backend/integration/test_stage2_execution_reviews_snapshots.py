"""Integration tests for sandbox idempotency, concurrency, reviews, snapshots, SDK & restart."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy.exc import IntegrityError

from clarix import create_app
from clarix.core.enums import ActionType, EnvironmentType
from clarix.core.schemas import DecisionVerifyRequest, ProposedAction, SandboxExecuteRequest
from clarix.integrations.database import NoOpEscalationHook
from clarix.sdk import ClariXClient
from tests.backend.stage2_helpers import login_headers, seed_test_users, uat_deploy_receipt_payload


def test_end_to_end_it_flow_idempotency_and_evidence_separation(app, client) -> None:
    users = seed_test_users(app)
    c_hdr = login_headers(client, users["acme_client"]["email"], users["acme_client"]["password"])
    a_hdr = login_headers(client, users["acme_agent"]["email"], users["acme_agent"]["password"])

    # Create & confirm receipt.
    r1 = client.post(
        "/api/v1/receipts", json=uat_deploy_receipt_payload(case_id="E2E-001"), headers=c_hdr
    ).get_json()["receipt"]
    client.post(f"/api/v1/receipts/{r1['receipt_id']}/confirm", json={}, headers=c_hdr)

    uat_action = {
        "action_type": "deploy_build",
        "target_service": "billing-api",
        "project_id": "PRJ-BILLING",
        "build_version": "2.4",
        "environment": "uat",
        "scope": ["application"],
        "summary": "Deploy build 2.4 to UAT.",
    }
    # Step 3: prod blocked.
    prod_dec = client.post(
        "/api/v1/decisions/verify",
        json={
            "case_id": "E2E-001",
            "project_id": "PRJ-BILLING",
            "proposed_action": {**uat_action, "environment": "production"},
        },
        headers=a_hdr,
    ).get_json()
    assert prod_dec["decision"] == "BLOCK"
    assert prod_dec["risk_level"] == "CRITICAL"

    # Step 4: UAT approved.
    uat_dec = client.post(
        "/api/v1/decisions/verify",
        json={"case_id": "E2E-001", "project_id": "PRJ-BILLING", "proposed_action": uat_action},
        headers=a_hdr,
    ).get_json()
    assert uat_dec["decision"] == "APPROVE"

    # Step 5: Issue simulator-only approval.
    appr = client.post(
        "/api/v1/approvals", json={"decision_id": uat_dec["decision_id"]}, headers=a_hdr
    ).get_json()

    # Missing Idempotency-Key -> 400.
    missing_key = client.post(
        "/api/v1/sandbox/actions/execute",
        headers=a_hdr,
        json={
            "approval_id": appr["approval"]["approval_id"],
            "approval_token": appr["approval_token"],
            "case_id": "E2E-001",
            "proposed_action": uat_action,
        },
    )
    assert missing_key.status_code == 400

    # Step 6: Execute once without synthetic evidence -> PENDING_VERIFICATION.
    ex1 = client.post(
        "/api/v1/sandbox/actions/execute",
        headers={**a_hdr, "Idempotency-Key": "e2e-idem-1"},
        json={
            "approval_id": appr["approval"]["approval_id"],
            "approval_token": appr["approval_token"],
            "case_id": "E2E-001",
            "proposed_action": uat_action,
            "attach_synthetic_evidence": False,
        },
    )
    assert ex1.status_code == 200
    d1 = ex1.get_json()
    assert d1["idempotent_replay"] is False
    assert d1["resolution_status"] == "PENDING_VERIFICATION"
    assert d1["live_execution_performed"] is False

    # Step 7: Retry with same key -> exact same execution_id, idempotent_replay=True.
    ex2 = client.post(
        "/api/v1/sandbox/actions/execute",
        headers={**a_hdr, "Idempotency-Key": "e2e-idem-1"},
        json={
            "approval_id": appr["approval"]["approval_id"],
            "approval_token": appr["approval_token"],
            "case_id": "E2E-001",
            "proposed_action": uat_action,
            "attach_synthetic_evidence": False,
        },
    )
    assert ex2.status_code == 200
    d2 = ex2.get_json()
    assert d2["execution_id"] == d1["execution_id"]
    assert d2["idempotent_replay"] is True

    # Reuse same key with DIFFERENT params -> 409 conflict.
    conflict = client.post(
        "/api/v1/sandbox/actions/execute",
        headers={**a_hdr, "Idempotency-Key": "e2e-idem-1"},
        json={
            "approval_id": appr["approval"]["approval_id"],
            "approval_token": appr["approval_token"],
            "case_id": "E2E-001",
            "proposed_action": {**uat_action, "summary": "Tampered summary."},
            "attach_synthetic_evidence": False,
        },
    )
    assert conflict.status_code == 409
    assert conflict.get_json()["error_code"] == "IDEMPOTENCY_KEY_CONFLICT"

    # Exactly ONE execution exists in dev store.
    execs = app.extensions["clarix_dev_store"].list_executions("cmp_acme_global", "E2E-001")
    assert len(execs) == 1

    # Live execution endpoint stays strictly unmounted (404).
    assert client.post("/api/v1/actions/execute", headers=a_hdr, json={}).status_code == 404


def test_concurrent_duplicate_executions_create_exactly_one_record(tmp_path) -> None:
    file_app = create_app(
        "testing",
        config_overrides={"DATABASE_URL": f"sqlite:///{(tmp_path / 'exec_race.db').as_posix()}"},
    )
    users = seed_test_users(file_app)
    svc = file_app.extensions["clarix_stage2_service"]
    client = file_app.test_client()

    c_hdr = login_headers(client, users["acme_client"]["email"], users["acme_client"]["password"])
    a_hdr = login_headers(client, users["acme_agent"]["email"], users["acme_agent"]["password"])
    r1 = client.post(
        "/api/v1/receipts", json=uat_deploy_receipt_payload(case_id="RACE-EX"), headers=c_hdr
    ).get_json()["receipt"]
    client.post(f"/api/v1/receipts/{r1['receipt_id']}/confirm", json={}, headers=c_hdr)
    action = ProposedAction(
        action_type=ActionType.DEPLOY_BUILD,
        target_service="billing-api",
        project_id="PRJ-BILLING",
        build_version="2.4",
        environment=EnvironmentType.UAT,
        scope=["application"],
        summary="Race deploy.",
    )
    dec = client.post(
        "/api/v1/decisions/verify",
        json={
            "case_id": "RACE-EX",
            "project_id": "PRJ-BILLING",
            "proposed_action": action.model_dump(mode="json"),
        },
        headers=a_hdr,
    ).get_json()
    appr = client.post(
        "/api/v1/approvals", json={"decision_id": dec["decision_id"]}, headers=a_hdr
    ).get_json()

    agent_actor, _, _ = svc.auth.resolve_session(a_hdr["Authorization"].split(" ", 1)[1])
    req = SandboxExecuteRequest(
        approval_id=appr["approval"]["approval_id"],
        approval_token=appr["approval_token"],
        case_id="RACE-EX",
        proposed_action=action,
        attach_synthetic_evidence=True,
    )

    def _run(idx: int):
        try:
            out = svc.execute_sandbox_action(
                agent_actor, req, idempotency_key=f"race-key-{idx}", request_id=f"rq_{idx}"
            )
            return out.execution_id
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = [x for x in pool.map(_run, range(4)) if x is not None]

    # Single-use approval guarantees EXACTLY ONE succeeds across distinct keys!
    assert len(outcomes) == 1
    assert len(svc.store.list_executions("cmp_acme_global", "RACE-EX")) == 1


def test_human_review_workflow_and_escalation_hook() -> None:
    hook = NoOpEscalationHook()
    app = create_app("testing", escalation_hook=hook)
    users = seed_test_users(app)
    client = app.test_client()

    a_hdr = login_headers(client, users["acme_agent"]["email"], users["acme_agent"]["password"])
    r_hdr = login_headers(
        client, users["acme_reviewer"]["email"], users["acme_reviewer"]["password"]
    )

    created = client.post(
        "/api/v1/reviews",
        json={
            "case_id": "REV-001",
            "reason": "Conflicting instructions between Product and Finance.",
            "priority": "HIGH",
        },
        headers=a_hdr,
    )
    assert created.status_code == 201
    rev_id = created.get_json()["review"]["review_id"]
    assert len(hook.events) == 1

    # Listing with status filter works.
    listing = client.get("/api/v1/reviews?status=PENDING&case_id=REV-001", headers=r_hdr).get_json()
    assert listing["total"] == 1

    # Support Agent CANNOT resolve review.
    deny = client.post(
        f"/api/v1/reviews/{rev_id}/resolve",
        json={"outcome": "APPROVED_FOR_REEVALUATION", "notes": "Attempting self-resolve."},
        headers=a_hdr,
    )
    assert deny.status_code == 403

    # Reviewer resolves with evidence; preserves explicit rejections and forces re-evaluation.
    resolved = client.post(
        f"/api/v1/reviews/{rev_id}/resolve",
        json={
            "outcome": "APPROVED_FOR_REEVALUATION",
            "notes": "Verified stakeholder clarification memo.",
            "evidence_references": ["memo://stakeholder-2026-12-27"],
        },
        headers=r_hdr,
    )
    assert resolved.status_code == 200
    body = resolved.get_json()["review"]
    assert body["status"] == "APPROVED_FOR_REEVALUATION"
    assert body["preserves_explicit_rejections"] is True
    assert body["requires_reevaluation"] is True
    assert len(hook.events) == 2


def test_decision_snapshot_immutability_and_no_secret_leakage(app, client) -> None:
    users = seed_test_users(app)
    c_hdr = login_headers(client, users["acme_client"]["email"], users["acme_client"]["password"])
    a_hdr = login_headers(client, users["acme_agent"]["email"], users["acme_agent"]["password"])

    r1 = client.post(
        "/api/v1/receipts", json=uat_deploy_receipt_payload(case_id="SNAP-001"), headers=c_hdr
    ).get_json()["receipt"]
    client.post(f"/api/v1/receipts/{r1['receipt_id']}/confirm", json={}, headers=c_hdr)

    dec = client.post(
        "/api/v1/decisions/verify",
        json={
            "case_id": "SNAP-001",
            "project_id": "PRJ-BILLING",
            "proposed_action": {
                "action_type": "deploy_build",
                "target_service": "billing-api",
                "project_id": "PRJ-BILLING",
                "build_version": "2.4",
                "environment": "uat",
                "scope": ["application"],
                "summary": "Deploy with secret parameter test.",
                "parameters": {"api_key": "SUPER-SECRET-SHOULD-MASK", "note": "ok"},
            },
        },
        headers=a_hdr,
    ).get_json()

    snap_resp = client.get(f"/api/v1/decisions/{dec['decision_id']}/snapshot", headers=a_hdr)
    assert snap_resp.status_code == 200
    raw = snap_resp.get_data(as_text=True)
    assert "SUPER-SECRET-SHOULD-MASK" not in raw
    snap = snap_resp.get_json()["snapshot"]
    assert snap["policy_version"] == "acme-it-policy-v2.0.0"
    assert snap["receipt_version"] == 1
    assert snap["policy_snapshot"]["policy_id"] == "pol_acme_it"

    # Mutate receipt to v2 and confirm historical snapshot remains untouched.
    client.post(
        f"/api/v1/receipts/{r1['receipt_id']}/correct",
        json={
            "original_instruction_ref": "m2",
            "instruction_text": "Deploy build 2.9 to UAT.",
            "reason": "Later amendment.",
            "requested_actions": [],
            "allowed_scope": ["application"],
            "allowed_environments": ["uat"],
        },
        headers=c_hdr,
    )
    snap_after = client.get(
        f"/api/v1/decisions/{dec['decision_id']}/snapshot", headers=a_hdr
    ).get_json()["snapshot"]
    assert snap_after["receipt_version"] == 1

    # SQLite trigger MUST abort direct UPDATE or DELETE on append-only snapshot & audit tables.
    store = app.extensions["clarix_dev_store"]
    with store._engine.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.exec_driver_sql("UPDATE dev_decision_snapshots SET policy_version='hacked'")
        with pytest.raises(IntegrityError):
            conn.exec_driver_sql("DELETE FROM dev_audit_events")


def test_sdk_rest_parity_and_persistence_across_restart(tmp_path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'persist.db').as_posix()}"

    app1 = create_app("testing", config_overrides={"DATABASE_URL": db_url})
    users = seed_test_users(app1)
    c1 = app1.test_client()
    c_hdr = login_headers(c1, users["acme_client"]["email"], users["acme_client"]["password"])
    a_hdr = login_headers(c1, users["acme_agent"]["email"], users["acme_agent"]["password"])

    r1 = c1.post(
        "/api/v1/receipts", json=uat_deploy_receipt_payload(case_id="PERSIST-1"), headers=c_hdr
    ).get_json()["receipt"]
    c1.post(f"/api/v1/receipts/{r1['receipt_id']}/confirm", json={}, headers=c_hdr)
    action = {
        "action_type": "deploy_build",
        "target_service": "billing-api",
        "project_id": "PRJ-BILLING",
        "build_version": "2.4",
        "environment": "uat",
        "scope": ["application"],
        "summary": "Deploy 2.4 to UAT.",
    }
    api_dec = c1.post(
        "/api/v1/decisions/verify",
        json={"case_id": "PERSIST-1", "project_id": "PRJ-BILLING", "proposed_action": action},
        headers=a_hdr,
    ).get_json()
    app1.extensions["clarix_dev_store"].dispose()

    # Simulate fresh process restart opening the same SQLite database file.
    app2 = create_app("testing", config_overrides={"DATABASE_URL": db_url})
    c2 = app2.test_client()
    persisted_dec = c2.get(f"/api/v1/decisions/{api_dec['decision_id']}", headers=a_hdr).get_json()
    assert persisted_dec["decision_id"] == api_dec["decision_id"]
    assert persisted_dec["decision"] == "APPROVE"

    # SDK sharing the same service yields identical decision semantics.
    sdk = ClariXClient(service=app2.extensions["clarix_stage2_service"])
    sdk_tok = sdk.login(users["acme_agent"]["email"], users["acme_agent"]["password"]).access_token
    sdk_dec = sdk.verify_decision(
        DecisionVerifyRequest(
            case_id="PERSIST-1",
            project_id="PRJ-BILLING",
            proposed_action=ProposedAction.model_validate(action),
        ),
        session_token=sdk_tok,
    )
    assert sdk_dec.decision.value == api_dec["decision"]
    assert sdk_dec.risk_level.value == api_dec["risk_level"]
    assert sdk_dec.policy_version == api_dec["policy_version"]
    app2.extensions["clarix_dev_store"].dispose()
