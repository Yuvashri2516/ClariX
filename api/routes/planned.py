"""Stage 3+ planned API routes (intentionally NOT registered in Stage 2).

Documented here so no fake operational endpoints are ever exposed:

- POST /api/v1/actions/execute                  (LIVE external company execution — disabled)
- POST /api/v1/decisions/<decision_id>/replay   (Stage 3 Decision Replay innovation UI/API)
- GET  /api/v1/decisions/<decision_id>/report   (Stage 3 Explainable Decision Report API)
- POST /api/v1/simulations/what-if              (Stage 3 isolated What-If Analysis API)
"""
