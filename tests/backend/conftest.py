"""Shared pytest fixtures for isolated ClariX Stage 1 backend testing."""

from __future__ import annotations

import pytest
from apiflask import APIFlask

from clarix import create_app


@pytest.fixture()
def app() -> APIFlask:
    """Return an isolated APIFlask test app with demo routes and docs enabled."""
    return create_app("testing")


@pytest.fixture()
def client(app: APIFlask):
    """Return a Flask test client bound to the isolated testing app."""
    return app.test_client()


@pytest.fixture()
def prod_app() -> APIFlask:
    """Return a production-configured app verifying demo routes remain disabled."""
    return create_app(
        "production",
        config_overrides={"ENABLE_DEMO_ROUTES": True},  # Must still be forced False!
    )


@pytest.fixture()
def prod_client(prod_app: APIFlask):
    """Return a test client bound to the production-configured app."""
    return prod_app.test_client()
