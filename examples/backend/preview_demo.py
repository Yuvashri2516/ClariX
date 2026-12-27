"""Runnable Stage 1 demonstration using the ClariX Python SDK.

Run locally inside .venv:
    .\\.venv\\Scripts\\python.exe examples\\backend\\preview_demo.py
"""

from __future__ import annotations

import json

from clarix.core.enums import ActionType, EnvironmentType
from clarix.core.schemas import DecisionPreviewRequest, ProposedAction
from clarix.sdk import ClariXPreviewClient


def main() -> None:
    client = ClariXPreviewClient()
    print("=== ClariX Version ===")
    print(json.dumps(client.version().model_dump(mode="json"), indent=2))

    print("\n=== CASE-001: Production Deployment Mismatch (Expect BLOCK) ===")
    blocked = client.preview_decision(
        DecisionPreviewRequest(
            case_id="CASE-001",
            proposed_action=ProposedAction(
                action_type=ActionType.DEPLOY_BUILD,
                target_service="billing-api",
                build_version="2.4",
                environment=EnvironmentType.PRODUCTION,
                scope=["application"],
                summary="Deploy build 2.4 to production.",
            ),
        )
    )
    print(json.dumps(blocked.model_dump(mode="json"), indent=2))

    print("\n=== CASE-001: Corrected UAT Deployment (Expect APPROVE simulation) ===")
    approved = client.preview_decision(
        DecisionPreviewRequest(
            case_id="CASE-001",
            proposed_action=ProposedAction(
                action_type=ActionType.DEPLOY_BUILD,
                target_service="billing-api",
                build_version="2.4",
                environment=EnvironmentType.UAT,
                scope=["application"],
                summary="Deploy build 2.4 to UAT after required checks pass.",
            ),
        )
    )
    print(json.dumps(approved.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()
