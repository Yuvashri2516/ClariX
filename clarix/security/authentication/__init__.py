"""Authentication module exports."""

from clarix.security.authentication.context import ActorContext
from clarix.security.authentication.passwords import hash_password, verify_password
from clarix.security.authentication.rate_limiter import LoginRateLimiter
from clarix.security.authentication.sessions import AuthService, hash_opaque_token

__all__ = [
    "ActorContext",
    "AuthService",
    "LoginRateLimiter",
    "hash_opaque_token",
    "hash_password",
    "verify_password",
]
