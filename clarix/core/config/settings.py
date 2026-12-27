"""Environment-backed configuration classes for the ClariX APIFlask app.

Environment variable precedence (explicit ``CLARIX_*`` always wins over shared team names):
- ``CLARIX_ENV`` > ``APP_ENV`` > ``"development"``
- ``CLARIX_HOST`` > ``HOST`` > ``"127.0.0.1"``
- ``CLARIX_PORT`` > ``PORT`` > ``8000``
- ``CLARIX_DATABASE_URL`` > ``DATABASE_URL`` > ``sqlite:///./instance/clarix_stage2_dev.db``
- ``CLARIX_SECRET_KEY`` > ``SECRET_KEY`` > ephemeral CSPRNG secret (dev/test only)
- ``CLARIX_APPROVAL_SIGNING_SECRET`` > ``CLARIX_SECRET_KEY`` > ``SECRET_KEY`` > ephemeral CSPRNG
- ``CLARIX_CORS_ORIGINS`` > merged ``FRONTEND_URL`` > environment default origins
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Any, ClassVar

from dotenv import load_dotenv

from clarix.core.policies.loader import get_default_policy_path

_PACKAGE_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_POLICY_PATH = get_default_policy_path()


def _detect_repo_root() -> Path | None:
    """Return the repository root when running from source/editable layout, else None."""
    if (_PACKAGE_ROOT / "pyproject.toml").is_file():
        return _PACKAGE_ROOT
    return None


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: str | None, default: int, *, minimum: int = 1) -> int:
    if value is None or value.strip() == "":
        return default
    try:
        parsed = int(value.strip())
    except ValueError:
        return default
    return parsed if parsed >= minimum else default


def _parse_csv_origins(value: str | None, default: tuple[str, ...]) -> tuple[str, ...]:
    if value is None or value.strip() == "":
        return default
    origins = tuple(item.strip().rstrip("/") for item in value.split(",") if item.strip())
    # Never permit wildcard origins alongside credentialed or authenticated requests.
    return tuple(origin for origin in origins if origin != "*")


def _merge_frontend_origin(origins: tuple[str, ...], frontend_url: str | None) -> tuple[str, ...]:
    """Include team ``FRONTEND_URL`` when explicitly set and non-wildcard."""
    if not frontend_url:
        return origins
    candidate = frontend_url.strip().rstrip("/")
    if not candidate or candidate == "*" or candidate in origins:
        return origins
    return (*origins, candidate)


def _resolve_policy_path(raw_path: str | None) -> str:
    if raw_path is None or raw_path.strip() == "":
        return str(get_default_policy_path())
    candidate = Path(raw_path.strip())
    if not candidate.is_absolute():
        repo_root = _detect_repo_root()
        candidate = repo_root / candidate if repo_root is not None else Path.cwd() / candidate
    return str(candidate)


def _resolve_default_dev_db_url() -> str:
    """Resolve an ignored local SQLite database path inside ``instance/``."""
    repo_root = _detect_repo_root()
    base = repo_root if repo_root is not None else Path.cwd()
    db_file = (base / "instance" / "clarix_stage2_dev.db").resolve()
    return f"sqlite:///{db_file.as_posix()}"


def load_environment() -> None:
    """Load local .env values without overriding existing OS environment variables."""
    cwd_env = Path.cwd() / ".env"
    if cwd_env.is_file():
        load_dotenv(dotenv_path=cwd_env, override=False)
        return
    repo_root = _detect_repo_root()
    if repo_root is not None:
        repo_env = repo_root / ".env"
        if repo_env.is_file():
            load_dotenv(dotenv_path=repo_env, override=False)


class BaseConfig:
    """Shared defaults across all ClariX runtime environments."""

    APP_NAME: str = "ClariX Backend"
    API_VERSION: str = "v1"
    APP_VERSION: str = "0.1.0"
    ENV: str = "development"
    DEBUG: bool = False
    TESTING: bool = False

    # Keep network binding local-only by default.
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # Secret keys are intentionally empty in BaseConfig; never hardcode production secrets.
    SECRET_KEY: str = ""
    APPROVAL_SIGNING_SECRET: str = ""

    # Stage 2 authentication, approval, and rate-limit settings.
    SESSION_TTL_SECONDS: int = 3600
    SESSION_COOKIE_NAME: str = "clarix_session"
    SESSION_COOKIE_SECURE: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    APPROVAL_TTL_SECONDS: int = 300
    LOGIN_RATE_LIMIT_MAX: int = 10
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 60
    ALLOW_DEFAULT_COMPANY_POLICY_FALLBACK: bool = True
    LIVE_EXECUTION_ENABLED: bool = False

    # Request hardening limits.
    MAX_CONTENT_LENGTH: int = 1_048_576  # 1 MiB
    JSON_SORT_KEYS: bool = False

    # Demo & documentation controls.
    ENABLE_DEMO_ROUTES: bool = False
    ENABLE_DOCS: bool = True
    LOG_LEVEL: str = "INFO"

    # Explicit CORS allow-list (never wildcard with credentials).
    CORS_ORIGINS: tuple[str, ...] = ()
    CORS_ALLOW_CREDENTIALS: bool = False

    # Policy & isolated dev persistence paths.
    POLICY_FILE: str = str(_DEFAULT_POLICY_PATH)
    POLICY_DIR: str | None = None
    DATABASE_URL: str = "sqlite:///:memory:"

    # APIFlask OpenAPI & Swagger UI metadata.
    OPENAPI_VERSION: str = "3.0.3"
    AUTO_SERVERS: bool = False
    SYNC_LOCAL_SPEC: bool = False
    SPEC_FORMAT: str = "json"
    DOCS_UI: str = "swagger-ui"
    SECURITY_SCHEMES: ClassVar[dict[str, Any]] = {
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "Opaque Session Token",
            "description": (
                "Authenticate via POST /api/v1/auth/login and paste the returned "
                "access_token here (no 'Bearer ' prefix needed in Swagger UI)."
            ),
        },
        "CookieAuth": {
            "type": "apiKey",
            "in": "cookie",
            "name": "clarix_session",
            "description": (
                "Optional HttpOnly cookie authentication; state-changing requests "
                "using cookies MUST also include X-CSRF-Token."
            ),
        },
    }
    INFO: ClassVar[dict[str, Any]] = {
        "description": (
            "ClariX is an AI-powered client intent verification and service resolution "
            "intelligence platform (Stage 2: Core Decision Engine, Customer Intent Receipts, "
            "RBAC Authentication, Signed Single-Use Simulator Approvals, Human Review, and "
            "Immutable Decision Snapshots). Live external company execution is strictly disabled."
        ),
        "contact": {
            "name": "TEAM ASTRA — OpenVerse '26",
        },
    }
    SWAGGER_UI_CONFIG: ClassVar[dict[str, Any]] = {
        "displayRequestDuration": True,
        "docExpansion": "list",
        "tryItOutEnabled": True,
        "persistAuthorization": False,
    }
    TAGS: ClassVar[list[dict[str, str]]] = [
        {"name": "Meta", "description": "Service health, version, and runtime metadata."},
        {"name": "Auth", "description": "Session authentication, logout, and RBAC permissions."},
        {
            "name": "Policies",
            "description": "Company-scoped declarative YAML policy inspection (read-only).",
        },
        {
            "name": "Receipts",
            "description": "Customer Intent Receipt creation, confirmation, correction & history.",
        },
        {
            "name": "Decisions",
            "description": "Deterministic verification engine and immutable decision snapshots.",
        },
        {
            "name": "Approvals",
            "description": "Short-lived signed single-use simulator-only authorization tokens.",
        },
        {
            "name": "Sandbox",
            "description": (
                "Isolated local simulator execution with idempotency protection. "
                "Live company system execution is strictly disabled."
            ),
        },
        {
            "name": "Reviews",
            "description": "Human review, ambiguity resolution, and escalation workflows.",
        },
        {"name": "Audit", "description": "Append-only audit event inspection (Company Admin)."},
        {
            "name": "Demo",
            "description": (
                "Isolated Stage 1 demonstration routes (development/testing only). "
                "Never issue real authorizations or execute company actions."
            ),
        },
    ]

    @classmethod
    def from_env(cls) -> dict[str, Any]:
        """Build a Flask config dict from class defaults and environment variables."""
        load_environment()
        values: dict[str, Any] = {
            key: getattr(cls, key) for key in dir(cls) if key.isupper() and not key.startswith("_")
        }
        values["HOST"] = (
            os.getenv("CLARIX_HOST") or os.getenv("HOST") or cls.HOST
        ).strip() or cls.HOST
        # Explicit precedence: CLARIX_PORT > PORT > cls.PORT.
        raw_port = os.getenv("CLARIX_PORT")
        if raw_port is None or raw_port.strip() == "":
            raw_port = os.getenv("PORT")
        values["PORT"] = _parse_int(raw_port, cls.PORT, minimum=1)

        values["LOG_LEVEL"] = os.getenv("CLARIX_LOG_LEVEL", cls.LOG_LEVEL).strip().upper()
        values["MAX_CONTENT_LENGTH"] = _parse_int(
            os.getenv("CLARIX_MAX_CONTENT_LENGTH"),
            cls.MAX_CONTENT_LENGTH,
            minimum=1024,
        )
        values["CORS_ORIGINS"] = _parse_csv_origins(
            os.getenv("CLARIX_CORS_ORIGINS"),
            cls.CORS_ORIGINS,
        )
        if not os.getenv("CLARIX_CORS_ORIGINS"):
            values["CORS_ORIGINS"] = _merge_frontend_origin(
                values["CORS_ORIGINS"],
                os.getenv("FRONTEND_URL"),
            )
        values["CORS_ALLOW_CREDENTIALS"] = _parse_bool(
            os.getenv("CLARIX_CORS_ALLOW_CREDENTIALS"),
            cls.CORS_ALLOW_CREDENTIALS,
        )
        values["POLICY_FILE"] = _resolve_policy_path(os.getenv("CLARIX_POLICY_FILE"))
        raw_policy_dir = os.getenv("CLARIX_POLICY_DIR")
        values["POLICY_DIR"] = (
            _resolve_policy_path(raw_policy_dir)
            if raw_policy_dir and raw_policy_dir.strip()
            else None
        )
        default_db = _resolve_default_dev_db_url() if cls.ENV == "development" else cls.DATABASE_URL
        values["DATABASE_URL"] = (
            os.getenv("CLARIX_DATABASE_URL") or os.getenv("DATABASE_URL") or default_db
        ).strip()
        values["ENABLE_DOCS"] = _parse_bool(os.getenv("CLARIX_ENABLE_DOCS"), cls.ENABLE_DOCS)
        values["SESSION_TTL_SECONDS"] = _parse_int(
            os.getenv("CLARIX_SESSION_TTL_SECONDS"),
            cls.SESSION_TTL_SECONDS,
            minimum=60,
        )
        values["APPROVAL_TTL_SECONDS"] = _parse_int(
            os.getenv("CLARIX_APPROVAL_TTL_SECONDS"),
            cls.APPROVAL_TTL_SECONDS,
            minimum=10,
        )
        values["LOGIN_RATE_LIMIT_MAX"] = _parse_int(
            os.getenv("CLARIX_LOGIN_RATE_LIMIT_MAX"),
            cls.LOGIN_RATE_LIMIT_MAX,
            minimum=1,
        )
        values["LOGIN_RATE_LIMIT_WINDOW_SECONDS"] = _parse_int(
            os.getenv("CLARIX_LOGIN_RATE_LIMIT_WINDOW_SECONDS"),
            cls.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
            minimum=1,
        )
        values["ALLOW_DEFAULT_COMPANY_POLICY_FALLBACK"] = _parse_bool(
            os.getenv("CLARIX_ALLOW_DEFAULT_POLICY_FALLBACK"),
            cls.ALLOW_DEFAULT_COMPANY_POLICY_FALLBACK,
        )
        # Safety invariant: live external company execution is disabled in Stage 2.
        values["LIVE_EXECUTION_ENABLED"] = False

        env_secret = (os.getenv("CLARIX_SECRET_KEY") or os.getenv("SECRET_KEY") or "").strip()
        if env_secret:
            values["SECRET_KEY"] = env_secret
        elif cls.ENV in {"development", "testing"}:
            # Generate an ephemeral CSPRNG key in memory so secrets are never hardcoded.
            values["SECRET_KEY"] = secrets.token_urlsafe(32)

        approval_secret = (os.getenv("CLARIX_APPROVAL_SIGNING_SECRET") or "").strip()
        if approval_secret:
            values["APPROVAL_SIGNING_SECRET"] = approval_secret
        elif values.get("SECRET_KEY"):
            values["APPROVAL_SIGNING_SECRET"] = values["SECRET_KEY"]

        # Demo routes may only be enabled explicitly in development or testing.
        if cls.ENV in {"development", "testing"}:
            values["ENABLE_DEMO_ROUTES"] = _parse_bool(
                os.getenv("CLARIX_ENABLE_DEMO_ROUTES"),
                cls.ENABLE_DEMO_ROUTES,
            )
            values["SESSION_COOKIE_SECURE"] = _parse_bool(
                os.getenv("CLARIX_SESSION_COOKIE_SECURE"),
                cls.SESSION_COOKIE_SECURE,
            )
        else:
            values["ENABLE_DEMO_ROUTES"] = False
            values["SESSION_COOKIE_SECURE"] = True

        return values


class DevelopmentConfig(BaseConfig):
    """Local development configuration with demo preview endpoints and local SQLite dev store."""

    ENV: str = "development"
    DEBUG: bool = False
    ENABLE_DEMO_ROUTES: bool = True
    ENABLE_DOCS: bool = True
    LOG_LEVEL: str = "INFO"
    SESSION_COOKIE_SECURE: bool = False  # Localhost HTTP dev only; True in production.
    CORS_ORIGINS: tuple[str, ...] = (
        "http://127.0.0.1:3000",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    )


class TestingConfig(BaseConfig):
    """Isolated automated test configuration."""

    ENV: str = "testing"
    DEBUG: bool = False
    TESTING: bool = True
    ENABLE_DEMO_ROUTES: bool = True
    ENABLE_DOCS: bool = True
    LOG_LEVEL: str = "WARNING"
    SESSION_COOKIE_SECURE: bool = False
    DATABASE_URL: str = "sqlite:///:memory:"
    CORS_ORIGINS: tuple[str, ...] = ("http://127.0.0.1:3000",)


class ProductionConfig(BaseConfig):
    """Hardened baseline for future production deployments (demo routes disabled)."""

    ENV: str = "production"
    DEBUG: bool = False
    TESTING: bool = False
    ENABLE_DEMO_ROUTES: bool = False
    ENABLE_DOCS: bool = False
    LOG_LEVEL: str = "INFO"
    SESSION_COOKIE_SECURE: bool = True
    ALLOW_DEFAULT_COMPANY_POLICY_FALLBACK: bool = False
    CORS_ORIGINS: tuple[str, ...] = ()


_CONFIG_MAP: dict[str, type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "dev": DevelopmentConfig,
    "testing": TestingConfig,
    "test": TestingConfig,
    "production": ProductionConfig,
    "prod": ProductionConfig,
}


def get_config(config_name: str | None = None) -> type[BaseConfig]:
    """Resolve the configuration class for the requested environment name."""
    load_environment()
    raw_env = config_name or os.getenv("CLARIX_ENV") or os.getenv("APP_ENV") or "development"
    selected = raw_env.strip().lower()
    if selected not in _CONFIG_MAP:
        allowed = ", ".join(sorted({"development", "testing", "production"}))
        raise ValueError(f"Unsupported CLARIX_ENV value '{selected}'. Expected one of: {allowed}.")
    return _CONFIG_MAP[selected]
