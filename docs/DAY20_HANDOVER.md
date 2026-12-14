# Day 20 handover — leases and stale-worker fencing

## Implemented

- Migration `0007_job_processing_leases` adds `processing_lease_owner`, `processing_lease_expires_at`, `processing_attempts`, a nonnegative-attempt constraint, and `ix_jobs_expired_processing_leases`.
- `process_job` claims only `uploaded` jobs under tenant-scoped `SELECT ... FOR UPDATE`, assigns a unique invocation owner and 30-minute expiry, and increments attempts with a maximum of three.
- Duplicate deliveries for already claimed jobs are skipped. Before output persistence/final completion, the worker verifies its lease owner and that the lease has not expired.
- `apps/worker_docx/leases.py` recovers expired leases per explicitly configured tenant, locks rows with `SKIP LOCKED`, and marks stale jobs failed with `STALE_LEASE_EXPIRED`. It does not automatically retry because crash-time object cleanup is not atomic with the database.
- Worker runs lease recovery alongside outbox relay for each allowlisted tenant.
- Unit tests assert tenant scoping, skip-locked SQL generation, clearing of lease fields, and fail-closed recovery.

## Verification

- 153 passed, 19 PostgreSQL-marked tests deselected in the non-live test suite.
- Python compileall passed.
- Alembic offline SQL generated successfully through `0007`.
- Live PostgreSQL, Redis and Docker are unavailable here; migration application, RLS enforcement, concurrent workers, Redis downtime recovery and complete upload-to-download flow are unverified.

## Known limits

- 30-minute fixed lease; no heartbeat.
- No automatic retry for stale jobs; orphaned output reconciliation needs a safe tenant-scoped cleanup path.
- API/frontend integration and Groq provider wiring remain outstanding. AI remains off by default and must never edit DOCX.
- Only Calibri 12 for body and tables is approved. Equations, images, spacing and other layout rules remain TBD pending centre approval.
