"""Local Python SDK reusing the exact same Stage 1 and Stage 2 services as REST APIs."""

from __future__ import annotations

import secrets
from pathlib import Path
from typing import Any

from clarix.core.enums import ReviewStatus
from clarix.core.policies import PolicyRegistry, get_default_policy_path, load_policy_yaml
from clarix.core.schemas import (
    ApprovalCreateRequest,
    ApprovalDetailResponse,
    ApprovalIssueResponse,
    ApprovalRevokeRequest,
    AuditEventListResponse,
    DecisionPreviewRequest,
    DecisionPreviewResponse,
    DecisionSnapshotResponse,
    DemoCasesResponse,
    HealthResponse,
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    PermissionMatrixResponse,
    ReceiptCancelRequest,
    ReceiptConfirmRequest,
    ReceiptCorrectRequest,
    ReceiptCreateRequest,
    ReceiptHistoryResponse,
    ReceiptResponse,
    ReviewCreateRequest,
    ReviewListResponse,
    ReviewResolveRequest,
    ReviewResponse,
    SandboxExecuteRequest,
    SandboxExecuteResponse,
    Stage2DecisionResponse,
    VersionResponse,
)
from clarix.core.services import ClariXPreviewService, ClariXService
from clarix.integrations.ai import AIExtractorProtocol, MockAIAdapter
from clarix.integrations.database import DemoFixtureStore, DevSQLAlchemyStore
from clarix.security.authentication import ActorContext
from clarix.utils import generate_id


class ClariXPreviewClient:
    """In-process Stage 1 SDK reusing the exact same preview service layer as the REST API."""

    def __init__(
        self,
        service: ClariXPreviewService | None = None,
        *,
        policy_file: str | Path | None = None,
    ) -> None:
        if service is not None:
            self._service = service
            return
        fixture_store = DemoFixtureStore()
        policy = load_policy_yaml(policy_file or get_default_policy_path())
        ai_adapter = MockAIAdapter(fixture_store)
        self._service = ClariXPreviewService(
            app_name="ClariX Backend",
            package_version="0.1.0",
            api_version="v1",
            environment="development",
            demo_routes_enabled=True,
            docs_enabled=True,
            policy=policy,
            fixture_store=fixture_store,
            ai_adapter=ai_adapter,
        )

    def health(self) -> HealthResponse:
        """Return service health metadata."""
        return self._service.get_health(request_id=generate_id("sdk"))

    def version(self) -> VersionResponse:
        """Return application and version metadata."""
        return self._service.get_version(request_id=generate_id("sdk"))

    def list_demo_cases(self) -> DemoCasesResponse:
        """List server-side mock demo scenarios."""
        return self._service.list_demo_cases(request_id=generate_id("sdk"))

    def preview_decision(self, request: DecisionPreviewRequest) -> DecisionPreviewResponse:
        """Run a non-executing deterministic decision preview via the shared service."""
        return self._service.preview_decision(request, request_id=generate_id("sdk"))


class ClariXClient:
    """Authenticated Stage 2 Python SDK sharing ``ClariXService`` directly with REST APIs.

    Never bypasses authentication, RBAC, tenant isolation, approval signing, or policies.
    Call ``authenticate(email, password)`` or pass a verified ``session_token`` on each call.
    """

    def __init__(
        self,
        service: ClariXService | None = None,
        *,
        database_url: str = "sqlite:///:memory:",
        signing_secret: str | None = None,
        ai_adapter: AIExtractorProtocol | None = None,
        policy_dir: str | Path | None = None,
        allow_default_fallback: bool = True,
    ) -> None:
        if service is not None:
            self._service = service
        else:
            store = DevSQLAlchemyStore(database_url)
            registry = PolicyRegistry.from_directory(
                policy_dir,
                allow_default_fallback=allow_default_fallback,
            )
            fixtures = DemoFixtureStore()
            extractor = ai_adapter if ai_adapter is not None else MockAIAdapter(fixtures)
            self._service = ClariXService(
                store=store,
                policy_registry=registry,
                ai_adapter=extractor,
                signing_secret=signing_secret or secrets.token_urlsafe(32),
            )
        self._session_token: str | None = None

    @property
    def service(self) -> ClariXService:
        return self._service

    def _resolve_actor(self, session_token: str | None = None) -> ActorContext:
        token = session_token if session_token is not None else self._session_token
        actor, _user, _exp = self._service.auth.resolve_session(token, auth_method="bearer")
        return actor

    # Authentication
    def login(self, email: str, password: str) -> LoginResponse:
        resp, _csrf = self._service.login(
            LoginRequest(email=email, password=password),
            request_id=generate_id("sdk"),
        )
        self._session_token = resp.access_token
        return resp

    def logout(self, *, session_token: str | None = None) -> LogoutResponse:
        actor = self._resolve_actor(session_token)
        out = self._service.logout(actor, request_id=generate_id("sdk"))
        if session_token is None or session_token == self._session_token:
            self._session_token = None
        return out

    def permissions(self, *, session_token: str | None = None) -> PermissionMatrixResponse:
        actor = self._resolve_actor(session_token)
        return self._service.get_permission_matrix(actor, request_id=generate_id("sdk"))

    def active_policy(self, *, session_token: str | None = None) -> dict[str, Any]:
        actor = self._resolve_actor(session_token)
        return self._service.get_active_company_policy(actor, request_id=generate_id("sdk"))

    # Intent receipts
    def create_receipt(
        self,
        request: ReceiptCreateRequest,
        *,
        session_token: str | None = None,
    ) -> ReceiptResponse:
        actor = self._resolve_actor(session_token)
        return self._service.create_receipt(actor, request, request_id=generate_id("sdk"))

    def get_receipt(
        self,
        receipt_id: str,
        *,
        session_token: str | None = None,
    ) -> ReceiptResponse:
        actor = self._resolve_actor(session_token)
        return self._service.get_receipt(actor, receipt_id, request_id=generate_id("sdk"))

    def confirm_receipt(
        self,
        receipt_id: str,
        request: ReceiptConfirmRequest | None = None,
        *,
        session_token: str | None = None,
    ) -> ReceiptResponse:
        actor = self._resolve_actor(session_token)
        return self._service.confirm_receipt(
            actor,
            receipt_id,
            request or ReceiptConfirmRequest(),
            request_id=generate_id("sdk"),
        )

    def correct_receipt(
        self,
        receipt_id: str,
        request: ReceiptCorrectRequest,
        *,
        session_token: str | None = None,
    ) -> ReceiptResponse:
        actor = self._resolve_actor(session_token)
        return self._service.correct_receipt(
            actor,
            receipt_id,
            request,
            request_id=generate_id("sdk"),
        )

    def cancel_receipt(
        self,
        receipt_id: str,
        request: ReceiptCancelRequest,
        *,
        session_token: str | None = None,
    ) -> ReceiptResponse:
        actor = self._resolve_actor(session_token)
        return self._service.cancel_receipt(
            actor,
            receipt_id,
            request,
            request_id=generate_id("sdk"),
        )

    def get_receipt_history(
        self,
        receipt_id: str,
        *,
        session_token: str | None = None,
    ) -> ReceiptHistoryResponse:
        actor = self._resolve_actor(session_token)
        return self._service.get_receipt_history(
            actor,
            receipt_id,
            request_id=generate_id("sdk"),
        )

    # Decisions & snapshots
    def verify_decision(
        self,
        request: Any,
        *,
        session_token: str | None = None,
    ) -> Stage2DecisionResponse:
        actor = self._resolve_actor(session_token)
        return self._service.verify_decision(actor, request, request_id=generate_id("sdk"))

    def get_decision(
        self,
        decision_id: str,
        *,
        session_token: str | None = None,
    ) -> Stage2DecisionResponse:
        actor = self._resolve_actor(session_token)
        return self._service.get_decision(actor, decision_id)

    def get_decision_snapshot(
        self,
        decision_id: str,
        *,
        session_token: str | None = None,
    ) -> DecisionSnapshotResponse:
        actor = self._resolve_actor(session_token)
        return self._service.get_decision_snapshot(
            actor,
            decision_id,
            request_id=generate_id("sdk"),
        )

    # Approvals & isolated simulator execution
    def issue_approval(
        self,
        request: ApprovalCreateRequest,
        *,
        session_token: str | None = None,
    ) -> ApprovalIssueResponse:
        actor = self._resolve_actor(session_token)
        return self._service.issue_approval(actor, request, request_id=generate_id("sdk"))

    def get_approval(
        self,
        approval_id: str,
        *,
        session_token: str | None = None,
    ) -> ApprovalDetailResponse:
        actor = self._resolve_actor(session_token)
        return self._service.get_approval(actor, approval_id, request_id=generate_id("sdk"))

    def revoke_approval(
        self,
        approval_id: str,
        request: ApprovalRevokeRequest,
        *,
        session_token: str | None = None,
    ) -> ApprovalDetailResponse:
        actor = self._resolve_actor(session_token)
        return self._service.revoke_approval(
            actor,
            approval_id,
            request,
            request_id=generate_id("sdk"),
        )

    def execute_sandbox_action(
        self,
        request: SandboxExecuteRequest,
        *,
        idempotency_key: str,
        session_token: str | None = None,
    ) -> SandboxExecuteResponse:
        actor = self._resolve_actor(session_token)
        return self._service.execute_sandbox_action(
            actor,
            request,
            idempotency_key=idempotency_key,
            request_id=generate_id("sdk"),
        )

    # Human reviews & audit logs
    def create_review(
        self,
        request: ReviewCreateRequest,
        *,
        session_token: str | None = None,
    ) -> ReviewResponse:
        actor = self._resolve_actor(session_token)
        return self._service.create_review(actor, request, request_id=generate_id("sdk"))

    def list_reviews(
        self,
        *,
        status: ReviewStatus | None = None,
        case_id: str | None = None,
        session_token: str | None = None,
    ) -> ReviewListResponse:
        actor = self._resolve_actor(session_token)
        return self._service.list_reviews(
            actor,
            status=status,
            case_id=case_id,
            request_id=generate_id("sdk"),
        )

    def get_review(
        self,
        review_id: str,
        *,
        session_token: str | None = None,
    ) -> ReviewResponse:
        actor = self._resolve_actor(session_token)
        return self._service.get_review(actor, review_id, request_id=generate_id("sdk"))

    def resolve_review(
        self,
        review_id: str,
        request: ReviewResolveRequest,
        *,
        session_token: str | None = None,
    ) -> ReviewResponse:
        actor = self._resolve_actor(session_token)
        return self._service.resolve_review(
            actor,
            review_id,
            request,
            request_id=generate_id("sdk"),
        )

    def list_audit_events(
        self,
        *,
        case_id: str | None = None,
        event_type: str | None = None,
        limit: int = 100,
        session_token: str | None = None,
    ) -> AuditEventListResponse:
        actor = self._resolve_actor(session_token)
        return self._service.list_audit_events(
            actor,
            case_id=case_id,
            event_type=event_type,
            limit=limit,
            request_id=generate_id("sdk"),
        )
