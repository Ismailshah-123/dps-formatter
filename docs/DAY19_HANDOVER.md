# Day 19 handover — supervised outbox retry

## Implemented in this checkpoint

- Added migration `0006_outbox_retry_schedule` for `queue_outbox.next_attempt_at`, `last_error_code`, a pending-event lookup index, and a nonnegative attempts constraint.
- Added tenant-scoped retry scheduling to the Redis Streams outbox publisher. Redis failures persist only a bounded exception type, attempt count, and exponential retry time; message fields remain tenant/job UUIDs only.
- Added `EXAM_OUTBOX_TENANT_IDS` allowlist and periodic relay to the worker process. It does not scan all tenants or bypass RLS. If unset, relay is disabled and a warning is emitted.
- Added backoff/batch-limit unit tests.
- The API upload fast path remains; duplicates between fast path and relay are expected under at-least-once delivery.

## Verification performed

- `python -m pytest -q tests/unit tests/integration -m 'not pg' --disable-warnings --maxfail=3`: **145 passed**.
- `python -m compileall -q apps packages/docx_engine/src tests`: passed.
- `cd apps/api && python -m alembic -c alembic.ini upgrade head --sql`: generated SQL through migration `0006` successfully.
- Live PostgreSQL migration/RLS, Redis relay/restart, and Docker Compose runtime were not run in this environment. SQL generation is not equivalent to applying migrations.

## Required operator setup

Populate `EXAM_OUTBOX_TENANT_IDS` with tenant UUIDs from a trusted provisioning/admin workflow. This explicit allowlist avoids a cross-tenant database scan. For deployments with dynamic tenant onboarding, build a separately reviewed tenant-scoped relay scheduling mechanism rather than granting the worker `BYPASSRLS`.

## Still open

- Atomic job lease/heartbeat and stale-lease recovery after worker crash.
- Real PostgreSQL concurrency tests for duplicate deliveries and terminal-state idempotency.
- End-to-end synthetic DOCX upload -> queue -> worker -> verifier -> authorized download test against PostgreSQL, Redis, and Docker.
- Production object storage/KMS, retention/deletion lifecycle, auth onboarding/MFA flows, rate limiting, deployment/security scans, and penetration testing.
- Groq provider integration remains OFF and not wired to the worker. If added, it may classify blocks/suggest rules only, must not edit DOCX, and must not receive confidential content without explicit centre authorization.

## Content preservation contract

The deterministic formatter and independent verifier remain the only components allowed to write/approve DOCX output. Only Calibri 12 for body/table scope is confirmed. Equation, image, spacing, header/footer, and pagination rules require explicit centre approval. Use synthetic fixtures only.
