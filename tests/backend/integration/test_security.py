"""Security and environment-isolation integration tests."""

from __future__ import annotations

from clarix import create_app


def test_demo_routes_strictly_disabled_in_production(prod_client) -> None:
    assert prod_client.get("/api/v1/health").status_code == 200
    assert prod_client.get("/api/v1/demo/cases").status_code == 404
    assert prod_client.post("/api/v1/demo/decision-preview", json={}).status_code == 404
    assert prod_client.get("/docs").status_code == 404


def test_cors_allows_configured_origin_and_blocks_unknown(client) -> None:
    allowed = client.get("/api/v1/health", headers={"Origin": "http://127.0.0.1:3000"})
    assert allowed.headers.get("Access-Control-Allow-Origin") == "http://127.0.0.1:3000"
    assert "Access-Control-Allow-Credentials" not in allowed.headers

    blocked = client.get("/api/v1/health", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in blocked.headers


def test_oversized_payload_returns_413_without_stack_trace() -> None:
    small_app = create_app("testing", config_overrides={"MAX_CONTENT_LENGTH": 1024})
    small_client = small_app.test_client()
    big_body = '{"case_id": "CASE-001", "pad": "' + ("a" * 2048) + '"}'
    resp = small_client.post(
        "/api/v1/demo/decision-preview",
        data=big_body,
        content_type="application/json",
    )
    assert resp.status_code == 413
    data = resp.get_json()
    assert data["error_code"] == "PAYLOAD_TOO_LARGE"
    assert "traceback" not in resp.text.lower()


def test_unhandled_error_hides_stack_trace(app, client) -> None:
    @app.get("/api/v1/_test_boom")
    def _boom():
        raise RuntimeError("sensitive internal DB password=xyz")

    app.config["PROPAGATE_EXCEPTIONS"] = False
    app.config["TESTING"] = False
    resp = client.get("/api/v1/_test_boom")
    assert resp.status_code == 500
    data = resp.get_json()
    assert data["error_code"] == "INTERNAL_SERVER_ERROR"
    assert "password" not in resp.text.lower()
    assert "runtimeerror" not in resp.text.lower()
