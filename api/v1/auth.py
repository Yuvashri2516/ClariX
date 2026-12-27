"""Authentication and RBAC permission routes under /api/v1/auth."""

from __future__ import annotations

from apiflask import APIBlueprint
from flask import current_app, g, make_response, request

from api.middleware.auth import require_auth
from clarix.core.schemas import (
    AuthMeResponse,
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    PermissionMatrixResponse,
)
from clarix.core.services import ClariXService

auth_bp = APIBlueprint("auth_v1", __name__, tag="Auth")


def _get_service() -> ClariXService:
    return current_app.extensions["clarix_stage2_service"]


@auth_bp.post("/auth/login")
@auth_bp.input(LoginRequest, location="json")
@auth_bp.output(
    LoginResponse,
    status_code=200,
    description="Authenticated session response with opaque bearer token.",
)
@auth_bp.doc(
    summary="Sign in and create a server-side session",
    tags=["Auth"],
    description=(
        "Verifies email and password using scrypt and returns a short-lived opaque "
        "session token. Optionally sets an HttpOnly cookie plus CSRF token when "
        "`use_cookie: true`. Rate-limited against repeated failed attempts."
    ),
    responses={401: "Invalid credentials.", 429: "Login rate limit exceeded."},
)
def login(json_data: LoginRequest):
    client_ip = request.remote_addr or "127.0.0.1"
    payload, _raw_csrf = _get_service().login(
        json_data,
        client_ip=client_ip,
        request_id=g.request_id,
    )
    response = make_response(payload.model_dump(mode="json"), 200)
    response.headers["Content-Type"] = "application/json"
    if json_data.use_cookie:
        cookie_name = str(current_app.config.get("SESSION_COOKIE_NAME", "clarix_session"))
        secure_flag = bool(current_app.config.get("SESSION_COOKIE_SECURE", True))
        samesite = str(current_app.config.get("SESSION_COOKIE_SAMESITE", "Lax"))
        max_age = int(current_app.config.get("SESSION_TTL_SECONDS", 3600))
        response.set_cookie(
            cookie_name,
            value=payload.access_token,
            httponly=True,
            secure=secure_flag,
            samesite=samesite,
            max_age=max_age,
            path="/",
        )
    return response


@auth_bp.post("/auth/logout")
@auth_bp.output(LogoutResponse, status_code=200)
@auth_bp.doc(
    summary="Sign out and invalidate the active session",
    tags=["Auth"],
    security="BearerAuth",
    responses={401: "Missing, invalid, expired, or revoked session."},
)
@require_auth
def logout():
    result = _get_service().logout(g.actor, request_id=g.request_id)
    response = make_response(result.model_dump(mode="json"), 200)
    response.headers["Content-Type"] = "application/json"
    cookie_name = str(current_app.config.get("SESSION_COOKIE_NAME", "clarix_session"))
    if cookie_name in request.cookies:
        response.delete_cookie(cookie_name, path="/")
    return response


@auth_bp.get("/auth/me")
@auth_bp.output(AuthMeResponse, status_code=200)
@auth_bp.doc(
    summary="Return the authenticated caller profile and permissions",
    tags=["Auth"],
    security="BearerAuth",
    responses={401: "Missing, invalid, expired, or revoked session."},
)
@require_auth
def auth_me():
    return _get_service().get_me(
        g.actor,
        g.auth_user,
        g.auth_expires_at,
        request_id=g.request_id,
    )


@auth_bp.get("/auth/permissions")
@auth_bp.output(PermissionMatrixResponse, status_code=200)
@auth_bp.doc(
    summary="Inspect role permission matrix and separation-of-duties invariants",
    tags=["Auth"],
    security="BearerAuth",
    responses={401: "Authentication required."},
)
@require_auth
def auth_permissions():
    return _get_service().get_permission_matrix(g.actor, request_id=g.request_id)
