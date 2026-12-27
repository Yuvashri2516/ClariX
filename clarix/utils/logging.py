"""Structured JSON logging with sensitive data masking."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

REDACTED = "[REDACTED]"

_SENSITIVE_KEY_PARTS = (
    "authorization",
    "cookie",
    "token",
    "secret",
    "password",
    "passwd",
    "api_key",
    "apikey",
    "credential",
    "private_key",
    "signature",
    "session",
    "email",
    "phone",
)

_BEARER_PATTERN = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9\-._~+/]+=*")
_BASIC_PATTERN = re.compile(r"(?i)\bbasic\s+[A-Za-z0-9+/]+=*")
_SECRET_ASSIGN_PATTERN = re.compile(
    r"(?i)\b(password|passwd|secret|token|api[_-]?key)\s*([=:])\s*([^\s,;'\"]+)"
)


def _is_sensitive_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return any(part in normalized for part in _SENSITIVE_KEY_PARTS)


def mask_sensitive_string(value: str) -> str:
    """Mask common credential and bearer-token patterns inside free-form text."""
    masked = _BEARER_PATTERN.sub(f"Bearer {REDACTED}", value)
    masked = _BASIC_PATTERN.sub(f"Basic {REDACTED}", masked)
    masked = _SECRET_ASSIGN_PATTERN.sub(rf"\1\2{REDACTED}", masked)
    return masked


def mask_sensitive_data(data: Any) -> Any:
    """Recursively mask sensitive keys and token patterns for safe logging."""
    if isinstance(data, Mapping):
        sanitized: dict[str, Any] = {}
        for raw_key, raw_value in data.items():
            key_str = str(raw_key)
            if _is_sensitive_key(key_str):
                sanitized[key_str] = REDACTED
            else:
                sanitized[key_str] = mask_sensitive_data(raw_value)
        return sanitized
    if isinstance(data, list):
        return [mask_sensitive_data(item) for item in data]
    if isinstance(data, tuple):
        return tuple(mask_sensitive_data(item) for item in data)
    if isinstance(data, Sequence) and not isinstance(data, (str, bytes, bytearray)):
        return [mask_sensitive_data(item) for item in data]
    if isinstance(data, str):
        return mask_sensitive_string(data)
    return data


class StructuredJsonFormatter(logging.Formatter):
    """Emit structured single-line JSON log records with redacted fields."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": mask_sensitive_string(record.getMessage()),
        }
        for attr in ("request_id", "method", "path", "status_code", "duration_ms", "event"):
            value = getattr(record, attr, None)
            if value is not None:
                payload[attr] = value
        extra_context = getattr(record, "context", None)
        if extra_context is not None:
            payload["context"] = mask_sensitive_data(extra_context)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    """Configure the ``clarix`` logger hierarchy without duplicating handlers."""
    resolved_level = getattr(logging, level.upper(), logging.INFO)
    logger = logging.getLogger("clarix")
    logger.setLevel(resolved_level)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(StructuredJsonFormatter())
        logger.addHandler(handler)
    else:
        for handler in logger.handlers:
            handler.setFormatter(StructuredJsonFormatter())
