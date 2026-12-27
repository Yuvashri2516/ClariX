# ClariX Stage 2 Backend Architecture

> **Developer**: Tamilvanan G (Backend & Python Package Engineer) — TEAM ASTRA, OpenVerse '26  
> **Stage**: Stage 2 — Core Decision Engine, Intent Receipts, Authentication & Secure Action Authorization  
> **Safety Mode**: Isolated Local Simulation (`LIVE_EXECUTION_ENABLED = False`)

## High-Level Architecture

```mermaid
flowchart TD
    UI["Frontend Portal / SDK / Swagger UI"] --> API["APIFlask HTTP Layer (api/v1/*)"]
    API --> MW["Middleware: Request ID, CORS, Security Headers, Auth/CSRF"]
    MW --> SVC["ClariXService (clarix/core/services/stage2_service.py)"]
    SDK["ClariXClient Python SDK"] --> SVC

    SVC --> AUTH["AuthService & RBAC (scrypt + opaque sessions)"]
    SVC --> RCPT["IntentReceiptService (versioned lifecycle)"]
    SVC --> DEC["Core Decision Engine + Risk Engine"]
    SVC --> SNAP["DecisionSnapshot Builder (append-only)"]
    SVC --> APPR["AuthorizationGateway (ItsDangerous single-use)"]
    SVC --> SIM["SandboxExecutionSimulator (Idempotency-Key)"]
    SVC --> REV["HumanReviewService + Escalation Hook"]

    RCPT --> AI["AIExtractorProtocol (MockAIAdapter + Validator)"]
    DEC --> POL["PolicyRegistry (yaml.safe_load + Pydantic v2)"]
    AUTH --> DB["DevSQLAlchemyStore (isolated SQLite in instance/)"]
    RCPT --> DB
    DEC --> DB
    SNAP --> DB
    APPR --> DB
    SIM --> DB
    REV --> DB
```

## Beginner-Friendly Explanation (For Hackathon Judges)

Think of ClariX as a **safety checkpoint** sitting between what a client asked for and what a company's team or AI agent tries to execute:

1. **Authentication & RBAC** proves *who* is calling and *which company* they belong to (Client, Support Agent, Reviewer, or Company Admin).
2. **Customer Intent Receipt** turns a client's instruction into a numbered, tamper-evident contract (v1, v2, v3…). Only the owning client can confirm or change it.
3. **Company Policy Engine** loads declarative YAML rules (allowed actions, restricted environments, approval TTL, confidence thresholds) without hardcoding company logic in Python routes.
4. **Core Decision Engine & Risk Engine** checks the proposed action against the latest confirmed receipt, explicit rejections, scope, environment, project, deadline, duplicates, and policy. Output is strictly ordered: `BLOCK > REVIEW > CLARIFY > APPROVE`.
5. **Decision Snapshot** freezes every input, rule, and policy version in an append-only table so Stage 3 can replay, explain, and run What-If analysis accurately.
6. **Authorization Gateway** issues a short-lived signed single-use token (bound to exact action parameters and the `clarix-local-simulator` audience) *only* for `APPROVE` decisions.
7. **Sandbox Simulator** executes approved actions once locally using an `Idempotency-Key`, so network retries never run the same action twice.

## Separation of Concerns

| Layer | Location | Responsibility |
| --- | --- | --- |
| HTTP Routes | `api/v1/*.py`, `api/routes/demo.py` | Thin request/response wrappers with OpenAPI tags |
| Middleware & Errors | `api/middleware/*.py`, `api/errors/handlers.py` | Correlation IDs, CORS, security headers, auth/CSRF, uniform errors |
| Schemas & Enums | `clarix/core/schemas/*.py`, `clarix/core/enums/domain.py` | Strict Pydantic v2 contracts (`extra="forbid"`, UTC timestamps) |
| Config | `clarix/core/config/settings.py` | Environment precedence (`CLARIX_*` > team fallbacks) |
| Policies | `clarix/core/policies/*.py`, `companies/*.yaml` | Safe YAML company policy registry |
| Security | `clarix/security/{authentication,authorization,approvals}` | scrypt, opaque sessions, rate limiting, RBAC, signed tokens |
| Verification | `clarix/verification/{intent,decision,simulation,resolution}` | Receipt lifecycle, decision engine, risk, snapshots, simulator, review |
| Integrations | `clarix/integrations/{ai,database}` | Replaceable protocols + MockAIAdapter + isolated `DevSQLAlchemyStore` |
| Shared Services | `clarix/core/services/stage2_service.py` | Single business layer shared by REST API and Python SDK |
| Python SDK | `clarix/sdk/client.py` | `ClariXPreviewClient` (Stage 1) and `ClariXClient` (Stage 2) |

## Preserved Stage 1 Foundation

- All 4 Stage 1 endpoints (`/api/v1/health`, `/api/v1/version`, `/api/v1/demo/cases`, `/api/v1/demo/decision-preview`) remain active and unchanged in contract.
- `ClariXPreviewClient` and all 8 Stage 1 mock IT scenarios remain preserved.
- Demo routes remain strictly disabled in `production`.
- Live external company execution (`/api/v1/actions/execute`) remains unmounted and disabled.
