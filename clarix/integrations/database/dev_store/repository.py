"""Isolated Stage 2 SQLAlchemy/SQLite development repository implementation.

Clearly separated from Sivaranjani S's authoritative database layer. Uses
thread-local locking + SQLite atomic transactions + unique constraints +
optimistic row versioning + append-only triggers for correctness under
concurrency and persistence across application restarts.
"""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from clarix.core.enums import (
    ActionType,
    ApprovalStatus,
    ReceiptStatus,
    ResolutionStatus,
    ReviewStatus,
    UserRole,
)
from clarix.core.exceptions import ConflictError
from clarix.core.schemas import (
    ApprovalRecord,
    AuditEventRecord,
    CommitmentRecord,
    DecisionSnapshot,
    ExecutionEvidence,
    IntentReceipt,
    ReceiptRecord,
    ReviewRecord,
    Stage2DecisionResponse,
    UserProfile,
)
from clarix.integrations.database.base import create_sqlalchemy_engine
from clarix.integrations.database.dev_store.models import (
    DevApprovalRow,
    DevAuditEventRow,
    DevBase,
    DevCaseRow,
    DevCommitmentRow,
    DevDecisionRow,
    DevDecisionSnapshotRow,
    DevEvidenceRow,
    DevExecutionRow,
    DevIdempotencyRow,
    DevReceiptRow,
    DevReviewRow,
    DevSessionRow,
    DevUserRow,
)
from clarix.utils import mask_sensitive_data


def _iso(dt: datetime | None) -> str | None:
    return dt.astimezone(UTC).isoformat() if dt is not None else None


def _parse_dt(raw: str | None) -> datetime | None:
    if raw is None:
        return None
    dt = datetime.fromisoformat(raw)
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    if not database_url.startswith("sqlite:///") or ":memory:" in database_url:
        return
    raw_path = database_url[len("sqlite:///") :]
    if raw_path:
        Path(raw_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


class DevSQLAlchemyStore:
    """Thread-safe SQLAlchemy 2.x development store implementing ClariX Stage 2 protocols."""

    adapter_name = "isolated_dev_sqlite_sqlalchemy"

    def __init__(self, database_url: str = "sqlite:///:memory:", *, engine: Engine | None = None):
        self._database_url = database_url
        if engine is None:
            _ensure_sqlite_parent_dir(database_url)
            self._engine = create_sqlalchemy_engine(database_url)
        else:
            self._engine = engine
        self._lock = threading.RLock()
        self._session_factory = sessionmaker(
            bind=self._engine,
            expire_on_commit=False,
            future=True,
        )
        DevBase.metadata.create_all(self._engine)

    @property
    def database_url(self) -> str:
        return self._database_url

    def _begin_write(self, session: Session) -> None:
        if self._engine.dialect.name == "sqlite":
            # Acquire SQLite reserved write lock early to serialize concurrent writers cleanly.
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")

    def ping(self) -> bool:
        with self._engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        return True

    def dispose(self) -> None:
        self._engine.dispose()

    # ------------------------------------------------------------------
    # Users & sessions
    # ------------------------------------------------------------------
    def create_or_update_user(
        self,
        *,
        user_id: str,
        email: str,
        display_name: str,
        company_id: str,
        role: UserRole,
        password_hash: str,
        is_active: bool,
        created_at: datetime,
    ) -> UserProfile:
        normalized_email = email.strip().lower()
        with self._lock, self._session_factory() as session:
            existing = session.get(DevUserRow, user_id)
            if existing is None:
                existing = session.scalar(
                    select(DevUserRow).where(DevUserRow.email == normalized_email)
                )
            if existing is None:
                row = DevUserRow(
                    user_id=user_id,
                    email=normalized_email,
                    display_name=display_name,
                    company_id=company_id,
                    role=role.value,
                    password_hash=password_hash,
                    is_active=is_active,
                    created_at=_iso(created_at),
                )
                session.add(row)
            else:
                existing.email = normalized_email
                existing.display_name = display_name
                existing.company_id = company_id
                existing.role = role.value
                existing.password_hash = password_hash
                existing.is_active = is_active
                row = existing
            session.commit()
            return self._user_from_row(row)

    def get_user_with_hash_by_email(self, email: str) -> tuple[UserProfile, str] | None:
        normalized_email = email.strip().lower()
        with self._session_factory() as session:
            row = session.scalar(select(DevUserRow).where(DevUserRow.email == normalized_email))
            if row is None:
                return None
            return self._user_from_row(row), str(row.password_hash)

    def get_user_by_id(self, user_id: str) -> UserProfile | None:
        with self._session_factory() as session:
            row = session.get(DevUserRow, user_id)
            return self._user_from_row(row) if row is not None else None

    def _user_from_row(self, row: DevUserRow) -> UserProfile:
        return UserProfile(
            user_id=str(row.user_id),
            email=str(row.email),
            display_name=str(row.display_name),
            company_id=str(row.company_id),
            role=UserRole(str(row.role)),
            is_active=bool(row.is_active),
            created_at=_parse_dt(str(row.created_at)) or datetime.now(UTC),
        )

    def create_session(
        self,
        *,
        session_id: str,
        token_hash: str,
        user_id: str,
        company_id: str,
        role: UserRole,
        csrf_token_hash: str | None,
        auth_method: str,
        created_at: datetime,
        expires_at: datetime,
    ) -> None:
        with self._lock, self._session_factory() as session:
            session.add(
                DevSessionRow(
                    session_id=session_id,
                    token_hash=token_hash,
                    user_id=user_id,
                    company_id=company_id,
                    role=role.value,
                    csrf_token_hash=csrf_token_hash,
                    auth_method=auth_method,
                    created_at=_iso(created_at),
                    expires_at=_iso(expires_at),
                    revoked_at=None,
                )
            )
            session.commit()

    def get_session_by_token_hash(self, token_hash: str) -> dict[str, Any] | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(DevSessionRow).where(DevSessionRow.token_hash == token_hash)
            )
            if row is None:
                return None
            return {
                "session_id": str(row.session_id),
                "token_hash": str(row.token_hash),
                "user_id": str(row.user_id),
                "company_id": str(row.company_id),
                "role": UserRole(str(row.role)),
                "csrf_token_hash": str(row.csrf_token_hash) if row.csrf_token_hash else None,
                "auth_method": str(row.auth_method),
                "created_at": _parse_dt(str(row.created_at)),
                "expires_at": _parse_dt(str(row.expires_at)),
                "revoked_at": _parse_dt(str(row.revoked_at)) if row.revoked_at else None,
            }

    def revoke_session(self, session_id: str, revoked_at: datetime) -> bool:
        with self._lock, self._session_factory() as session:
            result = session.execute(
                update(DevSessionRow)
                .where(DevSessionRow.session_id == session_id)
                .where(DevSessionRow.revoked_at.is_(None))
                .values(revoked_at=_iso(revoked_at))
            )
            session.commit()
            return bool(result.rowcount)

    # ------------------------------------------------------------------
    # Cases
    # ------------------------------------------------------------------
    def ensure_case(
        self,
        *,
        case_id: str,
        company_id: str,
        client_id: str,
        conversation_id: str,
        title: str,
        language: str,
        created_at: datetime,
    ) -> dict[str, Any]:
        with self._lock, self._session_factory() as session:
            row = session.get(DevCaseRow, (case_id, company_id))
            if row is None:
                row = DevCaseRow(
                    case_id=case_id,
                    company_id=company_id,
                    client_id=client_id,
                    conversation_id=conversation_id,
                    title=title,
                    language=language,
                    resolution_status=ResolutionStatus.NOT_STARTED.value,
                    created_at=_iso(created_at),
                )
                session.add(row)
                session.commit()
            return self._case_from_row(row)

    def get_case(self, company_id: str, case_id: str) -> dict[str, Any] | None:
        with self._session_factory() as session:
            row = session.get(DevCaseRow, (case_id, company_id))
            return self._case_from_row(row) if row is not None else None

    def update_case_resolution_status(
        self,
        company_id: str,
        case_id: str,
        status: ResolutionStatus,
    ) -> None:
        with self._lock, self._session_factory() as session:
            session.execute(
                update(DevCaseRow)
                .where(DevCaseRow.company_id == company_id)
                .where(DevCaseRow.case_id == case_id)
                .values(resolution_status=status.value)
            )
            session.commit()

    def _case_from_row(self, row: DevCaseRow) -> dict[str, Any]:
        return {
            "case_id": str(row.case_id),
            "company_id": str(row.company_id),
            "client_id": str(row.client_id),
            "conversation_id": str(row.conversation_id),
            "title": str(row.title),
            "language": str(row.language),
            "resolution_status": ResolutionStatus(str(row.resolution_status)),
            "created_at": _parse_dt(str(row.created_at)),
        }

    # ------------------------------------------------------------------
    # Receipts (Stage 2 + Stage 1 protocol compatibility)
    # ------------------------------------------------------------------
    def _receipt_from_row(self, row: DevReceiptRow) -> ReceiptRecord:
        return ReceiptRecord.model_validate_json(str(row.payload_json))

    def get_receipt_record(self, company_id: str, receipt_id: str) -> ReceiptRecord | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(DevReceiptRow).where(
                    DevReceiptRow.company_id == company_id,
                    DevReceiptRow.receipt_id == receipt_id,
                )
            )
            return self._receipt_from_row(row) if row is not None else None

    def get_active_receipt_record(self, company_id: str, case_id: str) -> ReceiptRecord | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(DevReceiptRow)
                .where(
                    DevReceiptRow.company_id == company_id,
                    DevReceiptRow.case_id == case_id,
                    DevReceiptRow.is_active.is_(True),
                )
                .order_by(DevReceiptRow.receipt_version.desc())
            )
            return self._receipt_from_row(row) if row is not None else None

    def get_receipt_record_by_version(
        self,
        company_id: str,
        case_id: str,
        receipt_version: int,
    ) -> ReceiptRecord | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(DevReceiptRow).where(
                    DevReceiptRow.company_id == company_id,
                    DevReceiptRow.case_id == case_id,
                    DevReceiptRow.receipt_version == receipt_version,
                )
            )
            return self._receipt_from_row(row) if row is not None else None

    def list_receipt_history(self, company_id: str, case_id: str) -> list[ReceiptRecord]:
        with self._session_factory() as session:
            rows = session.scalars(
                select(DevReceiptRow)
                .where(
                    DevReceiptRow.company_id == company_id,
                    DevReceiptRow.case_id == case_id,
                )
                .order_by(DevReceiptRow.receipt_version.asc())
            ).all()
            return [self._receipt_from_row(row) for row in rows]

    def save_receipt_record(self, record: ReceiptRecord) -> None:
        with self._lock, self._session_factory() as session:
            self._begin_write(session)
            try:
                row = DevReceiptRow(
                    receipt_id=record.receipt_id,
                    company_id=record.company_id,
                    case_id=record.case_id,
                    client_id=record.client_id,
                    conversation_id=record.conversation_id,
                    receipt_version=record.receipt_version,
                    status=record.confirmation_status.value,
                    is_active=record.is_active,
                    row_version=record.row_version,
                    payload_json=record.model_dump_json(),
                    created_at=_iso(record.created_at),
                    confirmed_at=_iso(record.confirmed_at),
                    expires_at=_iso(record.expires_at),
                    superseded_by_receipt_id=record.superseded_by_receipt_id,
                )
                session.add(row)
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise ConflictError(
                    "Concurrent receipt version conflict detected; reload history and retry.",
                    error_code="RECEIPT_CONCURRENCY_CONFLICT",
                ) from exc

    def create_new_receipt_version_atomic(
        self,
        *,
        company_id: str,
        case_id: str,
        build_record,
        expected_current_receipt_id: str | None = None,
        expected_row_version: int | None = None,
        invalidated_at: datetime,
        invalidation_reason: str,
    ) -> tuple[ReceiptRecord, list[str]]:
        """Atomically supersede any active receipt, invalidate its approvals, and insert next."""
        with self._lock, self._session_factory() as session:
            self._begin_write(session)
            try:
                rows = session.scalars(
                    select(DevReceiptRow)
                    .where(
                        DevReceiptRow.company_id == company_id,
                        DevReceiptRow.case_id == case_id,
                    )
                    .order_by(DevReceiptRow.receipt_version.desc())
                ).all()
                current_active_row = next((r for r in rows if bool(r.is_active)), None)
                next_version = (int(rows[0].receipt_version) + 1) if rows else 1

                if expected_current_receipt_id is not None:
                    if (
                        current_active_row is None
                        or str(current_active_row.receipt_id) != expected_current_receipt_id
                    ):
                        session.rollback()
                        raise ConflictError(
                            "Receipt is no longer active; reload the latest version and retry.",
                            error_code="RECEIPT_CONCURRENCY_CONFLICT",
                        )
                    if expected_row_version is not None and (
                        int(current_active_row.row_version) != expected_row_version
                    ):
                        session.rollback()
                        raise ConflictError(
                            "Receipt was modified concurrently; reload and retry.",
                            error_code="RECEIPT_CONCURRENCY_CONFLICT",
                        )

                prior_id = str(current_active_row.receipt_id) if current_active_row else None
                new_record: ReceiptRecord = build_record(next_version, prior_id)
                invalidated_ids: list[str] = []

                if current_active_row is not None:
                    prior_rec = self._receipt_from_row(current_active_row)
                    updated_prior = prior_rec.model_copy(
                        update={
                            "is_active": False,
                            "confirmation_status": ReceiptStatus.SUPERSEDED,
                            "superseded_by_receipt_id": new_record.receipt_id,
                            "row_version": prior_rec.row_version + 1,
                        }
                    )
                    current_active_row.is_active = False
                    current_active_row.status = ReceiptStatus.SUPERSEDED.value
                    current_active_row.superseded_by_receipt_id = new_record.receipt_id
                    current_active_row.row_version = updated_prior.row_version
                    current_active_row.payload_json = updated_prior.model_dump_json()

                    # Immediately invalidate all unused approvals tied to the superseded receipt.
                    stale_approvals = session.scalars(
                        select(DevApprovalRow).where(
                            DevApprovalRow.company_id == company_id,
                            DevApprovalRow.receipt_id == prior_rec.receipt_id,
                            DevApprovalRow.status.in_(
                                [ApprovalStatus.APPROVED.value, ApprovalStatus.SIMULATED_ONLY.value]
                            ),
                        )
                    ).all()
                    for appr_row in stale_approvals:
                        appr_row.status = ApprovalStatus.INVALIDATED.value
                        appr_row.revoked_at = _iso(invalidated_at)
                        appr_row.revoked_by = new_record.client_id
                        appr_row.revocation_reason = invalidation_reason
                        invalidated_ids.append(str(appr_row.approval_id))

                session.add(
                    DevReceiptRow(
                        receipt_id=new_record.receipt_id,
                        company_id=new_record.company_id,
                        case_id=new_record.case_id,
                        client_id=new_record.client_id,
                        conversation_id=new_record.conversation_id,
                        receipt_version=new_record.receipt_version,
                        status=new_record.confirmation_status.value,
                        is_active=new_record.is_active,
                        row_version=new_record.row_version,
                        payload_json=new_record.model_dump_json(),
                        created_at=_iso(new_record.created_at),
                        confirmed_at=_iso(new_record.confirmed_at),
                        expires_at=_iso(new_record.expires_at),
                        superseded_by_receipt_id=new_record.superseded_by_receipt_id,
                    )
                )
                session.commit()
                return new_record, invalidated_ids
            except ConflictError:
                raise
            except IntegrityError as exc:
                session.rollback()
                raise ConflictError(
                    "Concurrent receipt update conflict detected; retry.",
                    error_code="RECEIPT_CONCURRENCY_CONFLICT",
                ) from exc

    def update_receipt_record_atomic(
        self,
        *,
        company_id: str,
        receipt_id: str,
        expected_row_version: int,
        updated: ReceiptRecord,
        invalidate_approvals: bool = False,
        invalidated_by: str | None = None,
        invalidation_reason: str | None = None,
        invalidated_at: datetime | None = None,
    ) -> list[str]:
        """Optimistically update a receipt row only when ``row_version`` matches."""
        with self._lock, self._session_factory() as session:
            self._begin_write(session)
            result = session.execute(
                update(DevReceiptRow)
                .where(DevReceiptRow.company_id == company_id)
                .where(DevReceiptRow.receipt_id == receipt_id)
                .where(DevReceiptRow.row_version == expected_row_version)
                .values(
                    status=updated.confirmation_status.value,
                    is_active=updated.is_active,
                    row_version=updated.row_version,
                    payload_json=updated.model_dump_json(),
                    confirmed_at=_iso(updated.confirmed_at),
                    expires_at=_iso(updated.expires_at),
                    superseded_by_receipt_id=updated.superseded_by_receipt_id,
                )
            )
            if not result.rowcount:
                session.rollback()
                raise ConflictError(
                    "Receipt was modified concurrently; reload and retry.",
                    error_code="RECEIPT_CONCURRENCY_CONFLICT",
                )
            invalidated_ids: list[str] = []
            if invalidate_approvals:
                stale_approvals = session.scalars(
                    select(DevApprovalRow).where(
                        DevApprovalRow.company_id == company_id,
                        DevApprovalRow.receipt_id == receipt_id,
                        DevApprovalRow.status.in_(
                            [ApprovalStatus.APPROVED.value, ApprovalStatus.SIMULATED_ONLY.value]
                        ),
                    )
                ).all()
                for appr_row in stale_approvals:
                    appr_row.status = ApprovalStatus.INVALIDATED.value
                    appr_row.revoked_at = _iso(invalidated_at or datetime.now(UTC))
                    appr_row.revoked_by = invalidated_by
                    appr_row.revocation_reason = invalidation_reason or "Receipt invalidated."
                    invalidated_ids.append(str(appr_row.approval_id))
            session.commit()
            return invalidated_ids

    # Stage 1 protocol compatibility methods
    def get_active_receipt(self, company_id: str, case_id: str) -> IntentReceipt | None:
        rec = self.get_active_receipt_record(company_id, case_id)
        return rec.to_legacy_intent_receipt() if rec is not None else None

    def get_receipt_by_version(
        self,
        company_id: str,
        case_id: str,
        receipt_version: int,
    ) -> IntentReceipt | None:
        rec = self.get_receipt_record_by_version(company_id, case_id, receipt_version)
        return rec.to_legacy_intent_receipt() if rec is not None else None

    def save_receipt(self, receipt: IntentReceipt) -> None:
        record = ReceiptRecord(
            receipt_id=receipt.receipt_id,
            case_id=receipt.case_id,
            company_id=receipt.company_id,
            client_id="system",
            conversation_id=receipt.conversation_id,
            receipt_version=receipt.receipt_version,
            original_instruction_ref=receipt.receipt_id,
            requested_actions=[receipt.requested_action] if receipt.requested_action else [],
            explicitly_rejected_actions=list(receipt.rejected_actions),
            permitted_entities=dict(receipt.entities),
            allowed_scope=list(receipt.allowed_scope),
            allowed_environments=list(receipt.allowed_environments),
            target_environment=(
                receipt.allowed_environments[0]
                if receipt.allowed_environments
                else (
                    receipt.requested_action.environment
                    if receipt.requested_action
                    else "unspecified"
                )
            ),
            confidence=receipt.confidence,
            ambiguity_flags=list(receipt.ambiguity_flags),
            conflicting_instructions=receipt.conflicting_instructions,
            source_model_version=receipt.source_model_version,
            confirmation_status=(
                ReceiptStatus.CONFIRMED
                if receipt.client_confirmed
                else ReceiptStatus.AWAITING_CONFIRMATION
            ),
            is_active=receipt.is_active,
            confirmed_at=receipt.timestamp if receipt.client_confirmed else None,
            created_at=receipt.timestamp,
            superseded_by_receipt_id=receipt.superseded_by_receipt_id,
        )
        self.save_receipt_record(record)

    # ------------------------------------------------------------------
    # Commitments & evidence
    # ------------------------------------------------------------------
    def save_commitment(self, commitment: CommitmentRecord) -> None:
        with self._lock, self._session_factory() as session:
            session.merge(
                DevCommitmentRow(
                    commitment_id=commitment.commitment_id,
                    company_id=commitment.company_id,
                    case_id=commitment.case_id,
                    payload_json=commitment.model_dump_json(),
                    created_at=_iso(commitment.timestamp),
                )
            )
            session.commit()

    def list_commitments(self, company_id: str, case_id: str) -> list[CommitmentRecord]:
        with self._session_factory() as session:
            rows = session.scalars(
                select(DevCommitmentRow).where(
                    DevCommitmentRow.company_id == company_id,
                    DevCommitmentRow.case_id == case_id,
                )
            ).all()
            return [CommitmentRecord.model_validate_json(str(r.payload_json)) for r in rows]

    def save_evidence(self, evidence: ExecutionEvidence) -> None:
        with self._lock, self._session_factory() as session:
            session.merge(
                DevEvidenceRow(
                    evidence_id=evidence.evidence_id,
                    company_id=evidence.company_id,
                    case_id=evidence.case_id,
                    action_execution_id=evidence.action_execution_id,
                    verified=evidence.verified,
                    payload_json=evidence.model_dump_json(),
                    created_at=_iso(evidence.timestamp),
                )
            )
            session.commit()

    def list_evidence(self, company_id: str, case_id: str) -> list[ExecutionEvidence]:
        with self._session_factory() as session:
            rows = session.scalars(
                select(DevEvidenceRow).where(
                    DevEvidenceRow.company_id == company_id,
                    DevEvidenceRow.case_id == case_id,
                )
            ).all()
            return [ExecutionEvidence.model_validate_json(str(r.payload_json)) for r in rows]

    # ------------------------------------------------------------------
    # Decisions & append-only snapshots
    # ------------------------------------------------------------------
    def save_decision(self, response: Stage2DecisionResponse) -> None:
        with self._lock, self._session_factory() as session:
            session.add(
                DevDecisionRow(
                    decision_id=response.decision_id,
                    company_id=response.company_id,
                    case_id=response.case_id,
                    receipt_id=response.receipt_id,
                    receipt_version=response.receipt_version,
                    decision=response.decision.value,
                    risk_level=response.risk_level.value,
                    snapshot_id=response.snapshot_id,
                    response_json=response.model_dump_json(),
                    created_at=_iso(response.evaluated_at),
                )
            )
            session.commit()

    def get_decision(self, company_id: str, decision_id: str) -> Stage2DecisionResponse | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(DevDecisionRow).where(
                    DevDecisionRow.company_id == company_id,
                    DevDecisionRow.decision_id == decision_id,
                )
            )
            if row is None:
                return None
            return Stage2DecisionResponse.model_validate_json(str(row.response_json))

    def save_decision_snapshot(self, snapshot: DecisionSnapshot) -> None:
        snapshot_id = snapshot.snapshot_id or f"snap_{snapshot.decision_id}"
        sanitized = mask_sensitive_data(snapshot.model_dump(mode="json"))
        sanitized["snapshot_id"] = snapshot_id
        with self._lock, self._session_factory() as session:
            session.add(
                DevDecisionSnapshotRow(
                    snapshot_id=snapshot_id,
                    decision_id=snapshot.decision_id,
                    company_id=snapshot.company_id,
                    case_id=snapshot.case_id,
                    receipt_id=snapshot.receipt_id,
                    receipt_version=snapshot.receipt_version,
                    policy_version=snapshot.policy_version,
                    engine_version=snapshot.decision_engine_version,
                    snapshot_json=json.dumps(sanitized, ensure_ascii=False),
                    created_at=_iso(snapshot.timestamp),
                )
            )
            session.commit()

    def get_decision_snapshot(
        self,
        company_id: str,
        decision_id: str,
    ) -> DecisionSnapshot | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(DevDecisionSnapshotRow).where(
                    DevDecisionSnapshotRow.company_id == company_id,
                    DevDecisionSnapshotRow.decision_id == decision_id,
                )
            )
            if row is None:
                return None
            return DecisionSnapshot.model_validate_json(str(row.snapshot_json))

    # ------------------------------------------------------------------
    # Approvals (single-use atomic transitions)
    # ------------------------------------------------------------------
    def _approval_from_row(self, row: DevApprovalRow) -> ApprovalRecord:
        return ApprovalRecord(
            approval_id=str(row.approval_id),
            decision_id=str(row.decision_id),
            company_id=str(row.company_id),
            case_id=str(row.case_id),
            receipt_id=str(row.receipt_id),
            receipt_version=int(row.receipt_version),
            action_type=ActionType(str(row.action_type)),
            target_service=str(row.target_service),
            params_hash=str(row.params_hash),
            authorized_actor_id=str(row.authorized_actor_id),
            policy_version=str(row.policy_version),
            audience=str(row.audience),
            status=ApprovalStatus(str(row.status)),
            single_use=bool(row.single_use),
            token_fingerprint=str(row.token_fingerprint),
            issued_at=_parse_dt(str(row.issued_at)) or datetime.now(UTC),
            expires_at=_parse_dt(str(row.expires_at)) or datetime.now(UTC),
            consumed_at=_parse_dt(str(row.consumed_at)) if row.consumed_at else None,
            revoked_at=_parse_dt(str(row.revoked_at)) if row.revoked_at else None,
            revoked_by=str(row.revoked_by) if row.revoked_by else None,
            revocation_reason=str(row.revocation_reason) if row.revocation_reason else None,
            execution_id=str(row.execution_id) if row.execution_id else None,
        )

    def save_approval(self, record: ApprovalRecord) -> None:
        with self._lock, self._session_factory() as session:
            session.add(
                DevApprovalRow(
                    approval_id=record.approval_id,
                    decision_id=record.decision_id,
                    company_id=record.company_id,
                    case_id=record.case_id,
                    receipt_id=record.receipt_id,
                    receipt_version=record.receipt_version,
                    action_type=record.action_type.value,
                    target_service=record.target_service,
                    params_hash=record.params_hash,
                    authorized_actor_id=record.authorized_actor_id,
                    policy_version=record.policy_version,
                    audience=record.audience,
                    status=record.status.value,
                    single_use=record.single_use,
                    token_fingerprint=record.token_fingerprint,
                    issued_at=_iso(record.issued_at),
                    expires_at=_iso(record.expires_at),
                    consumed_at=_iso(record.consumed_at),
                    revoked_at=_iso(record.revoked_at),
                    revoked_by=record.revoked_by,
                    revocation_reason=record.revocation_reason,
                    execution_id=record.execution_id,
                )
            )
            session.commit()

    def get_approval(self, company_id: str, approval_id: str) -> ApprovalRecord | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(DevApprovalRow).where(
                    DevApprovalRow.company_id == company_id,
                    DevApprovalRow.approval_id == approval_id,
                )
            )
            return self._approval_from_row(row) if row is not None else None

    def mark_approval_expired(self, company_id: str, approval_id: str) -> None:
        with self._lock, self._session_factory() as session:
            session.execute(
                update(DevApprovalRow)
                .where(DevApprovalRow.company_id == company_id)
                .where(DevApprovalRow.approval_id == approval_id)
                .where(DevApprovalRow.status == ApprovalStatus.APPROVED.value)
                .values(status=ApprovalStatus.EXPIRED.value)
            )
            session.commit()

    def consume_approval_atomically(
        self,
        *,
        company_id: str,
        approval_id: str,
        execution_id: str,
        consumed_at: datetime,
    ) -> bool:
        with self._lock, self._session_factory() as session:
            self._begin_write(session)
            result = session.execute(
                update(DevApprovalRow)
                .where(DevApprovalRow.company_id == company_id)
                .where(DevApprovalRow.approval_id == approval_id)
                .where(DevApprovalRow.status == ApprovalStatus.APPROVED.value)
                .where(DevApprovalRow.consumed_at.is_(None))
                .values(
                    status=ApprovalStatus.CONSUMED.value,
                    consumed_at=_iso(consumed_at),
                    execution_id=execution_id,
                )
            )
            session.commit()
            return bool(result.rowcount == 1)

    def revoke_approval(
        self,
        *,
        company_id: str,
        approval_id: str,
        revoked_by: str,
        revocation_reason: str,
        revoked_at: datetime,
    ) -> ApprovalRecord | None:
        with self._lock, self._session_factory() as session:
            self._begin_write(session)
            row = session.scalar(
                select(DevApprovalRow).where(
                    DevApprovalRow.company_id == company_id,
                    DevApprovalRow.approval_id == approval_id,
                )
            )
            if row is None:
                session.rollback()
                return None
            if str(row.status) == ApprovalStatus.CONSUMED.value:
                session.rollback()
                raise ConflictError(
                    "Approval has already been consumed and cannot be revoked.",
                    error_code="APPROVAL_ALREADY_CONSUMED",
                )
            row.status = ApprovalStatus.REVOKED.value
            row.revoked_at = _iso(revoked_at)
            row.revoked_by = revoked_by
            row.revocation_reason = revocation_reason
            session.commit()
            return self._approval_from_row(row)

    def invalidate_approvals_for_receipt(
        self,
        *,
        company_id: str,
        receipt_id: str,
        reason: str,
        invalidated_at: datetime,
    ) -> list[str]:
        with self._lock, self._session_factory() as session:
            self._begin_write(session)
            rows = session.scalars(
                select(DevApprovalRow).where(
                    DevApprovalRow.company_id == company_id,
                    DevApprovalRow.receipt_id == receipt_id,
                    DevApprovalRow.status.in_(
                        [ApprovalStatus.APPROVED.value, ApprovalStatus.SIMULATED_ONLY.value]
                    ),
                )
            ).all()
            ids: list[str] = []
            for row in rows:
                row.status = ApprovalStatus.INVALIDATED.value
                row.revoked_at = _iso(invalidated_at)
                row.revocation_reason = reason
                ids.append(str(row.approval_id))
            session.commit()
            return ids

    # ------------------------------------------------------------------
    # Simulated execution & idempotency
    # ------------------------------------------------------------------
    def get_idempotency_record(
        self,
        *,
        company_id: str,
        actor_id: str,
        operation: str,
        idempotency_key: str,
    ) -> dict[str, Any] | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(DevIdempotencyRow).where(
                    DevIdempotencyRow.company_id == company_id,
                    DevIdempotencyRow.actor_id == actor_id,
                    DevIdempotencyRow.operation == operation,
                    DevIdempotencyRow.idempotency_key == idempotency_key,
                )
            )
            if row is None:
                return None
            return {
                "request_hash": str(row.request_hash),
                "execution_id": str(row.execution_id) if row.execution_id else None,
                "status_code": int(row.status_code),
                "response_json": str(row.response_json),
            }

    def has_execution_for_fingerprint(
        self,
        *,
        company_id: str,
        case_id: str,
        receipt_id: str,
        receipt_version: int,
        action_fingerprint: str,
    ) -> bool:
        with self._session_factory() as session:
            existing = session.scalar(
                select(DevExecutionRow.execution_id).where(
                    DevExecutionRow.company_id == company_id,
                    DevExecutionRow.case_id == case_id,
                    DevExecutionRow.receipt_id == receipt_id,
                    DevExecutionRow.receipt_version == receipt_version,
                    DevExecutionRow.action_fingerprint == action_fingerprint,
                )
            )
            return existing is not None

    def execute_simulation_atomic(
        self,
        *,
        company_id: str,
        actor_id: str,
        operation: str,
        idempotency_key: str,
        request_hash: str,
        approval_id: str,
        case_id: str,
        receipt_id: str,
        receipt_version: int,
        action_fingerprint: str,
        action_type: str,
        target_service: str,
        execution_id: str,
        status: str,
        result_payload: dict[str, Any],
        executed_at: datetime,
        evidence: ExecutionEvidence | None = None,
        new_resolution_status: ResolutionStatus | None = None,
    ) -> tuple[bool, dict[str, Any]]:
        """Atomically enforce idempotency, consume approval, and record simulated execution.

        Returns ``(was_replay, payload_dict)``.
        Raises ``ConflictError`` if the idempotency key collides with a different request hash
        or if the approval was already consumed concurrently.
        """
        with self._lock, self._session_factory() as session:
            self._begin_write(session)
            try:
                idem_row = session.scalar(
                    select(DevIdempotencyRow).where(
                        DevIdempotencyRow.company_id == company_id,
                        DevIdempotencyRow.actor_id == actor_id,
                        DevIdempotencyRow.operation == operation,
                        DevIdempotencyRow.idempotency_key == idempotency_key,
                    )
                )
                if idem_row is not None:
                    if str(idem_row.request_hash) != request_hash:
                        session.rollback()
                        raise ConflictError(
                            "Idempotency-Key was already used with different request parameters.",
                            error_code="IDEMPOTENCY_KEY_CONFLICT",
                        )
                    stored = json.loads(str(idem_row.response_json))
                    stored["idempotent_replay"] = True
                    session.commit()
                    return True, stored

                # Atomically consume approval (single-use check inside same transaction!).
                upd = session.execute(
                    update(DevApprovalRow)
                    .where(DevApprovalRow.company_id == company_id)
                    .where(DevApprovalRow.approval_id == approval_id)
                    .where(DevApprovalRow.status == ApprovalStatus.APPROVED.value)
                    .where(DevApprovalRow.consumed_at.is_(None))
                    .values(
                        status=ApprovalStatus.CONSUMED.value,
                        consumed_at=_iso(executed_at),
                        execution_id=execution_id,
                    )
                )
                if upd.rowcount != 1:
                    session.rollback()
                    raise ConflictError(
                        "Approval token has already been consumed or is no longer usable.",
                        error_code="APPROVAL_ALREADY_CONSUMED",
                    )

                session.add(
                    DevExecutionRow(
                        execution_id=execution_id,
                        approval_id=approval_id,
                        idempotency_key=idempotency_key,
                        company_id=company_id,
                        case_id=case_id,
                        receipt_id=receipt_id,
                        receipt_version=receipt_version,
                        action_fingerprint=action_fingerprint,
                        action_type=action_type,
                        target_service=target_service,
                        status=status,
                        result_json=json.dumps(result_payload, ensure_ascii=False),
                        executed_by=actor_id,
                        executed_at=_iso(executed_at),
                    )
                )

                if evidence is not None:
                    session.add(
                        DevEvidenceRow(
                            evidence_id=evidence.evidence_id,
                            company_id=evidence.company_id,
                            case_id=evidence.case_id,
                            action_execution_id=evidence.action_execution_id,
                            verified=evidence.verified,
                            payload_json=evidence.model_dump_json(),
                            created_at=_iso(evidence.timestamp),
                        )
                    )

                if new_resolution_status is not None:
                    session.execute(
                        update(DevCaseRow)
                        .where(DevCaseRow.company_id == company_id)
                        .where(DevCaseRow.case_id == case_id)
                        .values(resolution_status=new_resolution_status.value)
                    )

                session.add(
                    DevIdempotencyRow(
                        company_id=company_id,
                        actor_id=actor_id,
                        operation=operation,
                        idempotency_key=idempotency_key,
                        request_hash=request_hash,
                        execution_id=execution_id,
                        status_code=200,
                        response_json=json.dumps(result_payload, ensure_ascii=False),
                        created_at=_iso(executed_at),
                    )
                )
                session.commit()
                return False, result_payload
            except ConflictError:
                raise
            except IntegrityError as exc:
                session.rollback()
                raise ConflictError(
                    "Concurrent duplicate execution attempt rejected.",
                    error_code="DUPLICATE_ACTION_ATTEMPT",
                ) from exc

    def list_executions(self, company_id: str, case_id: str | None = None) -> list[dict[str, Any]]:
        with self._session_factory() as session:
            stmt = select(DevExecutionRow).where(DevExecutionRow.company_id == company_id)
            if case_id is not None:
                stmt = stmt.where(DevExecutionRow.case_id == case_id)
            rows = session.scalars(stmt.order_by(DevExecutionRow.executed_at.asc())).all()
            return [json.loads(str(r.result_json)) for r in rows]

    # ------------------------------------------------------------------
    # Reviews
    # ------------------------------------------------------------------
    def save_review(self, review: ReviewRecord) -> None:
        with self._lock, self._session_factory() as session:
            session.merge(
                DevReviewRow(
                    review_id=review.review_id,
                    company_id=review.company_id,
                    case_id=review.case_id,
                    decision_id=review.decision_id,
                    receipt_id=review.receipt_id,
                    status=review.status.value,
                    requested_by=review.requested_by,
                    payload_json=review.model_dump_json(),
                    created_at=_iso(review.created_at),
                    updated_at=_iso(review.updated_at),
                )
            )
            session.commit()

    def get_review(self, company_id: str, review_id: str) -> ReviewRecord | None:
        with self._session_factory() as session:
            row = session.scalar(
                select(DevReviewRow).where(
                    DevReviewRow.company_id == company_id,
                    DevReviewRow.review_id == review_id,
                )
            )
            return ReviewRecord.model_validate_json(str(row.payload_json)) if row else None

    def list_reviews(
        self,
        company_id: str,
        *,
        status: ReviewStatus | None = None,
        case_id: str | None = None,
        requested_by: str | None = None,
    ) -> list[ReviewRecord]:
        with self._session_factory() as session:
            stmt = select(DevReviewRow).where(DevReviewRow.company_id == company_id)
            if status is not None:
                stmt = stmt.where(DevReviewRow.status == status.value)
            if case_id is not None:
                stmt = stmt.where(DevReviewRow.case_id == case_id)
            if requested_by is not None:
                stmt = stmt.where(DevReviewRow.requested_by == requested_by)
            rows = session.scalars(stmt.order_by(DevReviewRow.created_at.desc())).all()
            return [ReviewRecord.model_validate_json(str(r.payload_json)) for r in rows]

    # ------------------------------------------------------------------
    # Append-only audit events
    # ------------------------------------------------------------------
    def append_audit_event(self, event: AuditEventRecord) -> None:
        safe_details = mask_sensitive_data(event.details)
        with self._lock, self._session_factory() as session:
            session.add(
                DevAuditEventRow(
                    event_id=event.event_id,
                    correlation_id=event.correlation_id,
                    company_id=event.company_id,
                    case_id=event.case_id,
                    actor_id=event.actor_id,
                    actor_role=event.actor_role,
                    event_type=event.event_type,
                    resource_type=event.resource_type,
                    resource_id=event.resource_id,
                    details_json=json.dumps(safe_details, ensure_ascii=False, default=str),
                    created_at=_iso(event.created_at),
                )
            )
            session.commit()

    def list_audit_events(
        self,
        company_id: str,
        *,
        case_id: str | None = None,
        event_type: str | None = None,
        limit: int = 100,
    ) -> list[AuditEventRecord]:
        bounded = max(1, min(limit, 500))
        with self._session_factory() as session:
            stmt = select(DevAuditEventRow).where(DevAuditEventRow.company_id == company_id)
            if case_id is not None:
                stmt = stmt.where(DevAuditEventRow.case_id == case_id)
            if event_type is not None:
                stmt = stmt.where(DevAuditEventRow.event_type == event_type)
            rows = session.scalars(
                stmt.order_by(DevAuditEventRow.created_at.desc()).limit(bounded)
            ).all()
            return [
                AuditEventRecord(
                    event_id=str(r.event_id),
                    correlation_id=str(r.correlation_id),
                    company_id=str(r.company_id) if r.company_id else None,
                    case_id=str(r.case_id) if r.case_id else None,
                    actor_id=str(r.actor_id) if r.actor_id else None,
                    actor_role=str(r.actor_role) if r.actor_role else None,
                    event_type=str(r.event_type),
                    resource_type=str(r.resource_type),
                    resource_id=str(r.resource_id),
                    details=json.loads(str(r.details_json)),
                    created_at=_parse_dt(str(r.created_at)) or datetime.now(UTC),
                )
                for r in rows
            ]
