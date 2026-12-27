"""Customer Intent Receipt REST routes under /api/v1/receipts."""

from __future__ import annotations

from apiflask import APIBlueprint
from flask import current_app, g

from api.middleware.auth import require_auth
from clarix.core.schemas import (
    ReceiptCancelRequest,
    ReceiptConfirmRequest,
    ReceiptCorrectRequest,
    ReceiptCreateRequest,
    ReceiptHistoryResponse,
    ReceiptResponse,
)
from clarix.core.services import ClariXService

receipts_bp = APIBlueprint("receipts_v1", __name__, tag="Receipts")


def _get_service() -> ClariXService:
    return current_app.extensions["clarix_stage2_service"]


@receipts_bp.post("/receipts")
@receipts_bp.input(ReceiptCreateRequest, location="json")
@receipts_bp.output(ReceiptResponse, status_code=201)
@receipts_bp.doc(
    summary="Create a new Customer Intent Receipt version",
    tags=["Receipts"],
    security="BearerAuth",
    description=(
        "Creates a receipt in DRAFT or AWAITING_CONFIRMATION (never pre-confirmed). "
        "Derives company_id and role strictly from the authenticated session."
    ),
    responses={401: "Authentication required.", 403: "Permission denied.", 422: "Invalid payload."},
)
@require_auth
def create_receipt(json_data: ReceiptCreateRequest):
    return _get_service().create_receipt(g.actor, json_data, request_id=g.request_id)


@receipts_bp.get("/receipts/<receipt_id>")
@receipts_bp.output(ReceiptResponse, status_code=200)
@receipts_bp.doc(
    summary="Retrieve a Customer Intent Receipt",
    tags=["Receipts"],
    security="BearerAuth",
    responses={401: "Authentication required.", 403: "Forbidden.", 404: "Receipt not found."},
)
@require_auth
def get_receipt(receipt_id: str):
    return _get_service().get_receipt(g.actor, receipt_id, request_id=g.request_id)


@receipts_bp.post("/receipts/<receipt_id>/confirm")
@receipts_bp.input(ReceiptConfirmRequest, location="json")
@receipts_bp.output(ReceiptResponse, status_code=200)
@receipts_bp.doc(
    summary="Confirm an intent receipt (owning CLIENT only)",
    tags=["Receipts"],
    security="BearerAuth",
    description=(
        "Transitions the active receipt to CONFIRMED. Support agents, reviewers, and "
        "admins cannot impersonate the client or confirm on the client's behalf."
    ),
    responses={
        401: "Authentication required.",
        403: "Only the owning CLIENT may confirm.",
        409: "Receipt superseded, expired, cancelled, or concurrency conflict.",
    },
)
@require_auth
def confirm_receipt(receipt_id: str, json_data: ReceiptConfirmRequest):
    return _get_service().confirm_receipt(
        g.actor,
        receipt_id,
        json_data,
        request_id=g.request_id,
    )


@receipts_bp.post("/receipts/<receipt_id>/correct")
@receipts_bp.input(ReceiptCorrectRequest, location="json")
@receipts_bp.output(ReceiptResponse, status_code=201)
@receipts_bp.doc(
    summary="Submit a material client correction superseding the active receipt",
    tags=["Receipts"],
    security="BearerAuth",
    description=(
        "Atomically marks the prior receipt SUPERSEDED, invalidates all unused approvals "
        "tied to it, and creates the next version in AWAITING_CONFIRMATION."
    ),
    responses={
        401: "Authentication required.",
        403: "Only the owning CLIENT may correct.",
        409: "Receipt not active or concurrency conflict.",
    },
)
@require_auth
def correct_receipt(receipt_id: str, json_data: ReceiptCorrectRequest):
    return _get_service().correct_receipt(
        g.actor,
        receipt_id,
        json_data,
        request_id=g.request_id,
    )


@receipts_bp.post("/receipts/<receipt_id>/cancel")
@receipts_bp.input(ReceiptCancelRequest, location="json")
@receipts_bp.output(ReceiptResponse, status_code=200)
@receipts_bp.doc(
    summary="Cancel an intent receipt (owning CLIENT only)",
    tags=["Receipts"],
    security="BearerAuth",
    responses={401: "Authentication required.", 403: "Forbidden.", 409: "Invalid state."},
)
@require_auth
def cancel_receipt(receipt_id: str, json_data: ReceiptCancelRequest):
    return _get_service().cancel_receipt(
        g.actor,
        receipt_id,
        json_data,
        request_id=g.request_id,
    )


@receipts_bp.get("/receipts/<receipt_id>/history")
@receipts_bp.output(ReceiptHistoryResponse, status_code=200)
@receipts_bp.doc(
    summary="Retrieve full version history for the receipt's case",
    tags=["Receipts"],
    security="BearerAuth",
    responses={401: "Authentication required.", 403: "Forbidden.", 404: "Receipt not found."},
)
@require_auth
def receipt_history(receipt_id: str):
    return _get_service().get_receipt_history(g.actor, receipt_id, request_id=g.request_id)
