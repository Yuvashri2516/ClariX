"""Contract tests verifying OpenAPI 3.0 schema matches implemented routes and Pydantic models."""

from __future__ import annotations


def test_openapi_schema_documents_implemented_routes_and_schemas(client) -> None:
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    spec = resp.get_json()

    expected_paths = {
        "/api/v1/health": ("get", "Meta"),
        "/api/v1/version": ("get", "Meta"),
        "/api/v1/demo/cases": ("get", "Demo"),
        "/api/v1/demo/decision-preview": ("post", "Demo"),
    }
    for path, (method, expected_tag) in expected_paths.items():
        assert path in spec["paths"], f"Missing path in OpenAPI spec: {path}"
        assert method in spec["paths"][path], f"Missing {method.upper()} on {path}"
        assert spec["paths"][path][method].get("tags") == [expected_tag]

    # Verify live external execution route remains unmounted (disabled in Stage 2).
    assert "/api/v1/actions/execute" not in spec["paths"]

    # Verify core Stage 2 functional routes are documented in OpenAPI.
    stage2_paths = {
        "/api/v1/auth/login": ("post", "Auth"),
        "/api/v1/auth/logout": ("post", "Auth"),
        "/api/v1/auth/me": ("get", "Auth"),
        "/api/v1/auth/permissions": ("get", "Auth"),
        "/api/v1/policies/active": ("get", "Policies"),
        "/api/v1/receipts": ("post", "Receipts"),
        "/api/v1/receipts/{receipt_id}": ("get", "Receipts"),
        "/api/v1/receipts/{receipt_id}/confirm": ("post", "Receipts"),
        "/api/v1/receipts/{receipt_id}/correct": ("post", "Receipts"),
        "/api/v1/receipts/{receipt_id}/cancel": ("post", "Receipts"),
        "/api/v1/receipts/{receipt_id}/history": ("get", "Receipts"),
        "/api/v1/decisions/verify": ("post", "Decisions"),
        "/api/v1/decisions/{decision_id}": ("get", "Decisions"),
        "/api/v1/decisions/{decision_id}/snapshot": ("get", "Decisions"),
        "/api/v1/approvals": ("post", "Approvals"),
        "/api/v1/approvals/{approval_id}": ("get", "Approvals"),
        "/api/v1/approvals/{approval_id}/revoke": ("post", "Approvals"),
        "/api/v1/sandbox/actions/execute": ("post", "Sandbox"),
        "/api/v1/reviews": ("post", "Reviews"),
        "/api/v1/reviews/{review_id}": ("get", "Reviews"),
        "/api/v1/reviews/{review_id}/resolve": ("post", "Reviews"),
        "/api/v1/audit/events": ("get", "Audit"),
    }
    for path, (method, expected_tag) in stage2_paths.items():
        assert path in spec["paths"], f"Missing Stage 2 path in OpenAPI spec: {path}"
        assert method in spec["paths"][path], f"Missing {method.upper()} on {path}"
        assert spec["paths"][path][method].get("tags") == [expected_tag]

    # Verify Swagger security schemes are defined without embedding credentials.
    schemes = spec.get("components", {}).get("securitySchemes", {})
    assert "BearerAuth" in schemes
    assert "CookieAuth" in schemes

    # Ensure DecisionPreviewRequest schema constraints appear in OpenAPI components.
    raw_spec_text = resp.get_data(as_text=True)
    assert "DecisionPreviewRequest" in raw_spec_text
    assert "DecisionPreviewResponse" in raw_spec_text
    assert "ProposedAction" in raw_spec_text
    assert "deploy_build" in raw_spec_text
