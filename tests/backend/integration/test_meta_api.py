"""Integration tests for metadata endpoints, Swagger UI, OpenAPI spec, and request IDs."""

from __future__ import annotations


def test_health_endpoint(client) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["api_version"] == "v1"
    assert data["policy_loaded"] is True
    assert data["request_id"] == resp.headers["X-Request-ID"]
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"


def test_version_endpoint(client) -> None:
    resp = client.get("/api/v1/version")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["application"] == "ClariX Backend"
    assert data["package_version"] == "0.1.0"
    assert data["api_version"] == "v1"
    assert data["environment"] == "testing"


def test_request_id_echoes_valid_client_id_and_replaces_invalid(client) -> None:
    good = client.get("/api/v1/health", headers={"X-Request-ID": "trace-abc_123"})
    assert good.headers["X-Request-ID"] == "trace-abc_123"
    assert good.get_json()["request_id"] == "trace-abc_123"

    bad = client.get("/api/v1/health", headers={"X-Request-ID": "bad id with spaces;drop"})
    assert bad.headers["X-Request-ID"].startswith("req_")


def test_swagger_ui_and_openapi_json_available(client) -> None:
    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200
    assert b"swagger" in docs_resp.data.lower()

    spec_resp = client.get("/openapi.json")
    assert spec_resp.status_code == 200
    spec = spec_resp.get_json()
    assert spec["openapi"].startswith("3.0")
    assert "/api/v1/health" in spec["paths"]
    assert "/api/v1/version" in spec["paths"]
    assert "/api/v1/demo/cases" in spec["paths"]
    assert "/api/v1/demo/decision-preview" in spec["paths"]
