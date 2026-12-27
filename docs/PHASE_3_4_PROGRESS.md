# Phase 3.4 progress

Updated: 2026-12-27

## Completed or detected

- Inspected repository branch/status and Phase 3.4 artifacts. Branch is `feature/ai-ml-yuvashri`; tracked diff was clean at takeover. Extensive prior work exists as untracked files and was preserved.
- Confirmed synthetic challenge set has 60 context records (30 pair IDs × A/B), existing CRM CSV, pilot workbook, reliability module, tests, docs, reports, and seven PNG charts.
- Created timestamped backup before editing experiment scripts/reports under `backups/phase3_4_20261227_20261227_152836/`.
- `pip check`: passed.
- `pytest tests/ml -v`: 25 passed.
- Pilot validator: 180 planned, 12 annotated, 168 pending, 0 validation errors, 0 review warnings.
- Re-ran baseline after fixing the hardcoded conventional score and permissive missing-field check: conventional 72 questions/35 heuristic redundant flags, 21/30 decision matches and 9/30 exact missing-list matches; CRM-aware 31 questions/38 reused fields and 30/30 exact matches. Labels may have been tuned against these cases.
- Re-ran the 180-row benchmark and ablation. Current script results are preserved in raw CSVs and summarized in reports.
- Corrected the newer benchmark's project root to derive from `__file__` and added `evaluation` package markers for module execution.
- Created ablation interpretation document.
- Created requested four-sheet workbook at `datasets/annotated/ClariX_Human_Collection_Template.xlsx`; preserved the older one-sheet workbook.
- Regenerated seven research charts at 300 DPI and added seven SVG counterparts.

## Material audit limitations

- Benchmark labels in JSONL are declared before this run, but provenance/history cannot establish independent authorship; prior tuning against challenge cases is plausible.
- Both systems receive the same message, but system A intentionally gets no CRM, while B/C get context; this is a treatment comparison, not identical feature input.
- Legacy baseline is 15 message templates × two contexts, not 30 independently authored message pairs.
- The 60 newer rows represent 30 message pairs × 2 CRM contexts; language/family coverage and independent scenario authoring are not demonstrated.
- Question totals and “necessary” counts do not share a sound per-row field-level denominator. Redundant-question counts are produced by an external heuristic and conflict with actual engine output. Do not use these as reliable workload estimates.
- `_is_incorrect_reuse` has incomplete hardcoded freshness/source criteria. It does not independently validate all field-level outcomes.
- Reported accuracy is deterministic rule-system agreement with synthetic labels, with no uncertainty estimate. It is not a credible estimate of real customer intent performance.
- Existing benchmark timing measures repeated calls while `tracemalloc` runs; initialization is not separately reported. Memory is Python allocation peak. Sub-ms values are machine/runtime specific.
- Ablation results are preliminary; duplicate ablation toggles a simplistic exact question string check, not semantic duplicate detection.
- The requested workbook path now contains a blank-input template with scenario prompts only on Instructions; no customer messages or expected labels are prefilled. The prior one-sheet workbook remains preserved.

## Remaining

- Improve benchmark metric definitions and isolate timing/memory, before treating results as quantitative claims.
- Add the missing requested workbook at the requested path only after inspecting and preserving the existing workbook.
- Expand the tests to the full requested boundary list; current 25 are meaningful but do not cover every named case.
- Audit documentation and `.gitignore` in detail.
- Metric definitions and controlled timing/memory methodology remain unsuitable for firm operational claims.
