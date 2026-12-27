"""Human review and escalation routes under /api/v1/reviews."""

from __future__ import annotations

from apiflask import APIBlueprint
from flask import current_app, g, request

from api.middleware.auth import require_auth
from clarix.core.enums import ReviewStatus
from clarix.core.exceptions import BadRequestError
from clarix.core.schemas import (
    ReviewCreateRequest,
    ReviewListResponse,
    ReviewResolveRequest,
    ReviewResponse,
)
from clarix.core.services import ClariXService

reviews_bp = APIBlueprint("reviews_v1", __name__, tag="Reviews")


def _get_service() -> ClariXService:
    return current_app.extensions["clarix_stage2_service"]


@reviews_bp.post("/reviews")
@reviews_bp.input(ReviewCreateRequest, location="json")
@reviews_bp.output(ReviewResponse, status_code=201)
@reviews_bp.doc(
    summary="Create a human review or escalation request",
    tags=["Reviews"],
    security="BearerAuth",
    responses={401: "Authentication required.", 403: "Permission denied."},
)
@require_auth
def create_review(json_data: ReviewCreateRequest):
    return _get_service().create_review(g.actor, json_data, request_id=g.request_id)


@reviews_bp.get("/reviews")
@reviews_bp.output(ReviewListResponse, status_code=200)
@reviews_bp.doc(
    summary="List authorized human review records",
    tags=["Reviews"],
    security="BearerAuth",
    description="Supports optional query filters `status` and `case_id`.",
    responses={401: "Authentication required.", 403: "Permission denied."},
)
@require_auth
def list_reviews():
    raw_status = (request.args.get("status") or "").strip()
    status_filter: ReviewStatus | None = None
    if raw_status:
        try:
            status_filter = ReviewStatus(raw_status.upper())
        except ValueError as exc:
            raise BadRequestError(
                f"Unsupported review status filter '{raw_status}'.",
                error_code="INVALID_STATUS_FILTER",
            ) from exc
    case_id = (request.args.get("case_id") or "").strip() or None
    return _get_service().list_reviews(
        g.actor,
        status=status_filter,
        case_id=case_id,
        request_id=g.request_id,
    )


@reviews_bp.get("/reviews/<review_id>")
@reviews_bp.output(ReviewResponse, status_code=200)
@reviews_bp.doc(
    summary="Retrieve a human review record",
    tags=["Reviews"],
    security="BearerAuth",
    responses={401: "Authentication required.", 403: "Forbidden.", 404: "Review not found."},
)
@require_auth
def get_review(review_id: str):
    return _get_service().get_review(g.actor, review_id, request_id=g.request_id)


@reviews_bp.post("/reviews/<review_id>/resolve")
@reviews_bp.input(ReviewResolveRequest, location="json")
@reviews_bp.output(ReviewResponse, status_code=200)
@reviews_bp.doc(
    summary="Record an auditable review outcome (REVIEWER role only)",
    tags=["Reviews"],
    security="BearerAuth",
    description=(
        "Reviewers may resolve ambiguity with recorded evidence or request client confirmation. "
        "Explicit client rejections are always preserved; re-evaluation remains mandatory."
    ),
    responses={
        401: "Authentication required.",
        403: "Only REVIEWER may resolve reviews.",
        404: "Review not found.",
        409: "Review already finalized.",
    },
)
@require_auth
def resolve_review(review_id: str, json_data: ReviewResolveRequest):
    return _get_service().resolve_review(
        g.actor,
        review_id,
        json_data,
        request_id=g.request_id,
    )
