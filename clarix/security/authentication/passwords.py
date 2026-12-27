"""Secure password hashing using Werkzeug's stdlib-backed scrypt KDF."""

from __future__ import annotations

from werkzeug.security import check_password_hash, generate_password_hash

# Used only to equalize response timing when an email is not found.
_DUMMY_HASH = generate_password_hash("clarix-timing-equalization-placeholder", method="scrypt")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using memory-hard ``scrypt`` with per-user CSPRNG salt."""
    if not plain_password or len(plain_password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    return generate_password_hash(plain_password, method="scrypt")


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify a plaintext password in constant time via Werkzeug."""
    if not plain_password or not stored_hash:
        return False
    return bool(check_password_hash(stored_hash, plain_password))


def verify_dummy_password(plain_password: str) -> None:
    """Perform a dummy scrypt check to mitigate username enumeration via timing."""
    check_password_hash(_DUMMY_HASH, plain_password or "x")
