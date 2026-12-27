"""Focused unit tests for database.audit_log_manager using in-memory SQLite."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import unittest

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import sessionmaker

import clarix.database.audit_log_manager as alm
from clarix.database.audit_log_manager import (
    AuditLogConflictError,
    AuditLogError,
    AuditLogNotFoundError,
    CompanyMismatchError,
    MAX_PAGE_LIMIT,
    create_audit_log,
    get_audit_log_by_id,
    get_correlation_trail,
    get_entity_audit_history,
    query_audit_logs,
)
from clarix.database.models import AuditLog, Base, Company, Conversation, Customer
from clarix.monitoring.commitment_tracker import create_commitment


class TestAuditLogManager(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.SessionFactory = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.t0 = datetime(2026, 12, 26, 10, 0, 0, tzinfo=timezone.utc)

        with self.SessionFactory() as s:
            c1 = Company(company_code="acme", name="Acme Retail")
            c2 = Company(company_code="nova", name="Nova Food")
            s.add_all([c1, c2])
            s.flush()
            cu1 = Customer(company=c1, full_name="Alice")
            cu2 = Customer(company=c2, full_name="Bob")
            s.add_all([cu1, cu2])
            s.flush()
            conv1 = Conversation(company=c1, customer=cu1, channel="chat", started_at=self.t0)
            conv2 = Conversation(company=c2, customer=cu2, channel="email", started_at=self.t0)
            s.add_all([conv1, conv2])
            s.flush()
            cm1 = create_commitment(
                s, conv1.id, "refund", "Refund USD 50",
                company_id=c1.id, promised_at=self.t0,
                correlation_id="run-1",
            )
            cm2 = create_commitment(
                s, conv2.id, "callback", "Callback customer",
                company_id=c2.id, promised_at=self.t0,
                correlation_id="run-1",
            )
            s.commit()

            self.c1_id = c1.id
            self.c2_id = c2.id
            self.conv1_id = conv1.id
            self.cm1_id = cm1.id
            self.cm2_id = cm2.id

    def tearDown(self) -> None:
        self.engine.dispose()

    def test_create_and_preserve_before_after_json_states(self) -> None:
        before = {"status": "open", "owner": "tier1"}
        after = {"status": "in_progress", "owner": "billing", "meta": {"attempt": 1}}
        with self.SessionFactory() as s:
            entry = create_audit_log(
                s,
                "commitment",
                self.cm1_id,
                "status_changed",
                "agent",
                company_id=self.c1_id,
                actor_id="agent_1",
                correlation_id="run-1",
                before_state=before,
                after_state=after,
                reason="Escalated to billing",
                created_at=self.t0 + timedelta(minutes=10),
            )
            # Mutating caller dict must not mutate persisted JSON copy
            before["status"] = "MUTATED"
            after["meta"]["attempt"] = 99
            s.commit()

            fetched = get_audit_log_by_id(s, entry.id, company_id=self.c1_id)
            self.assertEqual(fetched.previous_state_json, {"status": "open", "owner": "tier1"})
            self.assertEqual(
                fetched.new_state_json,
                {"status": "in_progress", "owner": "billing", "meta": {"attempt": 1}},
            )

    def test_filtering_chronological_order_and_pagination(self) -> None:
        with self.SessionFactory() as s:
            for i in range(1, 5):
                create_audit_log(
                    s,
                    "commitment",
                    self.cm1_id,
                    "updated" if i % 2 == 0 else "status_changed",
                    "automation" if i <= 2 else "admin",
                    company_id=self.c1_id,
                    correlation_id="corr-batch" if i <= 3 else "corr-other",
                    after_state={"step": i},
                    created_at=self.t0 + timedelta(minutes=i),
                )
            # Spoofed JSON company_id on a LIVE company-2 commitment must NOT leak to company 1
            create_audit_log(
                s,
                "commitment",
                self.cm2_id,
                "updated",
                "system",
                after_state={"company_id": self.c1_id, "spoofed": True},
                created_at=self.t0 + timedelta(minutes=5),
            )
            s.commit()

            asc = get_entity_audit_history(
                s, "commitment", self.cm1_id, company_id=self.c1_id,
                start_time=self.t0 + timedelta(minutes=1),
                end_time=self.t0 + timedelta(minutes=4),
            )
            self.assertEqual([e.new_state_json["step"] for e in asc], [1, 2, 3, 4])

            desc = get_entity_audit_history(
                s, "commitment", self.cm1_id, company_id=self.c1_id,
                start_time=self.t0 + timedelta(minutes=1),
                end_time=self.t0 + timedelta(minutes=4),
                descending=True,
                limit=2,
                offset=1,
            )
            self.assertEqual([e.new_state_json["step"] for e in desc], [3, 2])

            filtered = query_audit_logs(
                s,
                company_id=self.c1_id,
                actor_type="automation",
                action="updated",
                correlation_id="corr-batch",
            )
            self.assertEqual([e.new_state_json["step"] for e in filtered], [2])

            # Company 1 sees zero rows for company 2's live commitment despite spoofed JSON
            c1_all = query_audit_logs(s, company_id=self.c1_id)
            self.assertNotIn(self.cm2_id, [e.entity_id for e in c1_all])

            # Correlation trail respects company_id isolation
            trail_c1 = get_correlation_trail(s, "run-1", company_id=self.c1_id)
            self.assertEqual([e.entity_id for e in trail_c1], [self.cm1_id])
            trail_c2 = get_correlation_trail(s, "run-1", company_id=self.c2_id)
            self.assertEqual([e.entity_id for e in trail_c2], [self.cm2_id])

    def test_archived_entity_json_company_fallback(self) -> None:
        with self.SessionFactory() as s:
            entry = create_audit_log(
                s,
                "commitment",
                999999,  # archived/deleted entity ID not in commitments table
                "deleted",
                "admin",
                after_state={"company_id": self.c1_id},
                created_at=self.t0 + timedelta(minutes=1),
            )
            s.commit()

            found = query_audit_logs(s, company_id=self.c1_id, entity_id=999999)
            self.assertEqual([e.id for e in found], [entry.id])
            self.assertEqual(query_audit_logs(s, company_id=self.c2_id, entity_id=999999), [])

    def test_company_isolation_and_append_only_api(self) -> None:
        # Ensure module exposes no mutation/deletion APIs
        public_names = set(alm.__all__)
        for forbidden in ("update", "delete", "remove", "clear", "truncate"):
            self.assertFalse(
                any(forbidden in name.lower() for name in public_names),
                f"Unexpected mutating export matching {forbidden!r}: {public_names}",
            )

        with self.SessionFactory() as s:
            with self.assertRaises(CompanyMismatchError):
                create_audit_log(
                    s, "commitment", self.cm1_id, "updated", "agent", company_id=self.c2_id
                )
            with self.assertRaises(CompanyMismatchError):
                get_entity_audit_history(s, "commitment", self.cm1_id, company_id=self.c2_id)
            c1_log_id = get_entity_audit_history(s, "commitment", self.cm1_id)[0].id
            with self.assertRaises(CompanyMismatchError):
                get_audit_log_by_id(s, c1_log_id, company_id=self.c2_id)

    def test_conflict_rollback_and_invalid_inputs(self) -> None:
        # Rollback discards uncommitted audit entries cleanly
        with self.SessionFactory() as s:
            create_audit_log(
                s, "conversation", self.conv1_id, "updated", "system",
                company_id=self.c1_id, after_state={"status": "monitoring"},
            )
            s.rollback()
        with self.SessionFactory() as s:
            self.assertEqual(get_entity_audit_history(s, "conversation", self.conv1_id), [])

            # Duplicate automated overdue_deadline_alert raises AuditLogConflictError
            create_audit_log(
                s, "commitment", self.cm1_id, "overdue_deadline_alert", "automation",
                company_id=self.c1_id,
            )
            with self.assertRaises(AuditLogConflictError):
                create_audit_log(
                    s, "commitment", self.cm1_id, "overdue_deadline_alert", "automation",
                    company_id=self.c1_id,
                )
            # Outer transaction still healthy after savepoint rollback
            s.commit()
            cnt = s.execute(
                select(func.count(AuditLog.id)).where(
                    AuditLog.entity_id == self.cm1_id,
                    AuditLog.action == "overdue_deadline_alert",
                )
            ).scalar_one()
            self.assertEqual(cnt, 1)

        # Invalid inputs
        naive = datetime(2026, 12, 26, 12, 0, 0)
        with self.SessionFactory() as s:
            with self.assertRaises(AuditLogNotFoundError):
                get_audit_log_by_id(s, 0)
            with self.assertRaises(AuditLogNotFoundError):
                get_audit_log_by_id(s, 99999)
            with self.assertRaises(ValueError):
                create_audit_log(s, "bad_entity", 1, "created", "system")
            with self.assertRaises(ValueError):
                create_audit_log(s, "commitment", True, "created", "system")  # type: ignore[arg-type]
            with self.assertRaises(ValueError):
                create_audit_log(s, "commitment", 1, "   ", "system")
            with self.assertRaises(ValueError):
                create_audit_log(s, "commitment", 1, "created", "bad_actor")
            with self.assertRaises(ValueError):
                create_audit_log(
                    s, "commitment", 1, "created", "system",
                    after_state={"bad": object()},
                )
            with self.assertRaises(ValueError):
                create_audit_log(
                    s, "commitment", 1, "created", "system", created_at=naive
                )
            with self.assertRaises(ValueError):
                query_audit_logs(s, limit=MAX_PAGE_LIMIT + 1)
            with self.assertRaises(ValueError):
                query_audit_logs(s, offset=-1)
            with self.assertRaises(ValueError):
                query_audit_logs(
                    s,
                    start_time=self.t0 + timedelta(hours=1),
                    end_time=self.t0,
                )

            # DB error wrapped cleanly
            s.execute(text("DROP TABLE audit_logs"))
            s.commit()
        with self.SessionFactory() as s:
            with self.assertRaises(AuditLogError):
                query_audit_logs(s)


if __name__ == "__main__":
    unittest.main()
