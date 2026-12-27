"""Public exports for ClariX AI/NLP integration boundary."""

from clarix.integrations.ai.base import AIExtractorProtocol
from clarix.integrations.ai.language import (
    SUPPORTED_CANONICAL_TAGS,
    is_non_english,
    language_group,
    normalize_language_tag,
)
from clarix.integrations.ai.mock_adapter import MockAIAdapter
from clarix.integrations.ai.validator import InvalidAIOutputError, validate_ai_output

__all__ = [
    "SUPPORTED_CANONICAL_TAGS",
    "AIExtractorProtocol",
    "InvalidAIOutputError",
    "MockAIAdapter",
    "is_non_english",
    "language_group",
    "normalize_language_tag",
    "validate_ai_output",
]
