"""Immutable server-side actor identity derived strictly from verified authentication."""

from __future__ import annotations

from dataclasses import dataclass

from clarix.core.enums import UserRole


@dataclass(frozen=True)
class ActorContext:
    """Trusted authenticated principal passed into ClariX domain services.

    Never construct this directly from unvalidated HTTP request body fields.
    """

    user_id: str
    email: str
    display_name: str
    company_id: str
    role: UserRole
    session_id: str
    auth_method: str = "bearer"
