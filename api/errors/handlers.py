"""Centralized error handling for APIFlask, Pydantic validation, and HTTP errors."""

from __future__ import annotations

import logging
from typing import Any

from apiflask import APIFlask, HTTPError
from flask import g, jsonify
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException

from clarix.core.exceptions import ClariXError
from clarix.core.schemas import ErrorDetailItem, StandardErrorResponse
from clarix.core.services import CaseNotFoundError
from clarix.utils import generate_id, utc_now

logger = logging.getLogger("clarix.errors")

_STATUS_CODE_MAP: dict[int, str] = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_SERVER_ERROR",
}


def _current_request_id() -> str:
    return getattr(g, "request_id", None) or generate_id("req")


def _extract_error_details(raw_detail: Any) -> list[ErrorDetailItem]:
    """Flatten APIFlask / Pydantic / Marshmallow error dicts into frontend-friendly items."""
    items: list[ErrorDetailItem] = []
    if not raw_detail:
        return items

    def _walk(node: Any, path_prefix: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                next_path = f"{path_prefix}.{key}" if path_prefix else str(key)
                _walk(value, next_path)
        elif isinstance(node, list):
            for entry in node:
                if isinstance(entry, str):
                    items.append(
                        ErrorDetailItem(
                            field=path_prefix or None,
                            code="INVALID_VALUE",
                            message=entry,
                        )
                    )
                elif isinstance(entry, dict) and "msg" in entry:
                    loc_parts = [str(part) for part in entry.get("loc", ())]
                    field_name = ".".join(loc_parts) if loc_parts else (path_prefix or None)
                    items.append(
                        ErrorDetailItem(
                            field=field_name,
                            code=str(entry.get("type", "INVALID_VALUE")).upper(),
                            message=str(entry["msg"]),
                        )
                    )
                else:
                    _walk(entry, path_prefix)
        elif isinstance(node, str):
            items.append(
                ErrorDetailItem(
                    field=path_prefix or None,
                    code="INVALID_VALUE",
                    message=node,
                )
            )

    _walk(raw_detail, "")
    return items


def build_error_response(
    *,
    error_code: str,
    message: str,
    status_code: int,
    details: list[ErrorDetailItem] | None = None,
    headers: dict[str, str] | None = None,
):
    """Build a uniform JSON error response matching ``StandardErrorResponse``."""
    payload = StandardErrorResponse(
        error_code=error_code,
        message=message,
        status_code=status_code,
        request_id=_current_request_id(),
        timestamp=utc_now(),
        details=details or [],
    )
    response = jsonify(payload.model_dump(mode="json"))
    response.status_code = status_code
    if headers:
        for header_name, header_value in headers.items():
            response.headers[header_name] = header_value
    return response


def register_error_handlers(app: APIFlask) -> None:
    """Register global APIFlask and Flask error handlers with safe messages only."""

    @app.error_processor
    def _apiflask_error_processor(error: HTTPError):
        status_code = int(error.status_code or 500)
        error_code = _STATUS_CODE_MAP.get(status_code, f"HTTP_{status_code}")
        details = _extract_error_details(error.detail)
        message = error.message or "Request failed."
        if status_code == 422:
            message = "Request validation failed. Check field errors and try again."
        elif status_code >= 500:
            message = "An internal server error occurred."
            details = []
        payload = StandardErrorResponse(
            error_code=error_code,
            message=message,
            status_code=status_code,
            request_id=_current_request_id(),
            timestamp=utc_now(),
            details=details,
        )
        return payload.model_dump(mode="json"), status_code, error.headers

    @app.errorhandler(ClariXError)
    def _handle_clarix_error(exc: ClariXError):
        details = [
            ErrorDetailItem(
                field=item.get("field"),
                code=str(item.get("code", exc.error_code)),
                message=str(item.get("message", str(exc))),
            )
            for item in exc.details
        ]
        return build_error_response(
            error_code=exc.error_code,
            message=str(exc),
            status_code=exc.status_code,
            details=details,
            headers=exc.headers or None,
        )

    @app.errorhandler(CaseNotFoundError)
    def _handle_case_not_found(exc: CaseNotFoundError):
        return build_error_response(
            error_code="CASE_NOT_FOUND",
            message=str(exc),
            status_code=404,
            details=[
                ErrorDetailItem(
                    field="case_id",
                    code="UNKNOWN_CASE_ID",
                    message=f"No demo case exists with id '{exc.case_id}'.",
                )
            ],
        )

    @app.errorhandler(ValidationError)
    def _handle_pydantic_validation_error(exc: ValidationError):
        details = [
            ErrorDetailItem(
                field=".".join(str(part) for part in err.get("loc", ())) or None,
                code=str(err.get("type", "INVALID_VALUE")).upper(),
                message=str(err.get("msg", "Invalid field value.")),
            )
            for err in exc.errors()
        ]
        return build_error_response(
            error_code="VALIDATION_ERROR",
            message="Request validation failed. Check field errors and try again.",
            status_code=422,
            details=details,
        )

    @app.errorhandler(HTTPException)
    def _handle_http_exception(exc: HTTPException):
        status_code = int(exc.code or 500)
        error_code = _STATUS_CODE_MAP.get(status_code, f"HTTP_{status_code}")
        message = (
            "An internal server error occurred."
            if status_code >= 500
            else (exc.description or exc.name or "Request failed.")
        )
        if status_code == 413:
            message = "Request body exceeds the configured maximum size limit."
        return build_error_response(
            error_code=error_code,
            message=message,
            status_code=status_code,
        )

    @app.errorhandler(Exception)
    def _handle_unexpected_exception(exc: Exception):
        logger.exception(
            "Unhandled server exception",
            extra={
                "request_id": _current_request_id(),
                "event": "unhandled_exception",
                "context": {"exception_type": type(exc).__name__},
            },
        )
        return build_error_response(
            error_code="INTERNAL_SERVER_ERROR",
            message="An internal server error occurred.",
            status_code=500,
        )
