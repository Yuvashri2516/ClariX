"""Focused unit tests for outcomes.outcome_verifier using in-memory SQLite."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import unittest

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from clarix.context.conversation_memory import store_message
from clarix.database.models import (
    AuditLog,
    Base,
    Commitment,
    Company,
    Conversation,
    Customer,
    Outcome,
)
from clarix.monitoring.commitment_tracker import create_commitment
from clarix.outcomes.outcome_verifier import (
    BusinessEvidence,
    CommitmentNotFoundError,
    CompanyMismatchError,
    EvidenceMessageMismatchError,
    EvidenceProviderError,
    FinalOutcomeAlreadyExistsError,
    OutcomeVerifierError,
    VERDICT_TO_OUTCOME_STATUS,
    get_final_outcome,
    get_outcomes_for_commitment,
    verify_commitment,
)


class _StubProvider:
    """Simple injectable stub implementing EvidenceProvider."""

    def __init__(self, payload: BusinessEvidence | None, error: Exception | None = None):
        self.payload = payload
        self.error = error
        self.calls: list[tuple[int, int]] = []

    def fetch_evidence(
        self,
        commitment: Commitment,
        *,
        company_id: int,
        as_of: datetime,
    ) -> BusinessEvidence | None:
        self.calls.append((commitment.id, company_id))
        if self.error is not None:
            raise self.error
        return self.payload


class TestOutcomeVerifier(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.SessionFactory = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.t0 = datetime(2026, 12, 26, 10, 0, 0, tzinfo=timezone.utc)
        self.due = self.t0 + timedelta(hours=2)

        with self.SessionFactory() as s:
            c1 = Company(company_code="acme", name="Acme Retail")
            c2 = Company(company_code="nova", name="Nova Bank")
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
            m1 = store_message(s, conv1.id, "Refund received", "customer", company_id=c1.id, sent_at=self.due)
            m2 = store_message(s, conv2.id, "Other company msg", "customer", company_id=c2.id, sent_at=self.due)
            cm1 = create_commitment(
                s, conv1.id, "refund", "Issue USD 50 refund",
                company_id=c1.id, promised_at=self.t0, due_at=self.due,
            )
            cm2 = create_commitment(
                s, conv1.id, "refund", "Issue USD 75 refund",
                company_id=c1.id, promised_at=self.t0, due_at=self.due,
            )
            s.commit()

            self.c1_id = c1.id
            self.c2_id = c2.id
            self.m1_id = m1.id
            self.m2_id = m2.id
            self.cm1_id = cm1.id
            self.cm2_id = cm2.id

    def tearDown(self) -> None:
        self.engine.dispose()

    def test_all_five_verdicts_and_evidence_json(self) -> None:
        cases = [
            (
                "matches",
                BusinessEvidence(
                    source="refund_ledger",
                    observed_status="completed",
                    completed_at=self.t0 + timedelta(hours=1),
                    expected_value=50.0,
                    actual_value=50.0,
                    reference_id="RF-100",
                    details={"currency": "USD"},
                ),
            ),
            (
                "mismatch",
                BusinessEvidence(
                    source="refund_ledger",
                    observed_status="completed",
                    completed_at=self.t0 + timedelta(hours=1),
                    expected_value=50.0,
                    actual_value=25.0,
                    reference_id="RF-101",
                ),
            ),
            (
                "pending",
                BusinessEvidence(
                    source="refund_ledger",
                    observed_status="processing",
                    reference_id="RF-102",
                ),
            ),
            (
                "late",
                BusinessEvidence(
                    source="refund_ledger",
                    observed_status="completed",
                    completed_at=self.due + timedelta(minutes=15),
                    reference_id="RF-103",
                ),
            ),
            ("unverified", None),
        ]

        with self.SessionFactory() as s:
            for idx, (expected_verdict, evidence) in enumerate(cases):
                out = verify_commitment(
                    s,
                    self.cm1_id,
                    company_id=self.c1_id,
                    evidence=evidence,
                    verified_at=self.t0 + timedelta(minutes=30 + idx),
                    evidence_message_id=self.m1_id if expected_verdict == "matches" else None,
                    is_final=False,
                )
                self.assertEqual(out.outcome_status, VERDICT_TO_OUTCOME_STATUS[expected_verdict])
                self.assertEqual(out.evidence_json["verdict"], expected_verdict)
                self.assertEqual(out.evidence_json["is_late"], expected_verdict == "late")
                if evidence is not None:
                    self.assertEqual(out.evidence_json["evidence"]["reference_id"], evidence.reference_id)
                else:
                    self.assertIsNone(out.evidence_json["evidence"])
            s.commit()

            outcomes = get_outcomes_for_commitment(s, self.cm1_id, company_id=self.c1_id)
            self.assertEqual(len(outcomes), 5)
            # Audit event recorded for every verification attempt
            audit_count = s.execute(
                select(func.count(AuditLog.id)).where(
                    AuditLog.entity_type == "outcome",
                    AuditLog.action == "verified",
                )
            ).scalar_one()
            self.assertEqual(audit_count, 5)
            # Commitment status must NOT be silently overwritten
            self.assertEqual(s.get(Commitment, self.cm1_id).status, "open")

    def test_pending_past_due_becomes_late(self) -> None:
        with self.SessionFactory() as s:
            out = verify_commitment(
                s,
                self.cm1_id,
                company_id=self.c1_id,
                evidence={"source": "order_api", "observed_status": "pending"},
                verified_at=self.due + timedelta(minutes=1),
            )
            self.assertEqual(out.evidence_json["verdict"], "late")
            self.assertEqual(out.outcome_status, "breached")

    def test_injectable_evidence_provider_and_failure_handling(self) -> None:
        provider = _StubProvider(
            BusinessEvidence(
                source="crm_stub",
                observed_status="fulfilled",
                completed_at=self.t0 + timedelta(minutes=45),
                reference_id="CRM-99",
            )
        )
        with self.SessionFactory() as s:
            out = verify_commitment(
                s,
                self.cm1_id,
                company_id=self.c1_id,
                evidence_provider=provider,
                verified_at=self.t0 + timedelta(hours=1),
                is_final=True,
                correlation_id="verify-run-1",
            )
            s.commit()
            self.assertEqual(provider.calls, [(self.cm1_id, self.c1_id)])
            self.assertEqual(out.evidence_json["provider_used"], "_StubProvider")
            self.assertEqual(out.evidence_json["verdict"], "matches")
            self.assertEqual(out.verified_by, "_StubProvider")

        failing = _StubProvider(None, error=RuntimeError("upstream timeout"))
        with self.SessionFactory() as s:
            with self.assertRaises(EvidenceProviderError):
                verify_commitment(
                    s, self.cm2_id, company_id=self.c1_id, evidence_provider=failing
                )

    def test_final_and_non_final_uniqueness(self) -> None:
        with self.SessionFactory() as s:
            interim = verify_commitment(
                s, self.cm1_id, company_id=self.c1_id, verdict="pending", is_final=False,
                verified_at=self.t0 + timedelta(minutes=10),
            )
            final = verify_commitment(
                s, self.cm1_id, company_id=self.c1_id, verdict="matches", is_final=True,
                verified_at=self.t0 + timedelta(minutes=20),
            )
            s.commit()

            self.assertFalse(interim.is_final)
            self.assertTrue(final.is_final)
            self.assertEqual(get_final_outcome(s, self.cm1_id, company_id=self.c1_id).id, final.id)

            with self.assertRaises(FinalOutcomeAlreadyExistsError):
                verify_commitment(
                    s, self.cm1_id, company_id=self.c1_id, verdict="mismatch", is_final=True,
                )
            # Non-final audit check is still allowed
            extra = verify_commitment(
                s, self.cm1_id, company_id=self.c1_id, verdict="unverified", is_final=False,
            )
            s.commit()
            self.assertFalse(extra.is_final)
            self.assertEqual(len(get_outcomes_for_commitment(s, self.cm1_id, company_id=self.c1_id)), 3)

    def test_ownership_and_validation_errors(self) -> None:
        with self.SessionFactory() as s:
            with self.assertRaises(CompanyMismatchError):
                verify_commitment(s, self.cm1_id, company_id=self.c2_id, verdict="matches")
            with self.assertRaises(CompanyMismatchError):
                get_outcomes_for_commitment(s, self.cm1_id, company_id=self.c2_id)
            with self.assertRaises(CompanyMismatchError):
                get_final_outcome(s, self.cm1_id, company_id=self.c2_id)

            for bad_id in (0, -3, True, 99999):
                with self.assertRaises(CommitmentNotFoundError):
                    verify_commitment(s, bad_id, verdict="matches")

            with self.assertRaises(EvidenceMessageMismatchError):
                verify_commitment(
                    s, self.cm1_id, company_id=self.c1_id,
                    verdict="matches", evidence_message_id=self.m2_id,
                )

            with self.assertRaises(ValueError):
                verify_commitment(
                    s, self.cm1_id, company_id=self.c1_id,
                    evidence={"source": "x", "observed_status": "completed"},
                    evidence_provider=_StubProvider(None),
                )
            with self.assertRaises(ValueError):
                verify_commitment(s, self.cm1_id, verdict="invalid_verdict")
            with self.assertRaises(ValueError):
                verify_commitment(
                    s, self.cm1_id, verdict="matches",
                    verified_at=datetime(2026, 12, 26, 12, 0, 0),
                )
            with self.assertRaises(ValueError):
                verify_commitment(
                    s, self.cm1_id,
                    evidence=BusinessEvidence(
                        source="s", observed_status="completed",
                        details={"bad": object()},
                    ),
                )

    def test_outer_rollback_and_db_error_safety(self) -> None:
        with self.SessionFactory() as s:
            verify_commitment(
                s, self.cm1_id, company_id=self.c1_id, verdict="matches", is_final=True
            )
            s.rollback()

        with self.SessionFactory() as s:
            self.assertEqual(get_outcomes_for_commitment(s, self.cm1_id, company_id=self.c1_id), [])
            audit_cnt = s.execute(
                select(func.count(AuditLog.id)).where(AuditLog.entity_type == "outcome")
            ).scalar_one()
            self.assertEqual(audit_cnt, 0)

            s.execute(text("DROP TABLE outcomes"))
            s.commit()

        with self.SessionFactory() as s:
            with self.assertRaises(OutcomeVerifierError):
                verify_commitment(s, self.cm1_id, company_id=self.c1_id, verdict="matches")


if __name__ == "__main__":
    unittest.main()
