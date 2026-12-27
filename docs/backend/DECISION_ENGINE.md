# Core Decision Engine & Risk Assessment

Module: `clarix/verification/decision/engine.py` & `clarix/verification/decision/risk.py`

## Deterministic Precedence

```
BLOCK > REVIEW > CLARIFY > APPROVE
```

An explicit client rejection **cannot** be overridden by high AI confidence, similarity scores, or any user role.

## Supported Detections

1. Wrong action (`ACTION_TYPE_MISMATCH`)
2. Explicit client rejection violation (`EXPLICIT_REJECTION_VIOLATION` — structured normalized match, never naive substring-only)
3. Incorrect target service or project (`TARGET_SERVICE_MISMATCH`, `PROJECT_ID_MISMATCH`)
4. Scope mismatch (`SCOPE_MISMATCH` including implied action scopes such as `update_ui_and_database` -> `{"ui", "database"}`)
5. Environment mismatch (`ENVIRONMENT_MISMATCH`)
6. Unauthorized additional actions / access-level escalation (`UNAUTHORIZED_ADDITIONAL_ACTION`, `ACCESS_LEVEL_ESCALATION`)
7. Outdated customer instruction (`OUTDATED_RECEIPT_VERSION`)
8. Missing client confirmation (`MISSING_CLIENT_CONFIRMATION`)
9. Ambiguous client intent (`AMBIGUOUS_CLIENT_INTENT`)
10. Conflicting stakeholder instructions (`CONFLICTING_INSTRUCTIONS`)
11. Missing required detail (`MISSING_REQUIRED_DETAIL`)
12. Company policy violation / disallowed action / restricted env (`POLICY_VIOLATION`, `DISALLOWED_ACTION_TYPE`, `RESTRICTED_ENVIRONMENT`, `UNSUPPORTED_ACTION`)
13. Insufficient trusted confidence or unavailable AI extraction (`LOW_CONFIDENCE_EXTRACTION`, `AI_EXTRACTION_UNAVAILABLE`)
14. Duplicate action attempt (`DUPLICATE_ACTION_ATTEMPT`)
15. Missing execution evidence when closing/claiming resolved (`MISSING_RESOLUTION_EVIDENCE`)
16. Deadline window violation (`DEADLINE_CONSTRAINT_VIOLATION`)
17. Expired or cancelled receipt (`RECEIPT_EXPIRED`, `RECEIPT_CANCELLED`)
18. Build version mismatch (`BUILD_VERSION_MISMATCH`)
19. High-impact action human review (`HIGH_RISK_ACTION_REQUIRES_REVIEW`)

## Explainable Risk Assessment

- Levels: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
- `risk_score` (0–100) is explicitly labelled **`risk_score_type: "rule_based_configurable"`** — it is a transparent sum of YAML-configured weights, **NOT** a trained ML probability.
- Critical explicit restriction violations force `risk_level = CRITICAL` (`critical_override_applied = true`) regardless of aggregate score.

## Separation of Approval vs. Outcome Verification

- `APPROVE` authorizes a simulator action only — `resolution_status` remains `NOT_STARTED` or `PENDING_VERIFICATION` until **verified** `ExecutionEvidence` is recorded.
