# ClariX Backend Architecture (Stage 1.5 — Team Repository Aligned)

**Project:** ClariX  
**Team:** TEAM ASTRA — OpenVerse '26  
**Owner:** Tamilvanan G (Backend & Python Package Engineering)  
**Architecture Style:** Modular Monolith (root-level `clarix/` + `api/`, APIFlask + Pydantic v2)

## 1. Design Principles

1. **Three-Stage Verification Separation**  
   ClariX compares:
   - What the client actually requested (`ClientMessage` -> `AIIntentResult` -> versioned `IntentReceipt`).
   - What the company or AI agent proposes (`ProposedAction`).
   - What the company actually executed and proved (`ExecutionEvidence` -> `ResolutionResult`).
2. **Untrusted Input Isolation**  
   External callers never supply authoritative roles, confidence scores, confirmation flags, or approval statuses. Pydantic v2 request schemas use `extra="forbid"` to reject injected privileged fields.
3. **Shared Core Service Layer**  
   Both the REST API (`APIFlask` blueprints) and the Python SDK (`clarix.sdk.ClariXPreviewClient`) delegate to the exact same business service (`ClariXPreviewService`). HTTP handlers contain no business logic.
4. **Replaceable Adapters**  
   Clear `typing.Protocol` interfaces separate backend logic from:
   - AI/NLP extraction (`AIExtractorProtocol` — Yuvashri N).
   - Database persistence (`ReceiptRepositoryProtocol`, `CaseRepositoryProtocol`, `CommitmentRepositoryProtocol`, `EvidenceRepositoryProtocol` — Sivaranjani S).
   - Automation workflows (`AutomationNotifierProtocol`).
   - Company system execution (`CompanyActionExecutorProtocol`).
5. **Approval != Resolution**  
   An approved action (`DecisionOutcome.APPROVE` or future `ActionApproval`) never automatically transitions a case to `VERIFIED_RESOLVED`. Resolution status requires verifiable `ExecutionEvidence`.
6. **Practical Local Footprint**  
   No microservices, Redis, Docker, or Kubernetes required. Stage 1 runs directly inside a project-local Python `.venv` on Windows (`127.0.0.1:8000`, CPU-only).

## 2. Package Layout

```text
D:\ClariX-Team\
├── api/                         # HTTP API layer (single canonical APIFlask app factory)
│   ├── __init__.py              # Lazy create_app export
│   ├── app.py                   # create_app() factory + port-safe local runner
│   ├── v1/meta.py               # GET /api/v1/health, GET /api/v1/version
│   ├── routes/demo.py           # GET /api/v1/demo/cases, POST /api/v1/demo/decision-preview
│   ├── routes/planned.py        # Documented Stage 2+ endpoints (NOT registered)
│   ├── errors/handlers.py       # Centralized error_processor & uniform StandardErrorResponse
│   └── middleware/request_context.py  # X-Request-ID, JSON access logs, security headers, CORS
├── clarix/                      # Single canonical ClariX Python package
│   ├── __init__.py              # Version metadata + lazy create_app export
│   ├── core/                    # [Backend] config/, enums/, schemas/, policies/, services/
│   ├── verification/            # [Backend] decision/, resolution/, explanation/, simulation/, intent/
│   ├── security/                # [Backend] authentication/, authorization/, approvals/ (pending)
│   ├── integrations/            # [Backend] ai/, database/, automation/, company/
│   ├── sdk/client.py            # [Backend] ClariXPreviewClient sharing ClariXPreviewService
│   ├── utils/                   # [Backend] IDs, UTC helpers, masked JSON logging
│   ├── context/                 # [Sivaranjani S] Preserved scaffold
│   ├── database/                # [Sivaranjani S] Preserved scaffold
│   ├── monitoring/              # [Sivaranjani S] Preserved scaffold
│   ├── outcomes/                # [Sivaranjani S] Preserved scaffold
│   └── intelligence/            # [Yuvashri N] Preserved scaffold
├── tests/backend/               # Backend unit/, integration/, contract/, fixtures/
├── docs/
│   ├── backend/BACKEND_ARCHITECTURE.md
│   ├── api/API_CONTRACT.md
│   └── integration/             # AI, Frontend, Database, TEAM_HANDOFF
├── examples/backend/preview_demo.py
└── scripts/run_dev.ps1
```

## 3. Request Lifecycle

```mermaid
flowchart LR
    C["HTTP Client / Frontend / SDK"] --> MW["before_request: X-Request-ID + CORS preflight"]
    MW --> R["APIFlask Route (@input Pydantic v2)"]
    R --> S["ClariXPreviewService"]
    S --> F["DemoFixtureStore (Stage 1 Mock)"]
    S --> E["evaluate_demo_decision(case, action, policy)"]
    E --> RES["DecisionPreviewResponse (mode=demo, executable=false)"]
    R -. "Exception / 400 / 404 / 413 / 422 / 500" .-> ERR["StandardErrorResponse Handler"]
    RES --> AFT["after_request: Security headers + CORS + masked JSON log"]
    ERR --> AFT
```

1. `before_request` validates or generates `X-Request-ID`, records a monotonic start timestamp, and answers CORS preflight only for explicitly allow-listed origins.
2. APIFlask parses JSON (enforcing `MAX_CONTENT_LENGTH`) and validates payloads directly against Pydantic v2 models (`extra="forbid"`).
3. The route invokes `ClariXPreviewService`, which loads trusted case facts from `DemoFixtureStore` and policy rules from `DemoPolicyConfig` (`demo_policy.yaml`).
4. `evaluate_demo_decision` evaluates structured facts with strict safety precedence:  
   `BLOCK` > `REVIEW` > `CLARIFY` > `APPROVE`.
5. `after_request` attaches `X-Request-ID`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, optional explicit CORS headers, and emits one structured JSON log line with sensitive fields redacted.
6. Any failure maps to `StandardErrorResponse` with zero leaked stack traces.

## 4. Environment Isolation Guarantees

| Setting | Development | Testing | Production |
|---|---|---|---|
| `ENABLE_DEMO_ROUTES` | `true` (configurable) | `true` (configurable) | Forced `false` (hard invariant) |
| `ENABLE_DOCS` | `true` | `true` | `false` |
| `DATABASE_URL` | placeholder SQLite path | `sqlite:///:memory:` | supplied via env |
| Demo `executable` flag | `false` | `false` | N/A (routes not mounted) |

## 5. Innovation Foundations Prepared

- **Decision Replay** (`DecisionSnapshot`, `DecisionReplayRequest`, `DecisionReplayResult`, `DecisionReplayProtocol`): captures original request snapshot, confirmed receipt version, AI extraction, policy version, engine version, decision, and reason codes.
- **Explainable Decision Report** (`ExplainableDecisionReport`, `build_explainable_report_from_decision`): copies factual quotes, violated rules, risk level, and recommended correction directly from verified evaluation outputs.
- **What-If Analysis** (`WhatIfRequest`, `WhatIfResponse`, `WhatIfSimulatorProtocol`): uses `SimulatedOutcome` (`WOULD_APPROVE`, `WOULD_BLOCK`, `WOULD_CLARIFY`, `WOULD_REVIEW`) and enforces `executable=False` and `mutated_live_state=False`.
