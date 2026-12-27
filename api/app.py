"""APIFlask application factory and local development entrypoint for ClariX."""

from __future__ import annotations

import logging
import secrets
import socket
from pathlib import Path
from typing import Any

from apiflask import APIFlask

from api.errors import register_error_handlers
from api.middleware import register_middleware
from api.routes import demo_bp
from api.v1 import (
    approvals_bp,
    audit_bp,
    auth_bp,
    decisions_bp,
    meta_bp,
    policies_bp,
    receipts_bp,
    reviews_bp,
    sandbox_bp,
)
from clarix.core.config import get_config
from clarix.core.policies import PolicyRegistry, load_policy_yaml
from clarix.core.services import ClariXPreviewService, ClariXService
from clarix.integrations.ai import AIExtractorProtocol, MockAIAdapter
from clarix.integrations.database import (
    DemoFixtureStore,
    DevSQLAlchemyStore,
    EscalationHookProtocol,
)
from clarix.utils import configure_logging

logger = logging.getLogger("clarix.app")

API_V1_PREFIX = "/api/v1"


def create_app(
    config_name: str | None = None,
    *,
    config_overrides: dict[str, Any] | None = None,
    fixture_store: DemoFixtureStore | None = None,
    ai_adapter: AIExtractorProtocol | None = None,
    dev_store: DevSQLAlchemyStore | None = None,
    policy_registry: PolicyRegistry | None = None,
    escalation_hook: EscalationHookProtocol | None = None,
) -> APIFlask:
    """Create and configure a ClariX Stage 2 APIFlask application instance."""
    config_cls = get_config(config_name)
    resolved_config = config_cls.from_env()
    if config_overrides:
        resolved_config.update(config_overrides)

    # Hard safety invariants: never allow demo routes or live execution in Stage 2.
    if resolved_config.get("ENV") == "production":
        resolved_config["ENABLE_DEMO_ROUTES"] = False
        resolved_config["SESSION_COOKIE_SECURE"] = True
    resolved_config["LIVE_EXECUTION_ENABLED"] = False

    configure_logging(str(resolved_config.get("LOG_LEVEL", "INFO")))

    enable_docs = bool(resolved_config.get("ENABLE_DOCS", True))
    app = APIFlask(
        __name__,
        title=str(resolved_config.get("APP_NAME", "ClariX Backend")),
        version=str(resolved_config.get("APP_VERSION", "0.1.0")),
        enable_openapi=enable_docs,
        docs_path="/docs" if enable_docs else None,
        spec_path="/openapi.json" if enable_docs else None,
        docs_ui=str(resolved_config.get("DOCS_UI", "swagger-ui")),
    )
    app.config.update(resolved_config)

    # Load Stage 1 demo YAML policy safely (yaml.safe_load + Pydantic validation).
    policy_path = Path(str(app.config["POLICY_FILE"]))
    policy = load_policy_yaml(policy_path)

    # Load Stage 2 company policy registry safely.
    registry = (
        policy_registry
        if policy_registry is not None
        else PolicyRegistry.from_directory(
            app.config.get("POLICY_DIR"),
            allow_default_fallback=bool(
                app.config.get("ALLOW_DEFAULT_COMPANY_POLICY_FALLBACK", True)
            ),
        )
    )

    store = fixture_store if fixture_store is not None else DemoFixtureStore()
    extractor = ai_adapter if ai_adapter is not None else MockAIAdapter(store)

    # Isolated development SQLAlchemy/SQLite adapter (replaceable with team DB).
    persistence = (
        dev_store
        if dev_store is not None
        else DevSQLAlchemyStore(str(app.config.get("DATABASE_URL", "sqlite:///:memory:")))
    )

    signing_secret = str(
        app.config.get("APPROVAL_SIGNING_SECRET") or app.config.get("SECRET_KEY") or ""
    ).strip()
    if not signing_secret:
        if app.config["ENV"] == "production":
            # In production, fail closed when no signing secret is supplied via env.
            signing_secret = secrets.token_urlsafe(32)
            app.config["SIGNING_SECRET_EPHEMERAL"] = True
            logger.warning(
                "No CLARIX_SECRET_KEY configured in production mode; generated ephemeral key.",
                extra={"event": "ephemeral_secret_warning"},
            )
        else:
            signing_secret = secrets.token_urlsafe(32)

    stage2_service = ClariXService(
        store=persistence,
        policy_registry=registry,
        ai_adapter=extractor,
        signing_secret=signing_secret,
        session_ttl_seconds=int(app.config.get("SESSION_TTL_SECONDS", 3600)),
        approval_ttl_seconds=int(app.config.get("APPROVAL_TTL_SECONDS", 300)),
        login_rate_limit_max=int(app.config.get("LOGIN_RATE_LIMIT_MAX", 10)),
        login_rate_limit_window_seconds=int(app.config.get("LOGIN_RATE_LIMIT_WINDOW_SECONDS", 60)),
        escalation_hook=escalation_hook,
    )

    db_ok = persistence.ping()
    preview_service = ClariXPreviewService(
        app_name=str(app.config["APP_NAME"]),
        package_version=str(app.config["APP_VERSION"]),
        api_version=str(app.config["API_VERSION"]),
        environment=str(app.config["ENV"]),
        demo_routes_enabled=bool(app.config.get("ENABLE_DEMO_ROUTES", False)),
        docs_enabled=enable_docs,
        policy=policy,
        fixture_store=store,
        ai_adapter=extractor,
        database_status=(
            "isolated_dev_sqlite_ok (team DB not yet connected)" if db_ok else "unavailable"
        ),
        company_policy_count=len(registry.list_policies()),
        live_execution_enabled=False,
        stage_label="stage-2-core-engine",
    )

    app.extensions["clarix_policy"] = policy
    app.extensions["clarix_policy_registry"] = registry
    app.extensions["clarix_fixtures"] = store
    app.extensions["clarix_dev_store"] = persistence
    app.extensions["clarix_ai_adapter"] = extractor
    app.extensions["clarix_service"] = preview_service
    app.extensions["clarix_stage2_service"] = stage2_service

    register_middleware(app)
    register_error_handlers(app)

    # Register Stage 1 metadata + Stage 2 versioned functional blueprints.
    app.register_blueprint(meta_bp, url_prefix=API_V1_PREFIX)
    app.register_blueprint(auth_bp, url_prefix=API_V1_PREFIX)
    app.register_blueprint(policies_bp, url_prefix=API_V1_PREFIX)
    app.register_blueprint(audit_bp, url_prefix=API_V1_PREFIX)
    app.register_blueprint(receipts_bp, url_prefix=API_V1_PREFIX)
    app.register_blueprint(decisions_bp, url_prefix=API_V1_PREFIX)
    app.register_blueprint(approvals_bp, url_prefix=API_V1_PREFIX)
    app.register_blueprint(sandbox_bp, url_prefix=API_V1_PREFIX)
    app.register_blueprint(reviews_bp, url_prefix=API_V1_PREFIX)

    # Register isolated Stage 1 demo routes only in explicitly enabled dev/test environments.
    if app.config.get("ENABLE_DEMO_ROUTES", False):
        app.register_blueprint(demo_bp, url_prefix=API_V1_PREFIX)

    logger.info(
        "ClariX APIFlask application initialized",
        extra={
            "event": "app_initialized",
            "context": {
                "environment": app.config["ENV"],
                "demo_routes_enabled": bool(app.config.get("ENABLE_DEMO_ROUTES", False)),
                "docs_enabled": enable_docs,
                "policy_version": policy.policy_version,
                "company_policies_loaded": len(registry.list_policies()),
                "demo_case_count": len(store.list_cases()),
                "live_execution_enabled": False,
            },
        },
    )
    return app


def _is_port_available(host: str, port: int) -> bool:
    """Return True if ``(host, port)`` can be bound right now without stopping any process."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind((host, port))
            return True
        except OSError:
            return False


def find_available_port(host: str, preferred_port: int, *, max_attempts: int = 20) -> int:
    """Return ``preferred_port`` if free, otherwise the next available local port."""
    for candidate in range(preferred_port, preferred_port + max_attempts):
        if _is_port_available(host, candidate):
            return candidate
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as ephemeral:
        ephemeral.bind((host, 0))
        return int(ephemeral.getsockname()[1])


def main() -> None:
    """Start the local ClariX development server on ``127.0.0.1`` with port collision safety."""
    app = create_app()
    host = str(app.config.get("HOST", "127.0.0.1"))
    preferred_port = int(app.config.get("PORT", 8000))
    actual_port = find_available_port(host, preferred_port)

    if actual_port != preferred_port:
        print(
            f"[ClariX] Port {preferred_port} is already in use; "
            f"starting safely on available port {actual_port}."
        )
    print(f"[ClariX] Server:  http://{host}:{actual_port}")
    print(f"[ClariX] Health:  http://{host}:{actual_port}{API_V1_PREFIX}/health")
    if app.config.get("ENABLE_DOCS", True):
        print(f"[ClariX] Swagger: http://{host}:{actual_port}/docs")
        print(f"[ClariX] OpenAPI: http://{host}:{actual_port}/openapi.json")
    print("[ClariX] Mode:    SIMULATION_ONLY (live company execution disabled)")
    print("[ClariX] Press Ctrl+C to stop.")

    app.run(host=host, port=actual_port, debug=bool(app.config.get("DEBUG", False)))


if __name__ == "__main__":
    main()
