"""Shared Stage 2 orchestration service used identically by REST APIs and Python SDK."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from clarix.core.enums import ExecutionMode, ResolutionStatus, ReviewStatus
from clarix.core.exceptions import AuthorizationError, ResourceNotFoundError
from clarix.core.policies import CompanyPolicyConfig, PolicyRegistry
from clarix.core.schemas import (
    ApprovalCreateRequest,
    ApprovalDetailResponse,
    ApprovalIssueResponse,
    ApprovalRevokeRequest,
    AuditEventListResponse,
    AuditEventRecord,
    AuthMeResponse,
    DecisionSnapshotResponse,
    DecisionVerifyRequest,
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
    UserProfile,
)
from clarix.integrations.ai import AIExtractorProtocol
from clarix.integrations.database.base import EscalationHookProtocol
from clarix.integrations.database.dev_store import DevSQLAlchemyStore
from clarix.security.approvals import AuthorizationGateway
from clarix.security.authentication import ActorContext, AuthService, LoginRateLimiter
from clarix.security.authorization import (
    SEPARATION_OF_DUTIES_INVARIANTS,
    Permission,
    export_permission_matrix,
    has_permission,
    list_role_permissions,
    require_permission,
    require_same_company,
)
from clarix.utils import generate_id, utc_now
from clarix.verification.decision import (
    build_decision_snapshot,
    compute_action_fingerprint,
    evaluate_stage2_decision,
)
from clarix.verification.intent import IntentReceiptService
from clarix.verification.resolution import HumanReviewService
from clarix.verification.simulation import SandboxExecutionSimulator


class ClariXService:
    """Central Stage 2 backend service uniting auth, receipts, decisions, approvals & reviews.

    Both HTTP routes and ``clarix.sdk.ClariXClient`` invoke this exact service layer so
    authentication, tenant isolation, RBAC, and business rules cannot diverge or be bypassed.
    """

    def __init__(
        self,
        *,
        store: DevSQLAlchemyStore,
        policy_registry: PolicyRegistry,
        ai_adapter: AIExtractorProtocol,
        signing_secret: str,
        session_ttl_seconds: int = 3600,
        approval_ttl_seconds: int = 300,
        login_rate_limit_max: int = 10,
        login_rate_limit_window_seconds: int = 60,
        escalation_hook: EscalationHookProtocol | None = None,
    ) -> None:
        self._store = store
        self._policy_registry = policy_registry
        self._ai_adapter = ai_adapter
        self._rate_limiter = LoginRateLimiter(
            max_attempts=login_rate_limit_max,
            window_seconds=login_rate_limit_window_seconds,
        )
        self.auth = AuthService(
            store,
            session_ttl_seconds=session_ttl_seconds,
            rate_limiter=self._rate_limiter,
        )
        self.receipts = IntentReceiptService(
            store=store,
            ai_adapter=ai_adapter,
            policy_registry=policy_registry,
        )
        self.approvals = AuthorizationGateway(
            store=store,
            policy_registry=policy_registry,
            signing_secret=signing_secret,
            default_ttl_seconds=approval_ttl_seconds,
        )
        self.simulator = SandboxExecutionSimulator(
            store=store,
            gateway=self.approvals,
        )
        self.reviews = HumanReviewService(
            store=store,
            escalation_hook=escalation_hook,
        )

    @property
    def store(self) -> DevSQLAlchemyStore:
        return self._store

    @property
    def policy_registry(self) -> PolicyRegistry:
        return self._policy_registry

    # ------------------------------------------------------------------
    # Authentication & RBAC
    # ------------------------------------------------------------------
    def login(
        self,
        payload: LoginRequest,
        *,
        client_ip: str = "127.0.0.1",
        request_id: str,
    ) -> tuple[LoginResponse, str | None]:
        """Authenticate and return ``(LoginResponse, raw_csrf_or_none)``."""
        raw_token, raw_csrf, session_id, expires_at, user = (
            self.auth.authenticate_and_create_session(
                email=payload.email,
                password=payload.password,
                client_ip=client_ip,
                use_cookie=payload.use_cookie,
                request_id=request_id,
            )
        )
        response = LoginResponse(
            access_token=raw_token,
            csrf_token=raw_csrf,
            session_id=session_id,
            expires_at=expires_at,
            user=user,
            permissions=list_role_permissions(user.role),
            request_id=request_id,
            timestamp=utc_now(),
        )
        return response, raw_csrf

    def logout(self, actor: ActorContext, *, request_id: str) -> LogoutResponse:
        self.auth.logout(actor, request_id=request_id)
        return LogoutResponse(
            logged_out=True,
            session_id=actor.session_id,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def get_me(
        self,
        actor: ActorContext,
        user: UserProfile,
        expires_at: datetime,
        *,
        request_id: str,
    ) -> AuthMeResponse:
        return AuthMeResponse(
            user=user,
            session_id=actor.session_id,
            expires_at=expires_at,
            auth_method=actor.auth_method,
            permissions=list_role_permissions(actor.role),
            request_id=request_id,
            timestamp=utc_now(),
        )

    def get_permission_matrix(
        self,
        actor: ActorContext,
        *,
        request_id: str,
    ) -> PermissionMatrixResponse:
        return PermissionMatrixResponse(
            caller_role=actor.role,
            caller_permissions=list_role_permissions(actor.role),
            matrix=export_permission_matrix(),
            separation_of_duties=list(SEPARATION_OF_DUTIES_INVARIANTS),
            request_id=request_id,
            timestamp=utc_now(),
        )

    # ------------------------------------------------------------------
    # Policies (read-only)
    # ------------------------------------------------------------------
    def get_active_company_policy(
        self,
        actor: ActorContext,
        *,
        request_id: str,
    ) -> dict[str, Any]:
        require_permission(actor, Permission.POLICY_READ_COMPANY)
        policy, used_fallback = self._policy_registry.get_policy(actor.company_id)
        return {
            "company_id": actor.company_id,
            "used_default_fallback": used_fallback,
            "policy": self._policy_registry.export_public_summary(policy),
            "request_id": request_id,
            "timestamp": utc_now().isoformat(),
        }

    # ------------------------------------------------------------------
    # Intent Receipts
    # ------------------------------------------------------------------
    def create_receipt(
        self,
        actor: ActorContext,
        payload: ReceiptCreateRequest,
        *,
        request_id: str,
    ) -> ReceiptResponse:
        receipt, invalidated_ids = self.receipts.create_receipt(
            actor=actor,
            payload=payload,
            request_id=request_id,
        )
        return ReceiptResponse(
            receipt=receipt,
            invalidated_approval_ids=invalidated_ids,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def get_receipt(
        self,
        actor: ActorContext,
        receipt_id: str,
        *,
        request_id: str,
    ) -> ReceiptResponse:
        receipt = self.receipts.get_receipt(actor=actor, receipt_id=receipt_id)
        return ReceiptResponse(
            receipt=receipt,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def confirm_receipt(
        self,
        actor: ActorContext,
        receipt_id: str,
        payload: ReceiptConfirmRequest,
        *,
        request_id: str,
    ) -> ReceiptResponse:
        receipt = self.receipts.confirm_receipt(
            actor=actor,
            receipt_id=receipt_id,
            payload=payload,
            request_id=request_id,
        )
        return ReceiptResponse(
            receipt=receipt,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def correct_receipt(
        self,
        actor: ActorContext,
        receipt_id: str,
        payload: ReceiptCorrectRequest,
        *,
        request_id: str,
    ) -> ReceiptResponse:
        receipt, invalidated_ids = self.receipts.correct_receipt(
            actor=actor,
            receipt_id=receipt_id,
            payload=payload,
            request_id=request_id,
        )
        return ReceiptResponse(
            receipt=receipt,
            invalidated_approval_ids=invalidated_ids,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def cancel_receipt(
        self,
        actor: ActorContext,
        receipt_id: str,
        payload: ReceiptCancelRequest,
        *,
        request_id: str,
    ) -> ReceiptResponse:
        receipt, invalidated_ids = self.receipts.cancel_receipt(
            actor=actor,
            receipt_id=receipt_id,
            payload=payload,
            request_id=request_id,
        )
        return ReceiptResponse(
            receipt=receipt,
            invalidated_approval_ids=invalidated_ids,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def get_receipt_history(
        self,
        actor: ActorContext,
        receipt_id: str,
        *,
        request_id: str,
    ) -> ReceiptHistoryResponse:
        history = self.receipts.get_history(actor=actor, receipt_id=receipt_id)
        active = next((r for r in reversed(history) if r.is_active), None)
        return ReceiptHistoryResponse(
            case_id=history[0].case_id,
            company_id=history[0].company_id,
            active_receipt_id=active.receipt_id if active else None,
            active_receipt_version=active.receipt_version if active else None,
            total=len(history),
            history=history,
            request_id=request_id,
            timestamp=utc_now(),
        )

    # ------------------------------------------------------------------
    # Decision Verification & Immutable Snapshots
    # ------------------------------------------------------------------
    def verify_decision(
        self,
        actor: ActorContext,
        payload: DecisionVerifyRequest,
        *,
        request_id: str,
    ) -> Stage2DecisionResponse:
        require_permission(actor, Permission.DECISION_VERIFY)

        # Load mandatory company policy (raises fail-closed error if missing/invalid).
        policy: CompanyPolicyConfig
        policy, _used_fallback = self._policy_registry.get_policy(actor.company_id)

        active_receipt = self._store.get_active_receipt_record(actor.company_id, payload.case_id)
        if active_receipt is not None:
            active_receipt = self.receipts._apply_expiry_if_needed(active_receipt)

        commitments = self._store.list_commitments(actor.company_id, payload.case_id)
        evidence = self._store.list_evidence(actor.company_id, payload.case_id)
        case_row = self._store.get_case(actor.company_id, payload.case_id)
        current_res_status = (
            case_row["resolution_status"] if case_row else ResolutionStatus.NOT_STARTED
        )

        is_dup = False
        if active_receipt is not None:
            fp = compute_action_fingerprint(
                payload.proposed_action,
                project_id=payload.project_id,
                access_level=payload.access_level,
            )
            is_dup = self._store.has_execution_for_fingerprint(
                company_id=actor.company_id,
                case_id=payload.case_id,
                receipt_id=active_receipt.receipt_id,
                receipt_version=active_receipt.receipt_version,
                action_fingerprint=fp,
            )

        now = utc_now()
        evaluation = evaluate_stage2_decision(
            policy=policy,
            active_receipt=active_receipt,
            proposed_action=payload.proposed_action,
            commitments=commitments,
            evidence=evidence,
            current_resolution_status=current_res_status,
            caller_receipt_id=payload.receipt_id,
            caller_receipt_version=payload.receipt_version,
            project_id=payload.project_id,
            extra_actions=payload.extra_actions,
            access_level=payload.access_level,
            is_duplicate_execution=is_dup,
            now=now,
        )

        decision_id = generate_id("dec")
        conversation_id = (
            active_receipt.conversation_id
            if active_receipt
            else (
                payload.conversation_id or (case_row["conversation_id"] if case_row else "unknown")
            )
        )
        model_version = (
            active_receipt.source_model_version
            if active_receipt is not None
            else self._ai_adapter.model_version
        )
        ai_is_mock = active_receipt.ai_is_mock if active_receipt is not None else True

        snapshot = build_decision_snapshot(
            decision_id=decision_id,
            request_id=request_id,
            company_id=actor.company_id,
            case_id=payload.case_id,
            conversation_id=conversation_id,
            proposed_action=payload.proposed_action,
            original_request_payload=payload.model_dump(mode="json"),
            active_receipt=active_receipt,
            commitments=commitments,
            policy=policy,
            evaluation=evaluation,
            model_version=model_version,
            evaluated_at=now,
        )
        snapshot_id = snapshot.snapshot_id or generate_id("snap")

        response = Stage2DecisionResponse(
            decision_id=decision_id,
            snapshot_id=snapshot_id,
            case_id=payload.case_id,
            company_id=actor.company_id,
            conversation_id=conversation_id,
            receipt_id=evaluation.referenced_receipt_id or evaluation.active_receipt_id,
            receipt_version=(
                evaluation.referenced_receipt_version or evaluation.active_receipt_version
            ),
            active_receipt_id=evaluation.active_receipt_id,
            active_receipt_version=evaluation.active_receipt_version,
            proposed_action=payload.proposed_action,
            decision=evaluation.decision,
            risk_level=evaluation.risk_assessment.risk_level,
            risk_assessment=evaluation.risk_assessment,
            reason_codes=evaluation.reason_codes,
            triggered_rule_ids=evaluation.triggered_rule_ids,
            evidence_references=evaluation.evidence_references,
            explanation=evaluation.explanation,
            recommended_correction=evaluation.recommended_correction,
            requires_confirmation=evaluation.requires_confirmation,
            requires_human_review=evaluation.requires_human_review,
            authorization_state=evaluation.authorization_state,
            resolution_status=evaluation.resolution_status,
            policy_version=policy.policy_version,
            engine_version=policy.decision_engine_version,
            model_version=model_version,
            evaluated_at=now,
            request_id=request_id,
            mode=ExecutionMode.SIMULATION,
            ai_is_mock=ai_is_mock,
        )

        # Persist immutable snapshot and decision record.
        self._store.save_decision_snapshot(snapshot)
        self._store.save_decision(response)
        self._store.append_audit_event(
            AuditEventRecord(
                event_id=generate_id("evt"),
                correlation_id=request_id,
                company_id=actor.company_id,
                case_id=payload.case_id,
                actor_id=actor.user_id,
                actor_role=actor.role.value,
                event_type="decision.verified",
                resource_type="decision",
                resource_id=decision_id,
                details={
                    "snapshot_id": snapshot_id,
                    "decision": response.decision.value,
                    "risk_level": response.risk_level.value,
                    "policy_version": response.policy_version,
                    "receipt_id": response.active_receipt_id,
                    "receipt_version": response.active_receipt_version,
                },
                created_at=now,
            )
        )
        return response

    def get_decision(
        self,
        actor: ActorContext,
        decision_id: str,
    ) -> Stage2DecisionResponse:
        decision = self._store.get_decision(actor.company_id, decision_id)
        if decision is None:
            raise ResourceNotFoundError(
                f"Decision '{decision_id}' was not found.",
                error_code="DECISION_NOT_FOUND",
            )
        require_same_company(actor, decision.company_id)
        if has_permission(actor, Permission.DECISION_READ_COMPANY):
            return decision
        require_permission(actor, Permission.DECISION_READ_OWN)
        case_row = self._store.get_case(actor.company_id, decision.case_id)
        if case_row is None or case_row["client_id"] != actor.user_id:
            raise AuthorizationError(
                "Clients may only view decisions belonging to their own cases.",
                error_code="PERMISSION_DENIED",
            )
        return decision

    def get_decision_snapshot(
        self,
        actor: ActorContext,
        decision_id: str,
        *,
        request_id: str,
    ) -> DecisionSnapshotResponse:
        require_permission(actor, Permission.DECISION_SNAPSHOT_READ)
        snapshot = self._store.get_decision_snapshot(actor.company_id, decision_id)
        if snapshot is None:
            raise ResourceNotFoundError(
                f"Decision snapshot for '{decision_id}' was not found.",
                error_code="SNAPSHOT_NOT_FOUND",
            )
        require_same_company(actor, snapshot.company_id)
        return DecisionSnapshotResponse(
            snapshot_id=snapshot.snapshot_id or f"snap_{snapshot.decision_id}",
            decision_id=snapshot.decision_id,
            company_id=snapshot.company_id,
            case_id=snapshot.case_id,
            snapshot=snapshot.model_dump(mode="json"),
            request_id=request_id,
            timestamp=utc_now(),
        )

    # ------------------------------------------------------------------
    # Approvals & isolated simulator execution
    # ------------------------------------------------------------------
    def issue_approval(
        self,
        actor: ActorContext,
        payload: ApprovalCreateRequest,
        *,
        request_id: str,
    ) -> ApprovalIssueResponse:
        record, raw_token = self.approvals.issue_approval(
            actor=actor,
            decision_id=payload.decision_id,
            ttl_seconds=payload.ttl_seconds,
            intended_audience=payload.intended_audience,
            request_id=request_id,
        )
        return ApprovalIssueResponse(
            approval=record,
            approval_token=raw_token,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def get_approval(
        self,
        actor: ActorContext,
        approval_id: str,
        *,
        request_id: str,
    ) -> ApprovalDetailResponse:
        record = self.approvals.get_approval(actor=actor, approval_id=approval_id)
        return ApprovalDetailResponse(
            approval=record,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def revoke_approval(
        self,
        actor: ActorContext,
        approval_id: str,
        payload: ApprovalRevokeRequest,
        *,
        request_id: str,
    ) -> ApprovalDetailResponse:
        record = self.approvals.revoke_approval(
            actor=actor,
            approval_id=approval_id,
            reason=payload.reason,
            request_id=request_id,
        )
        return ApprovalDetailResponse(
            approval=record,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def execute_sandbox_action(
        self,
        actor: ActorContext,
        payload: SandboxExecuteRequest,
        *,
        idempotency_key: str | None,
        request_id: str,
    ) -> SandboxExecuteResponse:
        return self.simulator.execute_simulated(
            actor=actor,
            payload=payload,
            idempotency_key=idempotency_key,
            request_id=request_id,
        )

    # ------------------------------------------------------------------
    # Human reviews & audit logs
    # ------------------------------------------------------------------
    def create_review(
        self,
        actor: ActorContext,
        payload: ReviewCreateRequest,
        *,
        request_id: str,
    ) -> ReviewResponse:
        review = self.reviews.create_review(actor=actor, payload=payload, request_id=request_id)
        return ReviewResponse(review=review, request_id=request_id, timestamp=utc_now())

    def list_reviews(
        self,
        actor: ActorContext,
        *,
        status: ReviewStatus | None = None,
        case_id: str | None = None,
        request_id: str,
    ) -> ReviewListResponse:
        items = self.reviews.list_reviews(actor=actor, status=status, case_id=case_id)
        return ReviewListResponse(
            total=len(items),
            reviews=items,
            request_id=request_id,
            timestamp=utc_now(),
        )

    def get_review(
        self,
        actor: ActorContext,
        review_id: str,
        *,
        request_id: str,
    ) -> ReviewResponse:
        review = self.reviews.get_review(actor=actor, review_id=review_id)
        return ReviewResponse(review=review, request_id=request_id, timestamp=utc_now())

    def resolve_review(
        self,
        actor: ActorContext,
        review_id: str,
        payload: ReviewResolveRequest,
        *,
        request_id: str,
    ) -> ReviewResponse:
        review = self.reviews.resolve_review(
            actor=actor,
            review_id=review_id,
            payload=payload,
            request_id=request_id,
        )
        return ReviewResponse(review=review, request_id=request_id, timestamp=utc_now())

    def list_audit_events(
        self,
        actor: ActorContext,
        *,
        case_id: str | None = None,
        event_type: str | None = None,
        limit: int = 100,
        request_id: str,
    ) -> AuditEventListResponse:
        require_permission(actor, Permission.AUDIT_READ_COMPANY)
        events = self._store.list_audit_events(
            actor.company_id,
            case_id=case_id,
            event_type=event_type,
            limit=limit,
        )
        return AuditEventListResponse(
            total=len(events),
            events=events,
            request_id=request_id,
            timestamp=utc_now(),
        )
