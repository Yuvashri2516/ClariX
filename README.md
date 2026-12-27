# ClariX
ClariX is an AI-powered communication integrity middleware that uses multilingual NLP and machine learning to verify customer intent, prevent incorrect business actions, track commitments and validate service outcomes.

---

## Database, Automation & QA

### Modules Added
- `clarix/database/db_connection.py` — Reusable `sqlite3` connection helper (`clarix/database/clarix.db`, `sqlite3.Row`, `PRAGMA foreign_keys = ON`).
- `clarix/database/models.py` — SQLAlchemy 2.x ORM models for all 8 tables (`companies`, `customers`, `conversations`, `conversation_messages`, `intent_records`, `commitments`, `outcomes`, `audit_logs`) with composite tenant FK and Option A intent versioning.
- `clarix/database/audit_log_manager.py` — Append-only audit logging, JSON before/after preservation, filtering, pagination, and correlation trails.
- `clarix/context/conversation_memory.py` — Ordered message storage/retrieval and `external_message_id` idempotency.
- `clarix/context/intent_versioning.py` — Per-`intent_key` series versioning with immutable `superseded` history.
- `clarix/monitoring/commitment_tracker.py` — Commitment lifecycle tracking, UTC deadlines, overdue queries, and audit logging.
- `clarix/monitoring/deadline_monitor.py` — APScheduler-backed periodic deadline monitor with concurrency-safe `overdue_deadline_alert` deduplication and outer-commit-only callback dispatch.
- `clarix/outcomes/outcome_verifier.py` — Deterministic outcome verification (`matches`, `mismatch`, `pending`, `late`, `unverified`) with injectable `EvidenceProvider`.
- `demo_companies/ecommerce/retail_system.py` & `demo_companies/food_delivery/food_delivery_system.py` — Independent simulated Flask + SQLAlchemy APIs (no external production integrations).

### Setup & Installation
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### Run Automated Tests
All unit, integration, and end-to-end tests run against isolated in-memory SQLite databases:
```powershell
python -W error -m pytest -v
```

### Start Simulated Business APIs Locally
```powershell
# Retail / E-commerce (port 5001)
python -c "from demo_companies.ecommerce.retail_system import create_retail_app; create_retail_app().run(host='127.0.0.1', port=5001)"

# Food Delivery (port 5002)
python -c "from demo_companies.food_delivery.food_delivery_system import create_food_delivery_app; create_food_delivery_app().run(host='127.0.0.1', port=5002)"
```

### Documentation & API Testing
- Schema specification: `docs/schema_design.md`
- QA report: `docs/QA_REPORT.md`
- Simulated API reference: `demo_companies/README.md`
- Postman v2.1 collection & environment: `docs/postman/` (`docs/postman/README.md`)

