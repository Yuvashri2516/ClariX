# ClariX Context Reliability — Placement & Learning Guide

**Module:** `clarix/intelligence/context_reliability.py`<br>
**Author:** Yuvashri N (Team Astra)<br>

---

## 1. Core Concepts in Beginner-Friendly English

- **Why verified information can still be unsuitable:** A saved delivery address verified 6 months ago may be stale; a verified multi-item order (`laptop|mouse`) does not tell us *which* item the customer wants refunded.
- **Data freshness:** Different fields expire at different speeds—order IDs are permanent (`365` days), delivery addresses can change (`30` days), and payment/refund status changes rapidly (`7` days).
- **Context relevance:** Delivery address is relevant for a `replacement`, not for a `refund`.
- **Rule-based systems:** Deterministic `if/else` and set-based policies that guarantee safety (e.g., never reusing unauthorized or conflicting records) without black-box guessing.
- **Experimental control groups:** Comparing System A (no CRM), System B (basic CRM), and System C (CRM + reliability) on the *exact same* 60 scenarios isolates the effect of reliability checks.
- **Baseline comparison:** Always evaluate the baseline (`A`) and proposed (`C`) using the *same* ground-truth labels and metrics—never hardcode baseline accuracy.
- **Ablation studies:** Turning off one component at a time (e.g., `No_Freshness`, `No_Contradictions`) in isolated experiments proves which module prevents which errors.
- **Data leakage:** Allowing ground-truth labels, agent proposals, or challenge-set tuning to leak into model training.
- **Confidence calibration:** Avoiding arbitrary numerical reliability weights presented as probabilities; ClariX uses explicit auditable rules (`REUSE`, `CLARIFY`, `REVIEW`, `UNAVAILABLE`).
- **False positives and false negatives:**
  - *False Positive (Unsafe Reuse):* Reusing stale/unverified CRM data as if valid.
  - *False Negative (False Block / Unnecessary Escalation):* Blocking or escalating a valid request unnecessarily.
- **Cohen's Kappa ($\kappa$):** Measures inter-annotator agreement corrected for random chance: $\kappa = \frac{p_o - p_e}{1 - p_e}$.
- **Accuracy vs. operational efficiency:** Reducing questions (`72` → `31`) only helps if decision accuracy and safety (`0` unsafe reuses) remain high.
- **Time and space complexity:** Checking ~5 fields per turn with `dict`/`set` lookups is $O(1)$ time and $O(1)$ per-turn memory.
- **Statistical uncertainty:** 60 synthetic scenarios show directional behavior, not production guarantees; always report sample sizes ($N=60$) and denominators.

---

## 2. Fifteen Placement Interview Questions & Answers

1. **Q: Why shouldn't all CRM fields share a 90-day expiration?**<br>
   **A:** An `order_id` never expires, while a `delivery_preference` can change in weeks and `payment_status` can change in minutes.
2. **Q: Why never let a numerical reliability score override authorization or identity?**<br>
   **A:** Security and privacy gates are hard invariants; high freshness never justifies leaking another customer's data.
3. **Q: What does an ablation study prove?**<br>
   **A:** It quantifies how much each individual component (freshness, contradiction detection, duplicate detection) contributes to overall accuracy and safety.
4. **Q: Why did System B (`Existing CRM`) fail on `stale_delivery_address`?**<br>
   **A:** System B used a uniform 90-day threshold, whereas the 45-day-old address exceeded the 30-day delivery freshness policy.
5. **Q: How did you make the 3-system benchmark fair?**<br>
   **A:** All 3 systems ran on the exact same 60 JSONL scenarios, evaluated against the same pre-defined `expected_decision` and `expected_missing_fields`.
6. **Q: What is the difference between `CLARIFY` and `REVIEW` in `context_reliability.py`?**<br>
   **A:** `CLARIFY` asks the customer for missing/stale/ambiguous details; `REVIEW` escalates hard conflicts (payment pending, ineligible, product mismatch, repeated unanswered questions).
7. **Q: How do you handle `multiple_active_orders=true`?**<br>
   **A:** `assess_field_reliability` returns `CLARIFY` (`MULTIPLE_ACTIVE_ORDERS`) instead of guessing an order ID.
8. **Q: What happens when CRM service is unavailable (`503`/timeout)?**<br>
   **A:** `assess_field_reliability` returns `UNAVAILABLE`, and the system gracefully falls back to asking the customer (`CLARIFY`).
9. **Q: Why is `confirmation` never reused from CRM?**<br>
   **A:** Stored preferences are not transactional consent; financial actions require explicit customer confirmation.
10. **Q: What is Cohen's Kappa and why is it better than raw % agreement?**<br>
    **A:** Raw agreement ignores chance agreement; Kappa adjusts for how often two annotators would agree by pure luck.
11. **Q: What is `trace_memory` (`tracemalloc`) measuring?**<br>
    **A:** Peak Python heap memory allocated during the benchmark run in kilobytes.
12. **Q: Why report Median and P95 latency alongside Mean?**<br>
    **A:** Mean can be skewed by outliers; Median shows typical latency and P95 shows worst-case tail latency.
13. **Q: Why keep `crm_challenge_cases.jsonl` out of training?**<br>
    **A:** Training on evaluation cases causes data leakage and invalidates generalization claims.
14. **Q: How does `clarify_with_reliability` handle repeated identical questions?**<br>
    **A:** If the generated question was already asked in `prior_questions`, it blocks the loop and escalates to `REVIEW`.
15. **Q: Why not claim real-world employee time savings from this benchmark?**<br>
    **A:** These are controlled synthetic simulations; real handling-time savings require live human-agent trials.
