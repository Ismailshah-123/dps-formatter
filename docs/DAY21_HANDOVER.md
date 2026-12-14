# Day 21 handover — orphan output reconciliation and audited retries

## Implemented

- Added `jobs.processing_output_key` and migration `0008`. The worker reserves a tenant/job/attempt-specific output key in the database before writing output bytes.
- Added `store_encrypted_at_key` / `put_at_key` to the local encrypted storage adapter. Reserved writes are exclusive (never overwrite an existing key), tenant-bound, AES-GCM encrypted, and atomic within the local filesystem.
- The worker writes verified output to its reserved key. On successful completion, the key is promoted to `output_key` and the reservation is cleared. Failed cleanup leaves the reserved key recorded for safe operator reconciliation.
- Stale-lease recovery keeps the reserved output pointer and does not delete or retry automatically.
- Added administrator-only `POST /api/v1/jobs/{job_id}/retry`, requiring an authenticated MFA principal and CSRF validation. It validates the source SHA-256 and pinned profile hash, deletes only the exact reserved output object, preserves the lifetime attempt count, caps attempts at three, resets the job, writes a transactional outbox event, and appends a content-free audit event.
- Frontend route scan found no API fetch/client integration in `apps/web/app`; frontend/backend integration is still outstanding rather than simulated.

## Verification

- `pytest -q -m 'not pg'`: 154 passed, 19 PostgreSQL-marked tests deselected.
- `python -m compileall -q apps packages tests`: passed.
- Reserved storage tests cover round-trip encryption, exclusive no-overwrite, and tenant-bound key validation.
- PostgreSQL migration `0008` has not been applied to a live database. Docker/Redis/PostgreSQL integration and full upload-to-authorized-download flow remain unverified.

## Remaining limitations

- No lease heartbeat; 30-minute lease can expire on long processing tasks.
- A storage delete failure deliberately blocks operator retry and leaves the reserved key recorded.
- Reconciliation is explicit per job/key; no bulk object-store listing is used.
- Local encrypted storage is development/demo only; production requires private object storage and managed encryption keys.
- Groq remains disabled by default and cannot edit documents. Only Calibri 12 body/table scope is approved.

## Day 22 addendum — retry guardrail tests

- Added synthetic unit tests for operator retry rejection when the job is not failed, source is missing, source SHA-256 mismatches, profile validation fails, cleanup fails, or the lifetime attempt cap is reached.
- Added a success-path test asserting state reset, preserved lifetime attempt count, a transactional `QueueOutbox` object, and content-free audit metadata.
- Strengthened stale-lease recovery coverage to assert the reserved output key survives recovery for explicit reconciliation.
- Frontend/API integration remains deliberately incomplete: the existing login page is a disabled placeholder, while owner/admin access requires cookie sessions, CSRF headers on mutations, and mandatory TOTP MFA enrollment. A partial upload UI without those flows would not be a safe working integration.
