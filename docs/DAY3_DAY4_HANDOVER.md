# Day 3 and Day 4 Handover — Formatting, Verification, Jobs and Governance

## Brief Summary
This checkpoint strengthens Day 3 formatting-profile validation and Day 4 job orchestration foundations. It adds tenant-scoped profile draft/approval/activation endpoints, batch creation, content-free job status retrieval, a fail-closed job state machine, a persistence adapter for trusted worker transitions, tests, and a private reference-paper folder requested by the project owner.

## Detailed Summary

### Day 3 — Formatting and verification
- Reused the deterministic OOXML formatter and independent verifier already present in `packages/docx_engine`.
- The engine remains AI-free; it edits only allowlisted formatting properties in existing package parts.
- Existing tests cover I1–I7, role mapping, no-op profiles, idempotence, deterministic output, unsupported constructs, source immutability, and fail-closed verification.
- Added profile API draft creation with strict `docx_engine.Profile` schema validation. If custom rules are submitted, unknown keys and unconfirmed enabled rules are rejected by the schema.
- Added explicit approve and activate transitions. Approval revalidates the stored schema and content hash; activation retires the previously active version in that profile. These routes require owner/admin privileges.
- The only confirmed sample rule remains Calibri 12 for body/table scope. Do not activate any additional rule from visual inference.

### Day 4 — Jobs, batches and governance foundations
- Added `apps/api/app/jobs/state_machine.py` with explicit allowed transitions. Unknown states and illegal transitions raise `InvalidJobTransition`.
- Added `apps/api/app/jobs/service.py` to lock and transition a tenant-scoped job and append content-free audit metadata. It is intended for trusted queue/worker use, not direct user state changes.
- Added authenticated `POST /api/v1/batches` with server-side centre membership checks and an audit event.
- Added authenticated `GET /api/v1/jobs/{job_id}` returning safe metadata/report only; formatter/teacher roles are restricted to their own jobs.
- The DB models already contain Batch and Job. The state machine is a service foundation; queue execution and full upload-to-download orchestration are not yet wired.

### Supplied sample-paper folder
- `reference_papers/user_supplied_samples/` contains the two user-supplied DOCX sample papers without edits.
- The answer-key PDF was not included.
- The papers are private reference material only: not tests, CI fixtures, AI prompts, public demos, or tracked Git content. Other inferred formatting rules remain TBD.

### Verification actually run
- `python -m pytest tests/unit tests/security -q` — **102 passed**.
- Python compilation and full database-backed tests still need to be run in the documented Python 3.12 + PostgreSQL/Compose environment before claiming integration readiness.

### Known limitations
- PostgreSQL/RLS integration has not been verified in this checkpoint environment.
- Profile and batch API routes need database-backed API integration tests.
- Queue, worker transitions, retention cleanup/deletion receipts, usage metering, billing, AI gateway, and end-to-end formatting/download are not complete.
- Profile approval currently supports draft → approved → active; profile editing/new-version creation and rollback UI/API remain future work.
- Local encrypted storage remains development-only; production private object storage and KMS-backed per-tenant envelope encryption are required.
