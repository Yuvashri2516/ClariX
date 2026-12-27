"""Cross-module integration tests for the complete ClariX pipeline."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import threading
import time
from typing import Any

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from clarix.context.conversation_memory import (
    CompanyMismatchError as MemoryCompanyMismatchError,
    ConversationNotFoundError as MemoryConvNotFoundError,
    DuplicateSequenceError,
    get_conversation_messages,
    get_recent_history,
    store_message,
)
from clarix.context.intent_versioning import (
    CompanyMismatchError as IntentCompanyMismatchError,
    IntentSeriesAlreadyExistsError,
    IntentSeriesNotFoundError,
    MessageConversationMismatchError,
    add_intent_version,
    create_intent_series,
    get_current_intent,
    get_intent_history,
)
from clarix.database.audit_log_manager import (
    AuditLogConflictError,
    create_audit_log,
    get_correlation_trail,
    get_entity_audit_history,
    query_audit_logs,
)
from clarix.database.db_connection import get_connection
from clarix.database.models import (
    AuditLog,
    Commitment,
    Conversation,
    ConversationMessage,
    IntentRecord,
    Outcome,
)
from clarix.monitoring.commitment_tracker import (
    CompanyMismatchError as CommitmentCompanyMismatchError,
    LinkedRecordMismatchError,
    create_commitment,
    get_commitments_by_conversation,
    get_overdue_commitments,
    update_commitment_status,
)
from clarix.monitoring.deadline_monitor import (
    ALERT_ACTION,
    check_overdue_deadlines,
    start_monitoring,
    stop_monitoring,
)
from clarix.outcomes.outcome_verifier import (
    BusinessEvidence,
    CompanyMismatchError as OutcomeCompanyMismatchError,
    verify_commitment,
)


class _FlaskApiEvidenceAdapter:
    """Test-only adapter connecting simulated Flask REST APIs to EvidenceProvider."""

    def __init__(self, client: Any, url: str) -> None:
        self.client = client
        self.url = url

    def fetch_evidence(
        self,
        commitment: Commitment,
        *,
        company_id: int,
        as_of: datetime,
    ) -> BusinessEvidence | None:
        resp = self.client.get(self.url, headers={"X-Company-Id": str(company_id)})
        if resp.status_code != 200:
            raise RuntimeError(f"Simulated API returned {resp.status_code}")
        data = resp.get_json()
        completed = (
            datetime.fromisoformat(data["completed_at"].replace("Z", "+00:00"))
            if data["completed_at"] is not None
            else None
        )
        return BusinessEvidence(
            source=data["source"],
            observed_status=data["observed_status"],
            completed_at=completed,
            expected_value=data["expected_value"],
            actual_value=data["actual_value"],
            reference_id=data["reference_id"],
            verification_method=data["verification_method"],
            confidence_score=data["confidence_score"],
            details=data["details"],
        )


def test_raw_db_connection_enforces_foreign_keys() -> None:
    conn = get_connection()
    try:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("SELECT 1").fetchone()[0] == 1
    finally:
        conn.close()


@pytest.mark.integration
def test_end_to_end_retail_pipeline(
    session_factory: sessionmaker[Session],
    seeded_world: dict[str, Any],
    retail_client: Any,
    base_time: datetime,
) -> None:
    r_co = seeded_world["retail_company_id"]
    r_cv = seeded_world["retail_conversation_id"]
    corr_id = "e2e-retail-run-1"
    alerts_fired: list[Any] = []

    with session_factory() as s:
        # 1. Conversation memory + idempotent duplicate ingestion
        m1 = store_message(
            s, r_cv, "My lamp arrived late; I want a refund.", "customer",
            company_id=r_co, external_message_id="ret-msg-1", sent_at=base_time,
        )
        m1_dup = store_message(
            s, r_cv, "RETRY PAYLOAD", "customer",
            company_id=r_co, external_message_id="ret-msg-1", sent_at=base_time,
        )
        assert m1_dup.id == m1.id
        m2 = store_message(
            s, r_cv, "We will refund USD 45 within 2 hours.", "agent",
            company_id=r_co, external_message_id="ret-msg-2",
            sent_at=base_time + timedelta(minutes=2),
        )
        assert [m.sequence_number for m in get_conversation_messages(s, r_cv, company_id=r_co)] == [1, 2]
        assert [m.sequence_number for m in get_recent_history(s, r_cv, limit=1, company_id=r_co)] == [2]

        # 2. Intent versioning (v1 -> v2, history preserved)
        v1 = create_intent_series(
            s, r_cv, "lamp_issue", "delivery_delay", 0.78, "rule_engine",
            company_id=r_co, message_id=m1.id,
        )
        v2 = add_intent_version(
            s, r_cv, "lamp_issue", "refund_request", 0.96, "llm_v1",
            company_id=r_co, message_id=m1.id, status="confirmed",
            change_reason="Customer explicitly requested a refund",
        )
        assert [r.version_number for r in get_intent_history(s, r_cv, "lamp_issue", company_id=r_co)] == [1, 2]
        assert v1.is_current is False and v1.status == "superseded"
        assert get_current_intent(s, r_cv, "lamp_issue", company_id=r_co).id == v2.id

        # 3. Commitment tracking linked to latest intent & agent message
        due = datetime(2026, 12, 26, 18, 0, 0, tzinfo=timezone.utc)
        cm = create_commitment(
            s, r_cv, "refund", "Refund USD 45 for RET-1003",
            company_id=r_co, intent_record_id=v2.id, source_message_id=m2.id,
            owner="billing_team", priority="high", promised_at=base_time, due_at=due,
            correlation_id=corr_id,
        )
        assert len(get_overdue_commitments(s, as_of=due + timedelta(minutes=10), company_id=r_co)) == 1

        # 4. Deadline monitor raises dedicated overdue_deadline_alert after commit
        alerts = check_overdue_deadlines(
            s, as_of=due + timedelta(minutes=10), company_id=r_co,
            alert_callback=alerts_fired.append, correlation_id=corr_id,
        )
        assert len(alerts) == 1
        assert alerts_fired == []  # Must NOT fire prior to commit
        s.commit()
        assert len(alerts_fired) == 1
        assert alerts_fired[0].commitment_id == cm.id

        # 5. Verify commitment via simulated Retail REST API adapter
        adapter = _FlaskApiEvidenceAdapter(
            retail_client, "/api/retail/orders/RET-1003/evidence?action=refund"
        )
        outcome = verify_commitment(
            s, cm.id, company_id=r_co, evidence_provider=adapter,
            verified_at=due + timedelta(minutes=15), is_final=True,
            correlation_id=corr_id,
        )
        assert outcome.outcome_status == "verified_fulfilled"
        assert outcome.evidence_json["verdict"] == "matches"

        # 6. Explicitly update commitment status to fulfilled
        update_commitment_status(
            s, cm.id, "fulfilled", company_id=r_co,
            verification_confidence=outcome.confidence_score,
            actor_type="automation", actor_id="verifier",
            correlation_id=corr_id, reason="Verified against RET-1003 refund",
        )
        s.commit()

        # 7. Audit consistency across the full correlation trail
        trail = get_correlation_trail(s, corr_id, company_id=r_co)
        assert [(a.entity_type, a.action) for a in trail] == [
            ("commitment", "created"),
            ("commitment", ALERT_ACTION),
            ("outcome", "verified"),
            ("commitment", "status_changed"),
        ]
        # Food company must see ZERO entries from Retail's correlation trail
        assert get_correlation_trail(s, corr_id, company_id=seeded_world["food_company_id"]) == []


@pytest.mark.integration
def test_end_to_end_food_delivery_late_and_cancellation_flow(
    session_factory: sessionmaker[Session],
    seeded_world: dict[str, Any],
    food_client: Any,
    base_time: datetime,
) -> None:
    f_co = seeded_world["food_company_id"]
    f_cv = seeded_world["food_conversation_id"]

    # Trigger a real item cancellation + refund inside the simulated Food Delivery API
    cnl = food_client.post(
        "/api/food/orders/FD-2001/items/ITEM-3/cancel",
        json={"company_id": f_co, "reason": "sold out"},
    )
    assert cnl.status_code == 200

    with session_factory() as s:
        # FD-2002 was promised at 12:30 UTC and delivered at 12:50 UTC (20 min late)
        cm_deliv = create_commitment(
            s, f_cv, "delivery", "Deliver FD-2002 within 30 minutes",
            company_id=f_co,
            promised_at=datetime(2026, 12, 26, 12, 0, 0, tzinfo=timezone.utc),
            due_at=datetime(2026, 12, 26, 12, 30, 0, tzinfo=timezone.utc),
        )
        cm_cancel = create_commitment(
            s, f_cv, "item_cancellation", "Cancel ITEM-3 on FD-2001",
            company_id=f_co, promised_at=base_time,
        )
        s.commit()

        out_late = verify_commitment(
            s, cm_deliv.id, company_id=f_co,
            evidence_provider=_FlaskApiEvidenceAdapter(
                food_client, "/api/food/orders/FD-2002/evidence?action=delivery"
            ),
            is_final=True,
        )
        out_cancel = verify_commitment(
            s, cm_cancel.id, company_id=f_co,
            evidence_provider=_FlaskApiEvidenceAdapter(
                food_client, "/api/food/orders/FD-2001/evidence?action=cancellation"
            ),
            is_final=True,
        )
        s.commit()

        assert out_late.evidence_json["verdict"] == "late"
        assert out_late.outcome_status == "breached"
        assert out_cancel.evidence_json["verdict"] == "matches"
        assert out_cancel.outcome_status == "verified_fulfilled"


@pytest.mark.integration
def test_cross_module_company_isolation_and_composite_fk(
    session_factory: sessionmaker[Session],
    seeded_world: dict[str, Any],
    base_time: datetime,
) -> None:
    r_co = seeded_world["retail_company_id"]
    f_co = seeded_world["food_company_id"]
    r_cv = seeded_world["retail_conversation_id"]
    f_cv = seeded_world["food_conversation_id"]
    r_cu = seeded_world["retail_customer_id"]

    # Database composite FK blocks attaching Retail customer to Food company conversation
    with session_factory() as s:
        s.add(Conversation(company_id=f_co, customer_id=r_cu, channel="sms", started_at=base_time))
        with pytest.raises(IntegrityError):
            s.flush()
        s.rollback()

    with session_factory() as s:
        m_f = store_message(s, f_cv, "Food msg", "customer", company_id=f_co, sent_at=base_time)
        i_f = create_intent_series(s, f_cv, "late_food", "delivery_delay", 0.9, "llm", company_id=f_co, message_id=m_f.id)
        cm_r = create_commitment(s, r_cv, "refund", "Retail refund", company_id=r_co, promised_at=base_time)
        s.commit()

        with pytest.raises(MemoryCompanyMismatchError):
            store_message(s, r_cv, "intrude", company_id=f_co)
        with pytest.raises(IntentCompanyMismatchError):
            create_intent_series(s, r_cv, "x", "y", 0.5, "r", company_id=f_co)
        with pytest.raises(CommitmentCompanyMismatchError):
            create_commitment(s, r_cv, "refund", "intrude", company_id=f_co)
        with pytest.raises(OutcomeCompanyMismatchError):
            verify_commitment(s, cm_r.id, company_id=f_co, verdict="matches")
        # Cross-conversation links rejected
        with pytest.raises(MessageConversationMismatchError):
            create_intent_series(s, r_cv, "cross", "y", 0.5, "r", company_id=r_co, message_id=m_f.id)
        with pytest.raises(LinkedRecordMismatchError):
            create_commitment(s, r_cv, "refund", "cross", company_id=r_co, intent_record_id=i_f.id)


@pytest.mark.integration
def test_cross_module_rollback_and_callback_suppression(
    session_factory: sessionmaker[Session],
    seeded_world: dict[str, Any],
    base_time: datetime,
) -> None:
    r_co = seeded_world["retail_company_id"]
    r_cv = seeded_world["retail_conversation_id"]
    callbacks: list[Any] = []

    with session_factory() as s:
        msg = store_message(s, r_cv, "Temp msg", "customer", company_id=r_co, sent_at=base_time)
        intent = create_intent_series(s, r_cv, "tmp_intent", "refund_request", 0.9, "r", company_id=r_co, message_id=msg.id)
        cm = create_commitment(
            s, r_cv, "refund", "Temp commitment", company_id=r_co,
            intent_record_id=intent.id, source_message_id=msg.id,
            promised_at=base_time, due_at=base_time + timedelta(minutes=30),
        )
        check_overdue_deadlines(
            s, as_of=base_time + timedelta(hours=1), company_id=r_co,
            alert_callback=callbacks.append,
        )
        # Releasing a nested SAVEPOINT must NOT trigger alert_callback
        with s.begin_nested():
            s.execute(select(func.count(Commitment.id))).scalar_one()
        assert callbacks == []
        verify_commitment(s, cm.id, company_id=r_co, verdict="pending")
        assert callbacks == []
        s.rollback()

    assert callbacks == []
    with session_factory() as s:
        for model in (ConversationMessage, IntentRecord, Commitment, Outcome, AuditLog):
            assert s.execute(select(func.count(model.id))).scalar_one() == 0


@pytest.mark.integration
def test_nested_savepoint_release_does_not_fire_before_outer_rollback(
    session_factory: sessionmaker[Session],
    seeded_world: dict[str, Any],
    base_time: datetime,
) -> None:
    r_co = seeded_world["retail_company_id"]
    r_cv = seeded_world["retail_conversation_id"]
    callbacks: list[Any] = []

    with session_factory() as s:
        cm = create_commitment(
            s, r_cv, "refund", "Nested savepoint check", company_id=r_co,
            promised_at=base_time, due_at=base_time + timedelta(minutes=30),
        )
        check_overdue_deadlines(
            s, as_of=base_time + timedelta(hours=1), company_id=r_co,
            alert_callback=callbacks.append,
        )
        # Explicit nested SAVEPOINT release must NOT dispatch queued callbacks
        with s.begin_nested():
            create_audit_log(
                s, "commitment", cm.id, "updated", "system", company_id=r_co
            )
        assert callbacks == []
        # Rolling back the outer transaction must discard queued callbacks and rows
        s.rollback()

    assert callbacks == []
    with session_factory() as s:
        assert s.execute(select(func.count(Commitment.id))).scalar_one() == 0
        assert s.execute(select(func.count(AuditLog.id))).scalar_one() == 0


@pytest.mark.integration
def test_duplicate_prevention_scheduler_and_invalid_inputs(
    session_factory: sessionmaker[Session],
    seeded_world: dict[str, Any],
    base_time: datetime,
) -> None:
    r_co = seeded_world["retail_company_id"]
    r_cv = seeded_world["retail_conversation_id"]
    due = base_time + timedelta(minutes=30)
    as_of = base_time + timedelta(hours=1)

    with session_factory() as s:
        store_message(s, r_cv, "First", "customer", company_id=r_co, sequence_number=1, sent_at=base_time)
        with pytest.raises(DuplicateSequenceError):
            store_message(s, r_cv, "Collide", "customer", company_id=r_co, sequence_number=1, sent_at=base_time)

        create_intent_series(s, r_cv, "dup_k", "x", 0.5, "r", company_id=r_co)
        with pytest.raises(IntentSeriesAlreadyExistsError):
            create_intent_series(s, r_cv, "dup_k", "x", 0.5, "r", company_id=r_co)
        with pytest.raises(IntentSeriesNotFoundError):
            add_intent_version(s, r_cv, "missing_k", "x", 0.5, "r", company_id=r_co)
        with pytest.raises(MemoryConvNotFoundError):
            get_conversation_messages(s, 99999)

        cm = create_commitment(s, r_cv, "refund", "Overdue item", company_id=r_co, promised_at=base_time, due_at=due)
        s.commit()
        cm_id = cm.id

    # Scheduler fires overdue_deadline_alert exactly once across multiple intervals
    evt = threading.Event()
    received: list[int] = []

    def on_alert(alert: Any) -> None:
        received.append(alert.commitment_id)
        evt.set()

    monitor = start_monitoring(
        session_factory,
        interval_seconds=0.1,
        company_id=r_co,
        alert_callback=on_alert,
        clock=lambda: as_of,
        run_immediately=True,
    )
    assert evt.wait(timeout=3.0)
    time.sleep(0.3)
    stop_monitoring(monitor)
    assert monitor.is_running is False
    assert received == [cm_id]

    # Duplicate manual alert via audit_log_manager hits unique index cleanly
    with session_factory() as s:
        with pytest.raises(AuditLogConflictError):
            create_audit_log(
                s, "commitment", cm_id, ALERT_ACTION, "automation", company_id=r_co
            )
        # Non-alert escalations remain permitted alongside the overdue alert
        create_audit_log(s, "commitment", cm_id, "escalated", "automation", company_id=r_co)
        create_audit_log(s, "commitment", cm_id, "escalated", "agent", company_id=r_co)
        s.commit()
        assert len(get_entity_audit_history(s, "commitment", cm_id, company_id=r_co)) == 4
        assert len(get_commitments_by_conversation(s, r_cv, company_id=r_co)) == 1
        assert len(query_audit_logs(s, company_id=r_co, action="escalated")) == 2

        # Failure handling: missing table wrapped cleanly
        s.execute(text("DROP TABLE audit_logs"))
        s.commit()
    with session_factory() as s:
        with pytest.raises(Exception):
            get_entity_audit_history(s, "commitment", cm_id, company_id=r_co)
