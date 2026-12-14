# Day 12 handover — trusted job-processing adapter

## Added
- `apps/worker_docx/process_job.py`: tenant-scoped trusted processing adapter that loads the job under RLS, pins to an active profile version (or the only confirmed Calibri 12 body/table baseline), checks the source SHA-256, calls the deterministic DOCX engine, and stores output only when the independent verifier returns `ready`.
- Failed profile resolution and source-integrity errors fail closed with content-free reason codes.
- Output is encrypted at rest and has a stored SHA-256 for the authenticated download route.
- Worker image now includes the API DB/session/model modules and SQLAlchemy/PostgreSQL/cryptography dependencies required by this adapter.
- Unit tests cover baseline-rule restriction, missing active profile rejection, and stable profile hashing.

## Validation
- `python -m compileall -q apps packages tests`: passed.
- `python -m pytest tests/unit tests/security -q`: 136 passed.
- `python -m pytest -q`: 136 passed, 19 errors during PostgreSQL test fixture setup because `psycopg` is not installed in the current runtime. These are not passing DB tests; install project dependencies and run PostgreSQL integration tests against a real PostgreSQL service.

## Remaining blockers
- This adapter is callable but is **not yet connected to a durable Redis queue consumer**; the worker container entrypoint still runs the one-shot sandbox runner.
- Full pipeline state changes, retry semantics, and output persistence need live PostgreSQL integration tests.
- The local encrypted storage adapter is development-only; production must use private object storage with KMS-managed keys.
- `process_job` should be wrapped by a queue consumer with atomic claim/lease, retry/backoff, dead-letter handling, and duplicate-delivery protection before production use.
- End-to-end upload → queue → worker → verify → download is not yet verified.

## Security contract
No document text is written to logs, database reports, audit metadata, or AI prompts. Output is persisted only when the independent verifier reports `ready`. The system must not claim perfect preservation; only say “automated content checks passed” after a ready verifier report.
