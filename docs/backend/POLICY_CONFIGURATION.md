# Declarative Policy Configuration

Policies live under `clarix/core/policies/companies/*.yaml` and are parsed exclusively with `yaml.safe_load()` and validated strictly with Pydantic v2 (`CompanyPolicyConfig`, `extra="forbid"`). Executable YAML tags (e.g., `!!python/object/apply`) are blocked automatically.

## Bundled Development Policies

| File | Company ID | Industry | Highlights |
| --- | --- | --- | --- |
| `it_default.yaml` | `*` (dev/test fallback) | `it_services` | Allows `dev`/`testing`/`uat`/`staging`; disallows `modify_schema`; high-impact review on DB/access changes |
| `cmp_acme_global.yaml` | `cmp_acme_global` | `it_services` | Restricts `production`; enforces `allowed_project_ids`; explicit `POL-ACME-PROD-BLOCK` & `POL-ACME-DB-SCHEMA-BLOCK` |
| `cmp_retail_demo.yaml` | `cmp_retail_demo` | `ecommerce` | Supports `issue_refund`, `cancel_order`, `update_service`, `close_ticket` |
| `cmp_food_demo.yaml` | `cmp_food_demo` | `food_delivery` | Supports `issue_refund`, `cancel_order`, `update_service`, `close_ticket` |

## Adding a New Company Without Code Changes

1. Create `clarix/core/policies/companies/<company_id>.yaml` (or point `CLARIX_POLICY_DIR` at your directory).
2. Set `policy_id`, `policy_version`, `company_id`, allowed/disallowed actions, environments, `explicit_restrictions`, `confidence_thresholds`, `risk_scoring`, and `approval_ttl_seconds`.
3. Restart the app; `PolicyRegistry` loads and validates it automatically and records the exact `policy_version` on every decision and snapshot.
4. In `production` mode, `ALLOW_DEFAULT_COMPANY_POLICY_FALLBACK` is forced `False` — missing mandatory policies fail closed with `MISSING_COMPANY_POLICY`.
