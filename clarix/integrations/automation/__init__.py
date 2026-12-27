"""Automation workflow adapter boundary (pending Stage 2, owned with Sivaranjani S).

Future integrations (notifications, escalation queues, ticket webhooks) will
implement a protocol in this package without coupling HTTP routes to external tools.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from clarix.core.schemas import DecisionResponse


@runtime_checkable
class AutomationNotifierProtocol(Protocol):
    """Planned contract for downstream escalation and notification workflows."""

    def notify_decision(self, decision: DecisionResponse) -> None:
        """Dispatch an auditable notification (not implemented in Stage 1)."""
        ...
