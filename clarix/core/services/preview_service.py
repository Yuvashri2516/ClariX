"""Shared Stage 1 application service layer used by REST APIs and the Python SDK."""

from __future__ import annotations

from clarix.core.enums import ExecutionMode
from clarix.core.policies import DemoPolicyConfig
from clarix.core.schemas import (
    DecisionPreviewRequest,
    DecisionPreviewResponse,
    DemoCasesResponse,
    HealthResponse,
    VersionResponse,
)
from clarix.integrations.ai import AIExtractorProtocol
from clarix.integrations.database import DemoFixtureStore
from clarix.utils import generate_id, utc_now
from clarix.verification.decision import evaluate_demo_decision


class CaseNotFoundError(Exception):
    """Raised when a caller references an unknown demo case identifier."""

    def __init__(self, case_id: str) -> None:
        self.case_id = case_id
        super().__init__(f"Demo case '{case_id}' was not found.")


class ClariXPreviewService:
    """Orchestrates Stage 1 metadata and isolated demo decision previews.

    Both HTTP route handlers and ``clarix.sdk.ClariXPreviewClient`` call this
    service so validation and business rules remain strictly centralized.
    """

    def __init__(
        self,
        *,
        app_name: str,
        package_version: str,
        api_version: str,
        environment: str,
        demo_routes_enabled: bool,
        docs_enabled: bool,
        policy: DemoPolicyConfig,
        fixture_store: DemoFixtureStore,
        ai_adapter: AIExtractorProtocol,
        database_status: str = "isolated_dev_sqlite_sqlalchemy (team DB not yet connected)",
        company_policy_count: int = 0,
        live_execution_enabled: bool = False,
        stage_label: str = "stage-2-core-engine",
    ) -> None:
        self._app_name = app_name
        self._package_version = package_version
        self._api_version = api_version
        self._environment = environment
        self._demo_routes_enabled = demo_routes_enabled
        self._docs_enabled = docs_enabled
        self._policy = policy
        self._fixture_store = fixture_store
        self._ai_adapter = ai_adapter
        self._database_status = database_status
        self._company_policy_count = company_policy_count
        self._live_execution_enabled = live_execution_enabled
        self._stage_label = stage_label

    @property
    def policy_version(self) -> str:
        return self._policy.policy_version

    @property
    def decision_engine_version(self) -> str:
        return self._policy.decision_engine_version

    def get_health(self, *, request_id: str) -> HealthResponse:
        """Return actual runtime health and loaded dependency status."""
        return HealthResponse(
            status="ok",
            service=self._app_name,
            api_version=self._api_version,
            environment=self._environment,
            mode=ExecutionMode.DEMO,
            demo_routes_enabled=self._demo_routes_enabled,
            policy_version=self._policy.policy_version,
            policy_loaded=True,
            checks={
                "policy_config": "ok",
                "company_policies_loaded": str(self._company_policy_count),
                "demo_fixtures": "ok" if self._fixture_store.list_cases() else "empty",
                "ai_adapter": f"mock ({self._ai_adapter.model_version})",
                "database": self._database_status,
                "live_execution": "enabled" if self._live_execution_enabled else "disabled",
            },
            request_id=request_id,
            timestamp=utc_now(),
        )

    def get_version(self, *, request_id: str) -> VersionResponse:
        """Return application name, API version, engine version, and environment."""
        return VersionResponse(
            application=self._app_name,
            package_version=self._package_version,
            api_version=self._api_version,
            environment=self._environment,
            stage=self._stage_label,
            decision_engine_version=self._policy.decision_engine_version,
            policy_version=self._policy.policy_version,
            demo_routes_enabled=self._demo_routes_enabled,
            docs_enabled=self._docs_enabled,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def list_demo_cases(self, *, request_id: str) -> DemoCasesResponse:
        """Return clearly labelled sample IT service cases from server-side fixtures."""
        summaries = [case.to_summary() for case in self._fixture_store.list_cases()]
        return DemoCasesResponse(
            mode=ExecutionMode.DEMO,
            executable=False,
            ai_model_used=False,
            disclaimer=(
                "Sample IT service scenarios backed by static Stage 1 mock fixtures. "
                "No real client records, database rows, or AI models are used."
            ),
            total=len(summaries),
            cases=summaries,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def preview_decision(
        self,
        payload: DecisionPreviewRequest,
        *,
        request_id: str,
    ) -> DecisionPreviewResponse:
        """Evaluate a validated demo preview request without side effects or execution."""
        case = self._fixture_store.get_case(payload.case_id)
        if case is None:
            raise CaseNotFoundError(payload.case_id)

        result = evaluate_demo_decision(
            case=case,
            proposed_action=payload.proposed_action,
            policy=self._policy,
            caller_receipt_id=payload.receipt_id,
            caller_receipt_version=payload.receipt_version,
        )
        first_message = case.messages[0]
        return DecisionPreviewResponse(
            decision_id=generate_id("dec_demo"),
            request_id=request_id,
            mode=ExecutionMode.DEMO,
            executable=False,
            ai_model_used=False,
            company_id=first_message.company_id,
            case_id=case.case_id,
            conversation_id=first_message.conversation_id,
            receipt_id=result.referenced_receipt_id or result.active_receipt_id,
            receipt_version=result.referenced_receipt_version or result.active_receipt_version,
            active_receipt_id=result.active_receipt_id,
            active_receipt_version=result.active_receipt_version,
            proposed_action=payload.proposed_action,
            decision=result.decision,
            risk_level=result.risk_level,
            reason_codes=result.reason_codes,
            explanation=result.explanation,
            evidence=result.evidence,
            violated_rules=result.violated_rules,
            recommended_action=result.recommended_action,
            resolution_status=result.resolution_status,
            confidence=result.confidence,
            ambiguity_flags=result.ambiguity_flags,
            policy_version=self._policy.policy_version,
            model_version=self._ai_adapter.model_version,
            decision_engine_version=self._policy.decision_engine_version,
            timestamp=utc_now(),
        )
