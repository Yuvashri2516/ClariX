"""Company system execution adapter boundary (pending Stage 2).

Stage 1 intentionally contains NO live execution adapter. Demo previews must
never deploy code, edit databases, modify tickets, or call external company APIs.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from clarix.core.schemas import ActionApproval, ExecutionEvidence, ProposedAction


@runtime_checkable
class CompanyActionExecutorProtocol(Protocol):
    """Planned contract for idempotent, approval-verified company system integrations."""

    def execute(
        self,
        approval: ActionApproval,
        action: ProposedAction,
        idempotency_key: str,
    ) -> ExecutionEvidence:
        """Execute an authorized action and return verifiable evidence (not in Stage 1)."""
        ...
