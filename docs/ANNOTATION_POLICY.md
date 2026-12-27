# ClariX Pilot Annotation Policy

**Project:** ClariX Multilingual Intent Verification<br>
**Owner:** Yuvashri N (Team Astra)<br>

---

## 1. Annotation Decision Rules

- **`MATCH`**: Use **only** when (1) `Requested action` is clear (`refund` or `replacement`), (2) all required fields (`product`, `order_id`, plus `delivery_preference` and `requested_variant` if applicable) are explicitly present, (3) `confirmation_status == confirmed`, and (4) `Agent proposal` agrees with all verified fields.
- **`BLOCK`**: Use when `Agent proposal` contradicts an explicitly `Rejected action` or proposes an action conflicting with `Requested action`.
- **`CLARIFY`**: Use when essential details are missing (e.g., missing delivery address, missing replacement dress size, or ambiguous order/item scope for a refund). Provide a single prioritized question in `Next question` in the customer's language. Never invent missing details.
- **`REVIEW`**: Use for unresolved conflicts (e.g., order ID changed mid-case, contradictory simultaneous instructions, or explicit escalation).
- **`ENQUIRY`**: Use for policy or status questions without a transactional instruction.

---

## 2. Linguistic & Edge-Case Rules

- **Negation Handling:** Capture both the rejected action (`Rejected action`) and active request (`Requested action`). Ensure `Evidence` quotes the verbatim negation/request phrase and set `negation_present = yes`.
- **Missing Information Handling:** Record explicit `unknown` in `product`, `order_id`, `quantity`, `amount`, `delivery_preference`, or `requested_variant` when not stated. List missing required fields in `missing_fields`.
- **Multiple Intent & Intent Change Handling:** Label the action still active after `Latest message`. Set `intent_changed = yes` when a customer reverses an earlier instruction (`Speech act = correction`), and invalidate prior confirmation (`confirmation_status = invalidated`).

---

## 3. Data Provenance, Leakage Prevention & Human Review

- **Provenance:** Label all AI-drafted rows with `Writer ID = AI_GENERATED` and `Review status = Draft`. Never label AI-generated rows as human-written or use them as an independent human benchmark.
- **Leakage Prevention:** Group translations and close paraphrases under the same `Family ID`, and keep all members of a `Family ID` in the same cross-validation fold/split. Exclude `Agent proposal`, `Expected response`, `missing_fields`, and `annotation_notes` from customer-message classifier inputs.
- **Human Review Procedure:** A second fluent English/Tamil/Tanglish annotator must independently review `Draft` rows in a separate copy, resolve disagreements (`Disputed` → `Resolved`), and promote verified rows to `Reviewed` only after passing `training/scripts/validate_pilot_dataset.py`.
