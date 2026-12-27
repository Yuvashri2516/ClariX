# Customer Intent Receipt Engine

The **Customer Intent Receipt** is the versioned, server-stored contract of what the client actually authorized and explicitly prohibited.

## Lifecycle States

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    [*] --> AWAITING_CONFIRMATION
    DRAFT --> AWAITING_CONFIRMATION
    AWAITING_CONFIRMATION --> CONFIRMED : Owning Client confirms
    AWAITING_CONFIRMATION --> CANCELLED : Owning Client cancels
    CONFIRMED --> SUPERSEDED : Client submits correction (v+1)
    CONFIRMED --> CANCELLED : Owning Client cancels
    AWAITING_CONFIRMATION --> EXPIRED : TTL elapsed
    CONFIRMED --> EXPIRED : TTL elapsed
```

## Key Guarantees

- **Strict ownership**: Only the owning `CLIENT` can confirm, correct, or cancel their receipt. Support agents, reviewers, and admins receive `403 CLIENT_CONFIRMATION_ONLY`.
- **Material correction puts actions on hold**: Calling `POST /api/v1/receipts/{receipt_id}/correct` atomically:
  1. Marks v1 `SUPERSEDED` (`superseded_by_receipt_id = v2`).
  2. Immediately invalidates all unused approvals bound to v1 (`status = INVALIDATED`).
  3. Creates v2 in `AWAITING_CONFIRMATION` (never pre-confirmed).
- **Optimistic concurrency & atomic versioning**:
  - `UNIQUE (company_id, case_id, receipt_version)` in SQLite.
  - `BEGIN IMMEDIATE` write lock + thread `RLock`.
  - Optional `expected_row_version` guard returns `409 RECEIPT_CONCURRENCY_CONFLICT` on stale updates.
- **Timezone-aware UTC timestamps**: All timestamps are validated and normalized to UTC.
- **Honest confidence tracking**: AI-extracted receipts carry validated adapter confidence; direct client-authored structured instructions record `confidence: null` (never fabricated).
