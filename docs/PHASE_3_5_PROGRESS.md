# Phase 3.5A progress

Updated 2026-12-27. Repository branch verified as `feature/ai-ml-yuvashri`.

## Completed
- Preserved prior verified backup `backups/phase3_5a_20261227_162204` (63/63 SHA-256 verified); no backup overwrite.
- Saved test and benchmark logs in `evaluation/logs/phase_3_5a/`.
- Original ML tests: 25 passed. After correction: 27 passed, 0 failed/errors/skipped (JUnit verified).
- Reproduced original pipeline counts from results CSV: A 36/60, B 54/60, C 57/60.
- Traced C errors P12B, P16B, P17B. Fixed unavailable/unauthorized required-field omission with two regression tests. Revised counts A 36/60, B 54/60, C 59/60.
- P17B is preserved and flagged for independent label adjudication; no expected labels changed.
- Created error analysis CSV/Markdown, baseline audit, repository audit, before/after CSV/report, and learning guide.
- Pilot validation still reports 12 annotated, 168 pending, zero validation errors, zero review warnings.

## Limitations / remaining
- Benchmark is a synthetic development set and not unseen evaluation. Label independence is unproven.
- Pipeline A/B failures require detailed review; reused field names and agent proposals are absent from result schema.
- Several metrics (false MATCH/BLOCK, unnecessary REVIEW) are unsupported and reported N/A.
- P17B expected label conflicts with explicit home-vs-office statement; requires human adjudication.
- Baseline and CRM pipelines receive different context availability by design; not equal-feature input.
- Timing/memory protocol and heuristic field metrics remain exploratory.
- Phase 3.5A complete; do not proceed to Phase 3.5B without a separate instruction.


## Phase 3.5B classification evaluator implementation

- Added reusable `evaluation/classification_evaluator.py` with schema validation, missing/duplicate checks, shared-label metrics, confusion matrices, and subgroup metrics.
- Added module runner `evaluation/reports/run_classification_evaluation.py`; outputs include primary all-60 metrics and secondary P17B-excluded sensitivity results.
- Added classification metric CSVs, per-class and subgroup CSVs, Markdown report, 3 confusion CSVs, and 10 PNG/SVG charts.
- Added 12 focused evaluator tests. Final ML suite: 39 passed, 0 failed/errors/skipped (JUnit in `evaluation/logs/phase_3_5b/pytest.xml`).
- Primary synthetic development-set scores: A accuracy .6000 / macro F1 .6209; B .9000 / .9310; C .9833 / .9895. P17B original expected label remains included; sensitivity is separately reported.
- Limitations: synthetic development-set only; label-set explicitly fixed to the five observed decisions; zero-division metrics are reported as 0; no action-level cost matrix; subgroup sample sizes are small.
