"""Secure Action Authorization Gateway using ItsDangerous signed single-use tokens.

Stage 2 binds approvals strictly to the isolated local simulator audience
(``clarix-local-simulator``). Real external company execution is disabled.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta
from typing import Any

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from clarix.core.enums import ApprovalStatus, DecisionOutcome, ReceiptStatus
from clarix.core.exceptions import (
    ApprovalError,
    ApprovalTokenError,
    AuthorizationError,
    ConflictError,
    PolicyConfigurationError,
    ResourceNotFoundError,
)
from clarix.core.policies import PolicyRegistry
from clarix.core.schemas import (
    ApprovalRecord,
    AuditEventRecord,
    ProposedAction,
    Stage2DecisionResponse,
)
from clarix.integrations.database.dev_store import DevSQLAlchemyStore
from clarix.security.authentication.context import ActorContext
from clarix.security.authorization import Permission, require_permission, require_same_company
from clarix.utils import generate_id, utc_now

SIMULATOR_AUDIENCE = "clarix-local-simulator"
_TOKEN_SALT = "clarix.approval.token.v1"


def canonical_action_params_hash(action: ProposedAction) -> str:
    """Compute a deterministic SHA-256 hash over normalized execution parameters."""
    canonical = {
        "action_type": action.action_type.value,
        "target_service": action.target_service.strip().lower(),
        "project_id": action.project_id.strip().upper() if action.project_id else None,
        "build_version": action.build_version.strip() if action.build_version else None,
        "environment": action.environment.value,
        "scope": sorted({s.strip().lower() for s in action.scope if s.strip()}),
        "access_level": action.access_level.strip().lower() if action.access_level else None,
        "scheduled_time": action.scheduled_time.strip() if action.scheduled_time else None,
        "parameters": action.parameters,
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _token_fingerprint(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()[:32]


class AuthorizationGateway:
    """Issues, validates, revokes, and atomically consumes simulator-only signed approvals."""

    def __init__(
        self,
        *,
        store: DevSQLAlchemyStore,
        policy_registry: PolicyRegistry,
        signing_secret: str,
        default_ttl_seconds: int = 300,
    ) -> None:
        if not signing_secret or not signing_secret.strip():
            raise PolicyConfigurationError(
                "Approval signing secret must be configured via environment variables.",
                error_code="MISSING_SIGNING_SECRET",
            )
        self._store = store
        self._policy_registry = policy_registry
        self._serializer = URLSafeTimedSerializer(signing_secret, salt=_TOKEN_SALT)
        self._default_ttl_seconds = max(10, min(default_ttl_seconds, 3600))

    def _emit_audit(
        self,
        *,
        request_id: str,
        actor: ActorContext | None,
        company_id: str,
        case_id: str,
        event_type: str,
        approval_id: str,
        details: dict[str, Any],
    ) -> None:
        # Never pass raw approval tokens into audit details.
        self._store.append_audit_event(
            AuditEventRecord(
                event_id=generate_id("evt"),
                correlation_id=request_id,
                company_id=company_id,
                case_id=case_id,
                actor_id=actor.user_id if actor else None,
                actor_role=actor.role.value if actor else None,
                event_type=event_type,
                resource_type="approval",
                resource_id=approval_id,
                details=details,
                created_at=utc_now(),
            )
        )

    def issue_approval(
        self,
        *,
        actor: ActorContext,
        decision_id: str,
        ttl_seconds: int | None = None,
        intended_audience: str = SIMULATOR_AUDIENCE,
        request_id: str,
    ) -> tuple[ApprovalRecord, str]:
        """Issue a short-lived signed single-use simulator token for an APPROVED decision."""
        require_permission(actor, Permission.APPROVAL_CREATE)

        if intended_audience != SIMULATOR_AUDIENCE:
            raise ApprovalError(
                "Stage 2 approvals are restricted to the 'clarix-local-simulator' audience; "
                "live company execution is disabled.",
                error_code="APPROVAL_AUDIENCE_FORBIDDEN",
                status_code=403,
            )

        decision: Stage2DecisionResponse | None = self._store.get_decision(
            actor.company_id, decision_id
        )
        if decision is None:
            raise ResourceNotFoundError(
                f"Decision '{decision_id}' was not found for your company.",
                error_code="DECISION_NOT_FOUND",
            )
        require_same_company(actor, decision.company_id)

        # Never issue approvals for BLOCK, CLARIFY, or REVIEW.
        if decision.decision != DecisionOutcome.APPROVE:
            raise ApprovalError(
                f"Cannot issue approval for decision outcome '{decision.decision.value}'. "
                "Only verified APPROVE decisions qualify.",
                error_code="DECISION_NOT_APPROVABLE",
                status_code=409,
            )
        if decision.requires_human_review or decision.requires_confirmation:
            raise ApprovalError(
                "Decision still requires confirmation or human review before approval.",
                error_code="DECISION_PENDING_PREREQUISITE",
                status_code=409,
            )

        # Re-validate current policy version and role permission against company policy.
        policy, _ = self._policy_registry.get_policy(actor.company_id)
        if actor.role not in policy.required_approval_roles:
            raise AuthorizationError(
                f"Role '{actor.role.value}' is not permitted to request approvals under "
                f"policy '{policy.policy_version}'.",
                error_code="POLICY_ROLE_DENIED",
            )
        if decision.policy_version != policy.policy_version:
            raise ApprovalError(
                "Company policy version has changed since decision evaluation; re-verify first.",
                error_code="POLICY_VERSION_CHANGED",
                status_code=409,
            )

        # Re-validate active receipt state, version, confirmation, and expiry.
        active_receipt = self._store.get_active_receipt_record(actor.company_id, decision.case_id)
        now = utc_now()
        if (
            active_receipt is None
            or active_receipt.receipt_id != decision.receipt_id
            or active_receipt.receipt_version != decision.receipt_version
        ):
            raise ApprovalError(
                "The decision references an outdated or superseded receipt; re-verify against "
                "the current confirmed receipt.",
                error_code="OUTDATED_RECEIPT_VERSION",
                status_code=409,
            )
        if active_receipt.confirmation_status != ReceiptStatus.CONFIRMED:
            raise ApprovalError(
                "Active intent receipt is not confirmed by the client.",
                error_code="MISSING_CLIENT_CONFIRMATION",
                status_code=409,
            )
        if active_receipt.expires_at is not None and active_receipt.expires_at <= now:
            raise ApprovalError(
                "Active intent receipt has expired; obtain a refreshed confirmation.",
                error_code="RECEIPT_EXPIRED",
                status_code=409,
            )

        max_ttl = min(self._default_ttl_seconds, policy.approval_ttl_seconds)
        effective_ttl = min(ttl_seconds or max_ttl, max_ttl)
        expires_at = now + timedelta(seconds=effective_ttl)
        approval_id = generate_id("appr")
        params_hash = canonical_action_params_hash(decision.proposed_action)

        # Non-confidential claims only (no client quotes, emails, passwords, or text).
        claims = {
            "aid": approval_id,
            "cid": actor.company_id,
            "case": decision.case_id,
            "did": decision.decision_id,
            "rid": active_receipt.receipt_id,
            "rver": active_receipt.receipt_version,
            "pver": policy.policy_version,
            "phash": params_hash,
            "aud": SIMULATOR_AUDIENCE,
            "act": actor.user_id,
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
            "mode": "simulation",
        }
        raw_token = self._serializer.dumps(claims)
        record = ApprovalRecord(
            approval_id=approval_id,
            decision_id=decision.decision_id,
            company_id=actor.company_id,
            case_id=decision.case_id,
            receipt_id=active_receipt.receipt_id,
            receipt_version=active_receipt.receipt_version,
            action_type=decision.proposed_action.action_type,
            target_service=decision.proposed_action.target_service,
            params_hash=params_hash,
            authorized_actor_id=actor.user_id,
            policy_version=policy.policy_version,
            audience=SIMULATOR_AUDIENCE,
            status=ApprovalStatus.APPROVED,
            single_use=True,
            token_fingerprint=_token_fingerprint(raw_token),
            issued_at=now,
            expires_at=expires_at,
        )
        self._store.save_approval(record)
        self._emit_audit(
            request_id=request_id,
            actor=actor,
            company_id=actor.company_id,
            case_id=decision.case_id,
            event_type="approval.issued_simulated",
            approval_id=approval_id,
            details={
                "decision_id": decision.decision_id,
                "receipt_id": active_receipt.receipt_id,
                "receipt_version": active_receipt.receipt_version,
                "policy_version": policy.policy_version,
                "audience": SIMULATOR_AUDIENCE,
                "expires_at": expires_at.isoformat(),
                "token_fingerprint": record.token_fingerprint,
            },
        )
        return record, raw_token

    def get_approval(self, *, actor: ActorContext, approval_id: str) -> ApprovalRecord:
        require_permission(actor, Permission.APPROVAL_READ_COMPANY)
        record = self._store.get_approval(actor.company_id, approval_id)
        if record is None:
            raise ResourceNotFoundError(
                f"Approval '{approval_id}' was not found.",
                error_code="APPROVAL_NOT_FOUND",
            )
        require_same_company(actor, record.company_id)
        if record.status == ApprovalStatus.APPROVED and record.expires_at <= utc_now():
            self._store.mark_approval_expired(actor.company_id, approval_id)
            record = record.model_copy(update={"status": ApprovalStatus.EXPIRED})
        return record

    def revoke_approval(
        self,
        *,
        actor: ActorContext,
        approval_id: str,
        reason: str,
        request_id: str,
    ) -> ApprovalRecord:
        require_permission(actor, Permission.APPROVAL_REVOKE)
        now = utc_now()
        updated = self._store.revoke_approval(
            company_id=actor.company_id,
            approval_id=approval_id,
            revoked_by=actor.user_id,
            revocation_reason=reason,
            revoked_at=now,
        )
        if updated is None:
            raise ResourceNotFoundError(
                f"Approval '{approval_id}' was not found.",
                error_code="APPROVAL_NOT_FOUND",
            )
        self._emit_audit(
            request_id=request_id,
            actor=actor,
            company_id=actor.company_id,
            case_id=updated.case_id,
            event_type="approval.revoked",
            approval_id=approval_id,
            details={"reason": reason},
        )
        return updated

    def verify_token_for_execution(
        self,
        *,
        actor: ActorContext,
        approval_id: str,
        raw_token: str,
        case_id: str,
        proposed_action: ProposedAction,
        expected_audience: str,
        now: datetime | None = None,
    ) -> ApprovalRecord:
        """Strictly validate signature, TTL, tenant, audience, receipt, policy, and params."""
        current = now or utc_now()

        if expected_audience != SIMULATOR_AUDIENCE:
            raise ApprovalError(
                "Only 'clarix-local-simulator' audience is permitted in Stage 2.",
                error_code="APPROVAL_AUDIENCE_MISMATCH",
                status_code=403,
            )

        record = self._store.get_approval(actor.company_id, approval_id)
        if record is None:
            raise ApprovalError(
                "Approval record was not found for your company.",
                error_code="APPROVAL_NOT_FOUND",
                status_code=404,
            )

        max_age = max(1, int((record.expires_at - record.issued_at).total_seconds()))
        try:
            claims = self._serializer.loads(raw_token, max_age=max_age)
        except SignatureExpired as exc:
            self._store.mark_approval_expired(actor.company_id, approval_id)
            raise ApprovalTokenError(
                "Approval token has expired.",
                error_code="APPROVAL_EXPIRED",
                status_code=403,
            ) from exc
        except BadSignature as exc:
            raise ApprovalTokenError(
                "Approval token signature is invalid.",
                error_code="APPROVAL_SIGNATURE_INVALID",
                status_code=401,
            ) from exc

        if not hmac.compare_digest(_token_fingerprint(raw_token), record.token_fingerprint):
            raise ApprovalTokenError(
                "Approval token does not match the recorded approval identifier.",
                error_code="APPROVAL_TOKEN_MISMATCH",
                status_code=403,
            )

        if claims.get("aid") != approval_id or claims.get("cid") != actor.company_id:
            raise ApprovalError(
                "Approval token tenant or identifier mismatch.",
                error_code="CROSS_TENANT_ACCESS_DENIED",
                status_code=403,
            )
        if claims.get("aud") != expected_audience or record.audience != expected_audience:
            raise ApprovalError(
                "Approval token audience does not match target simulator.",
                error_code="APPROVAL_AUDIENCE_MISMATCH",
                status_code=403,
            )
        if claims.get("case") != case_id or record.case_id != case_id:
            raise ApprovalError(
                "Approval token is not valid for the requested case.",
                error_code="APPROVAL_CASE_MISMATCH",
                status_code=403,
            )

        if record.status == ApprovalStatus.CONSUMED:
            raise ConflictError(
                "Approval token is single-use and has already been consumed.",
                error_code="APPROVAL_ALREADY_CONSUMED",
            )
        if record.status == ApprovalStatus.REVOKED:
            raise ApprovalError(
                "Approval has been revoked and cannot be used.",
                error_code="APPROVAL_REVOKED",
                status_code=403,
            )
        if record.status == ApprovalStatus.INVALIDATED:
            raise ApprovalError(
                "Approval was invalidated because the client intent receipt changed.",
                error_code="APPROVAL_INVALIDATED",
                status_code=409,
            )
        if record.status == ApprovalStatus.EXPIRED or record.expires_at <= current:
            self._store.mark_approval_expired(actor.company_id, approval_id)
            raise ApprovalError(
                "Approval has expired.",
                error_code="APPROVAL_EXPIRED",
                status_code=403,
            )
        if record.status != ApprovalStatus.APPROVED:
            raise ApprovalError(
                f"Approval is not usable in status '{record.status.value}'.",
                error_code="APPROVAL_INVALID_STATE",
                status_code=409,
            )

        # Verify exact normalized action parameters match signed hash.
        actual_hash = canonical_action_params_hash(proposed_action)
        if not hmac.compare_digest(actual_hash, record.params_hash) or not hmac.compare_digest(
            actual_hash, str(claims.get("phash", ""))
        ):
            raise ApprovalError(
                "Proposed execution parameters do not match the signed approval.",
                error_code="APPROVAL_PARAMS_MISMATCH",
                status_code=403,
            )

        # Re-validate active receipt version & confirmation at execution time.
        active_receipt = self._store.get_active_receipt_record(actor.company_id, case_id)
        if (
            active_receipt is None
            or active_receipt.receipt_id != record.receipt_id
            or active_receipt.receipt_version != record.receipt_version
            or active_receipt.confirmation_status != ReceiptStatus.CONFIRMED
        ):
            raise ApprovalError(
                "Approval is invalid because the client intent receipt has changed or is "
                "no longer confirmed.",
                error_code="APPROVAL_INVALIDATED",
                status_code=409,
            )
        if active_receipt.expires_at is not None and active_receipt.expires_at <= current:
            raise ApprovalError(
                "Associated intent receipt has expired.",
                error_code="RECEIPT_EXPIRED",
                status_code=409,
            )

        # Re-validate policy version at execution time.
        policy, _ = self._policy_registry.get_policy(actor.company_id)
        if policy.policy_version != record.policy_version:
            raise ApprovalError(
                "Company policy version changed after approval issuance; re-evaluation required.",
                error_code="POLICY_VERSION_CHANGED",
                status_code=409,
            )

        return record
