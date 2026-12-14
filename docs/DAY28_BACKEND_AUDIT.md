# Day 28 — Backend audit and deadline reality check

## Scope
This checkpoint starts from the Day 27 archive. It performs a repository-level backend audit and records a truthful release boundary. It does not claim live infrastructure or production verification.

## Test baseline rerun
Command: `pytest -q -m 'not pg'`
Result in this execution environment: **195 passed, 19 deselected**.
A pytest cache permission warning appeared because the extracted archive directory is not writable for cache creation. It did not change the test result. No PostgreSQL-marked tests were run.

## Backend components present in the repository
- FastAPI application and route modules for auth, tenancy, profiles, batches/jobs, and upload.
- Password authentication, server-side opaque sessions, TOTP enrollment/verification, MFA-aware dependencies, and CSRF checks.
- Tenant-scoped SQLAlchemy session helper and PostgreSQL RLS migration/schema artifacts.
- DOCX upload validation and ClamAV TCP scanner integration, configured to fail closed.
- Encrypted local development storage adapter, output hash verification, and protected download route.
- Transactional queue outbox, Redis Streams publisher/consumer, worker lease/recovery, deterministic DOCX engine, and audit event chain.
- Strict content-free API projection for stored job reports (Day 27).
- AI gateway modules remain optional and OFF by default; they are not allowed to write document content.

## Critical blockers before calling the backend complete
1. **Live PostgreSQL validation:** apply all migrations to a clean database; run RLS tests with separate app/admin roles; verify tenant context is transaction-local; test concurrent retry, audit-chain locking, and outbox claims.
2. **Redis + worker end-to-end:** run Compose; upload a synthetic DOCX through HTTP; observe outbox dispatch, Redis stream consumption, worker processing, output storage, and authorized download; kill/restart worker mid-attempt and verify recovery.
3. **ClamAV integration:** verify clean, infected, unavailable, timeout, and malformed scanner responses with the actual service.
4. **Auth and abuse controls:** deployment-level rate limiting for public bootstrap/login; password reset/invitations/MFA recovery/session revocation UI and flows remain incomplete.
5. **Storage lifecycle:** retention scheduler, deletion receipts, object cleanup/reconciliation, production object store with KMS/envelope encryption and key rotation are not complete.
6. **Operational controls:** structured redacted logs, metrics/alerts, backup/restore drill, dependency/container scanning, secrets management, and incident runbooks.
7. **API contract review:** OpenAPI contract tests and exhaustive role/centre matrix for every endpoint, not just the retry/status/download paths.

## Production boundary
The local encrypted filesystem backend is a development adapter, not a production KMS-backed object store. Docker Compose has not been executed in this environment. No live PostgreSQL, Redis, MinIO, or ClamAV integration result is claimed. The 195 passing tests are non-PostgreSQL automated tests only.

## One-week deadline recommendation
Treat the deadline as an **internal demonstration / controlled pilot**, not a production SaaS launch. Freeze scope to:
- owner/admin bootstrap, login, MFA, logout/session revocation;
- centre/profile management with explicit approval;
- synthetic DOCX upload, scan, deterministic formatting, independent verification;
- job status, safe report, authorized download;
- audit trail and tenant isolation.

Do not promise billing, SSO, public onboarding, production KMS, compliance certification, or broad enterprise GA in one week. If PostgreSQL/Redis/ClamAV/Docker infrastructure and credentials are not available immediately, those remain explicit blockers, not features that can be marked done by unit tests.

## Non-negotiables
- No exam text is sent to external LLMs.
- AI never writes to DOCX.
- Only Calibri 12 body/table scope is confirmed; all other rules remain TBD.
- Fail closed on scanner, profile, package, verification, tenant, or storage uncertainty.
- Never claim "100% unchanged" or production readiness. Use "Automated content checks passed" only after the independent verifier passes.
