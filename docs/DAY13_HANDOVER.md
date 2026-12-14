# Day 13 handover — queue dispatch foundation

## Implemented
- Migration `0005_queue_outbox` creates a tenant-RLS-protected transactional outbox.
- Upload creates the job and its outbox row in the same transaction.
- After commit, the upload route attempts to publish only `tenant_id` and `job_id` to Redis Streams. Redis failure does not delete the accepted job; response indicates `pending_dispatch`.
- Added `apps/worker_docx/queueing.py` and `apps/worker_docx/consumer.py`; worker image now starts the consumer group loop.
- Added `redis` dependency.

## Validation
- `python -m compileall -q apps packages tests`: passed.
- `python -m pytest tests/unit tests/security -q`: 136 passed.
- `python -m pytest -q`: 136 passed, 19 errors while setting up PostgreSQL tests because `psycopg` is absent. These are not passing integration tests.
- Docker availability was not established in this run; compose/build and live DB tests remain unverified.

## Critical remaining gaps
- A continuously supervised outbox relay/reconciliation loop for `pending_dispatch` rows is not yet wired. `publish_tenant_outbox()` is tenant-scoped helper only.
- Redis pending message reclaim, bounded retry/backoff and dead-letter handling need implementation.
- `process_job` currently assumes status `uploaded` and performs transitions in its own transaction; add durable lease/claim semantics before scaling multiple workers.
- Pin profile version at upload time and validate approved status/hash during processing.
- Run migration 0005 and all RLS/AI-controls tests against live PostgreSQL; then test upload → worker → verifier → authorized download using synthetic DOCX.
- Do not use confidential reference papers in CI, tests or AI prompts. Calibri 12 body/table is the only confirmed baseline rule.
