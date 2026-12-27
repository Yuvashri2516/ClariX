"""Secure Action Authorization routes under /api/v1/approvals (simulator-only)."""

from __future__ import annotations

from apiflask import APIBlueprint
from flask import current_app, g

from api.middleware.auth import require_auth
from clarix.core.schemas import (
    ApprovalCreateRequest,
    ApprovalDetailResponse,
    ApprovalIssueResponse,
    ApprovalRevokeRequest,
)
from clarix.core.services import ClariXService

approvals_bp = APIBlueprint("approvals_v1", __name__, tag="Approvals")


def _get_service() -> ClariXService:
    return current_app.extensions["clarix_stage2_service"]


@approvals_bp.post("/approvals")
@approvals_bp.input(ApprovalCreateRequest, location="json")
@approvals_bp.output(ApprovalIssueResponse, status_code=201)
@approvals_bp.doc(
    summary="Issue a short-lived signed single-use simulator approval token",
    tags=["Approvals"],
    security="BearerAuth",
    description=(
        "Issues an ItsDangerous signed token ONLY for verified APPROVE decisions bound to "
        "the current confirmed receipt, policy version, normalized action parameters, and "
        "the 'clarix-local-simulator' audience. Live execution tokens are disabled."
    ),
    responses={
        401: "Authentication required.",
        403: "Role/policy/audience forbidden.",
        404: "Decision not found.",
        409: "Decision not approvable or receipt/policy changed.",
    },
)
@require_auth
def issue_approval(json_data: ApprovalCreateRequest):
    return _get_service().issue_approval(g.actor, json_data, request_id=g.request_id)


@approvals_bp.get("/approvals/<approval_id>")
@approvals_bp.output(ApprovalDetailResponse, status_code=200)
@approvals_bp.doc(
    summary="Inspect non-secret approval metadata (never exposes the raw token)",
    tags=["Approvals"],
    security="BearerAuth",
    responses={401: "Authentication required.", 403: "Forbidden.", 404: "Approval not found."},
)
@require_auth
def get_approval(approval_id: str):
    return _get_service().get_approval(g.actor, approval_id, request_id=g.request_id)


@approvals_bp.post("/approvals/<approval_id>/revoke")
@approvals_bp.input(ApprovalRevokeRequest, location="json")
@approvals_bp.output(ApprovalDetailResponse, status_code=200)
@approvals_bp.doc(
    summary="Revoke an unused approval immediately",
    tags=["Approvals"],
    security="BearerAuth",
    responses={
        401: "Authentication required.",
        403: "Forbidden.",
        404: "Approval not found.",
        409: "Already consumed.",
    },
)
@require_auth
def revoke_approval(approval_id: str, json_data: ApprovalRevokeRequest):
    return _get_service().revoke_approval(
        g.actor,
        approval_id,
        json_data,
        request_id=g.request_id,
    )
