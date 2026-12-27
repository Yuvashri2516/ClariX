"""Protocol defining the backend integration contract for Yuvashri N's AI/NLP module."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from clarix.core.schemas import AIIntentResult, ClientMessage


@runtime_checkable
class AIExtractorProtocol(Protocol):
    """Contract any AI/NLP extractor adapter must satisfy to plug into ClariX."""

    model_version: str

    def extract_intent(self, message: ClientMessage) -> AIIntentResult:
        """Analyze a client message and return structured, validated intent facts."""
        ...
