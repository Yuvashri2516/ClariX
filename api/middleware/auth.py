"""Authentication decorators deriving ActorContext strictly from server-side sessions."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import current_app, g, request

from clarix.core.exceptions import AuthenticationError
from clarix.core.services import ClariXService
from clarix.security.authorization import Permission, require_permission

_STATE_CHANGING_METHODS: frozenset[str] = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _get_stage2_service() -> ClariXService:
    return current_app.extensions["clarix_stage2_service"]


def extract_session_credentials() -> tuple[str | None, str, str | None]:
    """Return ``(raw_token, auth_method, csrf_token)`` from Authorization header or cookie."""
    auth_header = (request.headers.get("Authorization") or "").strip()
    if auth_header:
        parts = auth_header.split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise AuthenticationError(
                "Authorization header must use the 'Bearer <token>' scheme.",
                error_code="INVALID_AUTH_HEADER",
            )
        return parts[1].strip(), "bearer", None

    cookie_name = str(current_app.config.get("SESSION_COOKIE_NAME", "clarix_session"))
    cookie_token = request.cookies.get(cookie_name)
    if cookie_token:
        csrf_token = request.headers.get("X-CSRF-Token")
        return cookie_token.strip(), "cookie", csrf_token

    return None, "bearer", None


def authenticate_current_request(*, require_csrf_on_mutation: bool = True):
    """Resolve and attach ``g.actor``, ``g.auth_user``, and ``g.auth_expires_at``."""
    raw_token, auth_method, csrf_token = extract_session_credentials()
    require_csrf = (
        require_csrf_on_mutation
        and auth_method == "cookie"
        and request.method in _STATE_CHANGING_METHODS
    )
    actor, user, expires_at = _get_stage2_service().auth.resolve_session(
        raw_token,
        auth_method=auth_method,
        csrf_token=csrf_token,
        require_csrf=require_csrf,
    )
    g.actor = actor
    g.auth_user = user
    g.auth_expires_at = expires_at
    return actor


def require_auth(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Require a valid, non-expired, non-revoked server-side session."""

    @wraps(fn)
    def _wrapped(*args: Any, **kwargs: Any) -> Any:
        authenticate_current_request()
        return fn(*args, **kwargs)

    return _wrapped


def require_perm(permission: Permission) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Require valid authentication AND a specific RBAC permission."""

    def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(fn)
        def _wrapped(*args: Any, **kwargs: Any) -> Any:
            actor = authenticate_current_request()
            require_permission(actor, permission)
            return fn(*args, **kwargs)

        return _wrapped

    return _decorator
