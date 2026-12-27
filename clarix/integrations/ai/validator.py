"""Strict validation wrapper for trusted server-side AIExtractorProtocol outputs."""

from __future__ import annotations

import math
from typing import Any

from pydantic import ValidationError

from clarix.core.exceptions import ServiceUnavailableError
from clarix.core.schemas import AIIntentResult
from clarix.integrations.ai.language import normalize_language_tag


class InvalidAIOutputError(ServiceUnavailableError):
    """Raised when an AI adapter returns missing, malformed, or cross-tenant output."""

    status_code = 502
    error_code = "AI_OUTPUT_INVALID"


def validate_ai_output(
    raw_output: Any,
    *,
    expected_company_id: str,
    expected_case_id: str,
    expected_conversation_id: str,
) -> AIIntentResult:
    """Validate and normalize an AI adapter result before receipt creation or decisioning.

    Never trusts raw frontend inputs and never fabricates confidence values.
    """
    if raw_output is None:
        raise InvalidAIOutputError(
            "AI intent extraction returned no result; manual clarification required.",
            error_code="AI_EXTRACTION_UNAVAILABLE",
        )

    if isinstance(raw_output, AIIntentResult):
        result = raw_output.model_copy(deep=True)
    elif isinstance(raw_output, dict):
        try:
            result = AIIntentResult.model_validate(raw_output)
        except ValidationError as exc:
            raise InvalidAIOutputError(
                "AI intent extraction output failed contract validation.",
                error_code="AI_EXTRACTION_INVALID",
            ) from exc
    else:
        raise InvalidAIOutputError(
            "AI adapter returned an unsupported payload type.",
            error_code="AI_EXTRACTION_INVALID",
        )

    if not math.isfinite(result.confidence) or not (0.0 <= result.confidence <= 1.0):
        raise InvalidAIOutputError(
            "AI confidence score must be a finite value between 0.0 and 1.0.",
            error_code="AI_EXTRACTION_INVALID",
        )

    if result.company_id != expected_company_id:
        raise InvalidAIOutputError(
            "AI adapter output company_id does not match the authorized tenant context.",
            error_code="AI_TENANT_MISMATCH",
        )
    if result.case_id != expected_case_id:
        raise InvalidAIOutputError(
            "AI adapter output case_id does not match the requested case.",
            error_code="AI_CASE_MISMATCH",
        )
    if result.conversation_id != expected_conversation_id:
        raise InvalidAIOutputError(
            "AI adapter output conversation_id does not match the requested conversation.",
            error_code="AI_CONVERSATION_MISMATCH",
        )

    normalized_lang = normalize_language_tag(result.detected_language)
    return result.model_copy(update={"detected_language": normalized_lang})
