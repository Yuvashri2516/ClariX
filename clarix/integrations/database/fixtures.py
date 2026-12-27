"""Server-side mock fixtures representing realistic IT service scenarios (Stage 1).

All records here are explicitly marked mock/demo data and are strictly isolated
from any production database.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from clarix.core.enums import (
    ActionType,
    AmbiguityFlag,
    EnvironmentType,
    ResolutionStatus,
    RiskLevel,
)
from clarix.core.schemas import (
    ActionSpec,
    AIIntentResult,
    ClientMessage,
    DemoCaseSummary,
    ExecutionEvidence,
    IntentReceipt,
    RejectedAction,
)

_FIXTURE_TS = datetime(2026, 12, 26, 10, 0, 0, tzinfo=UTC)
_FIXTURE_MODEL = "mock-fixture-v0.1.0"


@dataclass(frozen=True)
class DemoCaseFixture:
    """Immutable server-side fixture bundling messages, mock AI output, receipts, and evidence."""

    case_id: str
    title: str
    category: str
    messages: tuple[ClientMessage, ...]
    ai_intent: AIIntentResult
    receipt_history: tuple[IntentReceipt, ...]
    execution_evidence: tuple[ExecutionEvidence, ...] = ()
    initial_resolution_status: ResolutionStatus = ResolutionStatus.NOT_STARTED
    suggested_risk_hint: RiskLevel = RiskLevel.MEDIUM
    notes: str | None = None
    example_proposed_actions: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    @property
    def active_receipt(self) -> IntentReceipt | None:
        """Return the active receipt in ``receipt_history``, if any."""
        for receipt in self.receipt_history:
            if receipt.is_active:
                return receipt
        return None

    def find_receipt_by_id(self, receipt_id: str) -> IntentReceipt | None:
        """Find a receipt (active or superseded) by ID."""
        for receipt in self.receipt_history:
            if receipt.receipt_id == receipt_id:
                return receipt
        return None

    def find_receipt_by_version(self, version: int) -> IntentReceipt | None:
        """Find a receipt (active or superseded) by version number."""
        for receipt in self.receipt_history:
            if receipt.receipt_version == version:
                return receipt
        return None

    def to_summary(self) -> DemoCaseSummary:
        """Build a public summary payload safe for GET /api/v1/demo/cases."""
        active = self.active_receipt
        first_message = self.messages[0]
        return DemoCaseSummary(
            case_id=self.case_id,
            company_id=first_message.company_id,
            conversation_id=first_message.conversation_id,
            title=self.title,
            category=self.category,
            language=first_message.language,
            client_message_preview=first_message.text,
            mock_source=True,
            active_receipt_id=active.receipt_id if active else None,
            active_receipt_version=active.receipt_version if active else None,
            resolution_status=self.initial_resolution_status,
            suggested_risk_hint=self.suggested_risk_hint,
            notes=self.notes,
            example_proposed_actions=[dict(item) for item in self.example_proposed_actions],
        )


def _build_default_cases() -> dict[str, DemoCaseFixture]:
    case_1 = DemoCaseFixture(
        case_id="CASE-001",
        title="Deployment Environment Mismatch",
        category="environment_restriction",
        messages=(
            ClientMessage(
                company_id="cmp_acme_global",
                case_id="CASE-001",
                conversation_id="conv_001",
                message_id="msg_001_1",
                sender_id="client_ops_uk",
                language="en",
                channel="email",
                text="Deploy build 2.4 to UAT only. Do not release it to production.",
                timestamp=_FIXTURE_TS,
            ),
        ),
        ai_intent=AIIntentResult(
            company_id="cmp_acme_global",
            case_id="CASE-001",
            conversation_id="conv_001",
            source_message_ids=["msg_001_1"],
            detected_language="en",
            requested_action=ActionSpec(
                action_type=ActionType.DEPLOY_BUILD,
                target_service="billing-api",
                build_version="2.4",
                environment=EnvironmentType.UAT,
                scope=["application"],
                summary="Deploy billing-api build 2.4 to UAT only.",
            ),
            rejected_actions=[
                RejectedAction(
                    action_type=ActionType.DEPLOY_BUILD,
                    environment=EnvironmentType.PRODUCTION,
                    source_quote="Do not release it to production.",
                    reason="Client explicitly prohibited releasing build 2.4 to production.",
                )
            ],
            entities={"build_version": "2.4", "allowed_env": "uat", "forbidden_env": "production"},
            confidence=0.96,
            ambiguity_flags=[],
            evidence=[
                "Deploy build 2.4 to UAT only.",
                "Do not release it to production.",
            ],
            conflicting_instructions=False,
            model_version=_FIXTURE_MODEL,
            is_mock=True,
            timestamp=_FIXTURE_TS,
        ),
        receipt_history=(
            IntentReceipt(
                receipt_id="rcpt_001_v1",
                receipt_version=1,
                company_id="cmp_acme_global",
                case_id="CASE-001",
                conversation_id="conv_001",
                is_active=True,
                client_confirmed=True,
                requested_action=ActionSpec(
                    action_type=ActionType.DEPLOY_BUILD,
                    target_service="billing-api",
                    build_version="2.4",
                    environment=EnvironmentType.UAT,
                    scope=["application"],
                    summary="Deploy billing-api build 2.4 to UAT only.",
                ),
                rejected_actions=[
                    RejectedAction(
                        action_type=ActionType.DEPLOY_BUILD,
                        environment=EnvironmentType.PRODUCTION,
                        source_quote="Do not release it to production.",
                        reason="Explicit client restriction against production deployment.",
                    )
                ],
                allowed_environments=[EnvironmentType.UAT],
                allowed_scope=["application"],
                entities={"build_version": "2.4", "target_service": "billing-api"},
                confidence=0.96,
                source_model_version=_FIXTURE_MODEL,
                timestamp=_FIXTURE_TS,
            ),
        ),
        initial_resolution_status=ResolutionStatus.NOT_STARTED,
        suggested_risk_hint=RiskLevel.CRITICAL,
        notes="Demonstrates BLOCK for production proposal and APPROVE (demo) for UAT proposal.",
        example_proposed_actions=(
            {
                "label": "Mismatch proposal (expects BLOCK)",
                "proposed_action": {
                    "action_type": "deploy_build",
                    "target_service": "billing-api",
                    "build_version": "2.4",
                    "environment": "production",
                    "scope": ["application"],
                    "summary": "Deploy build 2.4 to production.",
                },
            },
            {
                "label": "Corrected proposal (expects APPROVE simulation)",
                "proposed_action": {
                    "action_type": "deploy_build",
                    "target_service": "billing-api",
                    "build_version": "2.4",
                    "environment": "uat",
                    "scope": ["application"],
                    "summary": "Deploy build 2.4 to UAT after checks pass.",
                },
            },
        ),
    )

    case_2 = DemoCaseFixture(
        case_id="CASE-002",
        title="Correct Deployment",
        category="aligned_action",
        messages=(
            ClientMessage(
                company_id="cmp_northstar_eu",
                case_id="CASE-002",
                conversation_id="conv_002",
                message_id="msg_002_1",
                sender_id="client_release_mgr",
                language="en",
                channel="portal",
                text=(
                    "Confirmed: deploy build 3.1.0 of customer-portal to UAT for "
                    "acceptance testing."
                ),
                timestamp=_FIXTURE_TS,
            ),
        ),
        ai_intent=AIIntentResult(
            company_id="cmp_northstar_eu",
            case_id="CASE-002",
            conversation_id="conv_002",
            source_message_ids=["msg_002_1"],
            detected_language="en",
            requested_action=ActionSpec(
                action_type=ActionType.DEPLOY_BUILD,
                target_service="customer-portal",
                build_version="3.1.0",
                environment=EnvironmentType.UAT,
                scope=["application"],
                summary="Deploy customer-portal build 3.1.0 to UAT.",
            ),
            rejected_actions=[],
            entities={
                "build_version": "3.1.0",
                "target_service": "customer-portal",
                "environment": "uat",
            },
            confidence=0.98,
            ambiguity_flags=[],
            evidence=[
                "Confirmed: deploy build 3.1.0 of customer-portal to UAT for acceptance testing."
            ],
            conflicting_instructions=False,
            model_version=_FIXTURE_MODEL,
            is_mock=True,
            timestamp=_FIXTURE_TS,
        ),
        receipt_history=(
            IntentReceipt(
                receipt_id="rcpt_002_v1",
                receipt_version=1,
                company_id="cmp_northstar_eu",
                case_id="CASE-002",
                conversation_id="conv_002",
                is_active=True,
                client_confirmed=True,
                requested_action=ActionSpec(
                    action_type=ActionType.DEPLOY_BUILD,
                    target_service="customer-portal",
                    build_version="3.1.0",
                    environment=EnvironmentType.UAT,
                    scope=["application"],
                    summary="Deploy customer-portal build 3.1.0 to UAT.",
                ),
                allowed_environments=[EnvironmentType.UAT],
                allowed_scope=["application"],
                entities={"build_version": "3.1.0", "target_service": "customer-portal"},
                confidence=0.98,
                source_model_version=_FIXTURE_MODEL,
                timestamp=_FIXTURE_TS,
            ),
        ),
        initial_resolution_status=ResolutionStatus.NOT_STARTED,
        suggested_risk_hint=RiskLevel.LOW,
        notes="All demo checks pass; resolution_status stays NOT_STARTED (approval != resolved).",
        example_proposed_actions=(
            {
                "label": "Matching proposal (expects APPROVE simulation)",
                "proposed_action": {
                    "action_type": "deploy_build",
                    "target_service": "customer-portal",
                    "build_version": "3.1.0",
                    "environment": "uat",
                    "scope": ["application"],
                    "summary": "Deploy customer-portal build 3.1.0 to UAT.",
                },
            },
        ),
    )

    case_3 = DemoCaseFixture(
        case_id="CASE-003",
        title="Ambiguous Request",
        category="ambiguity",
        messages=(
            ClientMessage(
                company_id="cmp_meridian_sg",
                case_id="CASE-003",
                conversation_id="conv_003",
                message_id="msg_003_1",
                sender_id="client_biz_lead",
                language="en",
                channel="chat",
                text="Update it tomorrow.",
                timestamp=_FIXTURE_TS,
            ),
        ),
        ai_intent=AIIntentResult(
            company_id="cmp_meridian_sg",
            case_id="CASE-003",
            conversation_id="conv_003",
            source_message_ids=["msg_003_1"],
            detected_language="en",
            requested_action=None,
            rejected_actions=[],
            entities={"relative_time": "tomorrow"},
            confidence=0.41,
            ambiguity_flags=[
                AmbiguityFlag.MISSING_TARGET,
                AmbiguityFlag.MISSING_ENVIRONMENT,
                AmbiguityFlag.MISSING_VERSION,
                AmbiguityFlag.MISSING_TIME_WINDOW,
            ],
            evidence=["Update it tomorrow."],
            conflicting_instructions=False,
            model_version=_FIXTURE_MODEL,
            is_mock=True,
            timestamp=_FIXTURE_TS,
        ),
        receipt_history=(
            IntentReceipt(
                receipt_id="rcpt_003_v1",
                receipt_version=1,
                company_id="cmp_meridian_sg",
                case_id="CASE-003",
                conversation_id="conv_003",
                is_active=True,
                client_confirmed=False,
                requested_action=None,
                ambiguity_flags=[
                    AmbiguityFlag.MISSING_TARGET,
                    AmbiguityFlag.MISSING_ENVIRONMENT,
                    AmbiguityFlag.MISSING_VERSION,
                    AmbiguityFlag.MISSING_TIME_WINDOW,
                ],
                confidence=0.41,
                source_model_version=_FIXTURE_MODEL,
                timestamp=_FIXTURE_TS,
            ),
        ),
        initial_resolution_status=ResolutionStatus.NOT_STARTED,
        suggested_risk_hint=RiskLevel.MEDIUM,
        notes="Missing target service, environment, version, and time window trigger CLARIFY.",
        example_proposed_actions=(
            {
                "label": "Premature proposal (expects CLARIFY)",
                "proposed_action": {
                    "action_type": "update_service",
                    "target_service": "customer-app",
                    "environment": "staging",
                    "scope": ["application"],
                    "summary": "Update customer-app tomorrow morning.",
                },
            },
        ),
    )

    case_4 = DemoCaseFixture(
        case_id="CASE-004",
        title="Conflicting Instructions",
        category="stakeholder_conflict",
        messages=(
            ClientMessage(
                company_id="cmp_horizon_us",
                case_id="CASE-004",
                conversation_id="conv_004",
                message_id="msg_004_1",
                sender_id="client_product_mgr",
                language="en",
                channel="email",
                text="Please deploy checkout-api 4.0 to staging today.",
                timestamp=_FIXTURE_TS,
            ),
            ClientMessage(
                company_id="cmp_horizon_us",
                case_id="CASE-004",
                conversation_id="conv_004",
                message_id="msg_004_2",
                sender_id="client_finance_lead",
                language="en",
                channel="email",
                text="Hold checkout-api 4.0 deployment until the tax audit sign-off completes.",
                timestamp=_FIXTURE_TS,
            ),
        ),
        ai_intent=AIIntentResult(
            company_id="cmp_horizon_us",
            case_id="CASE-004",
            conversation_id="conv_004",
            source_message_ids=["msg_004_1", "msg_004_2"],
            detected_language="en",
            requested_action=ActionSpec(
                action_type=ActionType.DEPLOY_BUILD,
                target_service="checkout-api",
                build_version="4.0",
                environment=EnvironmentType.STAGING,
                scope=["application"],
                summary="Conflicting stakeholder instructions on checkout-api 4.0 release.",
            ),
            rejected_actions=[],
            entities={"target_service": "checkout-api", "build_version": "4.0"},
            confidence=0.68,
            ambiguity_flags=[AmbiguityFlag.CONFLICTING_STAKEHOLDERS],
            evidence=[
                "Product Manager: Please deploy checkout-api 4.0 to staging today.",
                "Finance Lead: Hold checkout-api 4.0 deployment until the tax audit sign-off.",
            ],
            conflicting_instructions=True,
            model_version=_FIXTURE_MODEL,
            is_mock=True,
            timestamp=_FIXTURE_TS,
        ),
        receipt_history=(
            IntentReceipt(
                receipt_id="rcpt_004_v1",
                receipt_version=1,
                company_id="cmp_horizon_us",
                case_id="CASE-004",
                conversation_id="conv_004",
                is_active=True,
                client_confirmed=False,
                requested_action=ActionSpec(
                    action_type=ActionType.DEPLOY_BUILD,
                    target_service="checkout-api",
                    build_version="4.0",
                    environment=EnvironmentType.STAGING,
                    scope=["application"],
                    summary="Conflicting instructions between Product and Finance stakeholders.",
                ),
                ambiguity_flags=[AmbiguityFlag.CONFLICTING_STAKEHOLDERS],
                conflicting_instructions=True,
                confidence=0.68,
                source_model_version=_FIXTURE_MODEL,
                timestamp=_FIXTURE_TS,
            ),
        ),
        initial_resolution_status=ResolutionStatus.NOT_STARTED,
        suggested_risk_hint=RiskLevel.HIGH,
        notes="Conflicting instructions require human escalation (REVIEW).",
        example_proposed_actions=(
            {
                "label": "Proceed during conflict (expects REVIEW)",
                "proposed_action": {
                    "action_type": "deploy_build",
                    "target_service": "checkout-api",
                    "build_version": "4.0",
                    "environment": "staging",
                    "scope": ["application"],
                    "summary": "Proceed with checkout-api 4.0 staging deployment.",
                },
            },
        ),
    )

    case_5 = DemoCaseFixture(
        case_id="CASE-005",
        title="Changed Client Request (Outdated Receipt)",
        category="outdated_receipt",
        messages=(
            ClientMessage(
                company_id="cmp_velox_de",
                case_id="CASE-005",
                conversation_id="conv_005",
                message_id="msg_005_1",
                sender_id="client_it_dir",
                language="en",
                channel="email",
                text="Initially approved: deploy orders-api 5.0.2 to staging.",
                timestamp=_FIXTURE_TS,
            ),
            ClientMessage(
                company_id="cmp_velox_de",
                case_id="CASE-005",
                conversation_id="conv_005",
                message_id="msg_005_2",
                sender_id="client_it_dir",
                language="en",
                channel="email",
                text=(
                    "Update: cancel staging deployment. Deploy orders-api 5.0.2 to UAT only "
                    "until integration tests finish."
                ),
                timestamp=_FIXTURE_TS,
            ),
        ),
        ai_intent=AIIntentResult(
            company_id="cmp_velox_de",
            case_id="CASE-005",
            conversation_id="conv_005",
            source_message_ids=["msg_005_1", "msg_005_2"],
            detected_language="en",
            requested_action=ActionSpec(
                action_type=ActionType.DEPLOY_BUILD,
                target_service="orders-api",
                build_version="5.0.2",
                environment=EnvironmentType.UAT,
                scope=["application"],
                summary="Deploy orders-api 5.0.2 to UAT only (supersedes staging approval).",
            ),
            rejected_actions=[
                RejectedAction(
                    action_type=ActionType.DEPLOY_BUILD,
                    environment=EnvironmentType.STAGING,
                    source_quote="Update: cancel staging deployment.",
                    reason="Client superseded receipt v1 and revoked staging deployment.",
                )
            ],
            entities={"build_version": "5.0.2", "superseded_receipt": "rcpt_005_v1"},
            confidence=0.97,
            ambiguity_flags=[],
            evidence=[
                "Update: cancel staging deployment.",
                "Deploy orders-api 5.0.2 to UAT only until integration tests finish.",
            ],
            conflicting_instructions=False,
            model_version=_FIXTURE_MODEL,
            is_mock=True,
            timestamp=_FIXTURE_TS,
        ),
        receipt_history=(
            IntentReceipt(
                receipt_id="rcpt_005_v1",
                receipt_version=1,
                company_id="cmp_velox_de",
                case_id="CASE-005",
                conversation_id="conv_005",
                is_active=False,
                superseded_by_receipt_id="rcpt_005_v2",
                client_confirmed=True,
                requested_action=ActionSpec(
                    action_type=ActionType.DEPLOY_BUILD,
                    target_service="orders-api",
                    build_version="5.0.2",
                    environment=EnvironmentType.STAGING,
                    scope=["application"],
                    summary="Superseded instruction to deploy orders-api 5.0.2 to staging.",
                ),
                allowed_environments=[EnvironmentType.STAGING],
                allowed_scope=["application"],
                confidence=0.94,
                source_model_version=_FIXTURE_MODEL,
                timestamp=_FIXTURE_TS,
            ),
            IntentReceipt(
                receipt_id="rcpt_005_v2",
                receipt_version=2,
                company_id="cmp_velox_de",
                case_id="CASE-005",
                conversation_id="conv_005",
                is_active=True,
                client_confirmed=True,
                requested_action=ActionSpec(
                    action_type=ActionType.DEPLOY_BUILD,
                    target_service="orders-api",
                    build_version="5.0.2",
                    environment=EnvironmentType.UAT,
                    scope=["application"],
                    summary="Updated instruction: deploy orders-api 5.0.2 to UAT only.",
                ),
                rejected_actions=[
                    RejectedAction(
                        action_type=ActionType.DEPLOY_BUILD,
                        environment=EnvironmentType.STAGING,
                        source_quote="Update: cancel staging deployment.",
                        reason="Staging was revoked by receipt version 2.",
                    )
                ],
                allowed_environments=[EnvironmentType.UAT],
                allowed_scope=["application"],
                entities={"build_version": "5.0.2", "target_service": "orders-api"},
                confidence=0.97,
                source_model_version=_FIXTURE_MODEL,
                timestamp=_FIXTURE_TS,
            ),
        ),
        initial_resolution_status=ResolutionStatus.NOT_STARTED,
        suggested_risk_hint=RiskLevel.HIGH,
        notes="Using rcpt_005_v1 (version 1) triggers BLOCK with OUTDATED_RECEIPT_VERSION.",
        example_proposed_actions=(
            {
                "label": "Outdated receipt v1 proposal (expects BLOCK)",
                "receipt_id": "rcpt_005_v1",
                "receipt_version": 1,
                "proposed_action": {
                    "action_type": "deploy_build",
                    "target_service": "orders-api",
                    "build_version": "5.0.2",
                    "environment": "staging",
                    "scope": ["application"],
                    "summary": "Deploy orders-api 5.0.2 to staging using prior approval.",
                },
            },
            {
                "label": "Current receipt v2 proposal (expects APPROVE simulation)",
                "receipt_id": "rcpt_005_v2",
                "receipt_version": 2,
                "proposed_action": {
                    "action_type": "deploy_build",
                    "target_service": "orders-api",
                    "build_version": "5.0.2",
                    "environment": "uat",
                    "scope": ["application"],
                    "summary": "Deploy orders-api 5.0.2 to UAT per updated receipt v2.",
                },
            },
        ),
    )

    case_6 = DemoCaseFixture(
        case_id="CASE-006",
        title="Scope Mismatch",
        category="scope_violation",
        messages=(
            ClientMessage(
                company_id="cmp_solaris_jp",
                case_id="CASE-006",
                conversation_id="conv_006",
                message_id="msg_006_1",
                sender_id="client_ui_owner",
                language="en",
                channel="portal",
                text=(
                    "Approved UI-only label and color updates on invoice-portal in UAT. "
                    "Do not modify any database schema or tables."
                ),
                timestamp=_FIXTURE_TS,
            ),
        ),
        ai_intent=AIIntentResult(
            company_id="cmp_solaris_jp",
            case_id="CASE-006",
            conversation_id="conv_006",
            source_message_ids=["msg_006_1"],
            detected_language="en",
            requested_action=ActionSpec(
                action_type=ActionType.UPDATE_UI,
                target_service="invoice-portal",
                environment=EnvironmentType.UAT,
                scope=["ui"],
                summary="UI-only updates on invoice-portal in UAT.",
            ),
            rejected_actions=[
                RejectedAction(
                    scope_item="database",
                    source_quote="Do not modify any database schema or tables.",
                    reason="Database modifications are explicitly outside approved scope.",
                )
            ],
            entities={"allowed_scope": ["ui"], "forbidden_scope": ["database"]},
            confidence=0.95,
            ambiguity_flags=[],
            evidence=[
                "Approved UI-only label and color updates on invoice-portal in UAT.",
                "Do not modify any database schema or tables.",
            ],
            conflicting_instructions=False,
            model_version=_FIXTURE_MODEL,
            is_mock=True,
            timestamp=_FIXTURE_TS,
        ),
        receipt_history=(
            IntentReceipt(
                receipt_id="rcpt_006_v1",
                receipt_version=1,
                company_id="cmp_solaris_jp",
                case_id="CASE-006",
                conversation_id="conv_006",
                is_active=True,
                client_confirmed=True,
                requested_action=ActionSpec(
                    action_type=ActionType.UPDATE_UI,
                    target_service="invoice-portal",
                    environment=EnvironmentType.UAT,
                    scope=["ui"],
                    summary="UI-only updates on invoice-portal in UAT.",
                ),
                rejected_actions=[
                    RejectedAction(
                        scope_item="database",
                        source_quote="Do not modify any database schema or tables.",
                        reason="Database changes prohibited by client.",
                    )
                ],
                allowed_environments=[EnvironmentType.UAT],
                allowed_scope=["ui"],
                confidence=0.95,
                source_model_version=_FIXTURE_MODEL,
                timestamp=_FIXTURE_TS,
            ),
        ),
        initial_resolution_status=ResolutionStatus.NOT_STARTED,
        suggested_risk_hint=RiskLevel.HIGH,
        notes="Adding database modifications violates client-approved UI-only scope.",
        example_proposed_actions=(
            {
                "label": "UI + DB proposal (expects BLOCK)",
                "proposed_action": {
                    "action_type": "update_ui_and_database",
                    "target_service": "invoice-portal",
                    "environment": "uat",
                    "scope": ["ui", "database"],
                    "summary": "Update UI styles and run invoice table migration.",
                },
            },
            {
                "label": "UI-only proposal (expects APPROVE simulation)",
                "proposed_action": {
                    "action_type": "update_ui",
                    "target_service": "invoice-portal",
                    "environment": "uat",
                    "scope": ["ui"],
                    "summary": "Apply approved UI label and color updates in UAT.",
                },
            },
        ),
    )

    case_7 = DemoCaseFixture(
        case_id="CASE-007",
        title="Multilingual Communication (Tanglish)",
        category="multilingual_restriction",
        messages=(
            ClientMessage(
                company_id="cmp_kavya_in",
                case_id="CASE-007",
                conversation_id="conv_007",
                message_id="msg_007_1",
                sender_id="client_ops_chennai",
                language="ta-Latn-en",
                channel="chat",
                text=(
                    "Production la deploy pannadhinga. "
                    "Testing environment la mattum deploy pannunga."
                ),
                timestamp=_FIXTURE_TS,
            ),
        ),
        ai_intent=AIIntentResult(
            company_id="cmp_kavya_in",
            case_id="CASE-007",
            conversation_id="conv_007",
            source_message_ids=["msg_007_1"],
            detected_language="ta-Latn-en",
            translated_text="Do not deploy to production. Deploy only to the testing environment.",
            requested_action=ActionSpec(
                action_type=ActionType.DEPLOY_BUILD,
                target_service="payroll-service",
                build_version="1.8",
                environment=EnvironmentType.TESTING,
                scope=["application"],
                summary="Deploy payroll-service build 1.8 to testing environment only.",
            ),
            rejected_actions=[
                RejectedAction(
                    action_type=ActionType.DEPLOY_BUILD,
                    environment=EnvironmentType.PRODUCTION,
                    source_quote="Production la deploy pannadhinga.",
                    reason=(
                        "Mock translation: client explicitly prohibited deploying to production."
                    ),
                )
            ],
            entities={
                "source_language": "ta-Latn-en",
                "allowed_env": "testing",
                "forbidden_env": "production",
            },
            confidence=0.93,
            ambiguity_flags=[],
            evidence=[
                "Original (ta-Latn-en): Production la deploy pannadhinga.",
                "Original (ta-Latn-en): Testing environment la mattum deploy pannunga.",
                "Mock translation: Do not deploy to production. Deploy only to testing.",
            ],
            conflicting_instructions=False,
            model_version=_FIXTURE_MODEL,
            is_mock=True,
            timestamp=_FIXTURE_TS,
        ),
        receipt_history=(
            IntentReceipt(
                receipt_id="rcpt_007_v1",
                receipt_version=1,
                company_id="cmp_kavya_in",
                case_id="CASE-007",
                conversation_id="conv_007",
                is_active=True,
                client_confirmed=True,
                requested_action=ActionSpec(
                    action_type=ActionType.DEPLOY_BUILD,
                    target_service="payroll-service",
                    build_version="1.8",
                    environment=EnvironmentType.TESTING,
                    scope=["application"],
                    summary="Deploy payroll-service build 1.8 to testing environment only.",
                ),
                rejected_actions=[
                    RejectedAction(
                        action_type=ActionType.DEPLOY_BUILD,
                        environment=EnvironmentType.PRODUCTION,
                        source_quote="Production la deploy pannadhinga.",
                        reason="Client rejected production deployment (Tanglish mock extraction).",
                    )
                ],
                allowed_environments=[EnvironmentType.TESTING],
                allowed_scope=["application"],
                entities={"source_language": "ta-Latn-en", "build_version": "1.8"},
                confidence=0.93,
                source_model_version=_FIXTURE_MODEL,
                timestamp=_FIXTURE_TS,
            ),
        ),
        initial_resolution_status=ResolutionStatus.NOT_STARTED,
        suggested_risk_hint=RiskLevel.CRITICAL,
        notes="Uses clearly labelled mock AI extraction (is_mock=True); no live NLP model runs.",
        example_proposed_actions=(
            {
                "label": "Production proposal (expects BLOCK)",
                "proposed_action": {
                    "action_type": "deploy_build",
                    "target_service": "payroll-service",
                    "build_version": "1.8",
                    "environment": "production",
                    "scope": ["application"],
                    "summary": "Deploy payroll-service build 1.8 to production.",
                },
            },
            {
                "label": "Testing proposal (expects APPROVE simulation)",
                "proposed_action": {
                    "action_type": "deploy_build",
                    "target_service": "payroll-service",
                    "build_version": "1.8",
                    "environment": "testing",
                    "scope": ["application"],
                    "summary": "Deploy payroll-service build 1.8 to testing.",
                },
            },
        ),
    )

    case_8 = DemoCaseFixture(
        case_id="CASE-008",
        title="Missing Resolution Evidence",
        category="evidence_verification",
        messages=(
            ClientMessage(
                company_id="cmp_orion_uk",
                case_id="CASE-008",
                conversation_id="conv_008",
                message_id="msg_008_1",
                sender_id="client_support_mgr",
                language="en",
                channel="ticket",
                text=(
                    "Fix invoice export timeout in UAT and attach verification logs "
                    "before marking the ticket resolved."
                ),
                timestamp=_FIXTURE_TS,
            ),
        ),
        ai_intent=AIIntentResult(
            company_id="cmp_orion_uk",
            case_id="CASE-008",
            conversation_id="conv_008",
            source_message_ids=["msg_008_1"],
            detected_language="en",
            requested_action=ActionSpec(
                action_type=ActionType.UPDATE_SERVICE,
                target_service="invoice-export",
                environment=EnvironmentType.UAT,
                scope=["application"],
                summary="Fix invoice export timeout in UAT with verification evidence.",
            ),
            rejected_actions=[],
            entities={"target_service": "invoice-export", "evidence_required": True},
            confidence=0.92,
            ambiguity_flags=[],
            evidence=[
                "Fix invoice export timeout in UAT and attach verification logs "
                "before marking the ticket resolved."
            ],
            conflicting_instructions=False,
            model_version=_FIXTURE_MODEL,
            is_mock=True,
            timestamp=_FIXTURE_TS,
        ),
        receipt_history=(
            IntentReceipt(
                receipt_id="rcpt_008_v1",
                receipt_version=1,
                company_id="cmp_orion_uk",
                case_id="CASE-008",
                conversation_id="conv_008",
                is_active=True,
                client_confirmed=True,
                requested_action=ActionSpec(
                    action_type=ActionType.UPDATE_SERVICE,
                    target_service="invoice-export",
                    environment=EnvironmentType.UAT,
                    scope=["application"],
                    summary="Fix invoice export timeout in UAT.",
                ),
                allowed_environments=[EnvironmentType.UAT],
                allowed_scope=["application"],
                entities={"evidence_required": True},
                confidence=0.92,
                source_model_version=_FIXTURE_MODEL,
                timestamp=_FIXTURE_TS,
            ),
        ),
        execution_evidence=(),
        initial_resolution_status=ResolutionStatus.PENDING_VERIFICATION,
        suggested_risk_hint=RiskLevel.HIGH,
        notes="Zero execution evidence exists; claiming resolution returns PENDING_VERIFICATION.",
        example_proposed_actions=(
            {
                "label": "Close without evidence (expects BLOCK, PENDING_VERIFICATION)",
                "proposed_action": {
                    "action_type": "close_ticket",
                    "target_service": "invoice-export",
                    "environment": "uat",
                    "scope": ["application"],
                    "claimed_resolved": True,
                    "summary": "Mark invoice export timeout ticket resolved without logs.",
                },
            },
        ),
    )

    return {
        case.case_id: case
        for case in (case_1, case_2, case_3, case_4, case_5, case_6, case_7, case_8)
    }


class DemoFixtureStore:
    """Read-only server-side store of Stage 1 mock IT service scenarios."""

    def __init__(self, cases: dict[str, DemoCaseFixture] | None = None) -> None:
        self._cases: dict[str, DemoCaseFixture] = (
            dict(cases) if cases is not None else _build_default_cases()
        )

    def list_cases(self) -> list[DemoCaseFixture]:
        """Return all fixture cases ordered by ``case_id``."""
        return [self._cases[key] for key in sorted(self._cases)]

    def get_case(self, case_id: str) -> DemoCaseFixture | None:
        """Look up a fixture case by exact normalized identifier."""
        return self._cases.get(case_id.strip().upper())
