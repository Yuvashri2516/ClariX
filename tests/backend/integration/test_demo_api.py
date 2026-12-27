"""Integration tests for Stage 1 demo APIs, validation errors, and SDK parity."""

from __future__ import annotations

import pytest

from clarix.core.schemas import DecisionPreviewRequest
from clarix.sdk import ClariXPreviewClient
from tests.backend.fixtures import sample_payloads as sp


def test_list_demo_cases(client) -> None:
    resp = client.get("/api/v1/demo/cases")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["mode"] == "demo"
    assert data["executable"] is False
    assert data["ai_model_used"] is False
    assert data["total"] == 8
    case_ids = [item["case_id"] for item in data["cases"]]
    assert "CASE-001" in case_ids and "CASE-008" in case_ids


@pytest.mark.parametrize(
    ("payload", "expected_decision", "expected_code"),
    [
        (sp.CASE_001_PROD_BLOCK, "BLOCK", "EXPLICIT_REJECTION_VIOLATION"),
        (sp.CASE_001_UAT_APPROVE, "APPROVE", "POLICY_CHECKS_PASSED"),
        (sp.CASE_002_MATCHING_APPROVE, "APPROVE", "POLICY_CHECKS_PASSED"),
        (sp.CASE_003_AMBIGUOUS_CLARIFY, "CLARIFY", "AMBIGUOUS_CLIENT_INTENT"),
        (sp.CASE_004_CONFLICT_REVIEW, "REVIEW", "CONFLICTING_INSTRUCTIONS"),
        (sp.CASE_005_OUTDATED_RECEIPT_BLOCK, "BLOCK", "OUTDATED_RECEIPT_VERSION"),
        (sp.CASE_006_SCOPE_VIOLATION_BLOCK, "BLOCK", "SCOPE_MISMATCH"),
        (sp.CASE_007_MULTILINGUAL_PROD_BLOCK, "BLOCK", "MULTILINGUAL_RESTRICTION_VIOLATION"),
        (sp.CASE_008_CLOSE_WITHOUT_EVIDENCE_BLOCK, "BLOCK", "MISSING_RESOLUTION_EVIDENCE"),
    ],
)
def test_decision_preview_outcomes_and_non_executing_flags(
    client,
    payload: dict,
    expected_decision: str,
    expected_code: str,
) -> None:
    resp = client.post("/api/v1/demo/decision-preview", json=payload)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["mode"] == "demo"
    assert data["executable"] is False
    assert data["ai_model_used"] is False
    assert data["decision"] == expected_decision
    assert expected_code in data["reason_codes"]
    assert data["decision_id"].startswith("dec_demo_")
    assert data["request_id"] == resp.headers["X-Request-ID"]
    assert "approval_token" not in data


def test_unknown_case_id_returns_uniform_404(client) -> None:
    payload = dict(sp.CASE_001_UAT_APPROVE, case_id="CASE-999")
    resp = client.post("/api/v1/demo/decision-preview", json=payload)
    assert resp.status_code == 404
    data = resp.get_json()
    assert data["error_code"] == "CASE_NOT_FOUND"
    assert data["status_code"] == 404
    assert data["request_id"] == resp.headers["X-Request-ID"]
    assert data["details"][0]["field"] == "case_id"


def test_invalid_json_returns_400_uniform_error(client) -> None:
    resp = client.post(
        "/api/v1/demo/decision-preview",
        data="{invalid-json",
        content_type="application/json",
    )
    assert resp.status_code in {400, 422}
    data = resp.get_json()
    assert "error_code" in data
    assert "request_id" in data
    assert "traceback" not in resp.text.lower()


def test_empty_input_returns_uniform_error(client) -> None:
    resp = client.post(
        "/api/v1/demo/decision-preview",
        data="",
        content_type="application/json",
    )
    assert resp.status_code in {400, 422}
    data = resp.get_json()
    assert data["status_code"] == resp.status_code
    assert data["request_id"] == resp.headers["X-Request-ID"]


def test_missing_required_fields_returns_422(client) -> None:
    resp = client.post("/api/v1/demo/decision-preview", json={"case_id": "CASE-001"})
    assert resp.status_code == 422
    data = resp.get_json()
    assert data["error_code"] == "VALIDATION_ERROR"
    assert data["details"]


def test_unsupported_action_type_rejected(client) -> None:
    payload = {
        "case_id": "CASE-001",
        "proposed_action": {
            "action_type": "delete_entire_datacenter",
            "target_service": "billing-api",
            "environment": "production",
            "summary": "Unsupported action test.",
        },
    }
    resp = client.post("/api/v1/demo/decision-preview", json=payload)
    assert resp.status_code == 422
    assert resp.get_json()["error_code"] == "VALIDATION_ERROR"


def test_incorrect_data_types_rejected(client) -> None:
    payload = {
        "case_id": 12345,
        "receipt_version": "two",
        "proposed_action": "not-an-object",
    }
    resp = client.post("/api/v1/demo/decision-preview", json=payload)
    assert resp.status_code == 422
    assert resp.get_json()["error_code"] == "VALIDATION_ERROR"


def test_client_supplied_approval_or_confidence_rejected(client) -> None:
    payload = {
        **sp.CASE_001_PROD_BLOCK,
        "confidence": 1.0,
        "approved": True,
        "role": "admin",
    }
    resp = client.post("/api/v1/demo/decision-preview", json=payload)
    assert resp.status_code == 422
    assert resp.get_json()["error_code"] == "VALIDATION_ERROR"


def test_python_sdk_matches_rest_api_service_logic(client) -> None:
    api_resp = client.post("/api/v1/demo/decision-preview", json=sp.CASE_001_PROD_BLOCK).get_json()
    sdk_client = ClariXPreviewClient()
    sdk_resp = sdk_client.preview_decision(
        DecisionPreviewRequest.model_validate(sp.CASE_001_PROD_BLOCK)
    )
    assert sdk_resp.decision.value == api_resp["decision"]
    assert [c.value for c in sdk_resp.reason_codes] == api_resp["reason_codes"]
    assert sdk_resp.executable is False
    assert sdk_resp.mode.value == "demo"
