# ClariX CRM-Aware Clarification — Student & Placement Guide

**Module:** `clarix/intelligence/crm_clarification.py`<br>
**Author:** Yuvashri N (Team Astra)<br>

---

## 1. Core Concepts Explained Simply

1. **What is CRM?**<br>
   CRM (*Customer Relationship Management*) is the system where a company stores customer orders, products, delivery addresses, payment status, and eligibility rules.
2. **How CRM context improves customer service:**<br>
   Instead of forcing a customer to repeat their order ID or address when the CRM already has verified, recent records, the system reuses those facts and asks **only** for what is genuinely missing or needs confirmation.
3. **Python dictionaries and hash maps:**<br>
   A Python `dict` is a hash map with $O(1)$ average-time lookup by key—for example:
   ```python
   crm_store = {'CASE001': {'order_id': '2051', 'product': 'headphones'}}
   record = crm_store.get('CASE001')  # O(1) lookup
   ```
4. **Python sets:**<br>
   A `set` stores unique items with $O(1)$ membership testing (`'order_id' in available`).
5. **Union, intersection, and difference:**<br>
   ClariX computes missing fields using set operations:
   ```python
   available = set(customer_fields) | set(reused_crm_fields)   # Union (|)
   missing = [f for f in required if f not in available]     # Difference (-)
   overlap = set(customer_fields) & set(reused_crm_fields)     # Intersection (&)
   ```
6. **Time complexity:**<br>
   Looking up a case in `crm_store` and computing set differences across ~5 required fields takes $O(1)$ constant time per turn.
7. **Context retrieval:**<br>
   `retrieve_crm_context()` fetches the matching `case_id` record while enforcing authorization (`authorized=True`) and raising an error if `case_id` mismatches (preventing cross-customer leakage).
8. **Data freshness:**<br>
   Old CRM records (e.g., >90 days old in `information_timestamp`) may be stale; `evaluate_crm_freshness_and_validity()` rejects outdated fields so the bot asks the customer instead of using stale data.
9. **Entity resolution:**<br>
   Mapping multilingual mentions (`மடிக்கணினி`, `laptop`) to canonical keys (`laptop`), and refusing to guess when an order has multiple items (`laptop|mouse`).
10. **Data validation:**<br>
    Checking `information_verified == 'true'`, type/domain rules, and conflict detection before reusing any CRM field.
11. **Business rule engines:**<br>
    Deterministic rules (`ACTION_REQUIREMENTS`, `already_refunded`, `ineligible`) guarantee policy safety that statistical ML models alone cannot enforce.
12. **Why unnecessary questions increase workload:**<br>
    Re-asking for order ID or address lengthens conversations, increases customer drop-off, and forces human agents to read longer transcripts.
13. **How to benchmark computational efficiency:**<br>
    Use `time.perf_counter()` after warm-up on identical paired scenarios, comparing conventional vs. CRM-aware pipelines on question counts, redundant questions, and latency.
14. **How this module contributes to ClariX research:**<br>
    It combines multilingual NLP extraction with freshness-aware CRM verification, proving in controlled simulations that redundant questions drop from 35 to 0 without unsafe auto-authorization.

---

## 2. Fifteen Placement Interview Questions & Answers

1. **Q: How does `Missing = Required - (Customer ∪ CRM)` work?**<br>
   **A:** It takes the union of verified customer fields and verified fresh CRM fields, then subtracts them from the action's required schema fields.
2. **Q: Why can't we reuse unverified or outdated CRM fields?**<br>
   **A:** Unverified or stale records can ship replacements to old addresses or refund wrong items; ClariX excludes them so the customer is asked directly.
3. **Q: What happens if the customer says `home` while CRM says `office`?**<br>
   **A:** ClariX never silently overrides the customer's explicit instruction with an older CRM record; it records the conflict and respects/verifies the customer's choice.
4. **Q: Why is `confirmation` still required even when CRM has all order details?**<br>
   **A:** Stored CRM preferences are not customer consent for a financial transaction; confirmation must come explicitly from the customer.
5. **Q: How do you handle multi-item orders like `laptop|mouse`?**<br>
   **A:** `order_id` can be reused, but `product` is marked ambiguous so the customer is asked which item they mean.
6. **Q: How do you prevent cross-customer context leakage?**<br>
   **A:** `retrieve_crm_context()` checks `case_id == rec['case_id']` and raises a `ValueError` on any mismatch.
7. **Q: What is the time complexity of `dict` and `set` lookups in Python?**<br>
   **A:** $O(1)$ average case via hash tables, $O(n)$ worst case.
8. **Q: Why separate clarification from transaction authorization?**<br>
   **A:** NLP/clarification gathers structured intent safely; actual financial execution requires separate authentication, fraud, and company policy checks.
9. **Q: Why did you create 30 *paired* scenarios in the benchmark?**<br>
   **A:** Holding the customer message constant while varying only the CRM context isolates the exact effect of CRM context quality (verified vs. outdated vs. multi-item).
10. **Q: Why must expected answers in a benchmark be authored independently?**<br>
    **A:** Deriving expected answers from the code being tested creates circular validation and hides bugs—which is how our independent labels caught the `'ineligible'` string bug!
11. **Q: What happens when a customer asks `"Has my refund been processed?"`?**<br>
    **A:** It is classified as `ENQUIRY`, avoiding transactional clarification and preventing false `refund` action proposals.
12. **Q: Why use `time.perf_counter()` instead of `datetime.now()` for latency?**<br>
    **A:** `perf_counter()` is monotonic and high-resolution, avoiding clock-drift or wall-clock jump artifacts.
13. **Q: How does `crm_clarification.py` handle missing dress size?**<br>
    **A:** When `size`/`variant` is mentioned without a target size value, `requested_variant` is dynamically added to `required_fields`, triggering `CLARIFY`.
14. **Q: What is the difference between a validation error and a human-review warning?**<br>
    **A:** An error is an objective rule violation (e.g., `MATCH` with missing fields); a warning flags edge cases needing human linguistic judgment.
15. **Q: What are the limitations of this simulated CRM framework?**<br>
    **A:** It uses 20 synthetic CRM rows and 30 paired synthetic scenarios; real production impact requires live CRM APIs and human-agent A/B trials.
