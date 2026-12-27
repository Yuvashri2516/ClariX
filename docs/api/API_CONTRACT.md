# ClariX API Contract (v1 — Stage 2)

> Canonical machine-readable schema: `GET /openapi.json`  
> Interactive Swagger UI: `GET /docs`  
> Live external company execution (`POST /api/v1/actions/execute`) is **intentionally unmounted and disabled**.

## Authentication Schemes

- **BearerAuth** (default): `Authorization: Bearer <access_token>` from `POST /api/v1/auth/login`.
- **CookieAuth** (optional when `use_cookie: true`): `HttpOnly; SameSite=Lax` cookie `clarix_session` + mandatory `X-CSRF-Token` header on state-changing (`POST`) calls.

## Environment Variable Precedence (Backend URL & CORS)

- `CLARIX_HOST` > `HOST` > `127.0.0.1`
- `CLARIX_PORT` > `PORT` > `8000`
- `CLARIX_ENV` > `APP_ENV` > `development`
- `CLARIX_DATABASE_URL` > `DATABASE_URL` > `sqlite:///./instance/clarix_stage2_dev.db`
- `CLARIX_CORS_ORIGINS` > merged `FRONTEND_URL` > dev localhost defaults (no wildcard `*`)

## Endpoint Inventory

| Method | Path | Tag | Auth / Role | Purpose |
| --- | --- | --- | --- | --- |
| GET | `/api/v1/health` | Meta | Public | Runtime health & adapter readiness |
| GET | `/api/v1/version` | Meta | Public | App, API, engine, policy version |
| GET | `/api/v1/demo/cases` | Demo | Public (dev/test only) | 8 Stage 1 mock IT scenarios |
| POST | `/api/v1/demo/decision-preview` | Demo | Public (dev/test only) | Non-executing Stage 1 preview (never issues tokens) |
| POST | `/api/v1/auth/login` | Auth | Public (rate-limited) | Verify scrypt credentials & create opaque session |
| POST | `/api/v1/auth/logout` | Auth | Any authenticated | Invalidate active session |
| GET | `/api/v1/auth/me` | Auth | Any authenticated | Authenticated profile & permissions |
| GET | `/api/v1/auth/permissions` | Auth | Any authenticated | RBAC matrix & separation invariants |
| GET | `/api/v1/policies/active` | Policies | `COMPANY_ADMIN` | Active company YAML policy summary |
| POST | `/api/v1/receipts` | Receipts | `CLIENT` / `SUPPORT_AGENT` | Create new receipt (DRAFT or AWAITING_CONFIRMATION) |
| GET | `/api/v1/receipts/{receipt_id}` | Receipts | Owner `CLIENT` or company role | Retrieve receipt record |
| POST | `/api/v1/receipts/{receipt_id}/confirm` | Receipts | Owning `CLIENT` only | Confirm active receipt |
| POST | `/api/v1/receipts/{receipt_id}/correct` | Receipts | Owning `CLIENT` only | Supersede active receipt & invalidate old approvals |
| POST | `/api/v1/receipts/{receipt_id}/cancel` | Receipts | Owning `CLIENT` only | Cancel receipt & invalidate unused approvals |
| GET | `/api/v1/receipts/{receipt_id}/history` | Receipts | Owner `CLIENT` or company role | Ordered version history |
| POST | `/api/v1/decisions/verify` | Decisions | Agent / Reviewer / Admin | Evaluate deterministically & capture snapshot |
| GET | `/api/v1/decisions/{decision_id}` | Decisions | Owner `CLIENT` or company role | Retrieve stored decision |
| GET | `/api/v1/decisions/{decision_id}/snapshot` | Decisions | Agent / Reviewer / Admin | Retrieve immutable `DecisionSnapshot` |
| POST | `/api/v1/approvals` | Approvals | Policy-allowed role (Agent/Admin) | Issue simulator-only signed single-use token |
| GET | `/api/v1/approvals/{approval_id}` | Approvals | Company role | Non-secret approval metadata (never raw token) |
| POST | `/api/v1/approvals/{approval_id}/revoke` | Approvals | Reviewer / Admin | Revoke unused approval |
| POST | `/api/v1/sandbox/actions/execute` | Sandbox | `SUPPORT_AGENT` + `Idempotency-Key` | Isolated local simulation execution |
| POST | `/api/v1/reviews` | Reviews | Agent / Reviewer / Admin | Create human review escalation |
| GET | `/api/v1/reviews` | Reviews | Authenticated (scoped) | List reviews (`status`, `case_id` filters) |
| GET | `/api/v1/reviews/{review_id}` | Reviews | Owner or company role | Review detail |
| POST | `/api/v1/reviews/{review_id}/resolve` | Reviews | `REVIEWER` only | Record auditable outcome (preserves rejections) |
| GET | `/api/v1/audit/events` | Audit | `COMPANY_ADMIN` | List append-only audit trail |

## Error Envelope (`StandardErrorResponse`)

All errors return JSON with `error_code`, `message`, `status_code`, `request_id`, `timestamp` (UTC ISO-8601), and `details`. Common codes: `AUTH_REQUIRED` (401), `INVALID_CREDENTIALS` (401), `SESSION_EXPIRED` (401), `CSRF_TOKEN_INVALID` (401), `PERMISSION_DENIED` (403), `CLIENT_CONFIRMATION_ONLY` (403), `CROSS_TENANT_ACCESS_DENIED` (403), `APPROVAL_INVALIDATED` (409), `APPROVAL_ALREADY_CONSUMED` (409), `IDEMPOTENCY_KEY_CONFLICT` (409), `RECEIPT_CONCURRENCY_CONFLICT` (409), `LOGIN_RATE_LIMITED` (429), `VALIDATION_ERROR` (422).

## Simulation Limitations

- `POST /api/v1/sandbox/actions/execute` executes strictly inside the local SQLite simulator (`audience = "clarix-local-simulator"`).
- `attach_synthetic_evidence: false` keeps `resolution_status` strictly `PENDING_VERIFICATION`.
- AI extraction uses `MockAIAdapter` (`ai_is_mock: true`) until Yuvashri's ML service is connected.
