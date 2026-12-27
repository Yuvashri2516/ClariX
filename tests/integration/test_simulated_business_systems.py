"""Focused Flask test_client tests for simulated Retail and Food Delivery systems."""

from __future__ import annotations

from datetime import datetime, timezone
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from clarix.database.models import Base, Company, Conversation, Customer
from demo_companies.food_delivery.food_delivery_system import (
    DEFAULT_FOOD_COMPANY_ID,
    OTHER_FOOD_COMPANY_ID,
    create_food_delivery_app,
)
from demo_companies.ecommerce.retail_system import (
    DEFAULT_RETAIL_COMPANY_ID,
    OTHER_RETAIL_COMPANY_ID,
    create_retail_app,
)
from clarix.monitoring.commitment_tracker import create_commitment
from clarix.outcomes.outcome_verifier import BusinessEvidence, verify_commitment


def _to_business_evidence(payload: dict) -> BusinessEvidence:
    """Parse API evidence JSON into outcomes.outcome_verifier.BusinessEvidence."""
    completed = (
        datetime.fromisoformat(payload["completed_at"].replace("Z", "+00:00"))
        if payload["completed_at"] is not None
        else None
    )
    return BusinessEvidence(
        source=payload["source"],
        observed_status=payload["observed_status"],
        completed_at=completed,
        expected_value=payload["expected_value"],
        actual_value=payload["actual_value"],
        reference_id=payload["reference_id"],
        verification_method=payload["verification_method"],
        confidence_score=payload["confidence_score"],
        details=payload["details"],
    )


class TestRetailSimulatedSystem(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_retail_app("sqlite:///:memory:", seed_sample_data=True)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.app.config["ENGINE"].dispose()

    def test_health_and_order_lookup_with_company_isolation(self) -> None:
        self.assertEqual(self.client.get("/health").status_code, 200)
        # Missing company_id rejected
        self.assertEqual(self.client.get("/api/retail/orders/RET-1001").status_code, 400)
        # Cross-company lookup rejected with 403
        resp = self.client.get(
            f"/api/retail/orders/RET-9001?company_id={DEFAULT_RETAIL_COMPANY_ID}"
        )
        self.assertEqual(resp.status_code, 403)
        # Unknown order -> 404
        self.assertEqual(
            self.client.get(f"/api/retail/orders/RET-NONE?company_id={DEFAULT_RETAIL_COMPANY_ID}").status_code,
            404,
        )
        # List returns only default company orders
        listed = self.client.get(
            "/api/retail/orders",
            headers={"X-Company-Id": str(DEFAULT_RETAIL_COMPANY_ID)},
        )
        self.assertEqual(listed.status_code, 200)
        refs = [o["order_ref"] for o in listed.get_json()["orders"]]
        self.assertEqual(refs, ["RET-1001", "RET-1002", "RET-1003"])
        self.assertNotIn("RET-9001", refs)

        other_listed = self.client.get(
            f"/api/retail/orders?company_id={OTHER_RETAIL_COMPANY_ID}"
        )
        self.assertEqual([o["order_ref"] for o in other_listed.get_json()["orders"]], ["RET-9001"])

    def test_delivery_replacement_and_refund_flows(self) -> None:
        # Delivery status (delayed)
        deliv = self.client.get(
            f"/api/retail/orders/RET-1002/delivery?company_id={DEFAULT_RETAIL_COMPANY_ID}"
        )
        self.assertEqual(deliv.status_code, 200)
        djson = deliv.get_json()
        self.assertEqual(djson["delivery_status"], "delayed")
        self.assertEqual(djson["evidence"]["observed_status"], "pending")

        # Replacement validation + happy path
        bad_rep = self.client.post(
            "/api/retail/orders/RET-1001/replacements",
            json={"company_id": DEFAULT_RETAIL_COMPANY_ID, "reason": "damaged", "quantity": 5},
        )
        self.assertEqual(bad_rep.status_code, 400)

        rep = self.client.post(
            "/api/retail/orders/RET-1001/replacements",
            json={"company_id": DEFAULT_RETAIL_COMPANY_ID, "reason": "scratched", "quantity": 1, "status": "completed"},
        )
        self.assertEqual(rep.status_code, 201)
        self.assertEqual(rep.get_json()["evidence"]["observed_status"], "completed")

        # Refund validation (over-refund rejected) + partial refund accepted
        over = self.client.post(
            "/api/retail/orders/RET-1001/refunds",
            json={"company_id": DEFAULT_RETAIL_COMPANY_ID, "amount": 500, "reason": "too much"},
        )
        self.assertEqual(over.status_code, 400)

        ref = self.client.post(
            "/api/retail/orders/RET-1001/refunds",
            json={"company_id": DEFAULT_RETAIL_COMPANY_ID, "amount": 30.0, "reason": "courtesy credit"},
        )
        self.assertEqual(ref.status_code, 201)
        self.assertEqual(ref.get_json()["refund"]["amount"], 30.0)
        self.assertEqual(ref.get_json()["evidence"]["observed_status"], "completed")

        # Evidence endpoint matches BusinessEvidence contract
        ev_resp = self.client.get(
            f"/api/retail/orders/RET-1003/evidence?company_id={DEFAULT_RETAIL_COMPANY_ID}&action=refund"
        )
        self.assertEqual(ev_resp.status_code, 200)
        ev = _to_business_evidence(ev_resp.get_json())
        self.assertEqual(ev.source, "retail_ecommerce_api")
        self.assertEqual(ev.actual_value, 45.0)

        # Feed directly into OutcomeVerifier (using isolated in-memory ClariX DB)
        clarix_engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(clarix_engine)
        t0 = datetime(2026, 12, 24, 10, 0, 0, tzinfo=timezone.utc)
        with sessionmaker(bind=clarix_engine)() as s:
            co = Company(company_code="acme_retail", name="Acme Retail")
            s.add(co)
            s.flush()
            cu = Customer(company=co, full_name="Alice")
            s.add(cu)
            s.flush()
            cv = Conversation(company=co, customer=cu, channel="chat", started_at=t0)
            s.add(cv)
            s.flush()
            cm = create_commitment(s, cv.id, "refund", "Refund USD 45", company_id=co.id, promised_at=t0)
            outcome = verify_commitment(s, cm.id, company_id=co.id, evidence=ev, is_final=True)
            s.commit()
            self.assertEqual(outcome.evidence_json["verdict"], "matches")
        clarix_engine.dispose()


class TestFoodDeliverySimulatedSystem(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_food_delivery_app("sqlite:///:memory:", seed_sample_data=True)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.app.config["ENGINE"].dispose()

    def test_order_lookup_and_company_isolation(self) -> None:
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(
            self.client.get(f"/api/food/orders/FD-9001?company_id={DEFAULT_FOOD_COMPANY_ID}").status_code,
            403,
        )
        listed = self.client.get(f"/api/food/orders?company_id={DEFAULT_FOOD_COMPANY_ID}")
        self.assertEqual([o["order_ref"] for o in listed.get_json()["orders"]], ["FD-2001", "FD-2002"])
        other = self.client.get(f"/api/food/orders?company_id={OTHER_FOOD_COMPANY_ID}")
        self.assertEqual([o["order_ref"] for o in other.get_json()["orders"]], ["FD-9001"])

    def test_item_cancellation_refund_and_delivery_status(self) -> None:
        # Cancel item on preparing order -> 200
        cnl = self.client.post(
            "/api/food/orders/FD-2001/items/ITEM-3/cancel",
            json={"company_id": DEFAULT_FOOD_COMPANY_ID, "reason": "out of stock"},
        )
        self.assertEqual(cnl.status_code, 200)
        cjson = cnl.get_json()
        self.assertEqual(cjson["order_status"], "partially_cancelled")
        self.assertEqual(cjson["cancellation"]["cancelled_amount"], 8.0)
        self.assertEqual(cjson["evidence"]["observed_status"], "completed")

        # Duplicate cancel -> 409
        dup = self.client.post(
            "/api/food/orders/FD-2001/items/ITEM-3/cancel",
            json={"company_id": DEFAULT_FOOD_COMPANY_ID, "reason": "again"},
        )
        self.assertEqual(dup.status_code, 409)

        # Cancel on delivered order -> 409
        late_cnl = self.client.post(
            "/api/food/orders/FD-2002/items/ITEM-1/cancel",
            json={"company_id": DEFAULT_FOOD_COMPANY_ID, "reason": "too late"},
        )
        self.assertEqual(late_cnl.status_code, 409)

        # Refund for cancelled item -> 201
        ref = self.client.post(
            "/api/food/orders/FD-2001/refunds",
            json={"company_id": DEFAULT_FOOD_COMPANY_ID, "amount": 8.0, "reason": "cancelled lassi"},
        )
        self.assertEqual(ref.status_code, 201)
        self.assertEqual(ref.get_json()["evidence"]["observed_status"], "completed")

        # Delivery status + evidence endpoint
        deliv = self.client.get(
            f"/api/food/orders/FD-2002/delivery?company_id={DEFAULT_FOOD_COMPANY_ID}"
        )
        self.assertEqual(deliv.status_code, 200)
        self.assertEqual(deliv.get_json()["delivery_status"], "delivered")

        ev_resp = self.client.get(
            f"/api/food/orders/FD-2001/evidence?company_id={DEFAULT_FOOD_COMPANY_ID}&action=cancellation"
        )
        self.assertEqual(ev_resp.status_code, 200)
        ev = _to_business_evidence(ev_resp.get_json())
        self.assertEqual(ev.source, "food_delivery_api")
        self.assertEqual(ev.actual_value, "ITEM-3")


if __name__ == "__main__":
    unittest.main()
