# Day 5 / Day 6 Handover

## Day 5 — AI gateway foundation
Added `apps/ai_gateway/`:
- `schemas.py`: strict response gate for known block IDs, allowed roles, exact keys, unique IDs, confidence range, and required ID coverage.
- `classify.py`: conservative heuristic fallback; optional HTTPS OpenAI-compatible provider; redaction; budget reservation; circuit breaker; low-confidence/disagreement review; metadata-only failure logging.
- `policy.py`: explicit tenant consent/mode checks and process-local budget/breaker primitives.
- `copilot.py`: strict profile-schema validation and forced `tbd`/disabled state for all AI-proposed rules.
- `tests/unit/test_ai_gateway.py`: synthetic-only tests.

AI gateway is not wired into the job pipeline. No live provider call was made. The process-local budget and breaker are development primitives, not safe for multi-worker production accounting. Consent must be persisted and audited in PostgreSQL before tenant use. `EXAM_AI_ENDPOINT`, `EXAM_AI_API_KEY`, and `EXAM_AI_MODEL` are optional and should remain unset unless the integration has been reviewed.

## Day 6 — phone-photo reference review
The uploaded archive contained five JPEG phone photos. They are included in `reference_papers/phone_photos/` in this private ZIP for local visual reference. `.gitignore` excludes the photos from normal Git tracking. They must not be sent to AI providers or copied to tests, CI, logs, or public demos.

Added `docs/PHOTO_FORMAT_REVIEW_DAY6.md` with broad visual observations and a human approval checklist. These observations are not formatting rules. The only currently confirmed rule remains Calibri 12 for body and table scope.

## Verification status
- `python -m pytest tests/unit/test_ai_gateway.py tests/unit/test_job_state_machine.py -q` — **23 passed**.
- `python -m pytest tests/unit tests/security -q` — **118 passed**.
- `python -m pytest -q` — **118 passed, 13 errors**; all 13 setup errors are in PostgreSQL tenancy tests because `psycopg` is missing in this runtime. Database/RLS behavior is unverified.
- No live AI provider call was made. PostgreSQL/RLS integration and live provider behavior remain unverified. No production-readiness claim is made.

## Next
Use `docs/CONTINUATION_PROMPT_DAY7.md`. Priorities are persistent tenant consent/budgets, safe job pipeline integration, and PostgreSQL-backed integration tests.
