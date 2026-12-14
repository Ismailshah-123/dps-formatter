# Day 18 handover — storage boundary and API/worker path alignment

## Completed in this checkpoint
- Added `apps/api/app/storage/backend.py` with a small private-storage contract (`put`, `get`, `delete`) and an explicitly configured encrypted local adapter.
- Updated upload, verified download, and worker processing to use the same storage abstraction rather than importing local filesystem helpers directly.
- Changed Docker Compose so API and worker share the same named encrypted-storage volume at `/srv/private-storage`; both receive `EXAM_LOCAL_STORAGE_PATH=/srv/private-storage`. This fixes the prior API tmpfs vs worker filesystem path mismatch for local/demo Compose use.
- Added synthetic-only storage contract tests for tenant binding, deletion, and configured root consistency.

## Verification
- `python -m compileall -q apps packages tests`: passed.
- `python -m pytest tests/unit tests/security -q`: 145 passed.
- Docker Compose validation/runtime was not performed in this environment; Docker availability must be checked on the user's machine.
- PostgreSQL-backed integration tests are still not verified here; the previous checkpoint reported missing `psycopg` in its runtime. Do not treat database integration as passed.

## Important boundary
- This is a **development/demo storage adapter**, not production object storage. The named volume is shared encrypted local storage, not a KMS-backed multi-tenant object store. No public URL is used. Before production, replace/inject a private object-storage implementation with per-tenant envelope encryption, key rotation, lifecycle controls, and tested authorization.
- The shared volume is persistent; define and test retention/deletion before using real confidential exam papers.
- The queue consumer still needs supervised outbox reconciliation, atomic lease/stale recovery, and end-to-end integration tests. This checkpoint does not claim a complete processing pipeline or production readiness.
- Only confirmed document rule remains Calibri 12 for body and table scope. AI may classify/suggest only; deterministic formatter/verifier own all DOCX changes.
