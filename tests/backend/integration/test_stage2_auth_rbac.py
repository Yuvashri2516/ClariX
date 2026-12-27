"""Integration tests for authentication, sessions, cookies+CSRF, rate limiting, and RBAC."""

from __future__ import annotations

from datetime import timedelta

import pytest

from clarix import create_app
from clarix.core.config import get_config
from clarix.utils import utc_now
from tests.backend.stage2_helpers import login_headers, seed_test_users, uat_deploy_receipt_payload


def test_login_me_logout_and_revocation(app, client) -> None:
    users = seed_test_users(app)
    c = users["acme_client"]

    # Missing auth -> 401
    assert client.get("/api/v1/auth/me").status_code == 401

    # Invalid password -> 401
    bad = client.post(
        "/api/v1/auth/login", json={"email": c["email"], "password": "wrong-password"}
    )
    assert bad.status_code == 401
    assert bad.get_json()["error_code"] == "INVALID_CREDENTIALS"

    # Unknown email -> 401 (no user enumeration)
    unk = client.post(
        "/api/v1/auth/login", json={"email": "nobody@acme.test", "password": "pw123456"}
    )
    assert unk.status_code == 401
    assert unk.get_json()["error_code"] == "INVALID_CREDENTIALS"

    # Valid login -> opaque token + server-derived role/company
    ok = client.post("/api/v1/auth/login", json={"email": c["email"], "password": c["password"]})
    assert ok.status_code == 200
    data = ok.get_json()
    headers = {"Authorization": f"Bearer {data['access_token']}"}

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.get_json()["user"]["role"] == "client"
    assert me.get_json()["user"]["company_id"] == "cmp_acme_global"

    # Permissions matrix endpoint
    perms = client.get("/api/v1/auth/permissions", headers=headers)
    assert perms.status_code == 200
    assert "receipt:confirm_own" in perms.get_json()["caller_permissions"]

    # Logout invalidates session immediately
    out = client.post("/api/v1/auth/logout", headers=headers)
    assert out.status_code == 200
    after = client.get("/api/v1/auth/me", headers=headers)
    assert after.status_code == 401
    assert after.get_json()["error_code"] == "SESSION_REVOKED"


def test_expired_session_rejected(app) -> None:
    users = seed_test_users(app)
    svc = app.extensions["clarix_stage2_service"]
    c = users["acme_client"]
    raw_tok, _csrf, _sid, _exp, _user = svc.auth.authenticate_and_create_session(
        email=c["email"], password=c["password"], request_id="req_exp"
    )
    future = utc_now() + timedelta(hours=2)
    with pytest.raises(Exception) as exc_info:
        svc.auth.resolve_session(raw_tok, now=future)
    assert getattr(exc_info.value, "error_code", None) == "SESSION_EXPIRED"


def test_cookie_auth_enforces_csrf_on_state_change(app, client) -> None:
    users = seed_test_users(app)
    c = users["acme_client"]

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": c["email"], "password": c["password"], "use_cookie": True},
    )
    assert login_resp.status_code == 200
    csrf_token = login_resp.get_json()["csrf_token"]
    assert csrf_token
    set_cookie = login_resp.headers.get("Set-Cookie", "")
    assert "HttpOnly" in set_cookie
    assert "SameSite=Lax" in set_cookie

    # Read request works with cookie alone.
    assert client.get("/api/v1/auth/me").status_code == 200

    # State-changing request WITHOUT CSRF header -> 401 CSRF_TOKEN_INVALID.
    no_csrf = client.post("/api/v1/receipts", json=uat_deploy_receipt_payload())
    assert no_csrf.status_code == 401
    assert no_csrf.get_json()["error_code"] == "CSRF_TOKEN_INVALID"

    # With wrong CSRF token -> 401.
    bad_csrf = client.post(
        "/api/v1/receipts",
        json=uat_deploy_receipt_payload(),
        headers={"X-CSRF-Token": "wrong-token"},
    )
    assert bad_csrf.status_code == 401

    # With valid CSRF token -> 201!
    ok_csrf = client.post(
        "/api/v1/receipts",
        json=uat_deploy_receipt_payload(),
        headers={"X-CSRF-Token": csrf_token},
    )
    assert ok_csrf.status_code == 201


def test_login_rate_limiting_returns_429_with_retry_after() -> None:
    rl_app = create_app(
        "testing",
        config_overrides={"LOGIN_RATE_LIMIT_MAX": 3, "LOGIN_RATE_LIMIT_WINDOW_SECONDS": 60},
    )
    users = seed_test_users(rl_app)
    c = users["acme_client"]
    rl_client = rl_app.test_client()

    for _ in range(3):
        r = rl_client.post(
            "/api/v1/auth/login", json={"email": c["email"], "password": "bad-password"}
        )
        assert r.status_code == 401

    blocked = rl_client.post(
        "/api/v1/auth/login", json={"email": c["email"], "password": c["password"]}
    )
    assert blocked.status_code == 429
    assert blocked.get_json()["error_code"] == "LOGIN_RATE_LIMITED"
    assert int(blocked.headers["Retry-After"]) >= 1


def test_role_injection_and_cross_tenant_isolation(app, client) -> None:
    users = seed_test_users(app)
    # Attempt to inject privileged role/company_id at login -> 422 extra="forbid".
    inj = client.post(
        "/api/v1/auth/login",
        json={
            "email": users["acme_client"]["email"],
            "password": users["acme_client"]["password"],
            "role": "company_admin",
            "company_id": "cmp_other",
        },
    )
    assert inj.status_code == 422

    c_hdr = login_headers(client, users["acme_client"]["email"], users["acme_client"]["password"])
    a_hdr = login_headers(client, users["acme_agent"]["email"], users["acme_agent"]["password"])
    admin_hdr = login_headers(client, users["acme_admin"]["email"], users["acme_admin"]["password"])
    other_c_hdr = login_headers(
        client, users["other_client"]["email"], users["other_client"]["password"]
    )
    c2_hdr = login_headers(
        client, users["acme_client2"]["email"], users["acme_client2"]["password"]
    )

    # Client 1 creates receipt.
    rcpt_id = client.post(
        "/api/v1/receipts", json=uat_deploy_receipt_payload(), headers=c_hdr
    ).get_json()["receipt"]["receipt_id"]

    # Client 2 (same company, different owner) CANNOT read or confirm Client 1's receipt.
    assert client.get(f"/api/v1/receipts/{rcpt_id}", headers=c2_hdr).status_code == 403
    assert (
        client.post(f"/api/v1/receipts/{rcpt_id}/confirm", json={}, headers=c2_hdr).status_code
        == 403
    )

    # Agent CANNOT confirm on client's behalf.
    assert (
        client.post(f"/api/v1/receipts/{rcpt_id}/confirm", json={}, headers=a_hdr).status_code
        == 403
    )

    # Cross-tenant client CANNOT read Acme's receipt (404 avoids cross-tenant enumeration).
    assert client.get(f"/api/v1/receipts/{rcpt_id}", headers=other_c_hdr).status_code == 404

    # Policy & audit routes restricted to COMPANY_ADMIN only.
    assert client.get("/api/v1/policies/active", headers=a_hdr).status_code == 403
    assert client.get("/api/v1/audit/events", headers=a_hdr).status_code == 403
    assert client.get("/api/v1/policies/active", headers=admin_hdr).status_code == 200
    assert client.get("/api/v1/audit/events", headers=admin_hdr).status_code == 200


def test_port_vs_clarix_port_env_precedence(monkeypatch) -> None:
    monkeypatch.delenv("CLARIX_PORT", raising=False)
    monkeypatch.setenv("PORT", "5055")
    assert get_config("development").from_env()["PORT"] == 5055

    monkeypatch.setenv("CLARIX_PORT", "8088")
    assert get_config("development").from_env()["PORT"] == 8088
