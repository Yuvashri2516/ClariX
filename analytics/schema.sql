-- ClariX Relational Analytics Schema (SQLite / PostgreSQL compatible)
-- Tracks customer requests, Intent Receipts, company proposals, verification decisions,
-- human escalations, and customer commitments.

CREATE TABLE IF NOT EXISTS customer_requests (
    request_id        TEXT PRIMARY KEY,
    order_id          TEXT NOT NULL,
    customer_name     TEXT NOT NULL,
    company_name      TEXT NOT NULL,
    product_name      TEXT NOT NULL,
    channel           TEXT,
    language_tag      TEXT,
    customer_message  TEXT NOT NULL,
    created_at        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS intent_receipts (
    receipt_id            TEXT PRIMARY KEY,
    request_id            TEXT NOT NULL,
    status                TEXT CHECK (status IN ('pending_confirmation', 'confirmed', 'corrected')),
    confidence            REAL NOT NULL,
    requested_actions     TEXT NOT NULL,
    rejected_actions      TEXT NOT NULL,
    delivery_destination  TEXT,
    confirmed_at          TEXT,
    FOREIGN KEY (request_id) REFERENCES customer_requests(request_id)
);

CREATE TABLE IF NOT EXISTS agent_proposals (
    action_id         TEXT PRIMARY KEY,
    request_id        TEXT NOT NULL,
    agent_name        TEXT NOT NULL,
    proposed_type     TEXT NOT NULL,
    destination       TEXT,
    refund_amount     REAL DEFAULT 0,
    proposed_at       TEXT NOT NULL,
    FOREIGN KEY (request_id) REFERENCES customer_requests(request_id)
);

CREATE TABLE IF NOT EXISTS verification_decisions (
    decision_id       TEXT PRIMARY KEY,
    request_id        TEXT NOT NULL,
    decision          TEXT CHECK (decision IN ('APPROVE', 'BLOCK', 'REVIEW', 'CLARIFY')),
    risk_score        REAL NOT NULL,
    root_cause        TEXT,
    mismatch_summary  TEXT,
    evaluated_at      TEXT NOT NULL,
    FOREIGN KEY (request_id) REFERENCES customer_requests(request_id)
);

CREATE TABLE IF NOT EXISTS escalations (
    ticket_id         TEXT PRIMARY KEY,
    request_id        TEXT NOT NULL,
    priority          TEXT CHECK (priority IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    assigned_to       TEXT,
    status            TEXT NOT NULL,
    created_at        TEXT NOT NULL,
    FOREIGN KEY (request_id) REFERENCES customer_requests(request_id)
);

CREATE TABLE IF NOT EXISTS commitments (
    commitment_id     TEXT PRIMARY KEY,
    request_id        TEXT NOT NULL,
    title             TEXT NOT NULL,
    owner             TEXT NOT NULL,
    due_date          TEXT,
    verified          INTEGER DEFAULT 0,
    FOREIGN KEY (request_id) REFERENCES customer_requests(request_id)
);

-- Core Analytical Views
CREATE VIEW IF NOT EXISTS v_decision_summary AS
SELECT
    decision,
    COUNT(*) AS total_cases,
    ROUND(AVG(risk_score), 2) AS avg_risk_score,
    MAX(risk_score) AS max_risk_score
FROM verification_decisions
GROUP BY decision;

CREATE VIEW IF NOT EXISTS v_root_cause_breakdown AS
SELECT
    COALESCE(root_cause, 'None (Approved)') AS root_cause,
    COUNT(*) AS incident_count
FROM verification_decisions
WHERE decision IN ('BLOCK', 'REVIEW', 'CLARIFY')
GROUP BY root_cause
ORDER BY incident_count DESC;
