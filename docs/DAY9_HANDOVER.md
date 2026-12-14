# Day 9 handover — budget period correctness and database gate

## Implemented
- Normalized the timestamp used for budget reservations to UTC before choosing the monthly period. Previously an offset-aware timestamp near a month boundary could select the wrong period if its timezone was not UTC.
- Added explicit rejection of naive timestamps in the budget-period helper; implicit machine-local timezone behavior is unsafe for billing/usage boundaries.
- Added unit tests for UTC month-boundary normalization and naive-time rejection.
- Reviewed migration 0004 and added an explicit `USAGE, SELECT` grant on its newly created sequence for `exam_app`; grants on existing sequences do not cover future sequences.

## Verification
- `python -m compileall -q apps packages tests`: passed.
- `python -m pytest tests/unit tests/security -q`: 127 passed.
- `python -m pytest -q`: expected 127 passed and 19 skipped when run in this environment; PostgreSQL integration tests skip because `psycopg` is not installed.
- `alembic upgrade head --sql`: offline PostgreSQL migration SQL generation passed. This does not verify execution against a live server.
- ZIP integrity check: passed after packaging.

## Still blocked
- Run `scripts/pg_test_up.sh` on a machine with Docker and install dependencies from `pyproject.toml`, then run `python -m pytest tests/tenancy -q`.
- Confirm migration 0004 sequence permissions, RLS enforcement, append-only trigger behavior, and concurrent budget reservations against real PostgreSQL.
- Do not add AI settings HTTP endpoints until the complete route security stack (owner/admin authorization, MFA, CSRF, RLS and rate limiting) is implemented and tested.

## Safety contract unchanged
AI stays off by default and advisory only. No exam text or images are sent to an AI provider. The only approved formatting rule remains Calibri 12 for body/table scope; all other rules require centre approval.
