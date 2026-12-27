"""Typed domain and security exceptions shared across services, SDK, and HTTP handlers."""

from __future__ import annotations

from typing import Any


class ClariXError(Exception):
    """Base exception carrying a safe HTTP status code and machine-readable error code."""

    status_code: int = 400
    error_code: str = "CLARIX_ERROR"

    def __init__(
        self,
        message: str,
        *,
        error_code: str | None = None,
        status_code: int | None = None,
        details: list[dict[str, Any]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        if error_code is not None:
            self.error_code = error_code
        if status_code is not None:
            self.status_code = status_code
        self.details: list[dict[str, Any]] = details or []
        self.headers: dict[str, str] = headers or {}


class AuthenticationError(ClariXError):
    status_code = 401
    error_code = "UNAUTHORIZED"


class RateLimitedError(ClariXError):
    status_code = 429
    error_code = "RATE_LIMITED"


class AuthorizationError(ClariXError):
    status_code = 403
    error_code = "FORBIDDEN"


class ResourceNotFoundError(ClariXError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(ClariXError):
    status_code = 409
    error_code = "CONFLICT"


class InvalidStateError(ClariXError):
    status_code = 409
    error_code = "INVALID_STATE"


class PolicyConfigurationError(ClariXError):
    status_code = 500
    error_code = "POLICY_CONFIGURATION_ERROR"


class ApprovalError(ClariXError):
    status_code = 403
    error_code = "APPROVAL_INVALID"


class ApprovalTokenError(ApprovalError):
    status_code = 401
    error_code = "APPROVAL_TOKEN_INVALID"


class IdempotencyConflictError(ConflictError):
    status_code = 409
    error_code = "IDEMPOTENCY_KEY_CONFLICT"


class BadRequestError(ClariXError):
    status_code = 400
    error_code = "BAD_REQUEST"


class ServiceUnavailableError(ClariXError):
    status_code = 503
    error_code = "SERVICE_UNAVAILABLE"
