# Exam Centre Formatter AI — Enterprise SaaS Edition

## Brief Summary
Exam Centre Formatter AI is a multi-tenant SaaS application under active development for applying an examination centre's approved formatting rules to `.docx` exam papers while preserving all document content. The DOCX engine is deterministic; AI, when enabled with tenant consent, may classify blocks and propose rules but must never write to a document.

**Current delivery checkpoint (November 4, 2026):** Day 30 backend hardening plus the React/Vite frontend identity and security-UX checkpoint. This repository is still under development and is **not production-ready**. The latest UI work is documented in [`frontend/README.md`](frontend/README.md), [`frontend/docs/VITE_FRONTEND_HANDOFF.md`](frontend/docs/VITE_FRONTEND_HANDOFF.md), and [`docs/10_USER_RELEASE_GATE.md`](docs/10_USER_RELEASE_GATE.md).

## Detailed Summary
- **Core engine:** validates DOCX packages, extracts stable block identifiers, applies typed formatting profiles, and independently verifies content/structure invariants.
- **Backend:** FastAPI modular monolith, SQLAlchemy, PostgreSQL row-level security, safe error envelopes and audit primitives.
- **Frontend:** React 18, Vite, TypeScript and Tailwind-based workspace.
- **Trust zones:** API, isolated DOCX worker, and separately gated AI gateway. New tenants default to AI OFF.
- **Safety:** fail closed on unsupported constructs, scanner failure, invalid profiles or verification mismatches. No invented formatting rules.
- **Development data:** synthetic documents only. Do not commit real papers, answer keys, `.env` files, credentials or student data.

## Confirmed formatting rule
The controlling specification confirms **Calibri, 12 pt** for the first design-partner tenant. Other rules remain TBD until the centre approves them. See [`docs/FORMATTING_PROFILE.md`](docs/FORMATTING_PROFILE.md) and [`docs/SAMPLE_PAPER_OBSERVATIONS.md`](docs/SAMPLE_PAPER_OBSERVATIONS.md).

## Quick start
### Prerequisites
- Python 3.12+
- Node.js 20+ and npm
- Docker Desktop with WSL2 on Windows, if running PostgreSQL/Redis/MinIO/ClamAV through Compose

### Python tests
```powershell
# Windows PowerShell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest tests/unit tests/security -q
```

The tenancy suite requires PostgreSQL, the configured test roles/database, and the psycopg driver. Copy `.env.example` to `.env`, set unique secrets, then use `docker compose up --build` to start services and apply migrations automatically. The PostgreSQL tenancy suite uses the separate `exam_test` database; see `docs/DAY29_BACKEND_INTEGRATION.md` and `infra/postgres/init-roles.sh`. do not treat database-dependent tests as passed if they could not run.

### Inspect or format a synthetic/authorized sample
```powershell
python -m docx_engine inspect path\to\authorized-sample.docx --no-blocks
python -m docx_engine format path\to\authorized-sample.docx -o formatted.docx --report report.json
```
Only run formatting on papers you are authorized to process. Always open and visually inspect the result in Word/LibreOffice before printing.

## Frontend quick start (React + Vite)
From the repository root:
```powershell
cd frontend
copy .env.example .env.local
npm install
npm run check
npm run dev
```
Open `http://localhost:5173`. `npm run check` runs source audit, contract tests, TypeScript and production build. If dependency installation cannot complete, do not treat the frontend build as verified.

## AI gateway checkpoint (Day 5/6)
The separate `apps/ai_gateway/` contains strict role-response validation, conservative fallback, an optional HTTPS OpenAI-compatible provider adapter, text redaction, review-on-disagreement, a process-local budget/breaker primitive, and draft-only profile validation. AI is still off unless a tenant policy with explicit consent is supplied. Do not set provider credentials for ordinary deterministic use. The AI gateway is not yet connected to the job pipeline or backed by persistent consent/budget tables.

## Identity and upload API checkpoint
After configuring `.env`, starting PostgreSQL and ClamAV with Compose, and applying migrations (`alembic upgrade head` from `apps/api` with `EXAM_MIGRATION_DATABASE_URL` configured), the API exposes:

- `POST /api/v1/auth/bootstrap` — creates an organisation, first centre and owner; protect this public endpoint with deployment-level rate limiting before exposing it.
- `POST /api/v1/auth/login` — password login; returns opaque HttpOnly session cookie and readable CSRF cookie.
- `POST /api/v1/auth/mfa/setup` and `/api/v1/auth/mfa/verify` — required first-login TOTP enrollment for owners/admins. Send `X-CSRF-Token` with the value of the `exam_csrf` cookie on state-changing requests.
- `GET /api/v1/organization`, `GET /api/v1/centres`, `POST /api/v1/centres` — tenant-scoped organisation/centre operations with server-side role checks.
- `POST /api/v1/jobs/upload` — authenticated multipart `.docx` upload; required ClamAV scanning fails closed. The response does not claim formatting or content checks have completed.

The local encrypted file backend is for development only. Use private object storage with per-tenant envelope encryption/KMS for production.

## Architecture
```text
React/Vite web app ──▶ FastAPI API ──▶ PostgreSQL (RLS)
                         │
                         ├──▶ encrypted object-storage abstraction
                         ├──▶ queue ──▶ network-isolated DOCX worker ──▶ docx_engine
                         └──▶ AI gateway (optional; tenant consent; no raw DOCX bytes)
```
The engine in `packages/docx_engine` must remain independent of network, database and AI code. See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/CONTENT_PRESERVATION.md`](docs/CONTENT_PRESERVATION.md).

## Development status
This checkpoint includes password login, opaque server-side sessions, mandatory TOTP MFA enrollment for organisation owners/admins, CSRF checks, tenant/centre routes, authenticated DOCX upload, ClamAV TCP scanning, and encrypted local development storage. Database-backed behavior still requires migration and PostgreSQL integration tests. The encrypted local storage adapter is shared between API and worker in the Compose demo through a named volume, but it is not the production S3/KMS design. The queue/worker pipeline still needs supervised outbox recovery, leases/stale recovery, and end-to-end integration verification.

## Documentation
- [`docs/MASTER_PROMPT.md`](docs/MASTER_PROMPT.md) — controlling enterprise build requirements
- [`docs/CONTINUATION_PROMPT_DAY7.md`](docs/CONTINUATION_PROMPT_DAY7.md) — next checkpoint
- [`docs/DAY5_DAY6_HANDOVER.md`](docs/DAY5_DAY6_HANDOVER.md) — AI gateway and photo-reference handover
- [`docs/PHOTO_FORMAT_REVIEW_DAY6.md`](docs/PHOTO_FORMAT_REVIEW_DAY6.md) — human review workflow for supplied photos
- [`docs/CONTINUATION_PROMPT.md`](docs/CONTINUATION_PROMPT.md) — instructions for the next coding checkpoint
- [`docs/ENTERPRISE_DESIGN_ADDENDUM.md`](docs/ENTERPRISE_DESIGN_ADDENDUM.md) — v0-to-enterprise reconciliation
- [`docs/SECURITY.md`](docs/SECURITY.md) — security controls
- [`docs/API.md`](docs/API.md) — current identity, tenant/centre, and upload endpoints
- [`docs/DAY2_AUTH_UPLOAD_HANDOVER.md`](docs/DAY2_AUTH_UPLOAD_HANDOVER.md) — exact checkpoint handover
- [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) — explicit gaps
- [`docs/PROGRESS.md`](docs/PROGRESS.md) — verified status and next steps
- [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md) — test commands, release gates, and manual acceptance

## Security disclosure
Do not use this checkpoint as a production service. Do not expose it publicly or upload confidential examination material until PostgreSQL migration/RLS tests pass, public bootstrap and login rate limits are deployed, production private object storage/KMS replaces local storage, retention/deletion and worker sandboxing are wired, and the full security test suite has been reviewed.


## Day 3 / Day 4 checkpoint

- Deterministic formatting and independent verification remain in `packages/docx_engine`; approved rules only.
- Versioned profile endpoints are available under `/api/v1/profiles` for draft creation, approval, activation, and listing.
- Batch creation is available at `POST /api/v1/batches`; content-free job status/report metadata is available at `GET /api/v1/jobs/{job_id}`.
- `apps/api/app/jobs/state_machine.py` defines the legal processing transitions, and `apps/api/app/jobs/service.py` provides the audited tenant-scoped transition adapter for trusted worker code.
- Owner-supplied reference papers are kept outside shared release ZIPs and should remain private local reference only. They are not test fixtures and must not be sent to an AI provider or committed to a public repository.
- Current test checkpoint: `python -m pytest tests/unit tests/security -q` — 102 passed. PostgreSQL-backed integration and queue-driven end-to-end processing remain unverified/incomplete.
- Next: implement the Day 5 AI gateway under `docs/CONTINUATION_PROMPT_DAY5.md`.


## Latest development checkpoint

Day 7 adds tenant-persisted AI consent history and an atomic monthly token-budget service with a PostgreSQL migration. See `docs/DAY7_HANDOVER.md` and `docs/CONTINUATION_PROMPT_DAY8.md`. Database migration/RLS/concurrency behavior still requires verification against a configured PostgreSQL environment; do not treat this checkpoint as production-ready.


### Current checkpoint
See [`docs/DAY8_HANDOVER.md`](docs/DAY8_HANDOVER.md) for the exact Day 8 changes and verification limits. Run PostgreSQL tenancy tests against a real PostgreSQL server; skipped database tests are not evidence that database security has passed.

### Day 11 update — secure download boundary

The API now has a tenant-bound AES-GCM local development storage adapter and a protected output-download route. Download is allowed only for a `complete` job with a `ready` verification report and a matching SHA-256 output digest. Synthetic tests cover tampering, tenant binding, path traversal, weak secrets, and unauthenticated route access. This does **not** mean the queue/worker pipeline is complete: output production end-to-end verification, production private object storage/KMS, retention, and live PostgreSQL integration remain outstanding. See `docs/DAY11_HANDOVER.md` and `docs/CONTINUATION_PROMPT_DAY12.md`.


## Current checkpoint

Day 21 adds reserved per-attempt output keys, explicit audited administrator retry, source/profile revalidation, and a migration through `0008`. See `docs/DAY21_HANDOVER.md` and `docs/KNOWN_LIMITATIONS.md`. The frontend is still a shell; live PostgreSQL/Redis/Docker and full upload-to-download verification remain outstanding.

### Day 30 — container integration hardening

See [`docs/DAY30_HANDOVER.md`](docs/DAY30_HANDOVER.md) and [`docs/DAY30_BACKEND_INTEGRATION.md`](docs/DAY30_BACKEND_INTEGRATION.md). API/worker images now have explicit runtime dependencies and a shared non-root private-storage group; the API has a readiness healthcheck. Run `./scripts/verify_local_stack.ps1` on Windows with Docker Desktop to perform live Compose and PostgreSQL RLS verification. Those live checks have **not** been run in this execution environment.


## November 4, 2026 — school identity and multi-user readiness
- React/Vite workspace now carries the Dawood Public School emblem cropped from the supplied examination scan. The image is a low-resolution scan-derived placeholder; obtain the official PNG/SVG for a production-quality mark.
- Authentication UI includes the existing server-side password session, CSRF cookie, administrator TOTP enrollment, role-aware navigation, expired-session handling and cross-tab sign-out notification. No session token is broadcast to other tabs.
- Backend endpoints enforce tenant-scoped session/RLS context and role checks for profile/centre administration. UI hiding is not a substitute for API authorization.
- Automated local checks: Python compile and 195 non-PostgreSQL tests passed; frontend source audit and 9 contract tests passed. Full TypeScript build could not be run because npm dependency installation timed out in this environment.
- The app has no user invitation/management screen yet. Do not promise 5–10 staff onboarding from the UI until account provisioning is implemented. A real 10-user concurrent API/worker test and PostgreSQL RLS suite are still required.

## November 14 continuation documentation
- [`CLAUDE_START_HERE.md`](CLAUDE_START_HERE.md) — start here when continuing with Claude Code.
- [`docs/PROJECT_BUILD_LOG_AND_CURRENT_STATE.md`](docs/PROJECT_BUILD_LOG_AND_CURRENT_STATE.md) — project build history and verified current state.
- [`docs/PROFESSIONAL_COMPLETION_BLUEPRINT.md`](docs/PROFESSIONAL_COMPLETION_BLUEPRINT.md) — detailed requirements to complete the full product professionally.
- [`docs/CLAUDE_CONTINUATION_MASTER_PROMPT.md`](docs/CLAUDE_CONTINUATION_MASTER_PROMPT.md) — execution prompt for Claude Code.
- [`docs/FILE_DOCUMENTATION_STANDARD.md`](docs/FILE_DOCUMENTATION_STANDARD.md) — documentation standard for every maintained source/config/test file.
- [`docs/FILE_CATALOG.md`](docs/FILE_CATALOG.md) — source-file navigation catalog.
