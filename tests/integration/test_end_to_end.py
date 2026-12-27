"""Comprehensive end-to-end tests across all ClariX modules (in-memory SQLite only)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from clarix.context.conversation_memory import (
    get_conversation_messages,
    store_message,
)
from clarix.context.intent_versioning import (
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
from clarix.database.models import (
    AuditLog,
    Commitment,
    ConversationMessage,
    IntentRecord,
    Outcome,
)
from clarix.monitoring.commitment_tracker import (
    create_commitment,
    get_commitments_by_conversation,
    get_overdue_commitments,
    update_commitment_status,
)
from clarix.monitoring.deadline_monitor import ALERT_ACTION, check_overdue_deadlines
from clarix.outcomes.outcome_verifier import (
    BusinessEvidence,
    EvidenceProviderError,
    FinalOutcomeAlreadyExistsError,
    get_final_outcome,
    get_outcomes_for_commitment,
    verify_commitment,
)


class _SimulatorEvidenceAdapter:
    """In-process adapter feeding Flask simulator /evidence responses into OutcomeVerifier."""

    def __init__(self, client: Any, url: str, *, company_id_override: int | None = None) -> None:
        self.client = client
        self.url = url
        self.company_id_override = company_id_override

    def fetch_evidence(
        self,
        commitment: Commitment,
        *,
        company_id: int,
        as_of: datetime,
    ) -> BusinessEvidence | None:
        cid = self.company_id_override if self.company_id_override is not None else company_id
        resp = self.client.get(self.url, headers={"X-Company-Id": str(cid)})
        if resp.status_code != 200:
            raise RuntimeError(f"Simulated business API returned HTTP {resp.status_code}")
        data = resp.get_json()
        completed_at = (
            datetime.fromisoformat(data["completed_at"].replace("Z", "+00:00"))
            if data["completed_at"] is not None
            else None
        )
        return BusinessEvidence(
            source=data["source"],
            observed_status=data["observed_status"],
            completed_at=completed_at,
            expected_value=data["expected_value"],
            actual_value=data["actual_value"],
            reference_id=data["reference_id"],
            verification_method=data["verification_method"],
            confidence_score=data["confidence_score"],
            details=data["details"],
        )


@pytest.mark.integration
def test_e2e_all_five_verdicts_across_simulated_systems(
    session_factory: sessionmaker[Session],
    seeded_world: dict[str, Any],
    retail_client: Any,
    food_client: Any,
    base_time: datetime,
) -> None:
    """Exercise matches, mismatch, pending, late, and unverified end-to-end."""
    r_co = seeded_world["retail_company_id"]
    r_cv = seeded_world["retail_conversation_id"]
    f_co = seeded_world["food_company_id"]
    f_cv = seeded_world["food_conversation_id"]

    # Retail actions via simulated REST API:
    # 1) Completed replacement on RET-1001 (qty 1 == ordered qty 1 -> matches)
    rep_resp = retail_client.post(
        "/api/retail/orders/RET-1001/replacements",
        json={"company_id": r_co, "reason": "damaged box", "quantity": 1, "status": "completed"},
    )
    assert rep_resp.status_code == 201

    # 2) Partial refund on RET-1001 (actual $30 != expected order total $120 -> mismatch)
    ref_resp = retail_client.post(
        "/api/retail/orders/RET-1001/refunds",
        json={"company_id": r_co, "amount": 30.0, "reason": "partial goodwill", "status": "completed"},
    )
    assert ref_resp.status_code == 201

    # Use a generous deadline for immediate simulated actions so matches/mismatch are not late
    future_due = datetime(2027, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

    with session_factory() as s:
        # Retail commitments
        cm_match = create_commitment(
            s, r_cv, "replacement", "Replace damaged headset RET-1001",
            company_id=r_co, promised_at=base_time, due_at=future_due,
            correlation_id="e2e-verdicts-retail",
        )
        cm_mismatch = create_commitment(
            s, r_cv, "refund", "Full refund USD 120 for RET-1001",
            company_id=r_co, promised_at=base_time, due_at=future_due,
            correlation_id="e2e-verdicts-retail",
        )
        cm_pending = create_commitment(
            s, r_cv, "delivery", "Deliver RET-1002",
            company_id=r_co, promised_at=base_time,
            due_at=base_time + timedelta(hours=4),
            correlation_id="e2e-verdicts-retail",
        )
        # Food commitments
        cm_late = create_commitment(
            s, f_cv, "delivery", "Deliver FD-2002 within 30m",
            company_id=f_co,
            promised_at=datetime(2026, 12, 26, 12, 0, 0, tzinfo=timezone.utc),
            due_at=datetime(2026, 12, 26, 12, 30, 0, tzinfo=timezone.utc),
            correlation_id="e2e-verdicts-food",
        )
        cm_unverified = create_commitment(
            s, f_cv, "refund", "Refund for FD-2001 (none issued yet)",
            company_id=f_co, promised_at=base_time, due_at=future_due,
            correlation_id="e2e-verdicts-food",
        )
        s.commit()

        # Verify MATCHES
        out_match = verify_commitment(
            s, cm_match.id, company_id=r_co,
            evidence_provider=_SimulatorEvidenceAdapter(
                retail_client, "/api/retail/orders/RET-1001/evidence?action=replacement"
            ),
            is_final=True, correlation_id="e2e-verdicts-retail",
        )
        # Verify MISMATCH
        out_mismatch = verify_commitment(
            s, cm_mismatch.id, company_id=r_co,
            evidence_provider=_SimulatorEvidenceAdapter(
                retail_client, "/api/retail/orders/RET-1001/evidence?action=refund"
            ),
            is_final=True, correlation_id="e2e-verdicts-retail",
        )
        # Verify PENDING before deadline, then LATE after deadline (non-final -> final)
        out_pending = verify_commitment(
            s, cm_pending.id, company_id=r_co,
            evidence_provider=_SimulatorEvidenceAdapter(
                retail_client, "/api/retail/orders/RET-1002/evidence?action=delivery"
            ),
            verified_at=base_time + timedelta(hours=1),
            is_final=False, correlation_id="e2e-verdicts-retail",
        )
        out_pending_late = verify_commitment(
            s, cm_pending.id, company_id=r_co,
            evidence_provider=_SimulatorEvidenceAdapter(
                retail_client, "/api/retail/orders/RET-1002/evidence?action=delivery"
            ),
            verified_at=base_time + timedelta(hours=5),
            is_final=True, correlation_id="e2e-verdicts-retail",
        )
        # Verify LATE (completed after due_at)
        out_late = verify_commitment(
            s, cm_late.id, company_id=f_co,
            evidence_provider=_SimulatorEvidenceAdapter(
                food_client, "/api/food/orders/FD-2002/evidence?action=delivery"
            ),
            is_final=True, correlation_id="e2e-verdicts-food",
        )
        # Verify UNVERIFIED (no refund record yet -> not_found)
        out_unverified = verify_commitment(
            s, cm_unverified.id, company_id=f_co,
            evidence_provider=_SimulatorEvidenceAdapter(
                food_client, "/api/food/orders/FD-2001/evidence?action=refund"
            ),
            is_final=False, correlation_id="e2e-verdicts-food",
        )
        s.commit()

        assert (out_match.evidence_json["verdict"], out_match.outcome_status) == ("matches", "verified_fulfilled")
        assert (out_mismatch.evidence_json["verdict"], out_mismatch.outcome_status) == ("mismatch", "unfulfilled")
        assert (out_pending.evidence_json["verdict"], out_pending.outcome_status) == ("pending", "pending_verification")
        assert (out_pending_late.evidence_json["verdict"], out_pending_late.outcome_status) == ("late", "breached")
        assert (out_late.evidence_json["verdict"], out_late.outcome_status) == ("late", "breached")
        assert "promised_delivery_at" in out_late.evidence_json["evidence"]["details"]
        assert "delivered_at" in out_late.evidence_json["evidence"]["details"]
        assert (out_unverified.evidence_json["verdict"], out_unverified.outcome_status) == ("unverified", "inconclusive")

        # Interim + final outcome history preserved cleanly on cm_pending
        pending_hist = get_outcomes_for_commitment(s, cm_pending.id, company_id=r_co)
        assert [o.evidence_json["verdict"] for o in pending_hist] == ["pending", "late"]
        assert get_final_outcome(s, cm_pending.id, company_id=r_co).id == out_pending_late.id

        # Second final outcome must be rejected
        with pytest.raises(FinalOutcomeAlreadyExistsError):
            verify_commitment(s, cm_match.id, company_id=r_co, verdict="mismatch", is_final=True)

        # Verify audit trails match company scopes and event counts
        r_trail = get_correlation_trail(s, "e2e-verdicts-retail", company_id=r_co)
        f_trail = get_correlation_trail(s, "e2e-verdicts-food", company_id=f_co)
        assert [a.action for a in r_trail].count("created") == 3
        assert [a.action for a in r_trail].count("verified") == 4
        assert [a.action for a in f_trail].count("created") == 2
        assert [a.action for a in f_trail].count("verified") == 2


@pytest.mark.integration
def test_e2e_full_company_isolation_with_shared_keys(
    session_factory: sessionmaker[Session],
    seeded_world: dict[str, Any],
    retail_client: Any,
    food_client: Any,
    base_time: datetime,
) -> None:
    """Two companies using identical external IDs, intent keys, and correlation IDs stay isolated."""
    r_co = seeded_world["retail_company_id"]
    f_co = seeded_world["food_company_id"]
    r_cv = seeded_world["retail_conversation_id"]
    f_cv = seeded_world["food_conversation_id"]
    shared_corr = "shared-corr-001"
    due = base_time + timedelta(minutes=30)
    as_of = base_time + timedelta(hours=1)

    with session_factory() as s:
        rm = store_message(s, r_cv, "Retail msg", "customer", company_id=r_co, external_message_id="EXT-1", sent_at=base_time)
        fm = store_message(s, f_cv, "Food msg", "customer", company_id=f_co, external_message_id="EXT-1", sent_at=base_time)
        assert rm.id != fm.id

        ri = create_intent_series(s, r_cv, "same_key", "refund_request", 0.9, "llm", company_id=r_co, message_id=rm.id)
        fi = create_intent_series(s, f_cv, "same_key", "delivery_delay", 0.85, "llm", company_id=f_co, message_id=fm.id)
        assert ri.id != fi.id
        fi2 = add_intent_version(s, f_cv, "same_key", "refund_request", 0.97, "human", company_id=f_co, message_id=fm.id)

        rcm = create_commitment(s, r_cv, "refund", "Retail promise", company_id=r_co, intent_record_id=ri.id, promised_at=base_time, due_at=due, correlation_id=shared_corr)
        fcm = create_commitment(s, f_cv, "refund", "Food promise", company_id=f_co, intent_record_id=fi2.id, promised_at=base_time, due_at=due, correlation_id=shared_corr)

        check_overdue_deadlines(s, as_of=as_of, company_id=r_co, correlation_id=shared_corr)
        verify_commitment(s, rcm.id, company_id=r_co, verdict="pending", correlation_id=shared_corr)
        verify_commitment(s, fcm.id, company_id=f_co, verdict="unverified", correlation_id=shared_corr)
        s.commit()

        # Verify strict scoping across every read API
        assert [m.body for m in get_conversation_messages(s, r_cv, company_id=r_co)] == ["Retail msg"]
        assert [m.body for m in get_conversation_messages(s, f_cv, company_id=f_co)] == ["Food msg"]
        assert len(get_intent_history(s, r_cv, "same_key", company_id=r_co)) == 1
        assert get_current_intent(s, f_cv, "same_key", company_id=f_co).id == fi2.id
        assert [c.id for c in get_commitments_by_conversation(s, r_cv, company_id=r_co)] == [rcm.id]
        assert [c.id for c in get_overdue_commitments(s, as_of=as_of, company_id=f_co)] == [fcm.id]

        r_audit = get_correlation_trail(s, shared_corr, company_id=r_co)
        f_audit = get_correlation_trail(s, shared_corr, company_id=f_co)
        assert [(a.entity_type, a.action) for a in r_audit] == [
            ("commitment", "created"),
            ("commitment", ALERT_ACTION),
            ("outcome", "verified"),
        ]
        assert [(a.entity_type, a.action) for a in f_audit] == [
            ("commitment", "created"),
            ("outcome", "verified"),
        ]

        # Simulated Flask APIs also reject cross-company access
        assert retail_client.get(f"/api/retail/orders/RET-1001?company_id={f_co}").status_code == 403
        assert food_client.get(f"/api/food/orders/FD-2001?company_id={r_co}").status_code == 403


@pytest.mark.integration
def test_e2e_idempotency_failure_recovery_and_full_rollback(
    session_factory: sessionmaker[Session],
    seeded_world: dict[str, Any],
    retail_client: Any,
    food_client: Any,
    base_time: datetime,
) -> None:
    """Verify idempotency, provider failure recovery, and full multi-table rollback."""
    r_co = seeded_world["retail_company_id"]
    r_cv = seeded_world["retail_conversation_id"]
    f_co = seeded_world["food_company_id"]
    callbacks: list[Any] = []

    # 1. Provider HTTP error (403 cross-company request) rolls back cleanly with no partial outcome
    with session_factory() as s:
        m = store_message(s, r_cv, "Refund status?", "customer", company_id=r_co, external_message_id="idem-1", sent_at=base_time)
        m_dup = store_message(s, r_cv, "DUPLICATE", "customer", company_id=r_co, external_message_id="idem-1", sent_at=base_time)
        assert m_dup.id == m.id
        i1 = create_intent_series(s, r_cv, "refund_status", "refund_request", 0.9, "llm", company_id=r_co, message_id=m.id)
        cm = create_commitment(
            s, r_cv, "refund", "Refund USD 45", company_id=r_co,
            intent_record_id=i1.id, source_message_id=m.id,
            promised_at=base_time, due_at=base_time + timedelta(minutes=30),
        )
        s.commit()
        cm_id = cm.id

    with session_factory() as s:
        with pytest.raises(EvidenceProviderError):
            verify_commitment(
                s, cm_id, company_id=r_co,
                evidence_provider=_SimulatorEvidenceAdapter(
                    retail_client, "/api/retail/orders/RET-1003/evidence?action=refund",
                    company_id_override=f_co,  # triggers 403 from Retail API
                ),
            )
        assert get_outcomes_for_commitment(s, cm_id, company_id=r_co) == []

    # 2. Food Delivery duplicate cancel returns 409
    assert food_client.post(
        "/api/food/orders/FD-2001/items/ITEM-2/cancel",
        json={"company_id": f_co, "reason": "damaged"},
    ).status_code == 200
    assert food_client.post(
        "/api/food/orders/FD-2001/items/ITEM-2/cancel",
        json={"company_id": f_co, "reason": "retry"},
    ).status_code == 409

    # 3. Duplicate overdue alerts blocked across session restart while generic escalations allowed
    as_of = base_time + timedelta(hours=1)
    with session_factory() as s:
        first_alerts = check_overdue_deadlines(s, as_of=as_of, company_id=r_co, alert_callback=callbacks.append)
        s.commit()
        assert len(first_alerts) == 1 and len(callbacks) == 1

    with session_factory() as fresh:
        assert check_overdue_deadlines(fresh, as_of=as_of, company_id=r_co, alert_callback=callbacks.append) == []
        with pytest.raises(AuditLogConflictError):
            create_audit_log(fresh, "commitment", cm_id, ALERT_ACTION, "automation", company_id=r_co)
        create_audit_log(fresh, "commitment", cm_id, "escalated", "automation", company_id=r_co)
        create_audit_log(fresh, "commitment", cm_id, "escalated", "admin", company_id=r_co)
        fresh.commit()
        assert len(query_audit_logs(fresh, company_id=r_co, action=ALERT_ACTION)) == 1
        assert len(query_audit_logs(fresh, company_id=r_co, action="escalated")) == 2

    # 4. Snapshot counts, execute full multi-step uncommitted workflow (incl. nested savepoint), then rollback
    with session_factory() as s:
        before = {
            model: s.execute(select(func.count(model.id))).scalar_one()
            for model in (ConversationMessage, IntentRecord, Commitment, Outcome, AuditLog)
        }

    rb_callbacks: list[Any] = []
    with session_factory() as s:
        tm = store_message(s, r_cv, "Temp", "customer", company_id=r_co, sent_at=base_time)
        ti = create_intent_series(s, r_cv, "rb_k", "cancellation", 0.8, "r", company_id=r_co, message_id=tm.id)
        tcm = create_commitment(
            s, r_cv, "callback", "Temp cb", company_id=r_co,
            intent_record_id=ti.id, source_message_id=tm.id,
            promised_at=base_time, due_at=base_time + timedelta(minutes=10),
        )
        check_overdue_deadlines(s, as_of=as_of, company_id=r_co, alert_callback=rb_callbacks.append)
        update_commitment_status(s, tcm.id, "in_progress", company_id=r_co)
        verify_commitment(s, tcm.id, company_id=r_co, verdict="pending")
        create_audit_log(s, "commitment", tcm.id, "updated", "agent", company_id=r_co)
        assert rb_callbacks == []  # Nested savepoints must not dispatch callbacks
        s.rollback()

    assert rb_callbacks == []
    with session_factory() as s:
        after = {
            model: s.execute(select(func.count(model.id))).scalar_one()
            for model in (ConversationMessage, IntentRecord, Commitment, Outcome, AuditLog)
        }
        assert after == before
        # Committed commitment remains untouched and auditable
        assert len(get_entity_audit_history(s, "commitment", cm_id, company_id=r_co)) == 4
