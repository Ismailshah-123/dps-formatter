# Day 7 handover

## Implemented

- Added migration `0003_tenant_ai_controls.py` for append-only tenant AI consent history and atomic monthly usage budgets.
- Added `TenantAIConsent` and `AIUsageBudget` SQLAlchemy models. Existing migration 0001 RLS table list was intentionally left unchanged so historical migrations do not reference tables that did not exist at revision 0001; migration 0003 applies RLS to its new tables explicitly.
- Added `app.db.ai_controls`: privileged consent recording, latest consent lookup, fail-closed permission assertion, and atomic PostgreSQL monthly token reservation.
- Added synthetic-only tests for role/consent validation and the PostgreSQL upsert guard.
- Fixed missing `os` import in the optional provider factory.

## Important boundaries

- These are database/service primitives, not a complete user-facing AI settings API. No endpoint was added because endpoint rate limiting, owner/admin authorization, CSRF, and tenant-RLS wiring must be reviewed as a unit.
- All functions must be called inside `tenant_session(engine, tenant_id)`. `record_ai_consent` expects the already-authenticated actor's roles; it is not a substitute for route authentication.
- Budget reserves estimated tokens before provider invocation. There is no refund path; conservative over-reservation is preferred to unmetered calls. Monthly limits must be configured consistently.
- Migration execution, RLS behavior, concurrent budget reservations, and DB-backed consent lifecycle remain unverified until PostgreSQL integration tests run.
- AI stays off by default. Do not send the user-supplied exam papers or photos to any provider.

## Validation

- `python -m compileall -q apps packages tests`: passed.
- `python -m pytest tests/unit tests/security -q`: 125 passed.
- `python -m pytest -q`: 125 passed, 13 setup errors because `psycopg` is missing in this runtime.

## Next task (Day 8)

Install the declared Python 3.12 dependencies in the project environment, provision PostgreSQL using `docker-compose.yml`, run migrations from a clean database, add DB integration tests for consent grant/revoke and budget race/limit cases, then wire a protected AI-settings API only after rate limiting and CSRF are implemented and tested. Do not call the service production-ready.
