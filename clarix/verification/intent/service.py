"""Customer Intent Receipt lifecycle service with versioning and optimistic concurrency."""

from __future__ import annotations

from datetime import timedelta

from clarix.core.enums import AmbiguityFlag, EnvironmentType, ReceiptStatus, UserRole
from clarix.core.exceptions import AuthorizationError, InvalidStateError, ResourceNotFoundError
from clarix.core.policies import PolicyRegistry
from clarix.core.schemas import (
    AuditEventRecord,
    ClientMessage,
    ReceiptCancelRequest,
    ReceiptConfirmRequest,
    ReceiptCorrectRequest,
    ReceiptCreateRequest,
    ReceiptRecord,
)
from clarix.integrations.ai import (
    AIExtractorProtocol,
    InvalidAIOutputError,
    normalize_language_tag,
    validate_ai_output,
)
from clarix.integrations.database.dev_store import DevSQLAlchemyStore
from clarix.security.authentication.context import ActorContext
from clarix.security.authorization import (
    Permission,
    has_permission,
    require_client_owner,
    require_permission,
    require_same_company,
)
from clarix.utils import generate_id, utc_now


class IntentReceiptService:
    """Manages receipt creation, retrieval, confirmation, correction, cancellation, and history."""

    def __init__(
        self,
        *,
        store: DevSQLAlchemyStore,
        ai_adapter: AIExtractorProtocol,
        policy_registry: PolicyRegistry,
    ) -> None:
        self._store = store
        self._ai_adapter = ai_adapter
        self._policy_registry = policy_registry

    def _emit_audit(
        self,
        *,
        request_id: str,
        actor: ActorContext,
        case_id: str,
        receipt_id: str,
        event_type: str,
        details: dict,
    ) -> None:
        self._store.append_audit_event(
            AuditEventRecord(
                event_id=generate_id("evt"),
                correlation_id=request_id,
                company_id=actor.company_id,
                case_id=case_id,
                actor_id=actor.user_id,
                actor_role=actor.role.value,
                event_type=event_type,
                resource_type="intent_receipt",
                resource_id=receipt_id,
                details=details,
                created_at=utc_now(),
            )
        )

    def _apply_expiry_if_needed(self, receipt: ReceiptRecord) -> ReceiptRecord:
        now = utc_now()
        if (
            receipt.is_active
            and receipt.confirmation_status
            in {ReceiptStatus.DRAFT, ReceiptStatus.AWAITING_CONFIRMATION, ReceiptStatus.CONFIRMED}
            and receipt.expires_at is not None
            and receipt.expires_at <= now
        ):
            updated = receipt.model_copy(
                update={
                    "confirmation_status": ReceiptStatus.EXPIRED,
                    "row_version": receipt.row_version + 1,
                }
            )
            self._store.update_receipt_record_atomic(
                company_id=receipt.company_id,
                receipt_id=receipt.receipt_id,
                expected_row_version=receipt.row_version,
                updated=updated,
                invalidate_approvals=True,
                invalidated_by="system",
                invalidation_reason="Intent receipt expired per policy TTL.",
                invalidated_at=now,
            )
            return updated
        return receipt

    def _check_read_access(self, actor: ActorContext, receipt: ReceiptRecord) -> None:
        require_same_company(actor, receipt.company_id)
        if has_permission(actor, Permission.RECEIPT_READ_COMPANY):
            return
        require_permission(actor, Permission.RECEIPT_READ_OWN)
        if receipt.client_id != actor.user_id:
            raise AuthorizationError(
                "Clients may only view their own intent receipts.",
                error_code="PERMISSION_DENIED",
            )

    def create_receipt(
        self,
        *,
        actor: ActorContext,
        payload: ReceiptCreateRequest,
        request_id: str,
    ) -> tuple[ReceiptRecord, list[str]]:
        """Create a new versioned receipt (never pre-confirmed)."""
        require_permission(actor, Permission.RECEIPT_CREATE)

        # Determine owning client_id from authenticated server-side context.
        if actor.role == UserRole.CLIENT:
            client_id = actor.user_id
        else:
            if not payload.client_id:
                raise AuthorizationError(
                    "Support agents must specify the owning client_id for the case.",
                    error_code="CLIENT_ID_REQUIRED",
                    status_code=422,
                )
            client_user = self._store.get_user_by_id(payload.client_id)
            if client_user is None or client_user.company_id != actor.company_id:
                raise ResourceNotFoundError(
                    f"Client '{payload.client_id}' was not found in your company.",
                    error_code="CLIENT_NOT_FOUND",
                )
            client_id = client_user.user_id

        # If a case already exists, prevent cross-client ownership hijack.
        existing_case = self._store.get_case(actor.company_id, payload.case_id)
        if existing_case is not None and existing_case["client_id"] != client_id:
            raise AuthorizationError(
                "Case belongs to a different client within this company.",
                error_code="CASE_OWNERSHIP_MISMATCH",
            )

        now = utc_now()
        normalized_lang = normalize_language_tag(payload.language)
        self._store.ensure_case(
            case_id=payload.case_id,
            company_id=actor.company_id,
            client_id=client_id,
            conversation_id=payload.conversation_id,
            title=payload.title or f"Case {payload.case_id}",
            language=normalized_lang,
            created_at=now,
        )

        # Determine TTL bounded by policy if configured.
        ttl_seconds = payload.expires_in_seconds
        try:
            policy, _ = self._policy_registry.get_policy(actor.company_id)
            if policy.receipt_ttl_seconds is not None:
                ttl_seconds = (
                    min(ttl_seconds, policy.receipt_ttl_seconds)
                    if ttl_seconds is not None
                    else policy.receipt_ttl_seconds
                )
        except Exception:
            pass
        expires_at = (now + timedelta(seconds=ttl_seconds)) if ttl_seconds else None

        # Only the authenticated CLIENT owner may supply direct structured intent.
        if payload.structured_intent is not None:
            if actor.role != UserRole.CLIENT:
                raise AuthorizationError(
                    "Only the owning client may submit direct structured intent instructions; "
                    "support agents must rely on the server-side AI extractor.",
                    error_code="CLIENT_CONFIRMATION_ONLY",
                )
            si = payload.structured_intent
            requested_actions = list(si.requested_actions)
            rejected_actions = list(si.explicitly_rejected_actions)
            allowed_scope = sorted({s.strip().lower() for s in si.allowed_scope if s.strip()})
            allowed_envs = list(si.allowed_environments)
            target_env = si.target_environment
            if target_env == EnvironmentType.UNSPECIFIED and requested_actions:
                target_env = requested_actions[0].environment
            if not allowed_envs and target_env != EnvironmentType.UNSPECIFIED:
                allowed_envs = [target_env]
            permitted_entities = dict(si.permitted_entities)
            if si.allowed_action_types:
                permitted_entities["allowed_action_types"] = [
                    a.value for a in si.allowed_action_types
                ]
            if si.required_access_level:
                permitted_entities["required_access_level"] = si.required_access_level.lower()
            restricted_entities = dict(si.restricted_entities)
            project_id = si.project_id or payload.project_id
            deadlines = list(si.deadlines_or_constraints) or list(payload.deadlines_or_constraints)
            confidence = None  # Honest: no AI model executed for client-authored input.
            ambiguity_flags: list[AmbiguityFlag] = []
            conflicting = False
            evidence_refs = [f"client_instruction:{payload.original_instruction_ref}"]
            source_model_version = "client-structured-v1"
            ai_is_mock = False
        elif payload.use_ai_adapter:
            client_msg = ClientMessage(
                company_id=actor.company_id,
                case_id=payload.case_id,
                conversation_id=payload.conversation_id,
                message_id=payload.original_instruction_ref,
                sender_id=client_id,
                language=normalized_lang,
                channel=payload.channel,
                text=payload.instruction_text,
                timestamp=now,
            )
            try:
                raw_ai = self._ai_adapter.extract_intent(client_msg)
                ai_result = validate_ai_output(
                    raw_ai,
                    expected_company_id=actor.company_id,
                    expected_case_id=payload.case_id,
                    expected_conversation_id=payload.conversation_id,
                )
                requested_actions = (
                    [ai_result.requested_action] if ai_result.requested_action else []
                )
                rejected_actions = list(ai_result.rejected_actions)
                allowed_scope = sorted(
                    {
                        s.strip().lower()
                        for s in (
                            ai_result.requested_action.scope if ai_result.requested_action else []
                        )
                        if s.strip()
                    }
                )
                target_env = (
                    ai_result.requested_action.environment
                    if ai_result.requested_action
                    else EnvironmentType.UNSPECIFIED
                )
                allowed_envs = [target_env] if target_env != EnvironmentType.UNSPECIFIED else []
                permitted_entities = dict(ai_result.entities)
                restricted_entities = {}
                project_id = payload.project_id or (
                    ai_result.requested_action.project_id if ai_result.requested_action else None
                )
                deadlines = list(payload.deadlines_or_constraints)
                confidence = ai_result.confidence
                ambiguity_flags = list(ai_result.ambiguity_flags)
                conflicting = ai_result.conflicting_instructions
                evidence_refs = list(ai_result.evidence) or [
                    f"client_instruction:{payload.original_instruction_ref}"
                ]
                source_model_version = ai_result.model_version
                ai_is_mock = ai_result.is_mock
                normalized_lang = ai_result.detected_language
            except (KeyError, InvalidAIOutputError, RuntimeError, ValueError) as exc:
                # Safe fail-closed receipt: never fabricate confidence or auto-approve!
                requested_actions = []
                rejected_actions = []
                allowed_scope = []
                allowed_envs = []
                target_env = EnvironmentType.UNSPECIFIED
                permitted_entities = {}
                restricted_entities = {}
                project_id = payload.project_id
                deadlines = list(payload.deadlines_or_constraints)
                confidence = None
                ambiguity_flags = [
                    AmbiguityFlag.MISSING_TARGET,
                    AmbiguityFlag.MISSING_ENVIRONMENT,
                    AmbiguityFlag.UNCLEAR_SCOPE,
                ]
                conflicting = False
                evidence_refs = [
                    f"ai_extraction_unavailable:{type(exc).__name__}",
                    f"client_instruction:{payload.original_instruction_ref}",
                ]
                source_model_version = "ai-unavailable"
                ai_is_mock = True
        else:
            requested_actions = []
            rejected_actions = []
            allowed_scope = []
            allowed_envs = []
            target_env = EnvironmentType.UNSPECIFIED
            permitted_entities = {}
            restricted_entities = {}
            project_id = payload.project_id
            deadlines = list(payload.deadlines_or_constraints)
            confidence = None
            ambiguity_flags = [AmbiguityFlag.UNCLEAR_SCOPE]
            conflicting = False
            evidence_refs = [f"client_instruction:{payload.original_instruction_ref}"]
            source_model_version = "manual-unextracted"
            ai_is_mock = False

        def _build(next_version: int, prior_id: str | None) -> ReceiptRecord:
            return ReceiptRecord(
                receipt_id=generate_id("rcpt"),
                case_id=payload.case_id,
                company_id=actor.company_id,
                client_id=client_id,
                conversation_id=payload.conversation_id,
                receipt_version=next_version,
                original_instruction_ref=payload.original_instruction_ref,
                original_instruction_text=payload.instruction_text,
                requested_actions=requested_actions,
                explicitly_rejected_actions=rejected_actions,
                permitted_entities=permitted_entities,
                restricted_entities=restricted_entities,
                allowed_scope=allowed_scope,
                target_environment=target_env,
                allowed_environments=allowed_envs,
                project_id=project_id,
                deadlines_or_constraints=deadlines,
                confidence=confidence,
                language=normalized_lang,
                ambiguity_flags=ambiguity_flags,
                conflicting_instructions=conflicting,
                evidence_references=evidence_refs,
                source_model_version=source_model_version,
                ai_is_mock=ai_is_mock,
                confirmation_status=payload.initial_status,
                is_active=True,
                confirmed_by=None,
                confirmed_at=None,
                created_at=now,
                expires_at=expires_at,
                superseded_receipt_id=prior_id,
                superseded_by_receipt_id=None,
                row_version=1,
            )

        new_receipt, invalidated_ids = self._store.create_new_receipt_version_atomic(
            company_id=actor.company_id,
            case_id=payload.case_id,
            build_record=_build,
            invalidated_at=now,
            invalidation_reason="Superseded by newer intent receipt version.",
        )
        self._emit_audit(
            request_id=request_id,
            actor=actor,
            case_id=new_receipt.case_id,
            receipt_id=new_receipt.receipt_id,
            event_type="receipt.created",
            details={
                "receipt_version": new_receipt.receipt_version,
                "status": new_receipt.confirmation_status.value,
                "source_model_version": new_receipt.source_model_version,
                "superseded_receipt_id": new_receipt.superseded_receipt_id,
                "invalidated_approval_count": len(invalidated_ids),
            },
        )
        return new_receipt, invalidated_ids

    def get_receipt(self, *, actor: ActorContext, receipt_id: str) -> ReceiptRecord:
        receipt = self._store.get_receipt_record(actor.company_id, receipt_id)
        if receipt is None:
            raise ResourceNotFoundError(
                f"Intent receipt '{receipt_id}' was not found.",
                error_code="RECEIPT_NOT_FOUND",
            )
        self._check_read_access(actor, receipt)
        return self._apply_expiry_if_needed(receipt)

    def confirm_receipt(
        self,
        *,
        actor: ActorContext,
        receipt_id: str,
        payload: ReceiptConfirmRequest,
        request_id: str,
    ) -> ReceiptRecord:
        """Confirm an intent receipt (strictly owning CLIENT only)."""
        require_permission(actor, Permission.RECEIPT_CONFIRM_OWN)
        receipt = self._store.get_receipt_record(actor.company_id, receipt_id)
        if receipt is None:
            raise ResourceNotFoundError(
                f"Intent receipt '{receipt_id}' was not found.",
                error_code="RECEIPT_NOT_FOUND",
            )
        require_same_company(actor, receipt.company_id)
        require_client_owner(actor, receipt.client_id, "confirm")

        receipt = self._apply_expiry_if_needed(receipt)
        if not receipt.is_active or receipt.confirmation_status == ReceiptStatus.SUPERSEDED:
            raise InvalidStateError(
                "Only the latest active receipt version can be confirmed.",
                error_code="RECEIPT_SUPERSEDED",
            )
        if receipt.confirmation_status == ReceiptStatus.EXPIRED:
            raise InvalidStateError(
                "Expired intent receipts cannot be confirmed; submit a new instruction.",
                error_code="RECEIPT_EXPIRED",
            )
        if receipt.confirmation_status == ReceiptStatus.CANCELLED:
            raise InvalidStateError(
                "Cancelled intent receipts cannot be confirmed.",
                error_code="RECEIPT_CANCELLED",
            )
        if receipt.confirmation_status == ReceiptStatus.CONFIRMED:
            raise InvalidStateError(
                "Intent receipt is already confirmed.",
                error_code="RECEIPT_ALREADY_CONFIRMED",
            )

        expected_rv = payload.expected_row_version or receipt.row_version
        now = utc_now()
        evidence = list(receipt.evidence_references)
        if payload.confirmation_note:
            evidence.append(f"client_confirmation_note:{payload.confirmation_note}")
        updated = receipt.model_copy(
            update={
                "confirmation_status": ReceiptStatus.CONFIRMED,
                "confirmed_by": actor.user_id,
                "confirmed_at": now,
                "evidence_references": evidence,
                "row_version": receipt.row_version + 1,
            }
        )
        self._store.update_receipt_record_atomic(
            company_id=actor.company_id,
            receipt_id=receipt.receipt_id,
            expected_row_version=expected_rv,
            updated=updated,
        )
        self._emit_audit(
            request_id=request_id,
            actor=actor,
            case_id=updated.case_id,
            receipt_id=updated.receipt_id,
            event_type="receipt.confirmed",
            details={
                "receipt_version": updated.receipt_version,
                "confirmed_at": now.isoformat(),
            },
        )
        return updated

    def correct_receipt(
        self,
        *,
        actor: ActorContext,
        receipt_id: str,
        payload: ReceiptCorrectRequest,
        request_id: str,
    ) -> tuple[ReceiptRecord, list[str]]:
        """Supersede an active receipt with a client material correction (puts actions on hold)."""
        require_permission(actor, Permission.RECEIPT_CORRECT_OWN)
        existing = self._store.get_receipt_record(actor.company_id, receipt_id)
        if existing is None:
            raise ResourceNotFoundError(
                f"Intent receipt '{receipt_id}' was not found.",
                error_code="RECEIPT_NOT_FOUND",
            )
        require_same_company(actor, existing.company_id)
        require_client_owner(actor, existing.client_id, "correct")

        if not existing.is_active or existing.confirmation_status in {
            ReceiptStatus.SUPERSEDED,
            ReceiptStatus.CANCELLED,
        }:
            raise InvalidStateError(
                "Only the currently active receipt version may be superseded by a correction.",
                error_code="RECEIPT_NOT_ACTIVE",
            )

        now = utc_now()
        target_env = payload.target_environment
        if target_env == EnvironmentType.UNSPECIFIED and payload.requested_actions:
            target_env = payload.requested_actions[0].environment
        allowed_envs = list(payload.allowed_environments)
        if not allowed_envs and target_env != EnvironmentType.UNSPECIFIED:
            allowed_envs = [target_env]
        allowed_scope = sorted({s.strip().lower() for s in payload.allowed_scope if s.strip()})
        expires_at = (
            (now + timedelta(seconds=payload.expires_in_seconds))
            if payload.expires_in_seconds
            else None
        )
        normalized_lang = normalize_language_tag(payload.language)

        def _build(next_version: int, prior_id: str | None) -> ReceiptRecord:
            return ReceiptRecord(
                receipt_id=generate_id("rcpt"),
                case_id=existing.case_id,
                company_id=actor.company_id,
                client_id=actor.user_id,
                conversation_id=existing.conversation_id,
                receipt_version=next_version,
                original_instruction_ref=payload.original_instruction_ref,
                original_instruction_text=payload.instruction_text,
                requested_actions=list(payload.requested_actions),
                explicitly_rejected_actions=list(payload.explicitly_rejected_actions),
                permitted_entities=dict(payload.permitted_entities),
                restricted_entities=dict(payload.restricted_entities),
                allowed_scope=allowed_scope,
                target_environment=target_env,
                allowed_environments=allowed_envs,
                project_id=payload.project_id
                if payload.project_id is not None
                else existing.project_id,
                deadlines_or_constraints=list(payload.deadlines_or_constraints),
                confidence=None,
                language=normalized_lang,
                ambiguity_flags=[],
                conflicting_instructions=False,
                evidence_references=[
                    f"correction_reason:{payload.reason}",
                    f"client_instruction:{payload.original_instruction_ref}",
                    f"supersedes:{prior_id}",
                ],
                source_model_version="client-structured-v1",
                ai_is_mock=False,
                confirmation_status=ReceiptStatus.AWAITING_CONFIRMATION,
                is_active=True,
                confirmed_by=None,
                confirmed_at=None,
                created_at=now,
                expires_at=expires_at,
                superseded_receipt_id=prior_id,
                superseded_by_receipt_id=None,
                row_version=1,
            )

        new_receipt, invalidated_ids = self._store.create_new_receipt_version_atomic(
            company_id=actor.company_id,
            case_id=existing.case_id,
            build_record=_build,
            expected_current_receipt_id=existing.receipt_id,
            expected_row_version=payload.expected_row_version,
            invalidated_at=now,
            invalidation_reason=f"Receipt superseded by client correction: {payload.reason}",
        )
        self._emit_audit(
            request_id=request_id,
            actor=actor,
            case_id=new_receipt.case_id,
            receipt_id=new_receipt.receipt_id,
            event_type="receipt.corrected",
            details={
                "receipt_version": new_receipt.receipt_version,
                "superseded_receipt_id": existing.receipt_id,
                "invalidated_approval_ids": invalidated_ids,
                "reason": payload.reason,
            },
        )
        return new_receipt, invalidated_ids

    def cancel_receipt(
        self,
        *,
        actor: ActorContext,
        receipt_id: str,
        payload: ReceiptCancelRequest,
        request_id: str,
    ) -> tuple[ReceiptRecord, list[str]]:
        """Cancel an active receipt and invalidate any unused approvals bound to it."""
        require_permission(actor, Permission.RECEIPT_CANCEL_OWN)
        existing = self._store.get_receipt_record(actor.company_id, receipt_id)
        if existing is None:
            raise ResourceNotFoundError(
                f"Intent receipt '{receipt_id}' was not found.",
                error_code="RECEIPT_NOT_FOUND",
            )
        require_same_company(actor, existing.company_id)
        require_client_owner(actor, existing.client_id, "cancel")

        if existing.confirmation_status in {ReceiptStatus.SUPERSEDED, ReceiptStatus.CANCELLED}:
            raise InvalidStateError(
                f"Receipt cannot be cancelled from status '{existing.confirmation_status.value}'.",
                error_code="RECEIPT_NOT_CANCELLABLE",
            )

        now = utc_now()
        expected_rv = payload.expected_row_version or existing.row_version
        updated = existing.model_copy(
            update={
                "confirmation_status": ReceiptStatus.CANCELLED,
                "is_active": False,
                "cancellation_reason": payload.reason,
                "row_version": existing.row_version + 1,
            }
        )
        invalidated_ids = self._store.update_receipt_record_atomic(
            company_id=actor.company_id,
            receipt_id=existing.receipt_id,
            expected_row_version=expected_rv,
            updated=updated,
            invalidate_approvals=True,
            invalidated_by=actor.user_id,
            invalidation_reason=f"Receipt cancelled by client: {payload.reason}",
            invalidated_at=now,
        )
        self._emit_audit(
            request_id=request_id,
            actor=actor,
            case_id=updated.case_id,
            receipt_id=updated.receipt_id,
            event_type="receipt.cancelled",
            details={
                "reason": payload.reason,
                "invalidated_approval_ids": invalidated_ids,
            },
        )
        return updated, invalidated_ids

    def get_history(self, *, actor: ActorContext, receipt_id: str) -> list[ReceiptRecord]:
        receipt = self._store.get_receipt_record(actor.company_id, receipt_id)
        if receipt is None:
            raise ResourceNotFoundError(
                f"Intent receipt '{receipt_id}' was not found.",
                error_code="RECEIPT_NOT_FOUND",
            )
        self._check_read_access(actor, receipt)
        return self._store.list_receipt_history(actor.company_id, receipt.case_id)
