"""Independent simulated Food Delivery business system (Flask + SQLAlchemy)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
import sqlite3
from typing import Any

from flask import Flask, Response, jsonify, request
from sqlalchemy import (
    DateTime,
    Engine,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    func,
    select,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

DEFAULT_FOOD_DB_PATH: Path = Path(__file__).resolve().parent / "food_delivery_demo.db"
DEFAULT_FOOD_COMPANY_ID: int = 2
OTHER_FOOD_COMPANY_ID: int = 98
SYSTEM_SOURCE: str = "food_delivery_api"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _format_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    return aware.isoformat().replace("+00:00", "Z")


class FoodBase(DeclarativeBase):
    """Isolated declarative base for the simulated Food Delivery database."""


class FoodOrder(FoodBase):
    """Simulated food delivery order."""

    __tablename__ = "food_orders"
    __table_args__ = (
        UniqueConstraint("company_id", "order_ref", name="uq_food_company_order_ref"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    company_code: Mapped[str] = mapped_column(String(50), nullable=False)
    order_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    restaurant_name: Mapped[str] = mapped_column(String(150), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    order_status: Mapped[str] = mapped_column(String(32), nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(32), nullable=False)
    courier_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    promised_delivery_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    items: Mapped[list[FoodOrderItem]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="FoodOrderItem.id"
    )
    cancellations: Mapped[list[FoodItemCancellation]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    refunds: Mapped[list[FoodRefund]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    delivery_events: Mapped[list[FoodDeliveryEvent]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="FoodDeliveryEvent.occurred_at",
    )


class FoodOrderItem(FoodBase):
    """Individual dish/item inside a food delivery order."""

    __tablename__ = "food_order_items"
    __table_args__ = (
        UniqueConstraint("order_id", "item_ref", name="uq_food_order_item_ref"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("food_orders.id", ondelete="CASCADE"), nullable=False
    )
    item_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")

    order: Mapped[FoodOrder] = relationship(back_populates="items")


class FoodItemCancellation(FoodBase):
    """Audit record of a cancelled food order item."""

    __tablename__ = "food_item_cancellations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("food_orders.id", ondelete="CASCADE"), nullable=False
    )
    item_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    cancellation_ref: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    cancelled_amount: Mapped[float] = mapped_column(Float, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    cancelled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    order: Mapped[FoodOrder] = relationship(back_populates="cancellations")


class FoodRefund(FoodBase):
    """Refund record for a food delivery order."""

    __tablename__ = "food_refunds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("food_orders.id", ondelete="CASCADE"), nullable=False
    )
    refund_ref: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    order: Mapped[FoodOrder] = relationship(back_populates="refunds")


class FoodDeliveryEvent(FoodBase):
    """Delivery timeline update for a food order."""

    __tablename__ = "food_delivery_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("food_orders.id", ondelete="CASCADE"), nullable=False
    )
    event_status: Mapped[str] = mapped_column(String(40), nullable=False)
    details_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    order: Mapped[FoodOrder] = relationship(back_populates="delivery_events")


def _configure_sqlite_engine(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_connection: Any, _record: Any) -> None:
        if isinstance(dbapi_connection, sqlite3.Connection):
            dbapi_connection.isolation_level = None
            cur = dbapi_connection.cursor()
            try:
                cur.execute("PRAGMA foreign_keys = ON")
            finally:
                cur.close()

    @event.listens_for(engine, "begin")
    def _on_begin(conn: Any) -> None:
        dbapi = conn.connection.dbapi_connection
        if not getattr(dbapi, "in_transaction", False):
            conn.exec_driver_sql("BEGIN")


def _build_evidence(
    *,
    observed_status: str,
    completed_at: datetime | None = None,
    expected_value: Any = None,
    actual_value: Any = None,
    reference_id: str | None = None,
    confidence_score: float = 0.95,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a payload compatible with outcomes.outcome_verifier.BusinessEvidence."""
    return {
        "source": SYSTEM_SOURCE,
        "observed_status": observed_status,
        "completed_at": _format_utc(completed_at),
        "expected_value": expected_value,
        "actual_value": actual_value,
        "reference_id": reference_id,
        "verification_method": "automated_check",
        "confidence_score": confidence_score,
        "details": details or {},
    }


def _serialize_item(item: FoodOrderItem) -> dict[str, Any]:
    return {
        "item_ref": item.item_ref,
        "name": item.name,
        "quantity": item.quantity,
        "unit_price": round(item.unit_price, 2),
        "line_total": round(item.quantity * item.unit_price, 2),
        "status": item.status,
    }


def _serialize_order(order: FoodOrder) -> dict[str, Any]:
    return {
        "company_id": order.company_id,
        "company_code": order.company_code,
        "order_ref": order.order_ref,
        "customer_ref": order.customer_ref,
        "restaurant_name": order.restaurant_name,
        "currency": order.currency,
        "total_amount": round(order.total_amount, 2),
        "order_status": order.order_status,
        "delivery_status": order.delivery_status,
        "courier_name": order.courier_name,
        "promised_delivery_at": _format_utc(order.promised_delivery_at),
        "delivered_at": _format_utc(order.delivered_at),
        "created_at": _format_utc(order.created_at),
        "items": [_serialize_item(i) for i in order.items],
    }


def _serialize_cancellation(c: FoodItemCancellation) -> dict[str, Any]:
    return {
        "cancellation_ref": c.cancellation_ref,
        "item_ref": c.item_ref,
        "cancelled_amount": round(c.cancelled_amount, 2),
        "reason": c.reason,
        "cancelled_at": _format_utc(c.cancelled_at),
    }


def _serialize_refund(r: FoodRefund) -> dict[str, Any]:
    return {
        "refund_ref": r.refund_ref,
        "amount": round(r.amount, 2),
        "currency": r.currency,
        "reason": r.reason,
        "status": r.status,
        "created_at": _format_utc(r.created_at),
        "completed_at": _format_utc(r.completed_at),
    }


def _delivery_evidence(order: FoodOrder) -> dict[str, Any]:
    status_map = {
        "delivered": "delivered",
        "out_for_delivery": "pending",
        "preparing": "in_progress",
        "delayed": "pending",
        "cancelled": "cancelled",
    }
    return _build_evidence(
        observed_status=status_map.get(order.delivery_status, "unverified"),
        completed_at=order.delivered_at,
        expected_value=None,
        actual_value=None,
        reference_id=order.order_ref,
        details={
            "record_type": "delivery",
            "company_id": order.company_id,
            "order_ref": order.order_ref,
            "delivery_status": order.delivery_status,
            "courier_name": order.courier_name,
            "restaurant_name": order.restaurant_name,
            "promised_delivery_at": _format_utc(order.promised_delivery_at),
            "delivered_at": _format_utc(order.delivered_at),
        },
    )


def seed_food_sample_data(session_factory: sessionmaker[Session]) -> None:
    """Idempotently populate realistic sample food delivery orders."""
    base_time = datetime(2026, 12, 26, 12, 0, 0, tzinfo=timezone.utc)
    with session_factory() as s:
        existing = s.execute(select(func.count(FoodOrder.id))).scalar_one()
        if existing > 0:
            return

        f1 = FoodOrder(
            company_id=DEFAULT_FOOD_COMPANY_ID,
            company_code="quickbite_food",
            order_ref="FD-2001",
            customer_ref="CUST-F1",
            restaurant_name="Spice Garden",
            currency="USD",
            total_amount=34.00,
            order_status="preparing",
            delivery_status="preparing",
            courier_name="Sam",
            promised_delivery_at=base_time + timedelta(minutes=40),
            delivered_at=None,
            created_at=base_time,
        )
        f2 = FoodOrder(
            company_id=DEFAULT_FOOD_COMPANY_ID,
            company_code="quickbite_food",
            order_ref="FD-2002",
            customer_ref="CUST-F2",
            restaurant_name="Noodle House",
            currency="USD",
            total_amount=28.00,
            order_status="delivered",
            delivery_status="delivered",
            courier_name="Maya",
            promised_delivery_at=base_time + timedelta(minutes=30),
            delivered_at=base_time + timedelta(minutes=50),
            created_at=base_time,
        )
        f_other = FoodOrder(
            company_id=OTHER_FOOD_COMPANY_ID,
            company_code="other_food",
            order_ref="FD-9001",
            customer_ref="CUST-OX",
            restaurant_name="Other Bistro",
            currency="USD",
            total_amount=19.00,
            order_status="delivered",
            delivery_status="delivered",
            courier_name="Leo",
            promised_delivery_at=base_time + timedelta(minutes=35),
            delivered_at=base_time + timedelta(minutes=28),
            created_at=base_time,
        )
        s.add_all([f1, f2, f_other])
        s.flush()

        s.add_all(
            [
                FoodOrderItem(
                    order_id=f1.id, item_ref="ITEM-1", name="Paneer Bowl", quantity=1, unit_price=18.00, status="active"
                ),
                FoodOrderItem(
                    order_id=f1.id, item_ref="ITEM-2", name="Garlic Naan", quantity=2, unit_price=4.00, status="active"
                ),
                FoodOrderItem(
                    order_id=f1.id, item_ref="ITEM-3", name="Mango Lassi", quantity=1, unit_price=8.00, status="active"
                ),
                FoodOrderItem(
                    order_id=f2.id, item_ref="ITEM-1", name="Ramen Bowl", quantity=1, unit_price=20.00, status="delivered"
                ),
                FoodOrderItem(
                    order_id=f2.id, item_ref="ITEM-2", name="Gyoza", quantity=1, unit_price=8.00, status="delivered"
                ),
                FoodOrderItem(
                    order_id=f_other.id, item_ref="ITEM-1", name="Pasta", quantity=1, unit_price=19.00, status="delivered"
                ),
                FoodDeliveryEvent(
                    order_id=f1.id,
                    event_status="order_accepted",
                    occurred_at=base_time + timedelta(minutes=2),
                ),
                FoodDeliveryEvent(
                    order_id=f1.id,
                    event_status="preparing",
                    occurred_at=base_time + timedelta(minutes=5),
                ),
                FoodDeliveryEvent(
                    order_id=f2.id,
                    event_status="delivered",
                    details_json={"delay_minutes": 20},
                    occurred_at=base_time + timedelta(minutes=50),
                ),
            ]
        )
        s.commit()


def _parse_company_id(payload: dict[str, Any] | None = None) -> tuple[int | None, tuple[Response, int] | None]:
    raw: Any = (
        request.args.get("company_id")
        or request.headers.get("X-Company-Id")
        or (payload.get("company_id") if payload else None)
    )
    if raw is None or raw == "":
        return None, (jsonify({"error": "company_id is required."}), 400)
    if isinstance(raw, bool):
        return None, (jsonify({"error": "company_id must be a positive integer."}), 400)
    try:
        cid = int(raw)
    except (TypeError, ValueError):
        return None, (jsonify({"error": "company_id must be a positive integer."}), 400)
    if cid <= 0:
        return None, (jsonify({"error": "company_id must be a positive integer."}), 400)
    return cid, None


def _get_order_for_company(
    session: Session, order_ref: str, company_id: int
) -> tuple[FoodOrder | None, tuple[Response, int] | None]:
    order = session.execute(
        select(FoodOrder).where(
            FoodOrder.order_ref == order_ref,
            FoodOrder.company_id == company_id,
        )
    ).scalar_one_or_none()
    if order is not None:
        return order, None

    other = session.execute(
        select(FoodOrder.id).where(FoodOrder.order_ref == order_ref).limit(1)
    ).scalar_one_or_none()
    if other is not None:
        return None, (
            jsonify({"error": f"Order {order_ref!r} does not belong to company_id={company_id}."}),
            403,
        )
    return None, (jsonify({"error": f"Order {order_ref!r} not found."}), 404)


def create_food_delivery_app(
    database_url: str | None = None,
    *,
    seed_sample_data: bool = True,
) -> Flask:
    """Create and configure the simulated Food Delivery Flask application."""
    url = database_url or f"sqlite:///{DEFAULT_FOOD_DB_PATH}"
    engine = create_engine(url, connect_args={"check_same_thread": False})
    _configure_sqlite_engine(engine)
    FoodBase.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    if seed_sample_data:
        seed_food_sample_data(session_factory)

    app = Flask(__name__)
    app.config["ENGINE"] = engine
    app.config["SESSION_FACTORY"] = session_factory

    @app.get("/health")
    def health() -> tuple[Response, int]:
        return jsonify({"service": SYSTEM_SOURCE, "status": "ok"}), 200

    @app.get("/api/food/orders")
    def list_orders() -> tuple[Response, int]:
        company_id, err = _parse_company_id()
        if err is not None:
            return err
        assert company_id is not None

        customer_ref = request.args.get("customer_ref")
        status_filter = request.args.get("status")
        with session_factory() as s:
            stmt = select(FoodOrder).where(FoodOrder.company_id == company_id)
            if customer_ref:
                stmt = stmt.where(FoodOrder.customer_ref == customer_ref)
            if status_filter:
                stmt = stmt.where(FoodOrder.order_status == status_filter)
            orders = s.execute(stmt.order_by(FoodOrder.id.asc())).scalars().all()
            return jsonify({"company_id": company_id, "orders": [_serialize_order(o) for o in orders]}), 200

    @app.get("/api/food/orders/<string:order_ref>")
    def get_order(order_ref: str) -> tuple[Response, int]:
        company_id, err = _parse_company_id()
        if err is not None:
            return err
        assert company_id is not None

        with session_factory() as s:
            order, oerr = _get_order_for_company(s, order_ref, company_id)
            if oerr is not None:
                return oerr
            assert order is not None
            return jsonify(
                {
                    "order": _serialize_order(order),
                    "cancellations": [_serialize_cancellation(c) for c in order.cancellations],
                    "refunds": [_serialize_refund(r) for r in order.refunds],
                    "evidence": _delivery_evidence(order),
                }
            ), 200

    @app.get("/api/food/orders/<string:order_ref>/delivery")
    def get_delivery(order_ref: str) -> tuple[Response, int]:
        company_id, err = _parse_company_id()
        if err is not None:
            return err
        assert company_id is not None

        with session_factory() as s:
            order, oerr = _get_order_for_company(s, order_ref, company_id)
            if oerr is not None:
                return oerr
            assert order is not None
            events = [
                {
                    "event_status": e.event_status,
                    "details": e.details_json or {},
                    "occurred_at": _format_utc(e.occurred_at),
                }
                for e in order.delivery_events
            ]
            return jsonify(
                {
                    "company_id": order.company_id,
                    "order_ref": order.order_ref,
                    "delivery_status": order.delivery_status,
                    "courier_name": order.courier_name,
                    "promised_delivery_at": _format_utc(order.promised_delivery_at),
                    "delivered_at": _format_utc(order.delivered_at),
                    "events": events,
                    "evidence": _delivery_evidence(order),
                }
            ), 200

    @app.post("/api/food/orders/<string:order_ref>/items/<string:item_ref>/cancel")
    def cancel_item(order_ref: str, item_ref: str) -> tuple[Response, int]:
        payload = request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return jsonify({"error": "JSON body must be an object."}), 400
        company_id, err = _parse_company_id(payload)
        if err is not None:
            return err
        assert company_id is not None

        reason = payload.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            return jsonify({"error": "reason must be a non-empty string."}), 400

        with session_factory() as s:
            order, oerr = _get_order_for_company(s, order_ref, company_id)
            if oerr is not None:
                return oerr
            assert order is not None

            if order.delivery_status == "delivered":
                return jsonify({"error": "Cannot cancel item after order is delivered."}), 409

            item = next((i for i in order.items if i.item_ref == item_ref), None)
            if item is None:
                return jsonify({"error": f"Item {item_ref!r} not found in order {order_ref!r}."}), 404
            if item.status == "cancelled":
                return jsonify({"error": f"Item {item_ref!r} is already cancelled."}), 409

            now = _utc_now()
            cancelled_amount = round(item.quantity * item.unit_price, 2)
            item.status = "cancelled"
            seq = len(order.cancellations) + 1
            cancel_rec = FoodItemCancellation(
                order_id=order.id,
                item_ref=item.item_ref,
                cancellation_ref=f"CNL-{order.order_ref}-{seq}",
                cancelled_amount=cancelled_amount,
                reason=reason.strip(),
                cancelled_at=now,
            )
            if all(i.status == "cancelled" for i in order.items):
                order.order_status = "cancelled"
                order.delivery_status = "cancelled"
            else:
                order.order_status = "partially_cancelled"

            s.add(cancel_rec)
            s.commit()

            evidence = _build_evidence(
                observed_status="completed",
                completed_at=now,
                expected_value=item.item_ref,
                actual_value=item.item_ref,
                reference_id=cancel_rec.cancellation_ref,
                details={
                    "record_type": "item_cancellation",
                    "company_id": order.company_id,
                    "order_ref": order.order_ref,
                    "item_ref": item.item_ref,
                    "item_name": item.name,
                    "cancelled_amount": cancelled_amount,
                    "reason": cancel_rec.reason,
                },
            )
            return jsonify(
                {
                    "cancellation": _serialize_cancellation(cancel_rec),
                    "order_status": order.order_status,
                    "evidence": evidence,
                }
            ), 200

    @app.post("/api/food/orders/<string:order_ref>/refunds")
    def create_refund(order_ref: str) -> tuple[Response, int]:
        payload = request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return jsonify({"error": "JSON body must be an object."}), 400
        company_id, err = _parse_company_id(payload)
        if err is not None:
            return err
        assert company_id is not None

        reason = payload.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            return jsonify({"error": "reason must be a non-empty string."}), 400
        amount_raw = payload.get("amount")
        if isinstance(amount_raw, bool) or not isinstance(amount_raw, (int, float)):
            return jsonify({"error": "amount must be a positive number."}), 400
        amount = float(amount_raw)
        if not math.isfinite(amount) or amount <= 0.0:
            return jsonify({"error": "amount must be finite and greater than 0."}), 400
        status = payload.get("status", "completed")
        if status not in {"completed", "processing", "failed"}:
            return jsonify({"error": "Invalid refund status."}), 400

        with session_factory() as s:
            order, oerr = _get_order_for_company(s, order_ref, company_id)
            if oerr is not None:
                return oerr
            assert order is not None

            already_refunded = sum(r.amount for r in order.refunds if r.status != "failed")
            if status != "failed" and round(already_refunded + amount, 2) > round(order.total_amount, 2):
                return jsonify({"error": "Refund amount exceeds remaining refundable balance."}), 400

            seq = len(order.refunds) + 1
            now = _utc_now()
            completed = now if status == "completed" else None
            refund = FoodRefund(
                order_id=order.id,
                refund_ref=f"FRF-{order.order_ref}-{seq}",
                amount=round(amount, 2),
                currency=order.currency,
                reason=reason.strip(),
                status=status,
                created_at=now,
                completed_at=completed,
            )
            s.add(refund)
            s.commit()

            observed = "completed" if status == "completed" else ("failed" if status == "failed" else "pending")
            evidence = _build_evidence(
                observed_status=observed,
                completed_at=completed,
                expected_value=round(order.total_amount, 2),
                actual_value=round(refund.amount, 2),
                reference_id=refund.refund_ref,
                details={
                    "record_type": "refund",
                    "company_id": order.company_id,
                    "order_ref": order.order_ref,
                    "currency": refund.currency,
                    "refund_status": refund.status,
                    "reason": refund.reason,
                },
            )
            return jsonify({"refund": _serialize_refund(refund), "evidence": evidence}), 201

    @app.get("/api/food/orders/<string:order_ref>/refunds")
    def list_refunds(order_ref: str) -> tuple[Response, int]:
        company_id, err = _parse_company_id()
        if err is not None:
            return err
        assert company_id is not None

        with session_factory() as s:
            order, oerr = _get_order_for_company(s, order_ref, company_id)
            if oerr is not None:
                return oerr
            assert order is not None
            refunds = order.refunds
            if refunds:
                latest = refunds[-1]
                observed = "completed" if latest.status == "completed" else ("failed" if latest.status == "failed" else "pending")
                evidence = _build_evidence(
                    observed_status=observed,
                    completed_at=latest.completed_at,
                    expected_value=round(order.total_amount, 2),
                    actual_value=round(latest.amount, 2),
                    reference_id=latest.refund_ref,
                    details={"record_type": "refund", "order_ref": order.order_ref, "refund_status": latest.status},
                )
            else:
                evidence = _build_evidence(
                    observed_status="not_found",
                    reference_id=order.order_ref,
                    confidence_score=0.2,
                    details={"record_type": "refund", "order_ref": order.order_ref},
                )
            return jsonify({"order_ref": order.order_ref, "refunds": [_serialize_refund(r) for r in refunds], "evidence": evidence}), 200

    @app.get("/api/food/orders/<string:order_ref>/evidence")
    def get_evidence(order_ref: str) -> tuple[Response, int]:
        company_id, err = _parse_company_id()
        if err is not None:
            return err
        assert company_id is not None

        action = request.args.get("action", "delivery").strip().lower()
        if action not in {"delivery", "refund", "cancellation"}:
            return jsonify({"error": "action must be one of delivery, refund, cancellation."}), 400

        with session_factory() as s:
            order, oerr = _get_order_for_company(s, order_ref, company_id)
            if oerr is not None:
                return oerr
            assert order is not None

            if action == "delivery":
                return jsonify(_delivery_evidence(order)), 200
            if action == "refund":
                if not order.refunds:
                    return jsonify(_build_evidence(observed_status="not_found", reference_id=order.order_ref, confidence_score=0.2, details={"record_type": "refund", "order_ref": order.order_ref})), 200
                latest = order.refunds[-1]
                observed = "completed" if latest.status == "completed" else ("failed" if latest.status == "failed" else "pending")
                return jsonify(
                    _build_evidence(
                        observed_status=observed,
                        completed_at=latest.completed_at,
                        expected_value=round(order.total_amount, 2),
                        actual_value=round(latest.amount, 2),
                        reference_id=latest.refund_ref,
                        details={"record_type": "refund", "order_ref": order.order_ref, "refund_status": latest.status},
                    )
                ), 200

            if not order.cancellations:
                return jsonify(_build_evidence(observed_status="not_found", reference_id=order.order_ref, confidence_score=0.2, details={"record_type": "item_cancellation", "order_ref": order.order_ref})), 200
            latest_c = order.cancellations[-1]
            return jsonify(
                _build_evidence(
                    observed_status="completed",
                    completed_at=latest_c.cancelled_at,
                    expected_value=latest_c.item_ref,
                    actual_value=latest_c.item_ref,
                    reference_id=latest_c.cancellation_ref,
                    details={
                        "record_type": "item_cancellation",
                        "order_ref": order.order_ref,
                        "item_ref": latest_c.item_ref,
                        "cancelled_amount": round(latest_c.cancelled_amount, 2),
                    },
                )
            ), 200

    return app


__all__ = [
    "DEFAULT_FOOD_DB_PATH",
    "DEFAULT_FOOD_COMPANY_ID",
    "OTHER_FOOD_COMPANY_ID",
    "SYSTEM_SOURCE",
    "FoodBase",
    "FoodOrder",
    "FoodOrderItem",
    "FoodItemCancellation",
    "FoodRefund",
    "FoodDeliveryEvent",
    "seed_food_sample_data",
    "create_food_delivery_app",
]
