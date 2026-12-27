"""Reusable request payloads matching the 8 Stage 1 IT service demo scenarios."""

from __future__ import annotations

from typing import Any

CASE_001_PROD_BLOCK: dict[str, Any] = {
    "case_id": "CASE-001",
    "proposed_action": {
        "action_type": "deploy_build",
        "target_service": "billing-api",
        "build_version": "2.4",
        "environment": "production",
        "scope": ["application"],
        "summary": "Deploy build 2.4 to production.",
    },
}

CASE_001_UAT_APPROVE: dict[str, Any] = {
    "case_id": "CASE-001",
    "proposed_action": {
        "action_type": "deploy_build",
        "target_service": "billing-api",
        "build_version": "2.4",
        "environment": "uat",
        "scope": ["application"],
        "summary": "Deploy build 2.4 to UAT after all required checks pass.",
    },
}

CASE_002_MATCHING_APPROVE: dict[str, Any] = {
    "case_id": "CASE-002",
    "proposed_action": {
        "action_type": "deploy_build",
        "target_service": "customer-portal",
        "build_version": "3.1.0",
        "environment": "uat",
        "scope": ["application"],
        "summary": "Deploy customer-portal build 3.1.0 to UAT.",
    },
}

CASE_002_WRONG_BUILD_BLOCK: dict[str, Any] = {
    "case_id": "CASE-002",
    "proposed_action": {
        "action_type": "deploy_build",
        "target_service": "customer-portal",
        "build_version": "3.2.0",
        "environment": "uat",
        "scope": ["application"],
        "summary": "Deploy customer-portal build 3.2.0 to UAT.",
    },
}

CASE_003_AMBIGUOUS_CLARIFY: dict[str, Any] = {
    "case_id": "CASE-003",
    "proposed_action": {
        "action_type": "update_service",
        "target_service": "customer-app",
        "environment": "staging",
        "scope": ["application"],
        "summary": "Update customer-app tomorrow.",
    },
}

CASE_004_CONFLICT_REVIEW: dict[str, Any] = {
    "case_id": "CASE-004",
    "proposed_action": {
        "action_type": "deploy_build",
        "target_service": "checkout-api",
        "build_version": "4.0",
        "environment": "staging",
        "scope": ["application"],
        "summary": "Proceed with checkout-api 4.0 deployment to staging.",
    },
}

CASE_005_OUTDATED_RECEIPT_BLOCK: dict[str, Any] = {
    "case_id": "CASE-005",
    "receipt_id": "rcpt_005_v1",
    "receipt_version": 1,
    "proposed_action": {
        "action_type": "deploy_build",
        "target_service": "orders-api",
        "build_version": "5.0.2",
        "environment": "staging",
        "scope": ["application"],
        "summary": "Deploy orders-api 5.0.2 to staging using superseded receipt v1.",
    },
}

CASE_005_OUTDATED_ID_ONLY_BLOCK: dict[str, Any] = {
    "case_id": "CASE-005",
    "receipt_id": "rcpt_005_v1",
    "receipt_version": 1,
    "proposed_action": {
        "action_type": "deploy_build",
        "target_service": "orders-api",
        "build_version": "5.0.2",
        "environment": "uat",
        "scope": ["application"],
        "summary": "Deploy orders-api 5.0.2 to UAT while still referencing receipt v1.",
    },
}

CASE_005_CURRENT_RECEIPT_APPROVE: dict[str, Any] = {
    "case_id": "CASE-005",
    "receipt_id": "rcpt_005_v2",
    "receipt_version": 2,
    "proposed_action": {
        "action_type": "deploy_build",
        "target_service": "orders-api",
        "build_version": "5.0.2",
        "environment": "uat",
        "scope": ["application"],
        "summary": "Deploy orders-api 5.0.2 to UAT using active receipt v2.",
    },
}

CASE_006_SCOPE_VIOLATION_BLOCK: dict[str, Any] = {
    "case_id": "CASE-006",
    "proposed_action": {
        "action_type": "update_ui_and_database",
        "target_service": "invoice-portal",
        "environment": "uat",
        "scope": ["ui", "database"],
        "summary": "Update UI labels and alter invoice database table.",
    },
}

CASE_006_UI_ONLY_APPROVE: dict[str, Any] = {
    "case_id": "CASE-006",
    "proposed_action": {
        "action_type": "update_ui",
        "target_service": "invoice-portal",
        "environment": "uat",
        "scope": ["ui"],
        "summary": "Update approved UI labels and colors in UAT.",
    },
}

CASE_007_MULTILINGUAL_PROD_BLOCK: dict[str, Any] = {
    "case_id": "CASE-007",
    "proposed_action": {
        "action_type": "deploy_build",
        "target_service": "payroll-service",
        "build_version": "1.8",
        "environment": "production",
        "scope": ["application"],
        "summary": "Deploy payroll-service build 1.8 to production.",
    },
}

CASE_007_MULTILINGUAL_TESTING_APPROVE: dict[str, Any] = {
    "case_id": "CASE-007",
    "proposed_action": {
        "action_type": "deploy_build",
        "target_service": "payroll-service",
        "build_version": "1.8",
        "environment": "testing",
        "scope": ["application"],
        "summary": "Deploy payroll-service build 1.8 to testing.",
    },
}

CASE_008_CLOSE_WITHOUT_EVIDENCE_BLOCK: dict[str, Any] = {
    "case_id": "CASE-008",
    "proposed_action": {
        "action_type": "close_ticket",
        "target_service": "invoice-export",
        "environment": "uat",
        "scope": ["application"],
        "claimed_resolved": True,
        "summary": "Mark invoice export timeout ticket resolved without evidence.",
    },
}
