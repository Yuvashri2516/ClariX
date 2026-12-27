"""Isolated Stage 1 demonstration endpoints (development and testing environments only)."""

from __future__ import annotations

from apiflask import APIBlueprint
from flask import current_app, g

from clarix.core.schemas import (
    DecisionPreviewRequest,
    DecisionPreviewResponse,
    DemoCasesResponse,
)
from clarix.core.services import ClariXPreviewService

demo_bp = APIBlueprint("demo_v1", __name__, tag="Demo")


def _get_service() -> ClariXPreviewService:
    return current_app.extensions["clarix_service"]


@demo_bp.get("/demo/cases")
@demo_bp.output(
    DemoCasesResponse,
    status_code=200,
    description="Server-side mock IT service cases for Stage 1 demonstration.",
)
@demo_bp.doc(summary="List sample IT service demo cases", tags=["Demo"])
def list_demo_cases():
    """Return clearly labelled sample IT service cases backed by server-side fixtures."""
    return _get_service().list_demo_cases(request_id=g.request_id)


@demo_bp.post("/demo/decision-preview")
@demo_bp.input(DecisionPreviewRequest, location="json")
@demo_bp.output(
    DecisionPreviewResponse,
    status_code=200,
    description="Non-executing deterministic decision preview (mode=demo, executable=false).",
)
@demo_bp.doc(
    summary="Preview a deterministic demo decision",
    tags=["Demo"],
    description=(
        "Evaluates a proposed action against trusted server-side demo intent and receipt "
        "fixtures using deterministic policy rules. Never issues authorization tokens, "
        "executes company actions, invokes a trained AI model, or marks real cases resolved."
    ),
    responses={
        400: "Malformed JSON request body.",
        404: "Unknown demo case_id.",
        413: "Request body exceeds maximum size limit.",
        422: "Pydantic request validation failed.",
    },
)
def decision_preview(json_data: DecisionPreviewRequest):
    """Validate and preview a deterministic decision against server-side demo fixtures."""
    return _get_service().preview_decision(json_data, request_id=g.request_id)
