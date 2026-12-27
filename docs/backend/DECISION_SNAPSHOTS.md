# Decision Snapshots & Stage 3 Readiness

Module: `clarix/verification/decision/snapshots.py`

Every call to `POST /api/v1/decisions/verify` (or SDK `verify_decision`) captures an immutable, secret-sanitized `DecisionSnapshot` in the append-only `dev_decision_snapshots` table (enforced via SQLite `BEFORE UPDATE` and `BEFORE DELETE` triggers).

## Preserved Fields

- `snapshot_id`, `decision_id`, `request_id`, `company_id`, `case_id`, `conversation_id`
- `receipt_id`, `receipt_version`, `confirmed_receipt` (point-in-time copy unaffected by later v2 edits)
- `requested_actions`, `rejected_actions`, `original_proposed_action` (parameters sanitized)
- `original_request_snapshot` (masked via `mask_sensitive_data`)
- `policy_version`, `policy_snapshot` (immutable YAML config dump at evaluation time)
- `decision_engine_version`, `model_version`, `confidence`, `ambiguity_flags`
- `commitments_snapshot`, `action_constraints`, `evidence_references`
- `risk_level`, `risk_assessment`, `triggered_rule_ids`
- `original_decision`, `original_reason_codes`, `explanation`, `recommended_correction`, `timestamp`

## How This Enables Stage 3

1. **Decision Replay**: Re-run `evaluate_stage2_decision` against `confirmed_receipt` + `original_proposed_action` + `policy_snapshot` (or a new policy version) and detect drift.
2. **Explainable Decision Report**: Ground factual reports directly in `evidence_references`, `triggered_rule_ids`, `rejected_actions`, and `risk_assessment`.
3. **What-If Analysis**: Compare alternative `ProposedAction` payloads side-by-side against the frozen receipt and policy snapshot without mutating live state.
