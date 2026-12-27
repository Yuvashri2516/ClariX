# Database Integration Contract (Owner: Sivaranjani S)

> Status: **ISOLATED DEV ADAPTER** (`DevSQLAlchemyStore` in `clarix/integrations/database/dev_store/`, defaulting to ignored `instance/clarix_stage2_dev.db`). Remote branch `origin/feature/database-qa-sivaranjani` is currently at commit `e7b8d30` with no ORM schema published yet.

## Defined Backend Protocols (`clarix/integrations/database/base.py`)

- `ReceiptRepositoryProtocol` (Stage 1) and `Stage2ReceiptRepositoryProtocol` (Stage 2 full lifecycle + versioning)
- `CaseRepositoryProtocol` (immutable `DecisionSnapshot` storage & lookup)
- `DecisionRepositoryProtocol` (Stage 2 decisions)
- `CommitmentRepositoryProtocol` (client commitments)
- `EvidenceRepositoryProtocol` (execution evidence artifacts)
- `ApprovalRepositoryProtocol` (atomic single-use approval consumption, revocation, receipt-change invalidation)
- `ReviewRepositoryProtocol` (human review records & filtering)
- `AuditEventRepositoryProtocol` (append-only audit trail)
- `EscalationHookProtocol` (`on_review_created`, `on_review_resolved` — zero external sends in dev)

## Missing Capabilities Needed from Team Database Integration

1. Authoritative ORM tables for users, sessions, cases, versioned receipts, commitments, execution evidence, decisions, immutable snapshots, approvals, executions, idempotency keys, human reviews, and append-only audit events.
2. Transaction-safe unique constraints matching:
   - `UNIQUE (company_id, case_id, receipt_version)` on receipts
   - `UNIQUE (company_id, actor_id, operation, idempotency_key)` on idempotency keys
   - `UNIQUE (approval_id)` on executions
   - Atomic `UPDATE ... WHERE status = 'APPROVED' AND consumed_at IS NULL` for single-use approvals
3. Append-only enforcement on `decision_snapshots` and `audit_events`.
4. Real escalation automation implementation plugged into `EscalationHookProtocol`.

## Note on Separation

The `dev_*` SQLite tables in `clarix/integrations/database/dev_store/` exist solely to make Stage 2 runnable, persistent across restarts, and testable right now. They do **not** replace Sivaranjani's authoritative database architecture.
