"""Identifier generation and timezone-aware UTC timestamp utilities."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4


def generate_id(prefix: str) -> str:
    """Return a unique, readable prefixed identifier (e.g. ``req_...``)."""
    clean_prefix = prefix.strip().lower().rstrip("_")
    return f"{clean_prefix}_{uuid4().hex[:16]}"


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(UTC)
