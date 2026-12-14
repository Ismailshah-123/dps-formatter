# Day 28 continuation prompt — live integration readiness and frontend contract

Continue from Day 27. Read `docs/MASTER_PROMPT.md`, `docs/CONTENT_PRESERVATION.md`, `docs/DAY27_HANDOVER.md`, API routes, auth dependencies, storage adapters, migrations, and frontend app before changing code.

## Priorities
1. Inspect every API response field for privacy and stable contracts, including `label`, hashes, report projections, error envelopes, and upload responses.
2. Add ASGI tests for centre-manager download scope (no batch and another centre), and for upload intake report serialization.
3. Add storage backend contract tests for tenant-prefix enforcement, missing-object behavior, encryption roundtrip, and no path/key leakage.
4. Review auth/session/CSRF semantics against the actual login and MFA routes. Do not wire the frontend until the contracts are understood.
5. Inspect frontend routes and build a minimal typed API client only if the server contracts and cookie/CSRF model are clear. Do not fake authentication or bypass MFA.
6. If `TEST_DATABASE_URL` and `TEST_ADMIN_DATABASE_URL` become available, run real PostgreSQL RLS tests. Never simulate RLS and call it passed.
7. Run full non-PG tests, compileall, Ruff if installed, inspect output, update handover, package verified ZIP.

## Hard constraints
- No document text or student data in API reports, logs, tests, or third-party prompts without explicit authorization.
- AI never writes to DOCX. Deterministic formatting and independent verification only.
- Calibri 12 is the only confirmed rule; all other rules remain TBD.
- No production-readiness or “100% unchanged” claims.
