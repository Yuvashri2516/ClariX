"""Isolated local simulator execution route (live execution stays disabled)."""

from __future__ import annotations

from apiflask import APIBlueprint
from flask import current_app, g, request

from api.middleware.auth import require_auth
from clarix.core.schemas import SandboxExecuteRequest, SandboxExecuteResponse
from clarix.core.services import ClariXService

sandbox_bp = APIBlueprint("sandbox_v1", __name__, tag="Sandbox")


def _get_service() -> ClariXService:
    return current_app.extensions["clarix_stage2_service"]


@sandbox_bp.post("/sandbox/actions/execute")
@sandbox_bp.input(SandboxExecuteRequest, location="json")
@sandbox_bp.output(SandboxExecuteResponse, status_code=200)
@sandbox_bp.doc(
    summary="Execute an approved action inside the isolated local simulator",
    tags=["Sandbox"],
    security="BearerAuth",
    description=(
        "Requires an `Idempotency-Key` header and a valid unused simulator-only signed "
        "approval token. Guarantees local atomic single-use consumption and duplicate "
        "prevention. Never contacts any real external company system."
    ),
    responses={
        400: "Missing or invalid Idempotency-Key.",
        401: "Invalid session or approval token signature.",
        403: "Permission, audience, tenant, expiration, revocation, or parameter mismatch.",
        409: "Idempotency-Key conflict, invalidated approval, or already consumed.",
    },
)
@require_auth
def execute_sandbox_action(json_data: SandboxExecuteRequest):
    idempotency_key = request.headers.get("Idempotency-Key")
    return _get_service().execute_sandbox_action(
        g.actor,
        json_data,
        idempotency_key=idempotency_key,
        request_id=g.request_id,
    )
