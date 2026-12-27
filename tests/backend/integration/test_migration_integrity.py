"""Regression tests verifying Stage 1.5 migration into the official team layout."""

from __future__ import annotations

from pathlib import Path

import api
import clarix
from api.app import create_app as api_create_app
from clarix.core.config import get_config
from clarix.core.policies import get_default_policy_path, load_policy_yaml
from clarix.core.schemas import DecisionPreviewRequest
from clarix.sdk import ClariXPreviewClient
from tests.backend.fixtures import sample_payloads as sp


def test_single_canonical_packages_isolated_from_legacy_src() -> None:
    clarix_path = Path(clarix.__file__).resolve()
    api_path = Path(api.__file__).resolve()

    assert "src" not in clarix_path.parts
    assert "D:\\ClariX\\src" not in str(clarix_path)
    assert "D:\\ClariX\\src" not in str(api_path)
    assert clarix_path.name == "__init__.py"
    assert api_path.name == "__init__.py"
    assert clarix.create_app is api_create_app


def test_bundled_policy_resource_loads_via_importlib_resources() -> None:
    policy_path = get_default_policy_path()
    assert policy_path.is_file()
    policy = load_policy_yaml(policy_path)
    assert policy.policy_version == "demo-policy-v1.0.0"
    assert policy.decision_engine_version == "demo-engine-v0.1.0"


def test_team_env_fallbacks_are_supported_without_clobbering_clarix_vars(monkeypatch) -> None:
    monkeypatch.delenv("CLARIX_ENV", raising=False)
    monkeypatch.delenv("CLARIX_CORS_ORIGINS", raising=False)
    monkeypatch.delenv("CLARIX_DATABASE_URL", raising=False)
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("FRONTEND_URL", "http://127.0.0.1:5174/")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./team_test.db")

    cfg = get_config().from_env()
    assert cfg["ENV"] == "testing"
    assert "http://127.0.0.1:5174" in cfg["CORS_ORIGINS"]
    assert cfg["DATABASE_URL"] == "sqlite:///./team_test.db"

    # Explicit CLARIX_* overrides take precedence over shared fallback names.
    monkeypatch.setenv("CLARIX_DATABASE_URL", "sqlite:///:memory:")
    cfg_override = get_config().from_env()
    assert cfg_override["DATABASE_URL"] == "sqlite:///:memory:"


def test_migrated_app_registers_all_stage_1_routes() -> None:
    app = create_app_safe()
    rules = {rule.rule for rule in app.url_map.iter_rules()}
    assert {
        "/api/v1/health",
        "/api/v1/version",
        "/api/v1/demo/cases",
        "/api/v1/demo/decision-preview",
        "/docs",
        "/openapi.json",
    }.issubset(rules)


def test_sdk_reuses_shared_backend_service_after_migration() -> None:
    app = create_app_safe()
    client = app.test_client()
    sdk = ClariXPreviewClient()

    api_json = client.post("/api/v1/demo/decision-preview", json=sp.CASE_001_UAT_APPROVE).get_json()
    sdk_out = sdk.preview_decision(DecisionPreviewRequest.model_validate(sp.CASE_001_UAT_APPROVE))

    assert sdk_out.decision.value == api_json["decision"] == "APPROVE"
    assert sdk_out.mode.value == api_json["mode"] == "demo"
    assert sdk_out.executable is False
    assert api_json["executable"] is False
    assert sdk_out.resolution_status.value == api_json["resolution_status"] == "NOT_STARTED"


def create_app_safe():
    return clarix.create_app("testing")
