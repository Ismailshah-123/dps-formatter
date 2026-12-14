# Day 14–16 sprint handover — queue reliability checkpoint

## Implemented in this checkpoint
- Added bounded delivery handling to the Redis Streams consumer. Transient exceptions leave messages pending for redelivery; messages reaching the configured delivery threshold are written to a separate dead-letter stream and acknowledged.
- Added `XAUTOCLAIM` recovery for entries left pending by a dead worker, using a configurable idle threshold.
- Dead-letter records copy only bounded tenant/job identifiers, source message ID and an error type/reason code. Arbitrary queue fields are not copied; document content is never logged.
- Moved the `redis` import inside the worker entrypoint so unit tests can import and exercise message policy without the Redis client installed.
- Added synthetic unit tests for terminal acknowledgement, transient retry, bounded dead-lettering and malformed queue messages.

## Validation performed
- `python -m compileall -q apps packages tests` — passed.
- `python -m pytest tests/unit tests/security -q` — **140 passed**.
- `python -m pytest -q` — **140 passed, 19 errors** during PostgreSQL test fixture setup because this runtime does not have `psycopg` installed. These are not passing integration tests.
- Docker and `psql` are unavailable in this runtime, so migrations, PostgreSQL RLS/tenant tests, Redis integration and Docker Compose builds were not run.
- ZIP integrity check passed when packaging this checkpoint.

## Important limitations / next gates
- `XAUTOCLAIM` availability depends on Redis 6.2+; production should pin Redis 7 and monitor recovery.
- The outbox relay is still not a fully supervised tenant-discovery service. Fast-path upload dispatch exists; pending rows need a scheduled relay/reconciliation service that can safely enumerate tenant IDs without bypassing RLS or introducing a broad application DB role.
- The current `process_job` state changes and output persistence need a real PostgreSQL/Redis end-to-end test, plus stronger claim/lease semantics before multiple workers are trusted.
- API and worker local encrypted storage paths are not shared in Compose; use a shared private object-store adapter or a carefully scoped shared volume before relying on upload-to-worker processing.
- Profile selection/pinning at upload remains incomplete: the default baseline is used when `profile_version_id` is null. Do not assume an active centre profile is automatically selected.
- The only approved baseline rule remains Calibri 12 for body and tables. AI remains advisory; the deterministic formatter and independent verifier own all DOCX writes.
- Not production-ready. No confidential sample paper was used in tests or sent to AI.
