# ClariX Human Data Collection Guide

**Project:** ClariX – Adaptive Multilingual Intent Verification<br>
**Author:** Yuvashri N (Team Astra)<br>

---

## 1. Purpose & Privacy Rules
- Collect **100% fictional** customer support dialogues from fluent **English, Tamil, and Tanglish** contributors.
- **No Personal Information (PII):** Never include real names, phone numbers, emails, addresses, or real order IDs. Use invented order numbers (e.g., `4102`) and generic destinations (`home`, `office`).
- **Anonymous Writer IDs:** Assign each contributor an anonymous ID (e.g., `W01`, `W02`, `W03`)—never store contributor names in the dataset.

---

## 2. Language-Specific Instructions
- **English:** Write natural e-commerce support messages (direct requests, polite questions, explicit rejections, intent reversals).
- **Tamil:** Write natural Tamil script (`தமிழ்`) without translating word-for-word from English templates.
- **Tanglish:** Write conversational Tamil in Latin letters with natural English code-mixing (including realistic spelling variants like `venam`, `vendam`, `vendaam`).

---

## 3. Scenario Prompts for Contributors
1. **Direct Request:** Ask for a refund or replacement for a damaged/wrong item.
2. **Explicit Rejection:** Clearly decline one option (`refund` or `replacement`) and ask for the other.
3. **Change of Mind:** Start with one request, then reverse it in the final turn.
4. **Missing Detail:** Omit order number, item name, dress size, or delivery address.
5. **Policy/Status Enquiry:** Ask about refund timing or order status without requesting a new transaction.
6. **Ambiguous/Conflict:** Ask undecided questions (`"Refund or replacement?"`) or give conflicting instructions.

---

## 4. Independent Annotation, Disagreement Resolution & Cohen's Kappa
1. **Blind Second Annotation:** Have two fluent annotators label the same batch independently in separate copies of the template.
2. **Inter-Annotator Agreement (Cohen's Kappa):**
   $$\kappa = \frac{p_o - p_e}{1 - p_e}$$
   where $p_o$ is observed agreement and $p_e$ is chance agreement. Target $\kappa \ge 0.80$ before freezing ground truth.
3. **Disagreement Resolution:** Mark conflicting rows as `Disputed`, discuss against `ANNOTATION_POLICY.md`, and record the final consensus as `Resolved` → `Reviewed`.

---

## 5. Leakage-Free Splits
- Assign every translation or close paraphrase of a scenario the same **`Family ID`**.
- Keep all rows sharing a `Family ID` together inside **Train**, **Validation**, or **Test**—never split a family across sets.
- Never feed `Agent proposal` or `annotation_notes` into customer-intent classifier training inputs.
