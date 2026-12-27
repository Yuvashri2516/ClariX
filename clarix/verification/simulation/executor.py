"""Isolated local action simulator with Idempotency-Key duplicate prevention.

IMPORTANT:
- Live external company system execution is strictly disabled in Stage 2.
- All records written here represent local simulation artifacts only.
- Atomic SQLite transactions guarantee local single-use approval consumption and
  idempotent retries within the local development database; we do NOT claim
  exactly-once delivery to external systems lacking equivalent guarantees.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from clarix.core.enums import ExecutionMode, ResolutionStatus, SimulationExecutionStatus
from clarix.core.exceptions import BadRequestError, ConflictError
from clarix.core.schemas import (
    AuditEventRecord,
    ExecutionEvidence,
    SandboxExecuteRequest,
    SandboxExecuteResponse,
)
from clarix.integrations.database.dev_store import DevSQLAlchemyStore
from clarix.security.approvals import AuthorizationGateway
from clarix.security.authentication.context import ActorContext
from clarix.security.authorization import Permission, require_permission
from clarix.utils import generate_id, utc_now
from clarix.verification.decision import compute_action_fingerprint
from clarix.verification.resolution import derive_resolution_status

_VALID_IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9\-_.:]{1,128}$")
_OPERATION_NAME = "sandbox_execute"


def _compute_request_hash(payload: SandboxExecuteRequest) -> str:
    canonical = {
        "approval_id": payload.approval_id,
        "case_id": payload.case_id,
        "expected_audience": payload.expected_audience,
        "attach_synthetic_evidence": payload.attach_synthetic_evidence,
        "synthetic_evidence_summary": payload.synthetic_evidence_summary,
        "proposed_action": payload.proposed_action.model_dump(mode="json"),
    }
    return hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


class SandboxExecutionSimulator:
    """Executes approved actions strictly inside the isolated local simulator."""

    def __init__(
        self,
        *,
        store: DevSQLAlchemyStore,
        gateway: AuthorizationGateway,
    ) -> None:
        self._store = store
        self._gateway = gateway

    def execute_simulated(
        self,
        *,
        actor: ActorContext,
        payload: SandboxExecuteRequest,
        idempotency_key: str | None,
        request_id: str,
    ) -> SandboxExecuteResponse:
        """Validate signed approval, enforce idempotency, and record one simulated execution."""
        require_permission(actor, Permission.SANDBOX_EXECUTE)

        clean_key = (idempotency_key or "").strip()
        if not clean_key or not _VALID_IDEMPOTENCY_KEY.match(clean_key):
            raise BadRequestError(
                "A valid Idempotency-Key header (1-128 safe characters: A-Z, a-z, 0-9, "
                "-, _, ., :) is required for sandbox execution.",
                error_code="INVALID_IDEMPOTENCY_KEY",
            )

        request_hash = _compute_request_hash(payload)

        # Fast-path idempotency check BEFORE approval consumption check so legitimate
        # retries of an already-succeeded request safely return their stored result.
        existing_idem = self._store.get_idempotency_record(
            company_id=actor.company_id,
            actor_id=actor.user_id,
            operation=_OPERATION_NAME,
            idempotency_key=clean_key,
        )
        if existing_idem is not None:
            if existing_idem["request_hash"] != request_hash:
                raise ConflictError(
                    "Idempotency-Key was already used with different request parameters.",
                    error_code="IDEMPOTENCY_KEY_CONFLICT",
                )
            stored: dict[str, Any] = json.loads(existing_idem["response_json"])
            stored["idempotent_replay"] = True
            stored["request_id"] = request_id
            return SandboxExecuteResponse.model_validate(stored)

        now = utc_now()
        # Full signature, TTL, tenant, audience, receipt, policy, and parameter verification.
        approval = self._gateway.verify_token_for_execution(
            actor=actor,
            approval_id=payload.approval_id,
            raw_token=payload.approval_token,
            case_id=payload.case_id,
            proposed_action=payload.proposed_action,
            expected_audience=payload.expected_audience,
            now=now,
        )

        execution_id = generate_id("simexec")
        action_fp = compute_action_fingerprint(payload.proposed_action)

        synthetic_evidence: ExecutionEvidence | None = None
        if payload.attach_synthetic_evidence:
            synthetic_evidence = ExecutionEvidence(
                evidence_id=generate_id("ev_sim"),
                company_id=actor.company_id,
                case_id=payload.case_id,
                action_execution_id=execution_id,
                evidence_type="simulated_deployment_log",
                source_system="clarix-local-simulator",
                summary=(
                    payload.synthetic_evidence_summary
                    or (
                        f"[SYNTHETIC] Simulated {payload.proposed_action.action_type.value} "
                        f"on {payload.proposed_action.target_service} "
                        f"({payload.proposed_action.environment.value})."
                    )
                ),
                artifact_ref=f"simulator://artifacts/{execution_id}.json",
                checksum_sha256=hashlib.sha256(execution_id.encode("utf-8")).hexdigest(),
                verified=True,
                metadata={"synthetic": True, "live_system": False},
                timestamp=now,
            )

        existing_evidence = self._store.list_evidence(actor.company_id, payload.case_id)
        combined_evidence = (
            [*existing_evidence, synthetic_evidence] if synthetic_evidence else existing_evidence
        )
        # Strict separation: missing evidence keeps resolution strictly PENDING_VERIFICATION.
        resolution_status = derive_resolution_status(
            current_status=ResolutionStatus.PENDING_VERIFICATION,
            evidence=combined_evidence,
            claimed_resolved=bool(synthetic_evidence is not None),
        )

        response_obj = SandboxExecuteResponse(
            execution_id=execution_id,
            approval_id=approval.approval_id,
            company_id=actor.company_id,
            case_id=payload.case_id,
            receipt_id=approval.receipt_id,
            receipt_version=approval.receipt_version,
            idempotency_key=clean_key,
            idempotent_replay=False,
            mode=ExecutionMode.SIMULATION,
            status=SimulationExecutionStatus.EXECUTED_SIMULATED,
            resolution_status=resolution_status,
            evidence_id=synthetic_evidence.evidence_id if synthetic_evidence else None,
            evidence_verified=bool(synthetic_evidence is not None),
            result_summary=(
                f"Simulated {payload.proposed_action.action_type.value} on "
                f"{payload.proposed_action.target_service} "
                f"({payload.proposed_action.environment.value}) succeeded in local sandbox. "
                f"Outcome verification status: {resolution_status.value}."
            ),
            executed_by=actor.user_id,
            executed_at=now,
            request_id=request_id,
        )

        was_replay, stored_payload = self._store.execute_simulation_atomic(
            company_id=actor.company_id,
            actor_id=actor.user_id,
            operation=_OPERATION_NAME,
            idempotency_key=clean_key,
            request_hash=request_hash,
            approval_id=approval.approval_id,
            case_id=payload.case_id,
            receipt_id=approval.receipt_id,
            receipt_version=approval.receipt_version,
            action_fingerprint=action_fp,
            action_type=payload.proposed_action.action_type.value,
            target_service=payload.proposed_action.target_service,
            execution_id=execution_id,
            status=SimulationExecutionStatus.EXECUTED_SIMULATED.value,
            result_payload=response_obj.model_dump(mode="json"),
            executed_at=now,
            evidence=synthetic_evidence,
            new_resolution_status=resolution_status,
        )

        if was_replay:
            stored_payload["request_id"] = request_id
            return SandboxExecuteResponse.model_validate(stored_payload)

        self._store.append_audit_event(
            AuditEventRecord(
                event_id=generate_id("evt"),
                correlation_id=request_id,
                company_id=actor.company_id,
                case_id=payload.case_id,
                actor_id=actor.user_id,
                actor_role=actor.role.value,
                event_type="sandbox.action_executed",
                resource_type="simulated_execution",
                resource_id=execution_id,
                details={
                    "approval_id": approval.approval_id,
                    "receipt_id": approval.receipt_id,
                    "receipt_version": approval.receipt_version,
                    "idempotency_key": clean_key,
                    "resolution_status": resolution_status.value,
                    "synthetic_evidence_attached": synthetic_evidence is not None,
                    "live_execution": False,
                },
                created_at=now,
            )
        )
        return response_obj
