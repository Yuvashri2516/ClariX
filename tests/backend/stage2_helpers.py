"""Shared helpers for isolated Stage 2 tests (generates ephemeral credentials at runtime)."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from apiflask import APIFlask

from clarix.core.enums import UserRole
from clarix.core.services import ClariXService


def seed_test_users(app: APIFlask) -> dict[str, dict[str, str]]:
    """Register synthetic multi-role, multi-tenant users with ephemeral random passwords."""
    svc: ClariXService = app.extensions["clarix_stage2_service"]
    specs = [
        (
            "acme_client",
            "usr_c1",
            "c1@acme.test",
            "Acme Client 1",
            "cmp_acme_global",
            UserRole.CLIENT,
        ),
        (
            "acme_client2",
            "usr_c2",
            "c2@acme.test",
            "Acme Client 2",
            "cmp_acme_global",
            UserRole.CLIENT,
        ),
        (
            "acme_agent",
            "usr_a1",
            "a1@acme.test",
            "Acme Agent",
            "cmp_acme_global",
            UserRole.SUPPORT_AGENT,
        ),
        (
            "acme_reviewer",
            "usr_r1",
            "r1@acme.test",
            "Acme Reviewer",
            "cmp_acme_global",
            UserRole.REVIEWER,
        ),
        (
            "acme_admin",
            "usr_ad1",
            "ad1@acme.test",
            "Acme Admin",
            "cmp_acme_global",
            UserRole.COMPANY_ADMIN,
        ),
        (
            "other_client",
            "usr_nc1",
            "c1@northstar.test",
            "Other Client",
            "cmp_northstar_eu",
            UserRole.CLIENT,
        ),
        (
            "other_agent",
            "usr_na1",
            "a1@northstar.test",
            "Other Agent",
            "cmp_northstar_eu",
            UserRole.SUPPORT_AGENT,
        ),
    ]
    users: dict[str, dict[str, str]] = {}
    for key, uid, email, name, company_id, role in specs:
        pw = secrets.token_urlsafe(12)
        svc.auth.register_user(
            user_id=uid,
            email=email,
            display_name=name,
            company_id=company_id,
            role=role,
            plain_password=pw,
        )
        users[key] = {
            "user_id": uid,
            "email": email,
            "password": pw,
            "company_id": company_id,
            "role": role.value,
        }
    return users


def login_headers(client, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def uat_deploy_receipt_payload(
    *,
    case_id: str = "IT-CASE-001",
    project_id: str = "PRJ-BILLING",
    deadline_hours: int | None = None,
) -> dict[str, Any]:
    deadlines = []
    if deadline_hours is not None:
        deadlines.append(
            {
                "not_after": (datetime.now(UTC) + timedelta(hours=deadline_hours)).isoformat(),
                "deadline_description": "Deploy within approved deadline window.",
            }
        )
    return {
        "case_id": case_id,
        "conversation_id": f"conv_{case_id.lower()}",
        "original_instruction_ref": f"msg_{case_id.lower()}_1",
        "instruction_text": "Deploy build 2.4 to UAT only. Do not deploy to production.",
        "language": "en",
        "project_id": project_id,
        "structured_intent": {
            "requested_actions": [
                {
                    "action_type": "deploy_build",
                    "target_service": "billing-api",
                    "project_id": project_id,
                    "build_version": "2.4",
                    "environment": "uat",
                    "scope": ["application"],
                    "summary": "Deploy billing-api build 2.4 to UAT only.",
                }
            ],
            "explicitly_rejected_actions": [
                {
                    "action_type": "deploy_build",
                    "environment": "production",
                    "source_quote": "Do not deploy to production.",
                    "reason": "Client explicitly prohibited production deployment.",
                }
            ],
            "allowed_scope": ["application"],
            "allowed_environments": ["uat"],
            "target_environment": "uat",
            "project_id": project_id,
            "deadlines_or_constraints": deadlines,
        },
    }
