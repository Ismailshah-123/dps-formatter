# Day 26 handover — job access and download boundary

## Scope
Day 26 hardens the existing job status and output download routes with ASGI-level regression tests. It does not change the product's content-preservation contract or claim live database isolation.

## Added tests
`tests/integration/test_job_access_asgi.py` exercises the FastAPI routes through `TestClient` with the real MFA dependency and synthetic identities/job records. The DB tenant-session boundary and private storage adapter are replaced with controlled fakes; therefore these are API-boundary tests, not PostgreSQL/RLS integration tests.

Coverage:
- A teacher can read status for their own job.
- A teacher cannot read another user's job (404, avoiding existence disclosure).
- Status response does not expose the storage object key or document text field.
- An owner can download a complete/ready output when the stored bytes match the recorded SHA-256.
- Download response has DOCX media type, `no-store`, and `nosniff`.
- Tampered output bytes fail with `OUTPUT_INTEGRITY_FAILED`.
- Failed, manual-review, and missing-key outputs cannot be downloaded.

## Verification performed
- `pytest -q -m 'not pg'`: 187 passed, 19 deselected.
- `python -m compileall -q apps packages tests`: passed.
- `ruff check apps tests`: not run; Ruff is not installed in this environment.

## Limits / remaining verification
- Tests use fake tenant DB sessions; PostgreSQL RLS and cross-tenant query behavior require a live PostgreSQL integration environment.
- Storage is mocked for route tests; encrypted storage is separately unit-tested, but a production object-store adapter and KMS are not verified here.
- No live Redis, Docker, concurrency, browser, or end-to-end upload-to-download test was run.
- Existing status report JSON is returned as stored. Before enabling richer report fields, ensure the report schema rejects document text, question text, student identifiers, and arbitrary model output. The present test only confirms no direct `document_text` or `output_key` field is returned in its synthetic fixture.
- No new formatting rules were introduced. Calibri 12 remains the only confirmed rule; all other profile rules remain TBD until approved by the centre.

## Product invariants
- AI never writes to DOCX.
- Deterministic formatting only; fail closed on validation mismatch.
- No confidential exam papers in tests, CI, logs, or external model prompts without explicit tenant authorization.
- Never claim “100% unchanged” or production readiness. Use “Automated content checks passed” only when the independent verifier actually passes.
