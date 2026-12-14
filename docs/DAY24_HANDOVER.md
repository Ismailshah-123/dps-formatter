# Day 24 handover — retry service decoupling and contract audit

## Changes

- Moved operator retry orchestration into `apps/api/app/jobs/recovery.py`; the API route now imports the application-layer service rather than a worker package.
- Added shared immutable profile resolution and the lifetime processing-attempt limit in `apps/api/app/jobs/profile_validation.py`. Both API recovery and the DOCX worker use the same profile validation and limit.
- Kept `apps/worker_docx/operator_recovery.py` as a compatibility shim only; no orchestration remains there.
- Updated retry route and operator-recovery tests to exercise the new service boundary.
- Reviewed job status/report serialization. The verifier's report model documents and emits only check metadata, counts, hashes, profile metadata, and fixed notes; it does not serialize extracted document text. The API continues to return that report, so any future report field must preserve this constraint.

## Verification

- `python -m compileall -q apps packages tests`: passed.
- `pytest -q -m 'not pg'`: **174 passed, 19 deselected**.
- Ruff is not installed in this environment; lint was not run.
- `psycopg`, `redis`, and Docker are unavailable; no live PostgreSQL, Redis, Docker, migration-apply, or concurrency tests were run.
- Offline Alembic SQL generation is attempted separately and recorded in `migrations-through-0008.sql` if successful.

## Security and correctness notes

- The retry route has `require_mfa` and `require_csrf` dependencies and then checks owner/admin roles. Direct unit tests of the route function do not execute FastAPI dependency resolution; they verify only the handler's explicit role and error mapping. A real ASGI integration test with overridden principals is still required to prove dependency wiring and cookie/header behavior.
- `tenant_session` plus row lock is exercised with fake sessions in unit tests only. PostgreSQL RLS and concurrent retry/worker races remain unverified.
- The job status report remains constrained to verifier metadata. Do not add document text, snippets, extracted questions, or uploaded filenames to report/audit payloads.
- Frontend authentication, MFA, upload, polling, and download are still not implemented end to end.
- No claim of production readiness or complete content-preservation proof is made.
