"""Local-only synthetic demo account setup script (NEVER run in production).

Generates CSPRNG passwords (or reads CLARIX_DEMO_PASSWORD from the environment)
and stores only scrypt password hashes in the ignored local SQLite dev database.
Zero passwords are hardcoded in repository source files.

Usage (PowerShell):
    .\\.venv\\Scripts\\python.exe scripts\\setup_demo_accounts.py
    # Optional: specify a shared local-only password via env var before running:
    # $env:CLARIX_DEMO_PASSWORD = "<your-local-dev-passphrase>"
"""

from __future__ import annotations

import json
import os
import secrets
import sys
from pathlib import Path

from clarix.core.config import get_config
from clarix.core.enums import UserRole
from clarix.integrations.database import DevSQLAlchemyStore
from clarix.security.authentication import AuthService

_SYNTHETIC_ACCOUNTS: tuple[dict[str, object], ...] = (
    {
        "user_id": "usr_acme_client",
        "email": "client@acme-demo.local",
        "display_name": "Acme Client Lead (Synthetic)",
        "company_id": "cmp_acme_global",
        "role": UserRole.CLIENT,
    },
    {
        "user_id": "usr_acme_agent",
        "email": "agent@acme-demo.local",
        "display_name": "Acme Support Agent (Synthetic)",
        "company_id": "cmp_acme_global",
        "role": UserRole.SUPPORT_AGENT,
    },
    {
        "user_id": "usr_acme_reviewer",
        "email": "reviewer@acme-demo.local",
        "display_name": "Acme Reviewer (Synthetic)",
        "company_id": "cmp_acme_global",
        "role": UserRole.REVIEWER,
    },
    {
        "user_id": "usr_acme_admin",
        "email": "admin@acme-demo.local",
        "display_name": "Acme Company Admin (Synthetic)",
        "company_id": "cmp_acme_global",
        "role": UserRole.COMPANY_ADMIN,
    },
    {
        "user_id": "usr_northstar_client",
        "email": "client@northstar-demo.local",
        "display_name": "Northstar Client Lead (Synthetic)",
        "company_id": "cmp_northstar_eu",
        "role": UserRole.CLIENT,
    },
    {
        "user_id": "usr_northstar_agent",
        "email": "agent@northstar-demo.local",
        "display_name": "Northstar Support Agent (Synthetic)",
        "company_id": "cmp_northstar_eu",
        "role": UserRole.SUPPORT_AGENT,
    },
)


def main() -> int:
    cfg = get_config().from_env()
    if cfg.get("ENV") == "production":
        print("REFUSED: Demo accounts must never be seeded in production.", file=sys.stderr)
        return 1

    db_url = str(cfg["DATABASE_URL"])
    store = DevSQLAlchemyStore(db_url)
    auth = AuthService(store)

    env_password = (os.getenv("CLARIX_DEMO_PASSWORD") or "").strip()
    if env_password and len(env_password) < 8:
        print("ERROR: CLARIX_DEMO_PASSWORD must be at least 8 characters.", file=sys.stderr)
        return 1

    write_file = "--write-local-file" in sys.argv
    quiet = "--quiet" in sys.argv
    issued: list[dict[str, str]] = []

    for acct in _SYNTHETIC_ACCOUNTS:
        pw = env_password if env_password else secrets.token_urlsafe(14)
        user = auth.register_user(
            user_id=str(acct["user_id"]),
            email=str(acct["email"]),
            display_name=str(acct["display_name"]),
            company_id=str(acct["company_id"]),
            role=acct["role"],  # type: ignore[arg-type]
            plain_password=pw,
        )
        issued.append(
            {
                "user_id": user.user_id,
                "email": user.email,
                "company_id": user.company_id,
                "role": user.role.value,
                "password": pw,
            }
        )

    if write_file:
        out_path = Path("instance") / "demo_accounts.local.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(issued, indent=2), encoding="utf-8")
        print(f"Wrote local ignored credentials file: {out_path} (DO NOT COMMIT).")

    if not quiet:
        print(f"Seeded {len(issued)} synthetic accounts in {db_url}")
        print("Passwords are NOT logged or stored in Git. Local session output:")
        for row in issued:
            print(
                f"  - {row['email']} | role={row['role']} | company={row['company_id']} "
                f"| password={row['password']}"
            )
    store.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
