"""Middleware hooks for request correlation IDs, structured access logs, CORS, and headers."""

from __future__ import annotations

import logging
import re
import time

from apiflask import APIFlask
from flask import Response, g, request

from clarix.utils import generate_id

logger = logging.getLogger("clarix.http")

_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9\-_]{1,64}$")


def _resolve_request_id() -> str:
    incoming = (request.headers.get("X-Request-ID") or "").strip()
    if incoming and _VALID_REQUEST_ID.match(incoming):
        return incoming
    return generate_id("req")


def register_middleware(app: APIFlask) -> None:
    """Attach request ID, structured logging, restricted CORS, and security headers."""

    @app.before_request
    def _attach_request_context():
        g.request_id = _resolve_request_id()
        g.request_start_ns = time.perf_counter_ns()

        # Respond safely to CORS preflight requests only for explicitly allowed origins.
        if request.method == "OPTIONS":
            origin = request.headers.get("Origin")
            allowed_origins: tuple[str, ...] = tuple(app.config.get("CORS_ORIGINS", ()))
            if origin and origin in allowed_origins and origin != "*":
                preflight = Response(status=204)
                preflight.headers["Access-Control-Allow-Origin"] = origin
                preflight.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
                preflight.headers["Access-Control-Allow-Headers"] = (
                    "Content-Type, Authorization, X-Request-ID, X-CSRF-Token, Idempotency-Key"
                )
                preflight.headers["Access-Control-Max-Age"] = "600"
                preflight.headers["Vary"] = "Origin"
                if app.config.get("CORS_ALLOW_CREDENTIALS", False):
                    preflight.headers["Access-Control-Allow-Credentials"] = "true"
                return preflight
        return None

    @app.after_request
    def _finalize_response(response: Response) -> Response:
        request_id = getattr(g, "request_id", None) or generate_id("req")
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Cache-Control"] = "no-store"

        # Restrict CORS strictly to configured explicit origins (never '*' with credentials).
        origin = request.headers.get("Origin")
        allowed_origins: tuple[str, ...] = tuple(app.config.get("CORS_ORIGINS", ()))
        if origin and origin in allowed_origins and origin != "*":
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Expose-Headers"] = "X-Request-ID, Retry-After"
            if app.config.get("CORS_ALLOW_CREDENTIALS", False):
                response.headers["Access-Control-Allow-Credentials"] = "true"

        start_ns = getattr(g, "request_start_ns", None)
        duration_ms = (
            round((time.perf_counter_ns() - start_ns) / 1_000_000, 2) if start_ns else None
        )
        # Never log Authorization, Cookie, CSRF, or raw approval tokens.
        logger.info(
            "HTTP request completed",
            extra={
                "event": "http_request",
                "request_id": request_id,
                "method": request.method,
                "path": request.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response
