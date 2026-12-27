"""Decision verification and immutable snapshot routes under /api/v1/decisions."""

from __future__ import annotations

from apiflask import APIBlueprint
from flask import current_app, g

from api.middleware.auth import require_auth
from clarix.core.schemas import (
    DecisionSnapshotResponse,
    DecisionVerifyRequest,
    Stage2DecisionResponse,
)
from clarix.core.services import ClariXService

decisions_bp = APIBlueprint("decisions_v1", __name__, tag="Decisions")


def _get_service() -> ClariXService:
    return current_app.extensions["clarix_stage2_service"]


@decisions_bp.post("/decisions/verify")
@decisions_bp.input(DecisionVerifyRequest, location="json")
@decisions_bp.output(Stage2DecisionResponse, status_code=200)
@decisions_bp.doc(
    summary="Verify a proposed action against confirmed intent and company policy",
    tags=["Decisions"],
    security="BearerAuth",
    description=(
        "Evaluates deterministically with precedence BLOCK > REVIEW > CLARIFY > APPROVE, "
        "captures an append-only DecisionSnapshot for future Replay/Report/What-If, and "
        "never executes any real action."
    ),
    responses={
        401: "Authentication required.",
        403: "Permission denied.",
        422: "Validation failed.",
    },
)
@require_auth
def verify_decision(json_data: DecisionVerifyRequest):
    return _get_service().verify_decision(g.actor, json_data, request_id=g.request_id)


@decisions_bp.get("/decisions/<decision_id>")
@decisions_bp.output(Stage2DecisionResponse, status_code=200)
@decisions_bp.doc(
    summary="Retrieve a previously evaluated decision",
    tags=["Decisions"],
    security="BearerAuth",
    responses={401: "Authentication required.", 403: "Forbidden.", 404: "Decision not found."},
)
@require_auth
def get_decision(decision_id: str):
    return _get_service().get_decision(g.actor, decision_id)


@decisions_bp.get("/decisions/<decision_id>/snapshot")
@decisions_bp.output(DecisionSnapshotResponse, status_code=200)
@decisions_bp.doc(
    summary="Retrieve the immutable DecisionSnapshot captured for this decision",
    tags=["Decisions"],
    security="BearerAuth",
    responses={401: "Authentication required.", 403: "Forbidden.", 404: "Snapshot not found."},
)
@require_auth
def get_decision_snapshot(decision_id: str):
    return _get_service().get_decision_snapshot(g.actor, decision_id, request_id=g.request_id)
