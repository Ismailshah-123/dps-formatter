# Day 27 handover — report privacy and centre scope

## Implemented
- Added a strict API-side report allowlist/projection in `batches_jobs.py`.
- Verifier reports are projected to status, check IDs/pass flags, counts, block count and engine version. Human-readable findings/messages, notes, profile names, rule metadata, and arbitrary details are not serialized.
- Unknown top-level report keys, unknown nested check keys, malformed checks, and unsupported report variants fail closed with `REPORT_UNAVAILABLE`.
- Added synthetic ASGI tests for report projection, content-string suppression, unknown-key rejection, centre-manager access without a batch, centre mismatch, missing output objects, and generic storage failures.
- Existing download handling returns stable safe error codes for missing objects and backend failures; tests confirm filesystem paths and exception strings do not leak.

## Verification
- `pytest -q -m 'not pg'`: **195 passed, 19 deselected**.
- `python -m compileall -q apps packages tests`: passed.
- Ruff: not installed; not run.
- `TEST_DATABASE_URL` and `TEST_ADMIN_DATABASE_URL`: not configured; live RLS tests were not run.
- No migrations changed; offline migration SQL was not regenerated.

## Important limitations
- ASGI tests use fake tenant sessions and fake storage. They do not prove PostgreSQL RLS or real object-store behavior.
- Report producer variants currently covered: full verifier reports, compact failed/retry reports, and upload-intake reports. Unknown formats fail closed; if a future producer adds fields, update the schema and tests intentionally.
- Centre-manager restrictions are tested at the route boundary with synthetic batch records. Database enforcement still requires live PostgreSQL tests.
- Label and hashes remain in the job metadata response; labels must remain safe filenames/operational labels, not user-entered confidential question text.
- No live Redis, Docker, browser, production storage, or full upload-to-download workflow was exercised.

## Product invariants
- AI never writes to DOCX.
- Only deterministic formatting may modify document formatting.
- Calibri 12 remains the only confirmed formatting rule; all other rules remain TBD pending centre approval.
- Synthetic fixtures only. No confidential exam content in tests, logs, CI, or external model prompts without explicit authorization.
- Do not claim production readiness or “100% unchanged”.
