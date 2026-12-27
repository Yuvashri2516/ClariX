"""API v1 metadata routes (GET /api/v1/health and GET /api/v1/version)."""

from __future__ import annotations

from apiflask import APIBlueprint
from flask import current_app, g

from clarix.core.schemas import HealthResponse, VersionResponse
from clarix.core.services import ClariXPreviewService

meta_bp = APIBlueprint("meta_v1", __name__, tag="Meta")


def _get_service() -> ClariXPreviewService:
    return current_app.extensions["clarix_service"]


@meta_bp.get("/health")
@meta_bp.output(HealthResponse, status_code=200, description="Service health and runtime checks.")
@meta_bp.doc(summary="Get service health status", tags=["Meta"])
def health_check():
    """Return actual application health, policy status, and adapter readiness metadata."""
    return _get_service().get_health(request_id=g.request_id)


@meta_bp.get("/version")
@meta_bp.output(
    VersionResponse, status_code=200, description="Application and API version metadata."
)
@meta_bp.doc(summary="Get application version metadata", tags=["Meta"])
def version_info():
    """Return application name, package version, API version, and environment."""
    return _get_service().get_version(request_id=g.request_id)
