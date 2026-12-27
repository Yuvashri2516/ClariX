"""Integration tests for receipt lifecycle, concurrency, and approval gateway security."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from clarix.core.exceptions import ApprovalError, ApprovalTokenError, ConflictError
from clarix.core.schemas import ProposedAction
from clarix.security.approvals import SIMULATOR_AUDIENCE
from tests.backend.stage2_helpers import login_headers, seed_test_users, uat_deploy_receipt_payload


def test_receipt_versioning_correction_and_stale_approval_invalidation(app, client) -> None:
    users = seed_test_users(app)
    c_hdr = login_headers(client, users["acme_client"]["email"], users["acme_client"]["password"])
    a_hdr = login_headers(client, users["acme_agent"]["email"], users["acme_agent"]["password"])

    # Create & confirm v1 (UAT deploy).
    r1 = client.post(
        "/api/v1/receipts", json=uat_deploy_receipt_payload(case_id="VER-001"), headers=c_hdr
    ).get_json()["receipt"]
    assert r1["confirmation_status"] == "AWAITING_CONFIRMATION"
    assert r1["receipt_version"] == 1
    assert r1["confidence"] is None  # No fabricated AI confidence for client-structured input.

    r1_conf = client.post(
        f"/api/v1/receipts/{r1['receipt_id']}/confirm",
        json={"expected_row_version": r1["row_version"]},
        headers=c_hdr,
    )
    assert r1_conf.status_code == 200
    assert r1_conf.get_json()["receipt"]["confirmation_status"] == "CONFIRMED"

    uat_action = {
        "action_type": "deploy_build",
        "target_service": "billing-api",
        "project_id": "PRJ-BILLING",
        "build_version": "2.4",
        "environment": "uat",
        "scope": ["application"],
        "summary": "Deploy build 2.4 to UAT.",
    }
    dec1 = client.post(
        "/api/v1/decisions/verify",
        json={"case_id": "VER-001", "project_id": "PRJ-BILLING", "proposed_action": uat_action},
        headers=a_hdr,
    ).get_json()
    assert dec1["decision"] == "APPROVE"

    appr1_resp = client.post(
        "/api/v1/approvals",
        json={"decision_id": dec1["decision_id"]},
        headers=a_hdr,
    )
    assert appr1_resp.status_code == 201
    appr1_id = appr1_resp.get_json()["approval"]["approval_id"]
    appr1_token = appr1_resp.get_json()["approval_token"]

    # GET approval metadata must NEVER expose the raw signed token.
    meta = client.get(f"/api/v1/approvals/{appr1_id}", headers=a_hdr).get_json()
    assert "approval_token" not in meta
    assert appr1_token not in str(meta)

    # Client corrects instruction -> v1 SUPERSEDED, appr1 INVALIDATED, v2 AWAITING_CONFIRMATION.
    corr = client.post(
        f"/api/v1/receipts/{r1['receipt_id']}/correct",
        json={
            "expected_row_version": r1_conf.get_json()["receipt"]["row_version"],
            "original_instruction_ref": "msg_ver_001_v2",
            "instruction_text": "Hold build 2.4. Deploy build 2.5 to UAT instead.",
            "reason": "Updated target build version.",
            "project_id": "PRJ-BILLING",
            "requested_actions": [
                {
                    "action_type": "deploy_build",
                    "target_service": "billing-api",
                    "project_id": "PRJ-BILLING",
                    "build_version": "2.5",
                    "environment": "uat",
                    "scope": ["application"],
                    "summary": "Deploy build 2.5 to UAT.",
                }
            ],
            "allowed_scope": ["application"],
            "allowed_environments": ["uat"],
        },
        headers=c_hdr,
    )
    assert corr.status_code == 201
    corr_json = corr.get_json()
    assert corr_json["receipt"]["receipt_version"] == 2
    assert corr_json["receipt"]["confirmation_status"] == "AWAITING_CONFIRMATION"
    assert appr1_id in corr_json["invalidated_approval_ids"]

    # Old approval must now be rejected at execution time!
    exec_stale = client.post(
        "/api/v1/sandbox/actions/execute",
        headers={**a_hdr, "Idempotency-Key": "stale-key-1"},
        json={
            "approval_id": appr1_id,
            "approval_token": appr1_token,
            "case_id": "VER-001",
            "proposed_action": uat_action,
        },
    )
    assert exec_stale.status_code == 409
    assert exec_stale.get_json()["error_code"] == "APPROVAL_INVALIDATED"

    # Unconfirmed v2 puts affected actions on hold (CLARIFY).
    hold_dec = client.post(
        "/api/v1/decisions/verify",
        json={"case_id": "VER-001", "project_id": "PRJ-BILLING", "proposed_action": uat_action},
        headers=a_hdr,
    ).get_json()
    assert hold_dec["decision"] in {"BLOCK", "CLARIFY"}

    # History returns both v1 (SUPERSEDED) and v2 (AWAITING_CONFIRMATION).
    hist = client.get(f"/api/v1/receipts/{r1['receipt_id']}/history", headers=c_hdr).get_json()
    assert hist["total"] == 2
    assert hist["history"][0]["confirmation_status"] == "SUPERSEDED"
    assert hist["history"][1]["confirmation_status"] == "AWAITING_CONFIRMATION"


def test_receipt_optimistic_concurrency_conflict(app, client) -> None:
    users = seed_test_users(app)
    c_hdr = login_headers(client, users["acme_client"]["email"], users["acme_client"]["password"])
    r1 = client.post(
        "/api/v1/receipts", json=uat_deploy_receipt_payload(case_id="CONC-001"), headers=c_hdr
    ).get_json()["receipt"]

    # First confirm succeeds (row_version 1 -> 2).
    ok = client.post(
        f"/api/v1/receipts/{r1['receipt_id']}/confirm",
        json={"expected_row_version": 1},
        headers=c_hdr,
    )
    assert ok.status_code == 200

    # Concurrent correction with stale expected_row_version=1 MUST fail with 409!
    stale = client.post(
        f"/api/v1/receipts/{r1['receipt_id']}/correct",
        json={
            "expected_row_version": 1,
            "original_instruction_ref": "msg_stale",
            "instruction_text": "Stale edit",
            "reason": "Stale race test",
            "requested_actions": [],
            "allowed_scope": ["application"],
            "allowed_environments": ["uat"],
        },
        headers=c_hdr,
    )
    assert stale.status_code == 409
    assert stale.get_json()["error_code"] == "RECEIPT_CONCURRENCY_CONFLICT"


def test_concurrent_receipt_confirmations_allow_only_one(app, tmp_path) -> None:
    from clarix import create_app

    file_app = create_app(
        "testing",
        config_overrides={"DATABASE_URL": f"sqlite:///{(tmp_path / 'race.db').as_posix()}"},
    )
    users = seed_test_users(file_app)
    svc = file_app.extensions["clarix_stage2_service"]
    c = users["acme_client"]
    raw_tok, _, _, _, _ = svc.auth.authenticate_and_create_session(
        email=c["email"], password=c["password"], request_id="r0"
    )
    actor, _, _ = svc.auth.resolve_session(raw_tok)
    from clarix.core.schemas import ReceiptConfirmRequest, ReceiptCreateRequest

    rcpt = svc.create_receipt(
        actor,
        ReceiptCreateRequest.model_validate(uat_deploy_receipt_payload(case_id="RACE-RCPT")),
        request_id="r1",
    ).receipt

    def _try_confirm(_i: int) -> bool:
        try:
            svc.confirm_receipt(
                actor,
                rcpt.receipt_id,
                ReceiptConfirmRequest(expected_row_version=1),
                request_id=f"r_c_{_i}",
            )
            return True
        except Exception:
            return False

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_try_confirm, range(4)))
    assert sum(results) == 1


def test_approval_security_checks_block_revoked_expired_tampered_and_wrong_params(app, client):
    users = seed_test_users(app)
    c_hdr = login_headers(client, users["acme_client"]["email"], users["acme_client"]["password"])
    a_hdr = login_headers(client, users["acme_agent"]["email"], users["acme_agent"]["password"])
    admin_hdr = login_headers(client, users["acme_admin"]["email"], users["acme_admin"]["password"])

    r1 = client.post(
        "/api/v1/receipts", json=uat_deploy_receipt_payload(case_id="APPR-SEC"), headers=c_hdr
    ).get_json()["receipt"]
    client.post(f"/api/v1/receipts/{r1['receipt_id']}/confirm", json={}, headers=c_hdr)

    # Blocked production decision must NEVER receive an approval.
    prod_dec = client.post(
        "/api/v1/decisions/verify",
        json={
            "case_id": "APPR-SEC",
            "project_id": "PRJ-BILLING",
            "proposed_action": {
                "action_type": "deploy_build",
                "target_service": "billing-api",
                "project_id": "PRJ-BILLING",
                "build_version": "2.4",
                "environment": "production",
                "scope": ["application"],
                "summary": "Prod deploy.",
            },
        },
        headers=a_hdr,
    ).get_json()
    assert prod_dec["decision"] == "BLOCK"
    deny_appr = client.post(
        "/api/v1/approvals", json={"decision_id": prod_dec["decision_id"]}, headers=a_hdr
    )
    assert deny_appr.status_code == 409

    # Valid UAT approval.
    uat_action = {
        "action_type": "deploy_build",
        "target_service": "billing-api",
        "project_id": "PRJ-BILLING",
        "build_version": "2.4",
        "environment": "uat",
        "scope": ["application"],
        "summary": "UAT deploy.",
    }
    uat_dec = client.post(
        "/api/v1/decisions/verify",
        json={"case_id": "APPR-SEC", "project_id": "PRJ-BILLING", "proposed_action": uat_action},
        headers=a_hdr,
    ).get_json()

    # Non-simulator audience forbidden.
    bad_aud = client.post(
        "/api/v1/approvals",
        json={"decision_id": uat_dec["decision_id"], "intended_audience": "live-prod-ci"},
        headers=a_hdr,
    )
    assert bad_aud.status_code == 403

    issued = client.post(
        "/api/v1/approvals", json={"decision_id": uat_dec["decision_id"]}, headers=a_hdr
    ).get_json()
    appr_id = issued["approval"]["approval_id"]
    token = issued["approval_token"]

    # Tampered signature -> 401.
    tampered = client.post(
        "/api/v1/sandbox/actions/execute",
        headers={**a_hdr, "Idempotency-Key": "k-tamp"},
        json={
            "approval_id": appr_id,
            "approval_token": token + "tampered",
            "case_id": "APPR-SEC",
            "proposed_action": uat_action,
        },
    )
    assert tampered.status_code == 401

    # Parameter mismatch (swap build version to 9.9) -> 403.
    bad_params = client.post(
        "/api/v1/sandbox/actions/execute",
        headers={**a_hdr, "Idempotency-Key": "k-params"},
        json={
            "approval_id": appr_id,
            "approval_token": token,
            "case_id": "APPR-SEC",
            "proposed_action": {**uat_action, "build_version": "9.9"},
        },
    )
    assert bad_params.status_code == 403
    assert bad_params.get_json()["error_code"] == "APPROVAL_PARAMS_MISMATCH"

    # Admin revokes approval -> execution rejected 403.
    rev = client.post(
        f"/api/v1/approvals/{appr_id}/revoke",
        json={"reason": "Security drill revocation."},
        headers=admin_hdr,
    )
    assert rev.status_code == 200
    assert rev.get_json()["approval"]["status"] == "REVOKED"

    after_rev = client.post(
        "/api/v1/sandbox/actions/execute",
        headers={**a_hdr, "Idempotency-Key": "k-rev"},
        json={
            "approval_id": appr_id,
            "approval_token": token,
            "case_id": "APPR-SEC",
            "proposed_action": uat_action,
        },
    )
    assert after_rev.status_code == 403
    assert after_rev.get_json()["error_code"] == "APPROVAL_REVOKED"

    # Verify gateway expiration & single-use checks directly.
    svc = app.extensions["clarix_stage2_service"]
    issued2 = client.post(
        "/api/v1/approvals",
        json={"decision_id": uat_dec["decision_id"], "ttl_seconds": 10},
        headers=a_hdr,
    ).get_json()
    from datetime import timedelta

    from clarix.utils import utc_now

    actor_agent, _, _ = svc.auth.resolve_session(a_hdr["Authorization"].split(" ", 1)[1])
    with pytest.raises((ApprovalError, ApprovalTokenError)):
        svc.approvals.verify_token_for_execution(
            actor=actor_agent,
            approval_id=issued2["approval"]["approval_id"],
            raw_token=issued2["approval_token"],
            case_id="APPR-SEC",
            proposed_action=ProposedAction.model_validate(uat_action),
            expected_audience=SIMULATOR_AUDIENCE,
            now=utc_now() + timedelta(seconds=60),
        )

    # First consume succeeds, reusing token with NEW Idempotency-Key must fail 409.
    issued3 = client.post(
        "/api/v1/approvals", json={"decision_id": uat_dec["decision_id"]}, headers=a_hdr
    ).get_json()
    ok_exec = client.post(
        "/api/v1/sandbox/actions/execute",
        headers={**a_hdr, "Idempotency-Key": "k-once-1"},
        json={
            "approval_id": issued3["approval"]["approval_id"],
            "approval_token": issued3["approval_token"],
            "case_id": "APPR-SEC",
            "proposed_action": uat_action,
        },
    )
    assert ok_exec.status_code == 200
    reuse_exec = client.post(
        "/api/v1/sandbox/actions/execute",
        headers={**a_hdr, "Idempotency-Key": "k-once-2"},
        json={
            "approval_id": issued3["approval"]["approval_id"],
            "approval_token": issued3["approval_token"],
            "case_id": "APPR-SEC",
            "proposed_action": uat_action,
        },
    )
    assert reuse_exec.status_code == 409
    assert reuse_exec.get_json()["error_code"] == "APPROVAL_ALREADY_CONSUMED"
    assert ConflictError is not None
