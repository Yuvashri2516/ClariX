"""Clearly labelled mock AI/NLP adapter used strictly in Stage 1 demonstrations."""

from __future__ import annotations

from clarix.core.schemas import AIIntentResult, ClientMessage
from clarix.integrations.database.fixtures import DemoFixtureStore


class MockAIAdapter:
    """Fixture-backed mock extractor simulating Yuvashri N's future AI/NLP service.

    Does NOT run any trained machine-learning model or call external LLM APIs.
    Every returned ``AIIntentResult`` explicitly sets ``is_mock=True``.
    """

    model_version = "mock-fixture-v0.1.0"

    def __init__(self, fixture_store: DemoFixtureStore) -> None:
        self._fixture_store = fixture_store

    def extract_intent(self, message: ClientMessage) -> AIIntentResult:
        """Return pre-authored mock AI extraction for a known fixture case."""
        case = self._fixture_store.get_case(message.case_id)
        if case is None:
            raise KeyError(f"No mock AI extraction fixture found for case_id='{message.case_id}'.")
        return case.ai_intent.model_copy(deep=True)
