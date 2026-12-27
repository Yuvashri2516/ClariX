"""Independent simulated Retail / E-commerce business system (Flask + SQLAlchemy)."""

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

DEFAULT_RETAIL_DB_PATH: Path = Path(__file__).resolve().parent / "retail_demo.db"
DEFAULT_RETAIL_COMPANY_ID: int = 1
OTHER_RETAIL_COMPANY_ID: int = 99
SYSTEM_SOURCE: str = "retail_ecommerce_api"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _format_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    return aware.isoformat().replace("+00:00", "Z")


class RetailBase(DeclarativeBase):
    """Isolated declarative base for the simulated Retail database."""


class RetailOrder(RetailBase):
    """Simulated retail customer order."""

    __tablename__ = "retail_orders"
    __table_args__ = (
        UniqueConstraint("company_id", "order_ref", name="uq_retail_company_order_ref"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    company_code: Mapped[str] = mapped_column(String(50), nullable=False)
    order_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    item_sku: Mapped[str] = mapped_column(String(64), nullable=False)
    item_name: Mapped[str] = mapped_column(String(150), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    order_status: Mapped[str] = mapped_column(String(32), nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(32), nullable=False)
    tracking_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    carrier: Mapped[str | None] = mapped_column(String(64), nullable=True)
    promised_delivery_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    replacements: Mapped[list[RetailReplacement]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    refunds: Mapped[list[RetailRefund]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    shipment_events: Mapped[list[RetailShipmentEvent]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="RetailShipmentEvent.occurred_at",
    )


class RetailReplacement(RetailBase):
    """Replacement shipment record for a retail order."""

    __tablename__ = "retail_replacements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("retail_orders.id", ondelete="CASCADE"), nullable=False
    )
    replacement_ref: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="processing")
    tracking_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    order: Mapped[RetailOrder] = relationship(back_populates="replacements")


class RetailRefund(RetailBase):
    """Refund transaction record for a retail order."""

    __tablename__ = "retail_refunds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("retail_orders.id", ondelete="CASCADE"), nullable=False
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

    order: Mapped[RetailOrder] = relationship(back_populates="refunds")


class RetailShipmentEvent(RetailBase):
    """Shipment tracking timeline event."""

    __tablename__ = "retail_shipment_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("retail_orders.id", ondelete="CASCADE"), nullable=False
    )
    event_status: Mapped[str] = mapped_column(String(40), nullable=False)
    location: Mapped[str] = mapped_column(String(120), nullable=False)
    details_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    order: Mapped[RetailOrder] = relationship(back_populates="shipment_events")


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


def _serialize_order(order: RetailOrder) -> dict[str, Any]:
    return {
        "company_id": order.company_id,
        "company_code": order.company_code,
        "order_ref": order.order_ref,
        "customer_ref": order.customer_ref,
        "item_sku": order.item_sku,
        "item_name": order.item_name,
        "quantity": order.quantity,
        "currency": order.currency,
        "total_amount": round(order.total_amount, 2),
        "order_status": order.order_status,
        "delivery_status": order.delivery_status,
        "tracking_number": order.tracking_number,
        "carrier": order.carrier,
        "promised_delivery_at": _format_utc(order.promised_delivery_at),
        "delivered_at": _format_utc(order.delivered_at),
        "created_at": _format_utc(order.created_at),
    }


def _serialize_refund(refund: RetailRefund) -> dict[str, Any]:
    return {
        "refund_ref": refund.refund_ref,
        "amount": round(refund.amount, 2),
        "currency": refund.currency,
        "reason": refund.reason,
        "status": refund.status,
        "created_at": _format_utc(refund.created_at),
        "completed_at": _format_utc(refund.completed_at),
    }


def _serialize_replacement(rep: RetailReplacement) -> dict[str, Any]:
    return {
        "replacement_ref": rep.replacement_ref,
        "quantity": rep.quantity,
        "reason": rep.reason,
        "status": rep.status,
        "tracking_number": rep.tracking_number,
        "created_at": _format_utc(rep.created_at),
        "completed_at": _format_utc(rep.completed_at),
    }


def _delivery_evidence(order: RetailOrder) -> dict[str, Any]:
    status_map = {
        "delivered": "delivered",
        "in_transit": "in_progress",
        "out_for_delivery": "pending",
        "delayed": "pending",
        "cancelled": "cancelled",
    }
    observed = status_map.get(order.delivery_status, "unverified")
    return _build_evidence(
        observed_status=observed,
        completed_at=order.delivered_at,
        expected_value=None,
        actual_value=None,
        reference_id=order.tracking_number or order.order_ref,
        details={
            "record_type": "delivery",
            "company_id": order.company_id,
            "order_ref": order.order_ref,
            "delivery_status": order.delivery_status,
            "carrier": order.carrier,
            "promised_delivery_at": _format_utc(order.promised_delivery_at),
            "delivered_at": _format_utc(order.delivered_at),
        },
    )


def seed_retail_sample_data(session_factory: sessionmaker[Session]) -> None:
    """Idempotently populate realistic sample retail orders across two companies."""
    base_time = datetime(2026, 12, 24, 10, 0, 0, tzinfo=timezone.utc)
    with session_factory() as s:
        existing = s.execute(select(func.count(RetailOrder.id))).scalar_one()
        if existing > 0:
            return

        o1 = RetailOrder(
            company_id=DEFAULT_RETAIL_COMPANY_ID,
            company_code="acme_retail",
            order_ref="RET-1001",
            customer_ref="CUST-A1",
            item_sku="SKU-HEADSET-01",
            item_name="Noise-Cancelling Headset",
            quantity=1,
            currency="USD",
            total_amount=120.00,
            order_status="delivered",
            delivery_status="delivered",
            tracking_number="TRK-ACME-1001",
            carrier="FastShip",
            promised_delivery_at=base_time + timedelta(days=2),
            delivered_at=base_time + timedelta(days=1, hours=20),
            created_at=base_time,
        )
        o2 = RetailOrder(
            company_id=DEFAULT_RETAIL_COMPANY_ID,
            company_code="acme_retail",
            order_ref="RET-1002",
            customer_ref="CUST-A2",
            item_sku="SKU-KEYBOARD-02",
            item_name="Mechanical Keyboard",
            quantity=2,
            currency="USD",
            total_amount=180.00,
            order_status="shipped",
            delivery_status="delayed",
            tracking_number="TRK-ACME-1002",
            carrier="FastShip",
            promised_delivery_at=base_time + timedelta(days=1),
            delivered_at=None,
            created_at=base_time,
        )
        o3 = RetailOrder(
            company_id=DEFAULT_RETAIL_COMPANY_ID,
            company_code="acme_retail",
            order_ref="RET-1003",
            customer_ref="CUST-A1",
            item_sku="SKU-LAMP-03",
            item_name="LED Desk Lamp",
            quantity=1,
            currency="USD",
            total_amount=45.00,
            order_status="refunded",
            delivery_status="delivered",
            tracking_number="TRK-ACME-1003",
            carrier="ParcelPro",
            promised_delivery_at=base_time + timedelta(days=1),
            delivered_at=base_time + timedelta(days=2, hours=3),
            created_at=base_time,
        )
        # Separate company record to verify strict company ownership isolation.
        o_other = RetailOrder(
            company_id=OTHER_RETAIL_COMPANY_ID,
            company_code="other_retail",
            order_ref="RET-9001",
            customer_ref="CUST-X9",
            item_sku="SKU-OTHER-01",
            item_name="Other Store Mug",
            quantity=1,
            currency="USD",
            total_amount=25.00,
            order_status="delivered",
            delivery_status="delivered",
            tracking_number="TRK-OTHER-9001",
            carrier="MetroPost",
            promised_delivery_at=base_time + timedelta(days=2),
            delivered_at=base_time + timedelta(days=1, hours=12),
            created_at=base_time,
        )
        s.add_all([o1, o2, o3, o_other])
        s.flush()

        s.add_all(
            [
                RetailShipmentEvent(
                    order_id=o1.id,
                    event_status="picked_up",
                    location="Warehouse A",
                    occurred_at=base_time + timedelta(hours=6),
                ),
                RetailShipmentEvent(
                    order_id=o1.id,
                    event_status="delivered",
                    location="Customer Front Door",
                    occurred_at=base_time + timedelta(days=1, hours=20),
                ),
                RetailShipmentEvent(
                    order_id=o2.id,
                    event_status="delayed",
                    location="Regional Hub",
                    details_json={"delay_reason": "weather"},
                    occurred_at=base_time + timedelta(days=1, hours=4),
                ),
                RetailRefund(
                    order_id=o3.id,
                    refund_ref="RRF-1003-1",
                    amount=45.00,
                    currency="USD",
                    reason="Delivered late",
                    status="completed",
                    created_at=base_time + timedelta(days=2, hours=5),
                    completed_at=base_time + timedelta(days=2, hours=6),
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
) -> tuple[RetailOrder | None, tuple[Response, int] | None]:
    order = session.execute(
        select(RetailOrder).where(
            RetailOrder.order_ref == order_ref,
            RetailOrder.company_id == company_id,
        )
    ).scalar_one_or_none()
    if order is not None:
        return order, None

    other = session.execute(
        select(RetailOrder.id).where(RetailOrder.order_ref == order_ref).limit(1)
    ).scalar_one_or_none()
    if other is not None:
        return None, (
            jsonify({"error": f"Order {order_ref!r} does not belong to company_id={company_id}."}),
            403,
        )
    return None, (jsonify({"error": f"Order {order_ref!r} not found."}), 404)


def create_retail_app(
    database_url: str | None = None,
    *,
    seed_sample_data: bool = True,
) -> Flask:
    """Create and configure the simulated Retail / E-commerce Flask application."""
    url = database_url or f"sqlite:///{DEFAULT_RETAIL_DB_PATH}"
    engine = create_engine(url, connect_args={"check_same_thread": False})
    _configure_sqlite_engine(engine)
    RetailBase.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    if seed_sample_data:
        seed_retail_sample_data(session_factory)

    app = Flask(__name__)
    app.config["ENGINE"] = engine
    app.config["SESSION_FACTORY"] = session_factory

    @app.get("/health")
    def health() -> tuple[Response, int]:
        return jsonify({"service": SYSTEM_SOURCE, "status": "ok"}), 200

    @app.get("/api/retail/orders")
    def list_orders() -> tuple[Response, int]:
        company_id, err = _parse_company_id()
        if err is not None:
            return err
        assert company_id is not None

        customer_ref = request.args.get("customer_ref")
        status_filter = request.args.get("status")
        with session_factory() as s:
            stmt = select(RetailOrder).where(RetailOrder.company_id == company_id)
            if customer_ref:
                stmt = stmt.where(RetailOrder.customer_ref == customer_ref)
            if status_filter:
                stmt = stmt.where(RetailOrder.order_status == status_filter)
            orders = s.execute(stmt.order_by(RetailOrder.id.asc())).scalars().all()
            return jsonify({"company_id": company_id, "orders": [_serialize_order(o) for o in orders]}), 200

    @app.get("/api/retail/orders/<string:order_ref>")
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
                    "replacements": [_serialize_replacement(r) for r in order.replacements],
                    "refunds": [_serialize_refund(r) for r in order.refunds],
                    "evidence": _delivery_evidence(order),
                }
            ), 200

    @app.get("/api/retail/orders/<string:order_ref>/delivery")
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
                    "location": e.location,
                    "details": e.details_json or {},
                    "occurred_at": _format_utc(e.occurred_at),
                }
                for e in order.shipment_events
            ]
            return jsonify(
                {
                    "company_id": order.company_id,
                    "order_ref": order.order_ref,
                    "delivery_status": order.delivery_status,
                    "tracking_number": order.tracking_number,
                    "carrier": order.carrier,
                    "promised_delivery_at": _format_utc(order.promised_delivery_at),
                    "delivered_at": _format_utc(order.delivered_at),
                    "events": events,
                    "evidence": _delivery_evidence(order),
                }
            ), 200

    @app.post("/api/retail/orders/<string:order_ref>/replacements")
    def create_replacement(order_ref: str) -> tuple[Response, int]:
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
        qty = payload.get("quantity", 1)
        if isinstance(qty, bool) or not isinstance(qty, int) or qty <= 0:
            return jsonify({"error": "quantity must be a positive integer."}), 400
        status = payload.get("status", "processing")
        if status not in {"processing", "completed", "shipped", "cancelled"}:
            return jsonify({"error": "Invalid replacement status."}), 400

        with session_factory() as s:
            order, oerr = _get_order_for_company(s, order_ref, company_id)
            if oerr is not None:
                return oerr
            assert order is not None
            if qty > order.quantity:
                return jsonify({"error": "Replacement quantity exceeds ordered quantity."}), 400

            seq = len(order.replacements) + 1
            now = _utc_now()
            completed = now if status == "completed" else None
            rep = RetailReplacement(
                order_id=order.id,
                replacement_ref=f"REP-{order.order_ref}-{seq}",
                quantity=qty,
                reason=reason.strip(),
                status=status,
                tracking_number=f"TRK-REP-{order.order_ref}-{seq}",
                created_at=now,
                completed_at=completed,
            )
            order.order_status = "replacement_requested" if status != "completed" else "replaced"
            s.add(rep)
            s.commit()

            observed = "completed" if status == "completed" else ("cancelled" if status == "cancelled" else "pending")
            evidence = _build_evidence(
                observed_status=observed,
                completed_at=completed,
                expected_value=order.quantity,
                actual_value=qty,
                reference_id=rep.replacement_ref,
                details={
                    "record_type": "replacement",
                    "company_id": order.company_id,
                    "order_ref": order.order_ref,
                    "reason": rep.reason,
                    "replacement_status": rep.status,
                    "tracking_number": rep.tracking_number,
                },
            )
            return jsonify({"replacement": _serialize_replacement(rep), "evidence": evidence}), 201

    @app.get("/api/retail/orders/<string:order_ref>/replacements")
    def list_replacements(order_ref: str) -> tuple[Response, int]:
        company_id, err = _parse_company_id()
        if err is not None:
            return err
        assert company_id is not None

        with session_factory() as s:
            order, oerr = _get_order_for_company(s, order_ref, company_id)
            if oerr is not None:
                return oerr
            assert order is not None
            reps = order.replacements
            if reps:
                latest = reps[-1]
                observed = "completed" if latest.status == "completed" else ("cancelled" if latest.status == "cancelled" else "pending")
                evidence = _build_evidence(
                    observed_status=observed,
                    completed_at=latest.completed_at,
                    expected_value=order.quantity,
                    actual_value=latest.quantity,
                    reference_id=latest.replacement_ref,
                    details={"record_type": "replacement", "order_ref": order.order_ref, "replacement_status": latest.status},
                )
            else:
                evidence = _build_evidence(
                    observed_status="not_found",
                    reference_id=order.order_ref,
                    confidence_score=0.2,
                    details={"record_type": "replacement", "order_ref": order.order_ref},
                )
            return jsonify({"order_ref": order.order_ref, "replacements": [_serialize_replacement(r) for r in reps], "evidence": evidence}), 200

    @app.post("/api/retail/orders/<string:order_ref>/refunds")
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
            refund = RetailRefund(
                order_id=order.id,
                refund_ref=f"RRF-{order.order_ref}-{seq}",
                amount=round(amount, 2),
                currency=order.currency,
                reason=reason.strip(),
                status=status,
                created_at=now,
                completed_at=completed,
            )
            if status == "completed":
                order.order_status = (
                    "refunded"
                    if round(already_refunded + amount, 2) >= round(order.total_amount, 2)
                    else "partially_refunded"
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

    @app.get("/api/retail/orders/<string:order_ref>/refunds")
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

    @app.get("/api/retail/orders/<string:order_ref>/evidence")
    def get_evidence(order_ref: str) -> tuple[Response, int]:
        company_id, err = _parse_company_id()
        if err is not None:
            return err
        assert company_id is not None

        action = request.args.get("action", "delivery").strip().lower()
        if action not in {"delivery", "refund", "replacement"}:
            return jsonify({"error": "action must be one of delivery, refund, replacement."}), 400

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

            if not order.replacements:
                return jsonify(_build_evidence(observed_status="not_found", reference_id=order.order_ref, confidence_score=0.2, details={"record_type": "replacement", "order_ref": order.order_ref})), 200
            latest_rep = order.replacements[-1]
            observed = "completed" if latest_rep.status == "completed" else ("cancelled" if latest_rep.status == "cancelled" else "pending")
            return jsonify(
                _build_evidence(
                    observed_status=observed,
                    completed_at=latest_rep.completed_at,
                    expected_value=order.quantity,
                    actual_value=latest_rep.quantity,
                    reference_id=latest_rep.replacement_ref,
                    details={"record_type": "replacement", "order_ref": order.order_ref, "replacement_status": latest_rep.status},
                )
            ), 200

    return app


__all__ = [
    "DEFAULT_RETAIL_DB_PATH",
    "DEFAULT_RETAIL_COMPANY_ID",
    "OTHER_RETAIL_COMPANY_ID",
    "SYSTEM_SOURCE",
    "RetailBase",
    "RetailOrder",
    "RetailReplacement",
    "RetailRefund",
    "RetailShipmentEvent",
    "seed_retail_sample_data",
    "create_retail_app",
]
