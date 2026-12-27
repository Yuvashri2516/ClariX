# ClariX Database Schema Design

**Platform:** ClariX — Customer Communication Verification Platform  
**Status:** Proposed Design (Pending Approval — no SQLAlchemy models or migrations implemented yet)  
**Target Engine:** SQLite 3.49.1 (local/hackathon phase), designed for clean mapping to SQLAlchemy 2.x and future migration to PostgreSQL if needed.  
**Database File:** `clarix/database/clarix.db` (accessed via `clarix/database/db_connection.py`)

---

## 1. Design Conventions (SQLite & SQLAlchemy Compatibility)

To keep the schema portable between raw `sqlite3` and future SQLAlchemy 2.x ORM models, all tables follow these conventions:

| Logical Concept | SQLite Storage Type | SQLAlchemy Equivalent | Convention |
|---|---|---|---|
| Primary key | `INTEGER` | `Integer` (`primary_key=True`) | Auto-incrementing surrogate key (`id`) |
| Foreign key | `INTEGER` | `Integer`, `ForeignKey(...)` | Named `<singular_table>_id` or role-specific `<role>_message_id` |
| Timestamp | `TEXT` | `DateTime(timezone=True)` | ISO-8601 UTC string (e.g., `2026-12-26T13:30:00Z`) for safe lexicographic sorting |
| Boolean | `INTEGER` | `Boolean` | Stored as `0` (false) or `1` (true) with `CHECK (col IN (0, 1))` |
| Score / ratio | `REAL` | `Float` | Bounded via `CHECK (col >= 0.0 AND col <= 1.0)` |
| Controlled vocabulary | `TEXT` | `String` + `CheckConstraint` (or `Enum(..., native_enum=False)`) | Avoids rigid enum migration pain while enforcing allowed values |
| Semi-structured payload | `TEXT` | `JSON` | Valid JSON text (optionally checked with `json_valid(col)` in SQLite 3.49.1) |

> **Important SQLite Runtime Note:** SQLite disables foreign-key enforcement per connection by default. Future SQLAlchemy engine setup (and any `sqlite3` scripts performing writes) must run `PRAGMA foreign_keys = ON` on connection open.

---

## 2. Table Definitions

### 2.1 `companies`

Stores each tenant or simulated client company monitored by ClariX, along with its status and company-specific policy configuration.

| Column | SQLite Type | SQLAlchemy Type | PK | FK | Nullable | Purpose |
|---|---|---|---|---|---|---|
| `id` | `INTEGER` | `Integer` | Yes | — | No | Unique internal company identifier |
| `company_code` | `TEXT` | `String(50)` | No | — | No | Stable unique slug/code (e.g., `'acme_retail'`, `'nova_bank'`) used in configs and scripts |
| `name` | `TEXT` | `String(150)` | No | — | No | Human-readable company display name |
| `industry` | `TEXT` | `String(80)` | No | — | Yes | Industry sector (e.g., `'e-commerce'`, `'fintech'`, `'saas'`) |
| `status` | `TEXT` | `String(20)` | No | — | No | Company status (`'active'`, `'inactive'`, `'suspended'`); default `'active'` |
| `timezone` | `TEXT` | `String(64)` | No | — | No | Default IANA timezone for SLA/business-hour rules (e.g., `'UTC'`); default `'UTC'` |
| `policy_config_json` | `TEXT` | `JSON` | No | — | Yes | Company-specific business rules (SLA deadlines, refund thresholds, escalation triggers, verification rules) |
| `created_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Record creation timestamp (UTC) |
| `updated_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Last update timestamp (UTC) |

---

### 2.2 `customers`

Stores master records for customers communicating with a specific company monitored by ClariX.

| Column | SQLite Type | SQLAlchemy Type | PK | FK | Nullable | Purpose |
|---|---|---|---|---|---|---|
| `id` | `INTEGER` | `Integer` | Yes | — | No | Unique internal customer identifier |
| `company_id` | `INTEGER` | `Integer` | No | `companies.id` (`ON DELETE RESTRICT`) | No | Company that owns this customer record |
| `external_ref` | `TEXT` | `String(100)` | No | — | Yes | External CRM or company-side customer ID (unique per `company_id` when present) |
| `full_name` | `TEXT` | `String(150)` | No | — | No | Customer display/full name |
| `email` | `TEXT` | `String(255)` | No | — | Yes | Customer email address, normalized lowercase (unique per `company_id` when present) |
| `phone` | `TEXT` | `String(32)` | No | — | Yes | Customer phone number (recommended E.164 format) |
| `status` | `TEXT` | `String(20)` | No | — | No | Account status (`'active'`, `'inactive'`, `'blocked'`); default `'active'` |
| `metadata_json` | `TEXT` | `JSON` | No | — | Yes | Flexible extra attributes (tier, locale, CRM tags) |
| `created_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Record creation timestamp (UTC) |
| `updated_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Last update timestamp (UTC) |

*(Note: `company_name` from the initial draft was replaced by the normalized `company_id` foreign key referencing `companies.id`. Table-level constraint `UNIQUE (id, company_id)` — named `uq_customers_id_company_id` — is required so `conversations` can enforce same-company ownership via a composite foreign key.)*

---

### 2.3 `conversations`

Groups related customer–company interactions into a single communication thread across a channel, explicitly tagged with the company whose policies and business records apply.

| Column | SQLite Type | SQLAlchemy Type | PK | FK | Nullable | Purpose |
|---|---|---|---|---|---|---|
| `id` | `INTEGER` | `Integer` | Yes | — | No | Unique internal conversation identifier |
| `company_id` | `INTEGER` | `Integer` | No | `companies.id` (`ON DELETE RESTRICT`); composite FK `(customer_id, company_id)` → `customers (id, company_id)` | No | Company whose policies, SLAs, and business records apply to this conversation |
| `customer_id` | `INTEGER` | `Integer` | No | Composite FK `(customer_id, company_id)` → `customers (id, company_id)` (`ON DELETE RESTRICT`, `ON UPDATE RESTRICT`) | No | Customer who owns this conversation (guaranteed to belong to `company_id`) |
| `external_thread_id` | `TEXT` | `String(120)` | No | — | Yes | Source system thread/ticket/session ID (unique per `(company_id, channel)` when present) |
| `channel` | `TEXT` | `String(30)` | No | — | No | Channel (`'email'`, `'chat'`, `'phone'`, `'sms'`, `'ticket'`, `'other'`) |
| `subject` | `TEXT` | `String(255)` | No | — | Yes | Thread subject line or concise topic title |
| `status` | `TEXT` | `String(20)` | No | — | No | Lifecycle status (`'open'`, `'monitoring'`, `'resolved'`, `'closed'`, `'escalated'`); default `'open'` |
| `assigned_agent` | `TEXT` | `String(120)` | No | — | Yes | Responsible support agent name, email, or team identifier |
| `started_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Timestamp of the first interaction (UTC) |
| `last_message_at` | `TEXT` | `DateTime(timezone=True)` | No | — | Yes | Timestamp of the most recent message for fast queue sorting (UTC) |
| `closed_at` | `TEXT` | `DateTime(timezone=True)` | No | — | Yes | Timestamp when the conversation was closed (UTC) |
| `created_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Record creation timestamp (UTC) |
| `updated_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Last update timestamp (UTC) |

---

### 2.4 `conversation_messages`

Immutable, ordered record of individual messages inside a conversation. Serves as primary evidence for intent detection, commitment extraction, and outcome verification.

| Column | SQLite Type | SQLAlchemy Type | PK | FK | Nullable | Purpose |
|---|---|---|---|---|---|---|
| `id` | `INTEGER` | `Integer` | Yes | — | No | Unique internal message identifier |
| `conversation_id` | `INTEGER` | `Integer` | No | `conversations.id` (`ON DELETE CASCADE`) | No | Parent conversation thread |
| `external_message_id` | `TEXT` | `String(120)` | No | — | Yes | Source system message ID for idempotent ingestion (unique per `conversation_id` when present) |
| `sender_type` | `TEXT` | `String(20)` | No | — | No | Origin role (`'customer'`, `'agent'`, `'system'`, `'bot'`) |
| `sender_name` | `TEXT` | `String(150)` | No | — | Yes | Display name or handle of the sender |
| `sequence_number` | `INTEGER` | `Integer` | No | — | No | Deterministic 1-based position within the conversation |
| `body` | `TEXT` | `Text` | No | — | No | Message text or call transcript content |
| `content_type` | `TEXT` | `String(30)` | No | — | No | Content format (`'text/plain'`, `'text/html'`, `'transcript'`); default `'text/plain'` |
| `metadata_json` | `TEXT` | `JSON` | No | — | Yes | Channel headers, language code, attachment references, redaction flags |
| `sent_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Original send timestamp reported by the channel (UTC) |
| `ingested_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Timestamp when ClariX stored the message (UTC) |

---

### 2.5 `intent_records`

Stores versioned customer intents extracted from a conversation and optionally anchored to the triggering message. Multiple independent intent series may exist per conversation (grouped by `intent_key`), and each series preserves an immutable version history (`v1 → v2 → v3`) via `version_number`, `previous_intent_id`, and `is_current` even if `intent_label` changes across revisions.

| Column | SQLite Type | SQLAlchemy Type | PK | FK | Nullable | Purpose |
|---|---|---|---|---|---|---|
| `id` | `INTEGER` | `Integer` | Yes | — | No | Unique intent record identifier |
| `conversation_id` | `INTEGER` | `Integer` | No | `conversations.id` (`ON DELETE CASCADE`) | No | Conversation where the intent was detected |
| `message_id` | `INTEGER` | `Integer` | No | `conversation_messages.id` (`ON DELETE SET NULL`) | Yes | Specific message that triggered the intent detection, if attributable |
| `intent_key` | `TEXT` | `String(100)` | No | — | No | Logical intent-series identifier within a conversation; groups revisions of the same intent even if `intent_label` changes |
| `version_number` | `INTEGER` | `Integer` | No | — | No | 1-based sequential version number within `(conversation_id, intent_key)`; default `1` |
| `previous_intent_id` | `INTEGER` | `Integer` | No | `intent_records.id` (`ON DELETE SET NULL`) | Yes | Self-referencing link to the immediately prior version in the series (`NULL` for v1) |
| `is_current` | `INTEGER` | `Boolean` | No | — | No | `1` = active/latest version in the series, `0` = historical version; default `1` |
| `intent_label` | `TEXT` | `String(100)` | No | — | No | Canonical intent label (e.g., `'refund_request'`, `'delivery_delay'`, `'cancellation'`) |
| `intent_category` | `TEXT` | `String(60)` | No | — | Yes | High-level grouping (e.g., `'billing'`, `'fulfillment'`, `'account'`, `'support'`) |
| `summary` | `TEXT` | `Text` | No | — | Yes | Human-readable summary of what the customer asked for or expects |
| `confidence_score` | `REAL` | `Float` | No | — | No | Extraction confidence in `[0.0, 1.0]` |
| `urgency_level` | `TEXT` | `String(20)` | No | — | No | Urgency (`'low'`, `'medium'`, `'high'`, `'critical'`); default `'medium'` |
| `status` | `TEXT` | `String(20)` | No | — | No | Review/lifecycle state (`'detected'`, `'confirmed'`, `'overridden'`, `'resolved'`, `'dismissed'`, `'superseded'`); default `'detected'` |
| `detector_source` | `TEXT` | `String(50)` | No | — | No | Origin of detection (e.g., `'rule_engine'`, `'llm_v1'`, `'human_review'`) |
| `change_reason` | `TEXT` | `Text` | No | — | Yes | Optional explanation for why this new version was created (e.g., follow-up clarification, agent override) |
| `detected_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Timestamp when the intent version was detected (UTC) |
| `updated_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Last update/review timestamp (UTC) |

---

### 2.6 `commitments`

Tracks explicit promises or follow-up actions made by the company/agent during a conversation, including ownership and SLA deadlines for automated monitoring.

| Column | SQLite Type | SQLAlchemy Type | PK | FK | Nullable | Purpose |
|---|---|---|---|---|---|---|
| `id` | `INTEGER` | `Integer` | Yes | — | No | Unique commitment identifier |
| `conversation_id` | `INTEGER` | `Integer` | No | `conversations.id` (`ON DELETE CASCADE`) | No | Conversation containing the commitment |
| `intent_record_id` | `INTEGER` | `Integer` | No | `intent_records.id` (`ON DELETE SET NULL`) | Yes | Customer intent this commitment addresses |
| `source_message_id` | `INTEGER` | `Integer` | No | `conversation_messages.id` (`ON DELETE SET NULL`) | Yes | Exact agent/bot message where the promise was made |
| `commitment_type` | `TEXT` | `String(50)` | No | — | No | Category (e.g., `'refund'`, `'callback'`, `'replacement'`, `'ticket_update'`, `'account_credit'`, `'other'`) |
| `description` | `TEXT` | `Text` | No | — | No | Clear statement of the promised action and terms (amount, timeframe, etc.) |
| `owner` | `TEXT` | `String(120)` | No | — | Yes | Agent or team accountable for fulfilling the promise |
| `priority` | `TEXT` | `String(20)` | No | — | No | Priority (`'low'`, `'medium'`, `'high'`, `'critical'`); default `'medium'` |
| `status` | `TEXT` | `String(20)` | No | — | No | Fulfillment state (`'open'`, `'in_progress'`, `'fulfilled'`, `'breached'`, `'cancelled'`, `'disputed'`); default `'open'` |
| `promised_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | When the commitment was made (UTC) |
| `due_at` | `TEXT` | `DateTime(timezone=True)` | No | — | Yes | Promised deadline used by SLA/monitoring automation (UTC) |
| `fulfilled_at` | `TEXT` | `DateTime(timezone=True)` | No | — | Yes | When fulfillment occurred, if completed (UTC) |
| `verification_confidence` | `REAL` | `Float` | No | — | Yes | Latest verification confidence in `[0.0, 1.0]` |
| `created_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Record creation timestamp (UTC) |
| `updated_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Last update timestamp (UTC) |

---

### 2.7 `outcomes`

Stores verification results proving whether a commitment was actually fulfilled, partially met, or broken. Supports multiple historical checks per commitment (e.g., `pending_verification` → `inconclusive` → `verified_fulfilled`), with at most one finalized verdict (`is_final = 1`).

| Column | SQLite Type | SQLAlchemy Type | PK | FK | Nullable | Purpose |
|---|---|---|---|---|---|---|
| `id` | `INTEGER` | `Integer` | Yes | — | No | Unique outcome verification record identifier |
| `commitment_id` | `INTEGER` | `Integer` | No | `commitments.id` (`ON DELETE CASCADE`) | No | Commitment being verified |
| `evidence_message_id` | `INTEGER` | `Integer` | No | `conversation_messages.id` (`ON DELETE SET NULL`) | Yes | Supporting follow-up message (confirmation or customer complaint) |
| `outcome_status` | `TEXT` | `String(30)` | No | — | No | Verdict (`'pending_verification'`, `'verified_fulfilled'`, `'partially_fulfilled'`, `'unfulfilled'`, `'breached'`, `'inconclusive'`) |
| `verification_method` | `TEXT` | `String(40)` | No | — | No | How verification was performed (`'automated_check'`, `'customer_confirmation'`, `'external_webhook'`, `'manual_review'`, `'sla_timeout'`) |
| `verified_by` | `TEXT` | `String(120)` | No | — | Yes | Human reviewer ID/name or automation job name |
| `confidence_score` | `REAL` | `Float` | No | — | Yes | Verification confidence score in `[0.0, 1.0]` |
| `summary` | `TEXT` | `Text` | No | — | Yes | Concise narrative explaining the verdict |
| `evidence_json` | `TEXT` | `JSON` | No | — | Yes | Structured proof (refund transaction ID, webhook payload excerpt, matched text spans) |
| `is_final` | `INTEGER` | `Boolean` | No | — | No | `0` = interim check, `1` = finalized outcome; default `0` |
| `verified_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Timestamp when verification ran (UTC) |
| `created_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Record creation timestamp (UTC) |

---

### 2.8 `audit_logs`

Append-only audit trail capturing state transitions, automated detections, verifications, escalations, and manual overrides across all domain tables. Intentionally uses a polymorphic reference (`entity_type` + `entity_id`) instead of a hard foreign key so history remains intact even if a record is archived or deleted.

| Column | SQLite Type | SQLAlchemy Type | PK | FK | Nullable | Purpose |
|---|---|---|---|---|---|---|
| `id` | `INTEGER` | `Integer` | Yes | — | No | Sequential audit log entry identifier |
| `entity_type` | `TEXT` | `String(50)` | No | — | No | Target table/domain entity (`'company'`, `'customer'`, `'conversation'`, `'message'`, `'intent_record'`, `'commitment'`, `'outcome'`) |
| `entity_id` | `INTEGER` | `Integer` | No | — | No | Primary key value of the affected record |
| `action` | `TEXT` | `String(50)` | No | — | No | Event name (`'created'`, `'updated'`, `'status_changed'`, `'verified'`, `'escalated'`, `'overdue_deadline_alert'`, `'deleted'`) |
| `actor_type` | `TEXT` | `String(30)` | No | — | No | Who/what triggered the event (`'system'`, `'automation'`, `'agent'`, `'admin'`, `'customer'`, `'api'`) |
| `actor_id` | `TEXT` | `String(120)` | No | — | Yes | User identifier, job name, or API client ID |
| `correlation_id` | `TEXT` | `String(100)` | No | — | Yes | Groups related events from the same workflow run or request |
| `previous_state_json` | `TEXT` | `JSON` | No | — | Yes | Previous field values before the change |
| `new_state_json` | `TEXT` | `JSON` | No | — | Yes | New field values after the change |
| `reason` | `TEXT` | `Text` | No | — | Yes | Optional explanation or rule ID justifying the action |
| `created_at` | `TEXT` | `DateTime(timezone=True)` | No | — | No | Immutable event timestamp (UTC) |

---

## 3. Entity Relationships

```mermaid
erDiagram
    companies ||--o{ customers : owns
    companies ||--o{ conversations : governs
    customers ||--o{ conversations : has
    conversations ||--o{ conversation_messages : contains
    conversations ||--o{ intent_records : surfaces
    conversation_messages |o--o{ intent_records : triggers
    intent_records |o--o{ intent_records : supersedes
    conversations ||--o{ commitments : records
    intent_records |o--o{ commitments : motivates
    conversation_messages |o--o{ commitments : promises_in
    commitments ||--o{ outcomes : verified_by
    conversation_messages |o--o{ outcomes : evidences
    audit_logs }o..|| companies : "tracks (polymorphic)"
    audit_logs }o..|| customers : "tracks (polymorphic)"
    audit_logs }o..|| conversations : "tracks (polymorphic)"
    audit_logs }o..|| intent_records : "tracks (polymorphic)"
    audit_logs }o..|| commitments : "tracks (polymorphic)"
    audit_logs }o..|| outcomes : "tracks (polymorphic)"
```

### Cardinality Summary

- **`companies` 1 → 0..N `customers`**: Each company manages its own isolated set of customer records; every customer belongs to exactly one company.
- **`companies` 1 → 0..N `conversations`**: Every conversation explicitly references the company whose policies, SLAs, and business rules govern it.
- **`customers` 1 → 0..N `conversations`**: A customer can have many conversations across channels; each conversation belongs to exactly one customer (of the same company).
- **`conversations` 1 → 0..N `conversation_messages`**: A conversation holds an ordered sequence of messages.
- **`conversations` 1 → 0..N `intent_records`**: A conversation may surface zero, one, or multiple distinct customer intents.
- **`conversation_messages` 0..1 → 0..N `intent_records`**: An intent can optionally link to the exact message that triggered it.
- **`intent_records` 0..1 → 0..N `intent_records` (self-referencing)**: `previous_intent_id` links each revised intent version back to its prior version (`NULL` for v1), preserving the complete revision lineage per `(conversation_id, intent_key)` series.
- **`conversations` 1 → 0..N `commitments`**: A conversation can contain multiple promised actions.
- **`intent_records` 0..1 → 0..N `commitments`**: A commitment can optionally tie back to the customer intent it addresses.
- **`conversation_messages` 0..1 → 0..N `commitments`**: A commitment can optionally cite the exact message containing the promise.
- **`commitments` 1 → 0..N `outcomes`**: A commitment accumulates one or more verification checks over time, with at most one finalized verdict.
- **`conversation_messages` 0..1 → 0..N `outcomes`**: An outcome can optionally cite follow-up message evidence (e.g., confirmation or complaint).
- **`audit_logs`**: Polymorphically tracks changes across all core tables without cascading deletion of audit history.

---

## 4. Important Constraints

### Primary & Foreign Key Rules
- Every table has an `INTEGER` surrogate primary key (`id`).
- `customers.company_id` and `conversations.company_id` reference `companies.id` with `ON DELETE RESTRICT`.
- **Database-level tenant consistency (Composite Foreign Key):** `conversations` enforces that `conversations.company_id` **must equal** the `company_id` of its linked customer using a composite unique constraint on `customers` and a composite foreign key on `conversations` (no trigger needed; portable to SQLAlchemy 2.x and PostgreSQL):

  ```sql
  -- On customers: parent key target (must be non-partial UNIQUE in SQLite)
  CONSTRAINT uq_customers_id_company_id UNIQUE (id, company_id)

  -- On conversations: enforces conversations.company_id == customers.company_id
  CONSTRAINT fk_conversations_customer_company
      FOREIGN KEY (customer_id, company_id)
      REFERENCES customers (id, company_id)
      ON DELETE RESTRICT
      ON UPDATE RESTRICT
  ```

  In SQLAlchemy 2.x, this maps directly to `UniqueConstraint("id", "company_id", name="uq_customers_id_company_id")` on `Customer` and `ForeignKeyConstraint(["customer_id", "company_id"], ["customers.id", "customers.company_id"], ondelete="RESTRICT", onupdate="RESTRICT", name="fk_conversations_customer_company")` on `Conversation`.

  With `PRAGMA foreign_keys = ON`, SQLite automatically rejects:
  1. Inserting a conversation whose `company_id` differs from its customer's `company_id`.
  2. Updating `conversations.customer_id` or `conversations.company_id` to a mismatched pair.
  3. Reassigning `customers.company_id` while existing conversations still reference that customer (`ON UPDATE RESTRICT`).
  4. Deleting a customer who has existing conversations (`ON DELETE RESTRICT`).

- Child tables strictly scoped to a thread (`conversation_messages`, `intent_records`, `commitments` under `conversations`; `outcomes` under `commitments`) use `ON DELETE CASCADE`.
- Optional provenance links (`intent_records.message_id`, `intent_records.previous_intent_id`, `commitments.intent_record_id`, `commitments.source_message_id`, `outcomes.evidence_message_id`) use `ON DELETE SET NULL` so parent records remain intact if an optional reference is removed.

### Uniqueness Constraints
- `companies.company_code`: `UNIQUE` across the platform.
- `customers (id, company_id)`: `UNIQUE` (`uq_customers_id_company_id`) — non-partial table constraint backing the composite foreign key from `conversations`.
- `customers (company_id, external_ref)`: `UNIQUE` via partial unique index `WHERE external_ref IS NOT NULL` (scopes external CRM IDs per company).
- `customers (company_id, email)`: `UNIQUE` via partial unique index `WHERE email IS NOT NULL` (scopes emails per company so two companies can independently hold the same contact email; application should lowercase before insert/update).
- `conversations (company_id, channel, external_thread_id)`: `UNIQUE` via partial unique index `WHERE external_thread_id IS NOT NULL` to prevent duplicate thread imports within a company and channel.
- `conversation_messages (conversation_id, sequence_number)`: `UNIQUE` to guarantee deterministic message ordering per thread.
- `conversation_messages (conversation_id, external_message_id)`: `UNIQUE` via partial unique index `WHERE external_message_id IS NOT NULL` for idempotent ingestion.
- `intent_records (conversation_id, intent_key, version_number)`: `UNIQUE` (`uq_intents_conv_key_version`) to prevent duplicate version numbers within the same intent series.
- `intent_records (conversation_id, intent_key)`: Partial unique index `WHERE is_current = 1` (`ux_intents_conv_key_current`) so each logical intent series has at most **one** active/current version.
- `outcomes (commitment_id)`: Partial unique index `WHERE is_final = 1` so each commitment has at most **one** finalized outcome while keeping full verification history.
- `audit_logs (entity_type, entity_id, action, actor_type)`: Partial unique index `WHERE entity_type = 'commitment' AND action = 'overdue_deadline_alert' AND actor_type = 'automation'` (`ux_audit_commitment_overdue_alert`) to enforce concurrency-safe deduplication specifically of automated overdue deadline alerts without restricting generic automated escalations or other audit events.

### CHECK & Domain Constraints
- **Boolean flags:** `CHECK (intent_records.is_current IN (0, 1))` and `CHECK (outcomes.is_final IN (0, 1))`.
- **Confidence bounds:** `CHECK (score >= 0.0 AND score <= 1.0)` on `intent_records.confidence_score`, `commitments.verification_confidence`, and `outcomes.confidence_score`.
- **Sequence & version positivity:** `CHECK (conversation_messages.sequence_number >= 1)` and `CHECK (intent_records.version_number >= 1)`.
- **Enum whitelists:** `CHECK (col IN (...))` for `companies.status`, `customers.status`, `conversations.channel`, `conversations.status`, `conversation_messages.sender_type`, `conversation_messages.content_type`, `intent_records.urgency_level`, `intent_records.status` (includes `'superseded'`), `commitments.priority`, `commitments.status`, `outcomes.outcome_status`, `outcomes.verification_method`, `audit_logs.entity_type`, and `audit_logs.actor_type`.
- **Temporal sanity:**
  - `conversations`: `CHECK (closed_at IS NULL OR closed_at >= started_at)`.
  - `commitments`: `CHECK (due_at IS NULL OR due_at >= promised_at)`.
- **JSON validity (SQLite 3.49.1):** Optional `CHECK (col IS NULL OR json_valid(col))` on `*_json` columns (note: verify equivalent constraint or ORM-level validation if migrating to another engine).

### Cross-Table Consistency (Application / Trigger Rule)
While `conversations.company_id == customers.company_id` is **enforced directly by the database** via `fk_conversations_customer_company`, the following same-conversation checks remain enforced in the service/validation layer (or via optional SQLite triggers) and QA tests:
- `intent_records.message_id`, `intent_records.previous_intent_id`, `commitments.source_message_id`, `commitments.intent_record_id`, and `outcomes.evidence_message_id` must belong to the same `conversation_id`.
- When creating a new version of an existing intent series, `previous_intent_id` should also match the same `intent_key` and immediately preceding `version_number`.

### SQLAlchemy 2.x Intent Versioning Mapping
In `clarix/database/models.py`, `IntentRecord` maps Option A versioning using:
- `UniqueConstraint("conversation_id", "intent_key", "version_number", name="uq_intents_conv_key_version")`
- `CheckConstraint("version_number >= 1", name="ck_intents_version_positive")`
- `CheckConstraint("is_current IN (0, 1)", name="ck_intents_is_current_bool")`
- `CheckConstraint("status IN ('detected', 'confirmed', 'overridden', 'resolved', 'dismissed', 'superseded')", name="ck_intents_status")`
- `Index("ux_intents_conv_key_current", "conversation_id", "intent_key", unique=True, sqlite_where=text("is_current = 1"), postgresql_where=text("is_current IS TRUE"))`
- `Index("ix_intents_conv_key_version_desc", "conversation_id", "intent_key", text("version_number DESC"))`
- Self-referential relationships `previous_intent` (`remote_side=[id]`, `back_populates="next_versions"`) and `next_versions` (`back_populates="previous_intent"`, `passive_deletes=True`).

---

## 5. Recommended Indexes

| Table | Index Name | Columns / Expression | Query Pattern Served |
|---|---|---|---|
| `companies` | `ux_companies_company_code` | `(company_code)` | Fast tenant lookup by company slug/code |
| `companies` | `ix_companies_status` | `(status)` | Listing active vs. inactive/suspended companies |
| `customers` | `uq_customers_id_company_id` | `(id, company_id)` | Backs the composite foreign key from `conversations` (auto-created by `UNIQUE`) |
| `customers` | `ix_customers_company_id` | `(company_id)` | Scoping all customer queries to a company |
| `customers` | `ux_customers_company_ext_ref` | `(company_id, external_ref) WHERE external_ref IS NOT NULL` | Per-company CRM ID deduplication and lookup |
| `customers` | `ux_customers_company_email` | `(company_id, email) WHERE email IS NOT NULL` | Per-company email uniqueness and lookup |
| `customers` | `ix_customers_company_status` | `(company_id, status)` | Filtering active vs. inactive/blocked customers within a company |
| `conversations` | `ux_conversations_company_channel_ext_thread` | `(company_id, channel, external_thread_id) WHERE external_thread_id IS NOT NULL` | Per-company idempotent thread ingestion & deduplication |
| `conversations` | `ix_conversations_company_status_last_msg` | `(company_id, status, last_message_at DESC)` | Company-scoped monitoring queues and dashboards |
| `conversations` | `ix_conversations_customer_company` | `(customer_id, company_id)` | Composite FK enforcement and customer history lookups (covers `(customer_id)` prefix) |
| `conversations` | `ix_conversations_status_last_msg` | `(status, last_message_at DESC)` | Cross-company global monitoring queues |
| `conversation_messages` | `ux_messages_conv_seq` | `(conversation_id, sequence_number)` | Ordered transcript retrieval |
| `conversation_messages` | `ux_messages_conv_ext_msg` | `(conversation_id, external_message_id) WHERE external_message_id IS NOT NULL` | Idempotent message ingestion |
| `conversation_messages` | `ix_messages_conv_sent_at` | `(conversation_id, sent_at)` | Chronological timeline filtering |
| `intent_records` | `uq_intents_conv_key_version` | `(conversation_id, intent_key, version_number)` | Enforces unique sequential version numbers per intent series |
| `intent_records` | `ux_intents_conv_key_current` | `(conversation_id, intent_key) WHERE is_current = 1` | Guarantees at most one active/current version per intent series |
| `intent_records` | `ix_intents_conv_key_version_desc` | `(conversation_id, intent_key, version_number DESC)` | Fast lookup of latest and historical versions for an intent series |
| `intent_records` | `ix_intents_conversation_id` | `(conversation_id)` | Fetching all intents for a conversation |
| `intent_records` | `ix_intents_label_status` | `(intent_label, status)` | Analytics and triage by intent type/review status |
| `intent_records` | `ix_intents_urgency_status` | `(urgency_level, status)` | Prioritizing high/critical unreviewed intents |
| `commitments` | `ix_commitments_conversation_id` | `(conversation_id)` | Loading all promises made in a thread |
| `commitments` | `ix_commitments_intent_record_id` | `(intent_record_id)` | Joining commitments back to originating intents |
| `commitments` | `ix_commitments_status_due_at` | `(status, due_at)` | SLA breach scanner / overdue monitoring job |
| `commitments` | `ix_commitments_owner_status` | `(owner, status)` | Agent/team accountability views |
| `outcomes` | `ux_outcomes_commitment_final` | `(commitment_id) WHERE is_final = 1` | Guarantees single final outcome & fast final lookup |
| `outcomes` | `ix_outcomes_commitment_verified_at` | `(commitment_id, verified_at DESC)` | Verification history timeline per commitment |
| `outcomes` | `ix_outcomes_status_verified_at` | `(outcome_status, verified_at DESC)` | Verification dashboards and breach reporting |
| `audit_logs` | `ix_audit_entity_created` | `(entity_type, entity_id, created_at DESC)` | Full history view for any single record |
| `audit_logs` | `ux_audit_commitment_overdue_alert` | `(entity_type, entity_id, action, actor_type) WHERE entity_type = 'commitment' AND action = 'overdue_deadline_alert' AND actor_type = 'automation'` | Concurrency-safe deduplication of automated overdue deadline alerts only |
| `audit_logs` | `ix_audit_correlation_id` | `(correlation_id)` | Tracing one end-to-end automated pipeline run |
| `audit_logs` | `ix_audit_actor_created` | `(actor_type, actor_id, created_at DESC)` | Security review and actor-level activity audits |

*(SQLite note: unlike some RDBMS engines, SQLite does not automatically index foreign-key columns, so explicit indexes on FK columns above are essential for join and cascade performance.)*

---

## 6. How the Schema Supports ClariX's Core Workflow

```mermaid
flowchart LR
    T["0. Company Context: companies"] --> A["1. Ingest: customers, conversations, conversation_messages"]
    A --> B["2. Detect Intent: intent_records"]
    B --> C["3. Track Commitment: commitments"]
    C --> D["4. Verify Outcome: outcomes"]
    D -.->|"Follow-up evidence / re-check"| C
    T --> E["5. Full Traceability: audit_logs"]
    A --> E
    B --> E
    C --> E
    D --> E
```

1. **Communication Ingestion (`companies`, `customers`, `conversations`, `conversation_messages`)**  
   Incoming emails, chats, tickets, or call transcripts are scoped to a `company`, linked to that company's `customer`, and grouped into a `conversation` tagged with `company_id`. Each message is stored immutably with `sequence_number` and `external_message_id` (preventing duplicates on retries).
2. **Customer Intent Detection & Versioning (`intent_records`)**  
   ClariX analyzes messages to record structured customer intents (label, category, summary, confidence, urgency), linking back to the triggering `conversation_messages.id` and grouped by `intent_key`. When an intent evolves or is corrected by a reviewer, a new row is appended with `version_number = prev + 1`, `previous_intent_id` pointing to the prior row, optional `change_reason`, and `is_current = 1`, while the old row is marked `is_current = 0` and `status = 'superseded'`. Existing `commitments.intent_record_id` links remain intact and traceable to the exact version active when the promise was made.
3. **Commitment Tracking (`commitments`)**  
   Every promise made by an agent/bot is stored as a trackable commitment with `description`, `owner`, `priority`, `status`, and `due_at`. Linking `intent_record_id` and `source_message_id` preserves exact accountability from customer need → company promise. Scheduled monitoring queries `ix_commitments_status_due_at` to detect approaching or missed SLAs.
4. **Outcome Verification (`outcomes`)**  
   Automated checks, external webhooks, customer confirmations, SLA timeouts, or manual reviews write verification attempts into `outcomes` with `outcome_status`, `confidence_score`, `evidence_message_id`, and `evidence_json`. Once resolved, `is_final = 1` locks the canonical verdict while retaining earlier interim checks.
5. **Auditability & QA (`audit_logs`)**  
   Every state change (policy update, intent confirmed, commitment marked breached, outcome finalized, manual override) emits an append-only row in `audit_logs` carrying `previous_state_json`, `new_state_json`, `actor_type`/`actor_id`, and `correlation_id`. This enables end-to-end debugging, compliance traceability, and reliable QA assertions across automated workflows.

### 6.1 Supporting Two Simulated Companies with Separate Rules & Records

For the hackathon demo (e.g., two simulated companies stored under `demo_companies/`), the `companies` table cleanly separates business logic and customer data within a single SQLite database:

- **Isolated customer directories:** Each customer row carries `customers.company_id`, and uniqueness on `email` and `external_ref` is scoped per `company_id`. Both simulated companies can maintain completely independent customer lists—even if a test user email or CRM ID appears in both.
- **Explicit policy scoping per conversation:** Storing `conversations.company_id` directly lets intent extraction, commitment SLA calculation, monitoring jobs, and outcome verifiers immediately resolve the governing `companies.policy_config_json` and `companies.timezone` with a single join—without guessing rules from a customer's text label.
- **Different business rules side by side:** One simulated company can enforce strict SLA deadlines, refund approval thresholds, and escalation policies in `policy_config_json`, while the second uses different refund windows, channels, or verification requirements—all evaluated accurately by the same ClariX pipeline.
- **Clean QA and cross-tenant integrity:** The database itself rejects any mismatched `(customer_id, company_id)` pair via `fk_conversations_customer_company` (with `PRAGMA foreign_keys = ON`). Automated QA tests can directly assert that cross-company conversation inserts/updates fail, and that queries, dashboards, and SLA breach checks filtered by `company_id` never mix records between the two companies.
