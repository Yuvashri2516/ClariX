"""Opaque server-side session token authentication and CSRF validation."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from clarix.core.enums import UserRole
from clarix.core.exceptions import AuthenticationError, RateLimitedError
from clarix.core.schemas import AuditEventRecord, UserProfile
from clarix.integrations.database.dev_store import DevSQLAlchemyStore
from clarix.security.authentication.context import ActorContext
from clarix.security.authentication.passwords import (
    hash_password,
    verify_dummy_password,
    verify_password,
)
from clarix.security.authentication.rate_limiter import LoginRateLimiter
from clarix.utils import generate_id, utc_now


def hash_opaque_token(raw_token: str) -> str:
    """Hash opaque session/CSRF tokens with SHA-256 before persistence."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class AuthService:
    """Handles user verification, opaque session lifecycle, CSRF tokens, and rate limiting."""

    def __init__(
        self,
        store: DevSQLAlchemyStore,
        *,
        session_ttl_seconds: int = 3600,
        rate_limiter: LoginRateLimiter | None = None,
    ) -> None:
        self._store = store
        self._session_ttl_seconds = max(60, session_ttl_seconds)
        self._rate_limiter = rate_limiter or LoginRateLimiter()

    def register_user(
        self,
        *,
        user_id: str,
        email: str,
        display_name: str,
        company_id: str,
        role: UserRole,
        plain_password: str,
        is_active: bool = True,
    ) -> UserProfile:
        """Create or update a local user account with a scrypt password hash."""
        pw_hash = hash_password(plain_password)
        return self._store.create_or_update_user(
            user_id=user_id,
            email=email,
            display_name=display_name,
            company_id=company_id,
            role=role,
            password_hash=pw_hash,
            is_active=is_active,
            created_at=utc_now(),
        )

    def authenticate_and_create_session(
        self,
        *,
        email: str,
        password: str,
        client_ip: str = "127.0.0.1",
        use_cookie: bool = False,
        request_id: str,
    ) -> tuple[str, str | None, str, datetime, UserProfile]:
        """Verify credentials and issue an opaque server-side session token.

        Returns ``(raw_session_token, raw_csrf_token_or_none, session_id, expires_at, user)``.
        Raw tokens are returned once and NEVER persisted or logged.
        """
        normalized_email = email.strip().lower()
        rate_key = f"{client_ip}:{normalized_email}"
        allowed, retry_after = self._rate_limiter.check_allowed(rate_key)
        if not allowed:
            self._store.append_audit_event(
                AuditEventRecord(
                    event_id=generate_id("evt"),
                    correlation_id=request_id,
                    company_id=None,
                    actor_id=None,
                    actor_role=None,
                    event_type="auth.login_rate_limited",
                    resource_type="auth",
                    resource_id="login",
                    details={"retry_after_seconds": retry_after},
                    created_at=utc_now(),
                )
            )
            raise RateLimitedError(
                "Too many failed login attempts. Please retry later.",
                error_code="LOGIN_RATE_LIMITED",
                headers={"Retry-After": str(retry_after)},
            )

        lookup = self._store.get_user_with_hash_by_email(normalized_email)
        if lookup is None:
            verify_dummy_password(password)
            self._rate_limiter.record_failure(rate_key)
            raise AuthenticationError(
                "Invalid email or password.",
                error_code="INVALID_CREDENTIALS",
            )

        user, stored_hash = lookup
        if not user.is_active or not verify_password(password, stored_hash):
            self._rate_limiter.record_failure(rate_key)
            self._store.append_audit_event(
                AuditEventRecord(
                    event_id=generate_id("evt"),
                    correlation_id=request_id,
                    company_id=user.company_id,
                    actor_id=user.user_id,
                    actor_role=user.role.value,
                    event_type="auth.login_failed",
                    resource_type="user",
                    resource_id=user.user_id,
                    details={"reason": "invalid_credentials_or_inactive"},
                    created_at=utc_now(),
                )
            )
            raise AuthenticationError(
                "Invalid email or password.",
                error_code="INVALID_CREDENTIALS",
            )

        self._rate_limiter.clear(rate_key)
        now = utc_now()
        expires_at = now + timedelta(seconds=self._session_ttl_seconds)
        session_id = generate_id("sess")
        raw_token = f"clx_sess_{secrets.token_urlsafe(32)}"
        raw_csrf = secrets.token_urlsafe(24) if use_cookie else None

        self._store.create_session(
            session_id=session_id,
            token_hash=hash_opaque_token(raw_token),
            user_id=user.user_id,
            company_id=user.company_id,
            role=user.role,
            csrf_token_hash=hash_opaque_token(raw_csrf) if raw_csrf else None,
            auth_method="cookie" if use_cookie else "bearer",
            created_at=now,
            expires_at=expires_at,
        )
        self._store.append_audit_event(
            AuditEventRecord(
                event_id=generate_id("evt"),
                correlation_id=request_id,
                company_id=user.company_id,
                actor_id=user.user_id,
                actor_role=user.role.value,
                event_type="auth.login_succeeded",
                resource_type="session",
                resource_id=session_id,
                details={"auth_method": "cookie" if use_cookie else "bearer"},
                created_at=now,
            )
        )
        return raw_token, raw_csrf, session_id, expires_at, user

    def resolve_session(
        self,
        raw_token: str | None,
        *,
        auth_method: str = "bearer",
        csrf_token: str | None = None,
        require_csrf: bool = False,
        now: datetime | None = None,
    ) -> tuple[ActorContext, UserProfile, datetime]:
        """Validate an opaque token against server-side session state."""
        if not raw_token or not raw_token.strip():
            raise AuthenticationError(
                "Authentication credentials are required.",
                error_code="AUTH_REQUIRED",
            )
        token_hash = hash_opaque_token(raw_token.strip())
        sess = self._store.get_session_by_token_hash(token_hash)
        if sess is None:
            raise AuthenticationError(
                "Invalid or unrecognized session token.",
                error_code="INVALID_SESSION",
            )
        if sess["revoked_at"] is not None:
            raise AuthenticationError(
                "Session has been logged out or revoked.",
                error_code="SESSION_REVOKED",
            )
        current_time = now or utc_now()
        expires_at: datetime = sess["expires_at"]
        if expires_at <= current_time:
            raise AuthenticationError(
                "Session has expired. Please sign in again.",
                error_code="SESSION_EXPIRED",
            )

        if require_csrf and auth_method == "cookie":
            expected_csrf_hash = sess.get("csrf_token_hash")
            if not expected_csrf_hash or not csrf_token:
                raise AuthenticationError(
                    "Missing CSRF token for cookie-authenticated state-changing request.",
                    error_code="CSRF_TOKEN_INVALID",
                )
            presented_hash = hash_opaque_token(csrf_token.strip())
            if not hmac.compare_digest(expected_csrf_hash, presented_hash):
                raise AuthenticationError(
                    "Invalid CSRF token.",
                    error_code="CSRF_TOKEN_INVALID",
                )

        user = self._store.get_user_by_id(sess["user_id"])
        if user is None or not user.is_active:
            raise AuthenticationError(
                "Authenticated account is inactive or unavailable.",
                error_code="ACCOUNT_INACTIVE",
            )

        # Derive company_id and role strictly from persisted server-side user record.
        actor = ActorContext(
            user_id=user.user_id,
            email=user.email,
            display_name=user.display_name,
            company_id=user.company_id,
            role=user.role,
            session_id=sess["session_id"],
            auth_method=auth_method,
        )
        return actor, user, expires_at

    def logout(self, actor: ActorContext, *, request_id: str) -> None:
        """Invalidate the caller's server-side session immediately."""
        now = utc_now()
        self._store.revoke_session(actor.session_id, now)
        self._store.append_audit_event(
            AuditEventRecord(
                event_id=generate_id("evt"),
                correlation_id=request_id,
                company_id=actor.company_id,
                actor_id=actor.user_id,
                actor_role=actor.role.value,
                event_type="auth.logout",
                resource_type="session",
                resource_id=actor.session_id,
                details={},
                created_at=now,
            )
        )
