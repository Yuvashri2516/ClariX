"""Read-only company policy and audit event inspection routes."""

from __future__ import annotations

from apiflask import APIBlueprint
from flask import current_app, g, request

from api.middleware.auth import require_auth
from clarix.core.schemas import AuditEventListResponse
from clarix.core.services import ClariXService

policies_bp = APIBlueprint("policies_v1", __name__, tag="Policies")
audit_bp = APIBlueprint("audit_v1", __name__, tag="Audit")


def _get_service() -> ClariXService:
    return current_app.extensions["clarix_stage2_service"]


@policies_bp.get("/policies/active")
@policies_bp.doc(
    summary="Inspect active policy rules for the caller's company (Company Admin)",
    tags=["Policies"],
    security="BearerAuth",
    responses={401: "Authentication required.", 403: "Company Admin permission required."},
)
@require_auth
def get_active_policy():
    return _get_service().get_active_company_policy(g.actor, request_id=g.request_id)


@audit_bp.get("/audit/events")
@audit_bp.output(AuditEventListResponse, status_code=200)
@audit_bp.doc(
    summary="List append-only company audit events (Company Admin)",
    tags=["Audit"],
    security="BearerAuth",
    responses={401: "Authentication required.", 403: "Company Admin permission required."},
)
@require_auth
def list_audit_events():
    case_id = (request.args.get("case_id") or "").strip() or None
    event_type = (request.args.get("event_type") or "").strip() or None
    raw_limit = request.args.get("limit", "100")
    try:
        limit = int(raw_limit)
    except ValueError:
        limit = 100
    return _get_service().list_audit_events(
        g.actor,
        case_id=case_id,
        event_type=event_type,
        limit=limit,
        request_id=g.request_id,
    )
