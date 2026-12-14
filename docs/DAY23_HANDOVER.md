# Day 23 handover — worker lifecycle debugging

## Changes made

- Added `tests/unit/test_process_job_lifecycle.py` with synthetic DOCX and fake storage/session boundaries. It covers verified-ready output promotion, manual-review no-write behavior, exception cleanup, cleanup failure retaining the reserved key, source hash mismatch, replaced lease owner, expired lease, missing source, and invalid profile.
- Fixed a reservation-ordering bug in `apps/worker_docx/process_job.py`: `processing_output_key` is now reserved only after source/profile preflight succeeds, while still before any output bytes can be written. Missing source or invalid profile no longer leaves a stale output-cleanup pointer.
- Normalized retry API errors so `PROFILE_HASH_MISMATCH` and `APPROVED_PROFILE_UNAVAILABLE` return the stable public error code `PROFILE_INVALID`, without exposing profile-internal failure details.
- Regenerated offline Alembic SQL through migration `0008`.

## Verification

- `pytest -q -m 'not pg'`: **174 passed, 19 deselected**.
- `python -m compileall -q apps packages tests`: passed.
- Offline Alembic SQL generation from `apps/api`: passed through revision `0008`.

## Limits

- Worker lifecycle tests use fake DB/session and storage adapters. They are integration-style orchestration tests, not PostgreSQL/Redis integration tests.
- Live PostgreSQL, Redis, Docker, actual migration application, concurrency races, and complete upload-to-authorized-download remain unverified.
- The frontend remains an incomplete shell; authenticated upload/status/download is not implemented end to end.
- No lease heartbeat was added because atomic lease renewal and concurrent verification are not available in this environment.
- Groq remains off by default. No confidential exam content may be sent to hosted inference without explicit centre authorization.
- Only Calibri 12 for body/table scope is confirmed. Other rules remain unapproved.
