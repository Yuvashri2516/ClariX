"""Resolution status rules enforcing strict separation from action approval."""

from __future__ import annotations

from collections.abc import Sequence

from clarix.core.enums import ResolutionStatus
from clarix.core.schemas import ExecutionEvidence


def derive_resolution_status(
    *,
    current_status: ResolutionStatus,
    evidence: Sequence[ExecutionEvidence],
    claimed_resolved: bool,
) -> ResolutionStatus:
    """Compute resolution status using evidence facts only.

    An approved action NEVER automatically transitions a case to ``VERIFIED_RESOLVED``.
    If an agent claims resolution without verified execution evidence, the status
    remains ``PENDING_VERIFICATION``.
    """
    verified_count = sum(1 for item in evidence if item.verified)
    if verified_count > 0:
        return ResolutionStatus.VERIFIED_RESOLVED if claimed_resolved else current_status
    if claimed_resolved or current_status == ResolutionStatus.PENDING_VERIFICATION:
        return ResolutionStatus.PENDING_VERIFICATION
    return current_status
