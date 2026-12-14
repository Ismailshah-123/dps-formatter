# Progress

## Brief Summary
**Current checkpoint: Day 11 — secure storage and download boundary, still partial and not production-ready.** The repository contains deterministic formatting and independent verification, auth/MFA/session foundations, authenticated fail-closed ClamAV upload, tenant/centre routes, profile draft/approval/activation endpoints, batch creation, content-free job status retrieval, and an explicit job state machine. Queue-driven processing, PostgreSQL integration verification, production storage, and end-to-end formatting/download remain incomplete.

## Detailed Summary
### Earlier checkpoint verification (historical)
- Earlier command: `python -m pytest tests/unit tests/security -q` — 89 passed.
- Earlier full suite: 89 passed, 13 errors because the runtime did not have `psycopg`; PostgreSQL/RLS behavior remained unverified.

### Earlier Day 3 / Day 4 verification
- `python -m compileall -q apps packages tests` — passed.
- `python -m pytest tests/unit tests/security -q` — **102 passed in 7.38s**.
- `python -m pytest -q` — **102 passed, 13 errors**. All 13 errors occur during PostgreSQL tenancy fixture setup because `psycopg` is not installed in this runtime. Database/RLS behavior remains unverified.
- `ruff` was not available (`ruff: command not found`), so linting was not run.
- Runtime used for these commands: Python 3.13.5. The documented target remains Python 3.12+; rerun in the intended Compose/Windows environment before release.
- Added `apps/api/app/intake.py`: strict filename/size checks, existing DOCX package validation, scanner adapter contract, fail-closed behavior for missing/unavailable scanner when scanning is required, and content-free metadata output.
- Added `tests/unit/test_intake.py` using a generated synthetic DOCX fixture.
- Added role-specific formatting and no-enabled-rules tests in `tests/unit/test_engine_formatter.py`.
- Added `docs/TEST_PLAN.md` with local, PostgreSQL, security-gate, and manual acceptance procedures.
- Added a continuation prompt, updated README, and metadata-only notes on the supplied paper formats. The real papers and answer key were not copied into the repository.

### Current status
| Area | Status |
|---|---|
| DOCX engine / deterministic formatting | Role-scoped and no-op cases tested; broader full environment-specific validation still needed |
| Tenant schema / PostgreSQL RLS | Present; this runtime could not run the DB tests due missing psycopg |
| Safe intake and authenticated upload | Implemented at code level; PostgreSQL/storage integration tests pending |
| Malware scanner | ClamAV TCP adapter implemented; live ClamAV integration not yet verified |
| Auth, MFA, sessions, CSRF | Core login/session/TOTP/CSRF routes implemented; integration tests pending; invites/recovery remain |
| Encrypted file storage | AES-GCM local development backend implemented; production S3/KMS and retention cleanup remain |
| Queue and job lifecycle | Not wired end to end |
| AI gateway | Not implemented |
| Billing | Not implemented |
| Frontend | Shell; not a complete product |
| Production readiness | **No** |

## Next steps
1. Run migration `0002_auth_sessions.py` and validate login, MFA enrollment, CSRF, and RLS behavior against PostgreSQL.
2. Add login/bootstrap rate limiting, invitation and email-verification flows, password reset, MFA recovery codes, and session-management UI.
3. Replace local encrypted storage with the production private object-store adapter and KMS-managed per-tenant envelope encryption; implement retention and deletion receipts.
4. Add queue-driven jobs and test upload → scan → inspect → format → verify → download using synthetic fixtures.
5. Re-run the full suite in the documented Python 3.12 + PostgreSQL/Compose environment and record exact results.

## Rule status from supplied sample metadata
The master prompt still authorizes only Calibri 12. The supplied sample documents suggest additional layout questions, but no inferred margins, page size, spacing, question styling, answer-line or marks-alignment rule has been enabled. See `docs/SAMPLE_PAPER_OBSERVATIONS.md`.

## Authentication and protected intake checkpoint

Implemented in this checkpoint (code-level; database-backed behavior still requires PostgreSQL migration and integration tests):
- Argon2id password verification and opaque server-side sessions with only token digests stored.
- TOTP MFA enrollment and verification for `org_owner` and `org_admin`; MFA secrets are encrypted at rest using a key derived from `EXAM_SECRET_KEY`.
- CSRF token validation for cookie-authenticated state-changing routes; security cookies are HttpOnly for the session, SameSite configured, and Secure configurable (must be enabled behind HTTPS in production).
- Tenant bootstrap, organization details, centre listing/creation, and role checks. Tenant queries use transaction-local RLS context.
- Authenticated DOCX intake with package validation, ClamAV TCP INSTREAM scanning, fail-closed scanner behavior, content-free audit metadata, and AES-GCM encrypted local development storage.
- Alembic migration `0002_auth_sessions.py` adds session storage and encrypted MFA secret field.

Verification notes:
- Unit tests cover password hashing, RFC 6238 TOTP, MFA-secret encryption, and token digests.
- Must run `alembic upgrade head`, `pytest`, and the PostgreSQL RLS/security suite against a real PostgreSQL service before claiming database-backed auth or tenant isolation has passed.
- The local encrypted file backend is a development implementation, not a substitute for production S3-compatible private storage with KMS-managed per-tenant envelope keys. Set a strong unique `EXAM_SECRET_KEY`; key rotation requires a planned re-encryption process.
- Production still needs edge/API rate limiting for login and public organization bootstrap, email verification/invite onboarding, password reset, recovery codes, and security review. Do not expose the bootstrap endpoint publicly without abuse controls.


## Day 3 / Day 4 continuation checkpoint

### Implemented in this checkpoint
- Added profile draft creation/listing and explicit owner/admin approval and activation endpoints in `apps/api/app/api/routes/profiles.py`. Profile rule payloads are validated with the strict deterministic engine schema, and stored content hashes are checked at approval. Activation retires an existing active version of the same profile.
- Added `apps/api/app/jobs/state_machine.py` with explicit legal state transitions and fail-closed invalid transition handling.
- Added `apps/api/app/jobs/service.py` to perform tenant-scoped row locking, legal transitions, and metadata-only audit events for trusted worker code.
- Added batch creation and safe job metadata/report retrieval routes in `apps/api/app/api/routes/batches_jobs.py`. Registered the routes in the app factory.
- Added pure state-machine tests.
- Added `docs/DAY3_DAY4_HANDOVER.md` and `docs/CONTINUATION_PROMPT_DAY5.md`.
- Added the two user-supplied DOCX paper samples in `reference_papers/user_supplied_samples/` at the user's explicit request. They are excluded from normal Git tracking and are not used by tests/CI. The answer-key PDF is not included.

### Verification actually run
- `python -m pytest tests/unit tests/security -q` — **102 passed in 6.96s**.
- PostgreSQL integration, route-level integration tests, and full upload-to-download queue processing were not run in this checkpoint.

### Day 3 / Day 4 limitations
- Queue execution and worker integration are not wired; state transition service is a foundation only.
- Profile/batch route behavior still needs database-backed integration tests in PostgreSQL.
- No profile edit/new-version/rollback endpoints yet.
- Retention cleanup and deletion receipts, usage metering, billing, AI gateway, and full UI remain incomplete.
- Only Calibri 12 body/table scope is confirmed. No rule was inferred from the supplied papers.

### Next checkpoint
Implement the Day 5 AI gateway using `docs/CONTINUATION_PROMPT_DAY5.md`; preserve AI-off deterministic parity and do not send the private reference papers to any AI provider.


## Day 5 / Day 6 — AI gateway foundations and photo review

### Implemented
- Added isolated `apps/ai_gateway/` with strict role schema validation, conservative heuristic fallback, optional HTTPS OpenAI-compatible adapter, basic PII redaction, confidence/disagreement review, metadata-only failure logs, and draft-only profile copilot validation.
- Added process-local token budget and circuit breaker primitives. These are not production-persistent and are not wired to tenant database consent records yet.
- Added synthetic unit tests for malformed/extra/unknown/duplicate/missing output, AI-off mode, disagreement, budget exhaustion, redaction/failure fallback, circuit breaker, and draft rule disabling.
- Added five user-supplied phone photos to `reference_papers/phone_photos/` in the private handover ZIP, excluded from normal Git tracking and prohibited from tests/CI/prompts/provider calls.
- Added Day 6 human review workflow and Day 7 continuation prompt. Photos only support visual review; they do not approve any new format rule.

### Validation
- `python -m pytest tests/unit tests/security -q` — 118 passed.
- `python -m pytest -q` — 118 passed, 13 errors; all errors are PostgreSQL tenancy fixture setup failures because `psycopg` is unavailable in this runtime.
- Live provider calls were not made. PostgreSQL/RLS and live provider integration remain unverified.

### Remaining
- Persist AI consent and usage budgets atomically per tenant in PostgreSQL.
- Connect gateway safely to job workflow with explicit policy lookup and audit events.
- Add integration tests for tenant boundaries, profile approvals, and AI outage.
- Verify provider response format and privacy/retention terms with synthetic content before any live use.
- Keep all supplied papers/photos local and private. Only Calibri 12 for body and tables is confirmed.


## Day 7 checkpoint (in progress; database integration not yet verified)

Implemented tenant-persisted AI controls as backend primitives:
- `tenant_ai_consents` records append-only grant/revocation decisions with mode, terms version, actor, and timestamp. The tenant AI mode is updated in the same transaction.
- `ai_usage_budgets` stores per-tenant UTC-month token reservations. PostgreSQL `INSERT .. ON CONFLICT .. WHERE .. RETURNING` reserves estimated tokens atomically across workers and fails closed when the limit is exceeded or the configured limit changes.
- `apps/api/app/db/ai_controls.py` requires owner/admin role for consent changes, checks persisted consent before AI use, and writes content-free audit metadata. Caller must use `tenant_session` and authenticated/CSRF-protected route context. No HTTP route was added yet because rate limiting and route-level policy wiring need to be completed together.
- Fixed missing `os` import in optional AI provider environment configuration.
- Added synthetic unit tests for authorization gates, invalid consent settings, and atomic-budget SQL shape.

Validation: `python -m compileall -q apps packages tests` passed; `python -m pytest tests/unit tests/security -q` passed (125 tests). Full suite: 125 passed, 13 PostgreSQL tenancy setup errors because this runtime has no `psycopg` package / configured PostgreSQL test environment. The new migration and real concurrent reservations still require execution against PostgreSQL before they can be called verified.


## Day 8 — PostgreSQL policy verification preparation
- Added migration 0004 with a monotonic sequence for deterministic latest AI consent ordering.
- Added PostgreSQL integration coverage for consent grant/revoke, budget limits and changed limits, tenant isolation, concurrent reservations, and append-only consent.
- Offline Alembic SQL generation passed. Database execution verification remains blocked in the current runtime because psycopg/PostgreSQL are unavailable; see `docs/DAY8_HANDOVER.md`.

## Day 9 — UTC budget boundary correctness
- Budget reservation timestamps are normalized to UTC before selecting the month; naive timestamps are rejected.
- Added unit coverage for a non-UTC timestamp crossing a month boundary and for naive timestamp rejection.
- Reconfirmed the new consent sequence has an explicit runtime grant. Live PostgreSQL integration is still blocked in this runtime; see `docs/DAY9_HANDOVER.md`.

## Day 10 — database test gating
- PostgreSQL integration setup failures now fail the suite in CI instead of silently skipping RLS/migration tests. Local development retains explicit skips when the database driver/server is unavailable.
- Real PostgreSQL CI execution remains the next verification gate; see `docs/DAY10_HANDOVER.md`.

## Day 11 — secure output retrieval foundation

- Extracted local encrypted file handling into `apps/api/app/storage/local_encrypted.py` with AES-GCM, tenant-bound associated data, opaque tenant-relative keys, path traversal checks, restrictive permissions, atomic writes, and safe deletion.
- Added authenticated `GET /api/v1/jobs/{job_id}/download`, which refuses download unless job status is `complete`, report status is `ready`, an output object exists, and decrypted bytes match the persisted SHA-256 hash. It enforces tenant/user/centre access, returns a generic filename, and audits only metadata.
- Added storage tamper/path/tenant/secret tests and unauthenticated route smoke tests.
- Validation: compileall passed; unit + security suite **133 passed**.
- Full test suite cannot verify PostgreSQL tests in this environment because `psycopg` is missing. Run with PostgreSQL provisioned in CI before claiming tenant isolation/migrations pass.
- Important: this is not yet end-to-end processing. Compose currently gives the API local tmpfs storage, which is not shared with worker; queue orchestration and output production still need to be wired. Download intentionally fails closed until a trusted worker records a verified output.


## Day 12 — trusted job-processing adapter (2026-10-26)
- Added tenant-scoped `apps/worker_docx/process_job.py` to load a job, validate source hash, pin to approved profile or baseline, run deterministic formatting plus independent verification, and persist encrypted output only for `ready`.
- Added worker DB/storage dependencies and tests for baseline rule restrictions and fail-closed profile handling.
- Unit/security: 136 passed. Full suite: 136 passed, 19 PostgreSQL setup errors because `psycopg` is absent from this runtime.
- Durable queue consumer and live PostgreSQL tests remain required; this is not yet end-to-end complete. See `docs/DAY12_HANDOVER.md`.

## Day 13 — queue dispatch foundation (2026-10-26)

- Added a tenant-scoped `queue_outbox` table and migration `0005_queue_outbox` so upload job creation and dispatch intent are committed in the same database transaction.
- Upload attempts a fast-path Redis Streams publish after commit. The message contains only tenant/job UUIDs; if Redis is unavailable the durable outbox row remains pending and the response reports `queue_status=pending_dispatch`.
- Added Redis Streams consumer group helpers and a worker consumer that invokes the trusted `process_job` adapter; switched worker container entrypoint to that consumer.
- Added `redis` to project/runtime dependencies.
- Validation: `compileall` passed; `pytest tests/unit tests/security -q` => 136 passed. Full `pytest -q` => 136 passed, 19 errors during PostgreSQL fixture setup because `psycopg` is not installed in this runtime. No live PostgreSQL or Docker run was possible here.
- Important remaining work: pending outbox relay/reconciliation and Redis pending-entry reclaim/backoff are not yet wired as a continuously supervised loop; validate migrations/RLS against live PostgreSQL; test upload-to-download end-to-end. Do not treat this checkpoint as production-ready.

## Day 14–16 — queue reliability sprint (2026-10-27)
- Added Redis Streams pending-entry recovery with `XAUTOCLAIM` and configurable idle threshold.
- Added bounded delivery handling and a dead-letter stream; invalid messages are dead-lettered without copying arbitrary fields. Retry/dead-letter tests use synthetic queue payloads only.
- Unit/security tests: **140 passed**. Full suite: **140 passed, 19 PostgreSQL setup errors** because `psycopg` is absent. Docker and `psql` are unavailable; no live DB/Redis integration was verified.
- Remaining critical gates are shared private API/worker storage, supervised outbox reconciliation with safe tenant discovery, atomic job leases/stale lease recovery, profile pinning at submission, and the full synthetic upload-to-download integration suite. See `docs/DAY14_DAY16_HANDOVER.md` and `docs/CONTINUATION_PROMPT_DAY17.md`.


## Day 17 — Math/image preservation readiness
- Added regression tests for unchanged equation digests, byte-identical media parts, structural counts, and relationship digests using synthetic DOCX only.
- Updated worker profile loading so an already pinned immutable profile can still be used if its status later becomes `retired`; profile content hash validation remains mandatory.
- Added `docs/DAY17_MATH_IMAGE_READINESS.md` to capture how tomorrow's additional paper specifications should be reviewed and approved without guessing rules.
- Live PostgreSQL/Redis integration remains unverified in this environment.

## Day 17 — math/image preservation readiness
- Added regression tests for unchanged equation digests, byte-identical media parts, structural counts, and relationship digests using synthetic DOCX only.
- Updated worker profile loading so an already pinned immutable profile can still be used if its status later becomes `retired`; profile content hash validation remains mandatory.
- Added `docs/DAY17_MATH_IMAGE_READINESS.md` to capture how tomorrow's additional paper specifications should be reviewed and approved without guessing rules.
- Unit/security tests: 142 passed. Full suite: 142 passed, 19 PostgreSQL fixture errors because `psycopg` is missing; database integration remains unverified.

## Day 20 — processing leases and stale-worker fencing

- Added migration `0007_job_processing_leases` with lease owner, lease expiry, processing attempt count, a nonnegative-attempt constraint, and tenant/status/expiry index.
- Worker claims an `uploaded` job while holding its tenant-scoped row lock, records a unique invocation owner and a 30-minute lease, increments bounded attempts, and commits the transition before DOCX processing. Duplicate deliveries see a non-`uploaded` state and are skipped.
- Finalization checks the same lease owner and expiry before accepting output; a stale worker cannot finalize a job recovered by another process.
- Added tenant-scoped stale lease recovery using `FOR UPDATE SKIP LOCKED`. Expired jobs are marked failed with content-free reason `STALE_LEASE_EXPIRED`; they are not automatically retried because a crash may have left an output object requiring reconciliation.
- Recovery is invoked only for tenant UUIDs in the explicit `EXAM_OUTBOX_TENANT_IDS` allowlist. No cross-tenant scan or RLS bypass was added.
- Added synthetic unit tests for bounded recovery limits, fail-closed recovery, tenant-scoped SQL and row-lock semantics.

### Day 20 verification

- `python -m pytest -q tests/unit tests/integration tests/security tests/tenancy -m 'not pg'`: **153 passed, 19 deselected** (PostgreSQL-marked tests excluded).
- `python -m compileall -q apps packages/docx_engine/src tests`: passed.
- `cd apps/api && python -m alembic -c alembic.ini upgrade head --sql`: generated SQL through revision `0007` successfully. This is SQL generation only, not a live migration.
- Docker, Redis server and PostgreSQL executables are unavailable in this environment. Live database/Redis concurrency and end-to-end queue flow remain unverified.

### Remaining correctness caveats

- Lease is a fixed 30 minutes; no heartbeat is implemented. If processing exceeds the lease, recovery fails the job and the original worker is fenced from finalization.
- Crash-time storage orphan reconciliation is not implemented. Stale attempts fail closed and must not be automatically retried until output cleanup/reconciliation is added.
- End-to-end API upload -> transactional outbox -> Redis -> worker -> verifier -> authorized download has not been exercised against live infrastructure.
- Frontend API integration and Groq provider wiring remain incomplete. AI stays off by default; no paper content is sent to hosted models.

## Day 29 — deployment integration configuration (2026-10-31)

- Replaced fixed PostgreSQL bootstrap passwords with required environment-supplied owner/app passwords and created isolated `exam` and `exam_test` databases.
- Added `.env.example` with separate runtime (`exam_app`) and migration (`exam_owner`) connection URLs plus host-side PostgreSQL test URLs.
- Added a one-shot Compose migration service; API and worker wait for successful migrations and healthy Redis. PostgreSQL is reachable by the worker over the isolated internal network because the worker requires tenant-scoped DB access.
- Exposed PostgreSQL host port 5433 for local RLS tests and documented safe PowerShell setup/run commands in `docs/DAY29_BACKEND_INTEGRATION.md`.
- Validation in this execution environment: YAML parsed, shell script syntax passed, Python compileall passed, and non-PG tests **195 passed, 19 deselected**.
- Live Docker/PostgreSQL/Redis/ClamAV/worker execution remains unverified because Docker and PostgreSQL are not installed in this execution environment. Do not report RLS tests or upload-to-download E2E as passed until run on the user's Docker Desktop setup.
