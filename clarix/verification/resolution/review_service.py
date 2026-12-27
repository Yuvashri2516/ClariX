"""Human review and escalation workflow service.

Enforces auditable review outcomes and strictly forbids reviewers from silently
removing or overriding an explicit client rejection. Sends NO external emails/messages.
"""

from __future__ import annotations

from clarix.core.enums import ReviewOutcome, ReviewStatus
from clarix.core.exceptions import AuthorizationError, InvalidStateError, ResourceNotFoundError
from clarix.core.schemas import (
    AuditEventRecord,
    ReviewComment,
    ReviewCreateRequest,
    ReviewRecord,
    ReviewResolveRequest,
)
from clarix.integrations.database.base import EscalationHookProtocol, NoOpEscalationHook
from clarix.integrations.database.dev_store import DevSQLAlchemyStore
from clarix.security.authentication.context import ActorContext
from clarix.security.authorization import (
    Permission,
    has_permission,
    require_permission,
    require_same_company,
)
from clarix.utils import generate_id, utc_now

_OUTCOME_TO_STATUS: dict[ReviewOutcome, ReviewStatus] = {
    ReviewOutcome.APPROVED_FOR_REEVALUATION: ReviewStatus.APPROVED_FOR_REEVALUATION,
    ReviewOutcome.NEEDS_CLIENT_CONFIRMATION: ReviewStatus.NEEDS_CLIENT_CONFIRMATION,
    ReviewOutcome.REJECTED: ReviewStatus.REJECTED,
    ReviewOutcome.CLOSED: ReviewStatus.CLOSED,
}


class HumanReviewService:
    """Manages review creation, retrieval, escalation hooks, and auditable resolution."""

    def __init__(
        self,
        *,
        store: DevSQLAlchemyStore,
        escalation_hook: EscalationHookProtocol | None = None,
    ) -> None:
        self._store = store
        self._escalation_hook: EscalationHookProtocol = (
            escalation_hook if escalation_hook is not None else NoOpEscalationHook()
        )

    def _emit_audit(
        self,
        *,
        request_id: str,
        actor: ActorContext,
        review: ReviewRecord,
        event_type: str,
        details: dict,
    ) -> None:
        self._store.append_audit_event(
            AuditEventRecord(
                event_id=generate_id("evt"),
                correlation_id=request_id,
                company_id=actor.company_id,
                case_id=review.case_id,
                actor_id=actor.user_id,
                actor_role=actor.role.value,
                event_type=event_type,
                resource_type="review",
                resource_id=review.review_id,
                details=details,
                created_at=utc_now(),
            )
        )

    def create_review(
        self,
        *,
        actor: ActorContext,
        payload: ReviewCreateRequest,
        request_id: str,
    ) -> ReviewRecord:
        require_permission(actor, Permission.REVIEW_CREATE)
        now = utc_now()
        review = ReviewRecord(
            review_id=generate_id("rev"),
            company_id=actor.company_id,
            case_id=payload.case_id,
            decision_id=payload.decision_id,
            receipt_id=payload.receipt_id,
            status=ReviewStatus.PENDING,
            priority=payload.priority,
            requested_by=actor.user_id,
            assigned_to=payload.assigned_to,
            reason=payload.reason,
            comments=[
                ReviewComment(
                    comment_id=generate_id("cmt"),
                    author_id=actor.user_id,
                    author_role=actor.role.value,
                    body=payload.reason,
                    evidence_references=[],
                    created_at=now,
                )
            ],
            preserves_explicit_rejections=True,
            requires_reevaluation=True,
            created_at=now,
            updated_at=now,
        )
        self._store.save_review(review)
        self._escalation_hook.on_review_created(review)
        self._emit_audit(
            request_id=request_id,
            actor=actor,
            review=review,
            event_type="review.created",
            details={
                "priority": review.priority.value,
                "decision_id": review.decision_id,
                "receipt_id": review.receipt_id,
            },
        )
        return review

    def list_reviews(
        self,
        *,
        actor: ActorContext,
        status: ReviewStatus | None = None,
        case_id: str | None = None,
    ) -> list[ReviewRecord]:
        if has_permission(actor, Permission.REVIEW_READ_COMPANY):
            return self._store.list_reviews(
                actor.company_id,
                status=status,
                case_id=case_id,
            )
        require_permission(actor, Permission.REVIEW_READ_OWN)
        return self._store.list_reviews(
            actor.company_id,
            status=status,
            case_id=case_id,
            requested_by=actor.user_id,
        )

    def get_review(self, *, actor: ActorContext, review_id: str) -> ReviewRecord:
        review = self._store.get_review(actor.company_id, review_id)
        if review is None:
            raise ResourceNotFoundError(
                f"Review '{review_id}' was not found.",
                error_code="REVIEW_NOT_FOUND",
            )
        require_same_company(actor, review.company_id)
        if not has_permission(actor, Permission.REVIEW_READ_COMPANY):
            require_permission(actor, Permission.REVIEW_READ_OWN)
            if review.requested_by != actor.user_id:
                raise AuthorizationError(
                    "Clients may only view reviews they initiated.",
                    error_code="PERMISSION_DENIED",
                )
        return review

    def resolve_review(
        self,
        *,
        actor: ActorContext,
        review_id: str,
        payload: ReviewResolveRequest,
        request_id: str,
    ) -> ReviewRecord:
        require_permission(actor, Permission.REVIEW_RESOLVE)
        review = self._store.get_review(actor.company_id, review_id)
        if review is None:
            raise ResourceNotFoundError(
                f"Review '{review_id}' was not found.",
                error_code="REVIEW_NOT_FOUND",
            )
        require_same_company(actor, review.company_id)

        if review.status in {ReviewStatus.CLOSED, ReviewStatus.REJECTED}:
            raise InvalidStateError(
                f"Review is already finalized in status '{review.status.value}'.",
                error_code="REVIEW_ALREADY_RESOLVED",
            )

        now = utc_now()
        target_status = (
            ReviewStatus.NEEDS_CLIENT_CONFIRMATION
            if payload.request_client_confirmation
            else _OUTCOME_TO_STATUS[payload.outcome]
        )
        new_comment = ReviewComment(
            comment_id=generate_id("cmt"),
            author_id=actor.user_id,
            author_role=actor.role.value,
            body=payload.notes,
            evidence_references=list(payload.evidence_references),
            created_at=now,
        )
        combined_evidence = list(
            dict.fromkeys([*review.evidence_references, *payload.evidence_references])
        )
        # Note: Even on APPROVED_FOR_REEVALUATION, reviewers NEVER mutate explicit client
        # rejections or auto-issue approval tokens — re-evaluation through Decision Engine
        # and explicit client receipt confirmation remain mandatory.
        updated = review.model_copy(
            update={
                "status": target_status,
                "outcome": payload.outcome,
                "outcome_notes": payload.notes,
                "comments": [*review.comments, new_comment],
                "evidence_references": combined_evidence,
                "preserves_explicit_rejections": True,
                "requires_reevaluation": True,
                "updated_at": now,
                "resolved_at": now,
                "resolved_by": actor.user_id,
            }
        )
        self._store.save_review(updated)
        self._escalation_hook.on_review_resolved(updated)
        self._emit_audit(
            request_id=request_id,
            actor=actor,
            review=updated,
            event_type="review.resolved",
            details={
                "outcome": payload.outcome.value,
                "status": target_status.value,
                "evidence_count": len(combined_evidence),
                "preserves_explicit_rejections": True,
                "requires_reevaluation": True,
            },
        )
        return updated
