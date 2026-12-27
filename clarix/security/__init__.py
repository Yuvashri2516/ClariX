"""Security boundaries for ClariX Stage 2.

Implements scrypt password hashing, opaque SHA-256-hashed server-side sessions,
optional HttpOnly cookie + CSRF protection, configurable login rate limiting,
RBAC permission enforcement, multi-tenant and object-level isolation, and
ItsDangerous short-lived single-use simulator-only approval tokens.
"""
