# Day 29 continuation — Backend release gates

Continue from the Day 28 archive. Read `docs/DAY28_BACKEND_AUDIT.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/MASTER_PROMPT.md`, and `docs/CONTENT_PRESERVATION.md` first.

## Mission
Do not add marketing or AI features. Close backend release blockers with reproducible integration evidence.

## First actions
1. Inspect current repository and rerun `pytest -q -m 'not pg'`.
2. Check availability of Docker, PostgreSQL, Redis, MinIO, and ClamAV. Never claim a service test if the service is absent.
3. If Docker/infrastructure is available, bring up Compose and fix configuration/runtime failures before adding features.
4. Apply migrations to a clean PostgreSQL database using least-privilege app and admin roles. Run all `pg` tests and investigate every failure.
5. Add HTTP-level tests for login, MFA enrollment/verification, logout/revocation, upload, status, report, download, and centre/profile role matrix.
6. Exercise full synthetic upload → ClamAV → outbox → Redis → worker → deterministic DOCX format → verifier → encrypted output → authorized download. Verify source/output digests and content invariants.
7. Test worker kill/restart, duplicate queue delivery, expired leases, storage cleanup failures, and retry idempotency.
8. Fix defects found; do not weaken content preservation, RLS, MFA, CSRF, or fail-closed behavior to make tests pass.

## Constraints
- Use synthetic DOCX fixtures only.
- Never send confidential exam documents to hosted AI.
- AI never modifies document bytes.
- Only confirmed rule is Calibri 12 for body/table scope; all other formatting rules remain TBD.
- Do not claim production readiness, certification, or "100% unchanged."
- Report exact commands, test counts, skipped tests, and infrastructure actually exercised.
- If a dependency or service is unavailable, record it as a blocker and continue on code-only work without inventing a successful integration result.

## Deliverables
- Fixes and tests in source.
- `docs/DAY29_HANDOVER.md` with exact verification evidence and unresolved blockers.
- Updated known limitations and migration SQL if migrations change.
- Verified ZIP archive and next continuation prompt.
