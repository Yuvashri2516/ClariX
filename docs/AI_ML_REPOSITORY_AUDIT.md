# AI/ML repository audit

Branch at audit: `feature/ai-ml-yuvashri`. Tracked base contains package skeletons; most substantive AI/ML artifacts are currently untracked. No teammate modules were edited.

## Architecture and file classes

- AI/ML source: `clarix/intelligence/crm_clarification.py`, `context_reliability.py` (rule-based intent and field verification).
- Training/data utilities: `training/scripts/validate_pilot_dataset.py`; no model training executed.
- Evaluation: `evaluation/reports/run_*` scripts, result CSVs, baseline/audit/error reports.
- Tests: `tests/ml/test_crm_clarification.py`, `test_context_reliability.py`.
- Synthetic data: `datasets/synthetic/crm_context.csv`, `crm_challenge_cases.jsonl`.
- Human templates: pilot workbook (12 AI draft rows, 168 pending), human collection workbook(s). Do not treat AI drafts as human data.
- Docs: data dictionary, annotation policy, collection guides, learning docs, Phase 3.4/3.5 progress.
- Generated: reports and charts under evaluation; logs under `evaluation/logs/phase_3_5a`.
- Temporary/local: `.venv`, `.env` (never stage), caches, backup snapshots. `backups/` has prior snapshots and should remain local.

## Dependencies and reproducibility

Installed environment passes `pip check`; runtime uses Python 3.11.9 and pytest. Evaluation imports NumPy, Matplotlib, Seaborn, and openpyxl. A tracked dependency manifest is absent, so the environment is not reproducible from repository metadata. Benchmark root is now derived from `__file__`, but synthetic metrics have heuristic denominators and timings under tracemalloc. Add pinned requirements only after inventorying imports and agreeing on supported version policy.

## Technical debt and tracking

Challenge labels may share development history with rules; no blind test set. Result schemas omit reused field names and agent proposals. Existing expected label P17B needs adjudication. Untracked source/data/docs/results mean a fresh clone lacks current functionality. `.gitignore` already covers caches and common model binaries, but explicitly add `.env`, `.venv/`, `backups/`, and `evaluation/logs/` if not covered; never add credentials.

Recommended future review/staging commands (not executed):

```powershell
git add clarix/intelligence/context_reliability.py clarix/intelligence/crm_clarification.py tests/ml/
git add training/scripts/validate_pilot_dataset.py datasets/synthetic/
git add docs/AI_ML_REPOSITORY_AUDIT.md docs/PHASE_3_5_PROGRESS.md evaluation/reports/
```
Review generated datasets, pilot workbook, charts, and logs separately before staging. Do not stage `.env`, backups, or local environment files.
