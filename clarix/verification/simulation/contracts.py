"""Typed protocols defining future Decision Replay and What-If Analysis engines.

Stage 1 defines the contracts and architecture only; full replay drift detection
and sandboxed What-If endpoints will be implemented in Stage 2.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from clarix.core.schemas import (
    DecisionReplayRequest,
    DecisionReplayResult,
    WhatIfRequest,
    WhatIfResponse,
)


@runtime_checkable
class DecisionReplayProtocol(Protocol):
    """Planned contract for non-executing deterministic decision replay."""

    def replay(self, request: DecisionReplayRequest) -> DecisionReplayResult:
        """Re-evaluate a historical snapshot and flag any drift without side effects."""
        ...


@runtime_checkable
class WhatIfSimulatorProtocol(Protocol):
    """Planned contract for isolated alternative-action simulations."""

    def simulate(self, request: WhatIfRequest) -> WhatIfResponse:
        """Compare an alternative action against policy rules without mutating live state."""
        ...
