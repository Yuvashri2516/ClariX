"""Shared Pytest fixtures for ClariX automated tests (in-memory SQLite only)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime, timezone
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from clarix.database.models import Base, Company, Conversation, Customer
from demo_companies.food_delivery.food_delivery_system import (
    DEFAULT_FOOD_COMPANY_ID,
    create_food_delivery_app,
)
from demo_companies.ecommerce.retail_system import (
    DEFAULT_RETAIL_COMPANY_ID,
    create_retail_app,
)


@pytest.fixture
def base_time() -> datetime:
    """Deterministic timezone-aware UTC reference timestamp."""
    return datetime(2026, 12, 26, 10, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def sqlite_engine() -> Generator[Engine, None, None]:
    """Isolated in-memory SQLite engine safe for multi-threaded scheduler tests."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def session_factory(sqlite_engine: Engine) -> sessionmaker[Session]:
    """Reusable SQLAlchemy 2.x sessionmaker bound to the isolated engine."""
    return sessionmaker(bind=sqlite_engine, expire_on_commit=False)


@pytest.fixture
def db_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Fresh SQLAlchemy session rolled back and closed after each test."""
    session = session_factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def seeded_world(
    session_factory: sessionmaker[Session],
    base_time: datetime,
) -> dict[str, Any]:
    """Seed two isolated companies (Retail & Food Delivery) with customers/threads."""
    with session_factory() as s:
        retail = Company(
            id=DEFAULT_RETAIL_COMPANY_ID,
            company_code="acme_retail",
            name="Acme Retail",
            industry="e-commerce",
            policy_config_json={"refund_sla_hours": 2},
        )
        food = Company(
            id=DEFAULT_FOOD_COMPANY_ID,
            company_code="quickbite_food",
            name="QuickBite Food",
            industry="food_delivery",
            policy_config_json={"delivery_sla_minutes": 30},
        )
        s.add_all([retail, food])
        s.flush()

        cust_retail = Customer(
            company_id=retail.id,
            external_ref="CUST-A1",
            full_name="Alice Retail",
            email="shared@example.com",
        )
        cust_food = Customer(
            company_id=food.id,
            external_ref="CUST-F1",
            full_name="Bob Food",
            email="shared@example.com",  # Same email allowed across different companies
        )
        s.add_all([cust_retail, cust_food])
        s.flush()

        conv_retail = Conversation(
            company_id=retail.id,
            customer_id=cust_retail.id,
            channel="chat",
            external_thread_id="THR-R-1",
            started_at=base_time,
        )
        conv_food = Conversation(
            company_id=food.id,
            customer_id=cust_food.id,
            channel="email",
            external_thread_id="THR-F-1",
            started_at=base_time,
        )
        s.add_all([conv_retail, conv_food])
        s.commit()

        return {
            "retail_company_id": retail.id,
            "food_company_id": food.id,
            "retail_customer_id": cust_retail.id,
            "food_customer_id": cust_food.id,
            "retail_conversation_id": conv_retail.id,
            "food_conversation_id": conv_food.id,
        }


@pytest.fixture
def retail_client() -> Generator[Any, None, None]:
    """Flask test_client for the isolated simulated Retail system."""
    app = create_retail_app("sqlite:///:memory:", seed_sample_data=True)
    try:
        yield app.test_client()
    finally:
        app.config["ENGINE"].dispose()


@pytest.fixture
def food_client() -> Generator[Any, None, None]:
    """Flask test_client for the isolated simulated Food Delivery system."""
    app = create_food_delivery_app("sqlite:///:memory:", seed_sample_data=True)
    try:
        yield app.test_client()
    finally:
        app.config["ENGINE"].dispose()
