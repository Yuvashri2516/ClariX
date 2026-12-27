# Action Authorization Gateway & Duplicate Prevention

Module: `clarix/security/approvals/gateway.py` & `clarix/verification/simulation/executor.py`

## Signed Single-Use Approval Tokens

- Uses `itsdangerous.URLSafeTimedSerializer` with salt `clarix.approval.token.v1` and an environment-managed signing secret (`CLARIX_APPROVAL_SIGNING_SECRET` -> `CLARIX_SECRET_KEY` -> `SECRET_KEY` -> ephemeral CSPRNG in dev/test).
- Token payload carries **only non-confidential claims**: `aid`, `cid`, `case`, `did`, `rid`, `rver`, `pver`, `phash`, `aud`, `act`, `iat`, `exp`, `mode`.
- Raw approval tokens are returned **once** at issuance, never persisted raw (only SHA-256 fingerprint stored), and never logged.
- Issuance is blocked unless: decision is `APPROVE`, actor role is in `policy.required_approval_roles`, active receipt matches ID/version and is `CONFIRMED` and unexpired, policy version matches, and audience is `clarix-local-simulator`.

## Server-Side State & Atomic Consumption

A signed token alone cannot guarantee one-time use. ClariX stores server-side state in `dev_approvals` and executes inside a single SQLite `BEGIN IMMEDIATE` transaction:

1. Verify `Idempotency-Key` scoped to `(company_id, actor_id, "sandbox_execute", key)`.
   - Same key + same canonical request hash -> return stored response (`idempotent_replay: true`).
   - Same key + different request hash -> `409 IDEMPOTENCY_KEY_CONFLICT`.
2. Re-verify signature, TTL, audience, tenant, case, fingerprint, parameter hash, receipt version/confirmation, and policy version.
3. Atomically `UPDATE dev_approvals SET status='CONSUMED' WHERE status='APPROVED' AND consumed_at IS NULL` (verifying `rowcount == 1`).
4. Insert exactly one row in `dev_executions` (UNIQUE on `approval_id`) and store the idempotent response.

## Interrupted / Uncertain Execution Note

Because local simulation executes inside a single SQLite transaction, execution record + approval consumption + idempotency response commit atomically. The schema also includes `INTERRUPTED_UNCERTAIN` for future external integrations where a remote network call times out after dispatch; ClariX never claims exactly-once delivery to external systems lacking equivalent idempotency guarantees.
