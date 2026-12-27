# Frontend Integration Guide (Owner: Shamitha M)

## Base URL & Discovery

Do **not** hardcode one developer's localhost port. Read the backend URL from a frontend env var (e.g., `VITE_API_BASE_URL`), defaulting locally to the URL printed by `scripts\run_dev.ps1`:

- Default preferred port: `http://127.0.0.1:8000` (overridable via `CLARIX_PORT` or `PORT`; `CLARIX_PORT` takes precedence).
- OpenAPI 3.0 schema: `<BASE_URL>/openapi.json`
- Swagger UI: `<BASE_URL>/docs`

## CORS Configuration

Configured via `CLARIX_CORS_ORIGINS` (comma-separated explicit origins; `*` is always stripped) or team `FRONTEND_URL`. Default development allow-list includes:
- `http://127.0.0.1:3000`, `http://localhost:3000`
- `http://127.0.0.1:5173`, `http://localhost:5173`

Allowed request headers include `Content-Type`, `Authorization`, `X-Request-ID`, `X-CSRF-Token`, and `Idempotency-Key`.

## Authentication Flow (SPA / Vite / React)

```javascript
const BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

// 1. Login (Bearer mode recommended for SPAs)
const loginRes = await fetch(`${BASE}/api/v1/auth/login`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ email, password, use_cookie: false }),
});
const { access_token, user, permissions } = await loginRes.json();

// 2. Verify a proposed action
const verifyRes = await fetch(`${BASE}/api/v1/decisions/verify`, {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": `Bearer ${access_token}`,
  },
  body: JSON.stringify({
    case_id: "IT-DEMO-001",
    project_id: "PRJ-BILLING",
    proposed_action: {
      action_type: "deploy_build",
      target_service: "billing-api",
      project_id: "PRJ-BILLING",
      build_version: "2.4",
      environment: "production",
      scope: ["application"],
      summary: "Deploy build 2.4 to production.",
    },
  }),
});
const decision = await verifyRes.json();
```

## Key UI Enums

- `decision`: `APPROVE` | `BLOCK` | `CLARIFY` | `REVIEW`
- `risk_level`: `LOW` | `MEDIUM` | `HIGH` | `CRITICAL` (`risk_assessment.risk_score_type` is `"rule_based_configurable"`)
- `confirmation_status`: `DRAFT` | `AWAITING_CONFIRMATION` | `CONFIRMED` | `SUPERSEDED` | `CANCELLED` | `EXPIRED`
- `authorization_state`: `NOT_AUTHORIZED` | `AUTHORIZED_SIMULATED` | `PENDING_REVIEW` | `PENDING_CONFIRMATION` | `DENIED` | `REVOKED` | `EXPIRED` | `CONSUMED` | `INVALIDATED`
- `resolution_status`: `NOT_STARTED` | `IN_PROGRESS` | `PENDING_VERIFICATION` | `VERIFIED_RESOLVED` | `DISPUTED` | `FAILED`
- `review.status`: `PENDING` | `IN_REVIEW` | `NEEDS_CLIENT_CONFIRMATION` | `APPROVED_FOR_REEVALUATION` | `REJECTED` | `CLOSED`

See [AUTHENTICATION_AND_RBAC.md](../backend/AUTHENTICATION_AND_RBAC.md) for the full role matrix and [API_CONTRACT.md](../api/API_CONTRACT.md) for every route and error code.
