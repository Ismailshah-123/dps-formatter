# Day 11 — secure storage and download boundary

## Implemented in this checkpoint

- Extracted encrypted local-development storage into `apps/api/app/storage/local_encrypted.py`.
- Added tenant-bound AES-GCM encryption/decryption, opaque relative object keys, path-traversal rejection, restrictive file permissions, atomic writes, and deletion helper.
- Added an authenticated `GET /api/v1/jobs/{job_id}/download` route. It returns output only when the job is `complete`, the report says `ready`, an output object key exists, and the decrypted bytes match the persisted SHA-256 digest.
- Enforces tenant scope and existing role/ownership checks; returns a generic filename; adds a content-free audit event; does not expose storage keys.
- Added synthetic unit tests for storage round trips, ciphertext confidentiality, tenant binding, path traversal, tampering, and weak-key rejection.
- Added API smoke tests proving upload/download routes reject unauthenticated requests before performing their protected action.

## Verification run in this environment

- `python -m compileall -q apps packages tests` — passed.
- `python -m pytest tests/unit tests/security -q` — **133 passed**.
- Full `python -m pytest -q` — PostgreSQL integration setup fails here because `psycopg` is not installed. Run locally with `CI`/`GITHUB_ACTIONS` unset to see the intended local skips, and run the full CI suite with PostgreSQL provisioned to verify RLS/migrations.

## Important boundaries

- This is still a **development-only local storage adapter**. The current Docker Compose mounts API private storage in an API-local tmpfs, so it is not a shared production object store for a separate worker.
- The queue/worker pipeline is still not wired end to end. The download route is deliberately fail-closed and will not provide a file until a trusted worker records `complete`, `report_json.status == ready`, `output_key`, and matching `output_sha256`.
- Do not claim end-to-end production readiness. The next phase must implement a shared private object-storage adapter, queue worker orchestration, lifecycle/retention, and PostgreSQL-backed route tests.
- Only Calibri 12 for body and table scope is confirmed. Never rewrite or regenerate paper content.
