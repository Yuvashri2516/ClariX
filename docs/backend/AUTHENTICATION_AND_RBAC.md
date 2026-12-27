# Authentication & RBAC

## Mechanism

- **Password hashing**: `werkzeug.security.generate_password_hash(..., method="scrypt")` (stdlib memory-hard KDF with per-user CSPRNG salt). Dummy verification equalizes timing on unknown emails.
- **Session tokens**: Opaque CSPRNG tokens (`clx_sess_<token>`) stored **only as SHA-256 hashes** in `dev_sessions`. Raw tokens are never persisted or logged.
- **Bearer & Cookie + CSRF**:
  - Primary: `Authorization: Bearer <access_token>` (recommended for SPAs, SDK, and Swagger UI).
  - Optional: `use_cookie: true` on login sets an `HttpOnly`, `SameSite=Lax` (`Secure` in production) cookie `clarix_session` and returns `csrf_token`. Every state-changing cookie request **must** send `X-CSRF-Token`.
- **Rate limiting**: In-process sliding window keyed by `(client_ip, normalized_email)` (`CLARIX_LOGIN_RATE_LIMIT_MAX` / `CLARIX_LOGIN_RATE_LIMIT_WINDOW_SECONDS`), returning HTTP `429` with `Retry-After`.
  - *Limitation*: Single-process only; multi-worker deployments require Redis or DB-backed rate limiting.
- **Demo accounts**: Zero hardcoded credentials in source code. Run `scripts/setup_demo_accounts.py` locally with generated CSPRNG passwords or `$env:CLARIX_DEMO_PASSWORD`.

## Role & Permission Matrix

| Permission | Client | Support Agent | Reviewer | Company Admin |
| --- | :---: | :---: | :---: | :---: |
| `receipt:create` | Yes | Yes | No | No |
| `receipt:read_own` | Yes | - | - | - |
| `receipt:read_company` | No | Yes | Yes | Yes |
| `receipt:confirm_own` | Yes (owner only) | **No** | **No** | **No** |
| `receipt:correct_own` | Yes (owner only) | **No** | **No** | **No** |
| `receipt:cancel_own` | Yes (owner only) | **No** | **No** | **No** |
| `decision:verify` | No | Yes | Yes | Yes |
| `decision:read_own` | Yes | - | - | - |
| `decision:read_company` | No | Yes | Yes | Yes |
| `decision:snapshot_read` | No | Yes | Yes | Yes |
| `approval:create` | No | Yes | No | Policy-gated |
| `approval:read_company` | No | Yes | Yes | Yes |
| `approval:revoke` | No | No | Yes | Yes |
| `sandbox:execute` | No | Yes | No | No |
| `review:create` | No | Yes | Yes | Yes |
| `review:read_own` | Yes | - | - | - |
| `review:read_company` | No | Yes | Yes | Yes |
| `review:resolve` | No | **No** | Yes | **No** |
| `policy:read_company` | No | No | No | Yes |
| `audit:read_company` | No | No | No | Yes |

## Security Invariants

1. `role`, `company_id`, and `user_id` are derived strictly from the persisted server-side session and user row — never from request body fields.
2. Multi-tenant checks (`require_same_company`) isolate every resource across companies.
3. No role may silently override an explicit client rejection or bypass mandatory company policies.
4. Unknown fields in request payloads are rejected (`extra="forbid"`).
