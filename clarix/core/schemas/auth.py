"""Authentication, session, and RBAC permission matrix schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, field_validator

from clarix.core.enums import UserRole
from clarix.core.schemas.common import ClariXBaseModel, ensure_utc


class UserProfile(ClariXBaseModel):
    """Public user identity view (never includes password hashes or secrets)."""

    user_id: str = Field(..., min_length=1, max_length=64)
    email: str = Field(..., min_length=3, max_length=254)
    display_name: str = Field(..., min_length=1, max_length=128)
    company_id: str = Field(..., min_length=1, max_length=64)
    role: UserRole
    is_active: bool = True
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def _validate_created_at(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class LoginRequest(ClariXBaseModel):
    """Login credentials submitted to POST /api/v1/auth/login.

    Rejects role, company_id, or permission fields so callers cannot self-escalate.
    """

    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=256)
    use_cookie: bool = Field(
        default=False,
        description="When True, also sets an HttpOnly session cookie and returns a CSRF token.",
    )


class LoginResponse(ClariXBaseModel):
    """Response returned after successful server-side authentication."""

    token_type: str = "Bearer"
    access_token: str = Field(..., min_length=1)
    csrf_token: str | None = Field(
        default=None,
        description="Required in X-CSRF-Token header when authenticating via session cookie.",
    )
    session_id: str = Field(..., min_length=1, max_length=64)
    expires_at: datetime
    user: UserProfile
    permissions: list[str]
    request_id: str
    timestamp: datetime

    @field_validator("expires_at", "timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class AuthMeResponse(ClariXBaseModel):
    """Response payload for GET /api/v1/auth/me."""

    user: UserProfile
    session_id: str = Field(..., min_length=1, max_length=64)
    expires_at: datetime
    auth_method: str = Field(..., description="'bearer' or 'cookie'.")
    permissions: list[str]
    request_id: str
    timestamp: datetime

    @field_validator("expires_at", "timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class LogoutResponse(ClariXBaseModel):
    """Response payload for POST /api/v1/auth/logout."""

    logged_out: bool = True
    session_id: str
    message: str = "Session invalidated successfully."
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class PermissionMatrixResponse(ClariXBaseModel):
    """Response describing ClariX's role permission matrix and caller permissions."""

    caller_role: UserRole
    caller_permissions: list[str]
    matrix: dict[str, list[str]]
    separation_of_duties: list[str]
    request_id: str
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)
