# QA Baseline and Defect Register — 11 December 2026

**Scope:** Stage 0 audit of `ExamFormatterAI-CLAUDE-QA-AND-PRODUCTION-COMPLETE-2026-12-11.zip`, as received, before broad changes.
**Auditor:** Claude Code (Opus 5.5), cloud container.
**Status vocabulary:** PASS, FAIL, SKIP, BLOCKED, NOT RUN. Nothing below is claimed as passing unless it was executed here.

## 1. What was received

| Item | Value |
|---|---|
| Archive | `ExamFormatterAI-CLAUDE-QA-AND-PRODUCTION-COMPLETE-2026-12-11.zip`, 262 files, 418.6 KB |
| Git | Not a git repository (no branch, commit or status available) |
| OS | Ubuntu 24.04.5 LTS (container) |
| Python | 3.13.18 (project targets ≥3.12; Docker images use 3.12) |
| Node / npm | 22.23.5 / 10.9.9 |
| Docker | 29.9.3 (daemon started manually inside the container) |
| PostgreSQL | 16 (local throwaway cluster on port 5433, roles `exam_owner`, `exam_app`) |
| Redis | `redis-server` available locally |
| ClamAV | Not installed locally; `clamav/clamav:stable` image used for the live stack |

Secrets/data check: no `.env`, keys, real exam papers or student data were found in the archive. `.env.example` uses placeholders only. The only binary asset is `frontend/public/dawood-emblem-scan.png` (school emblem).

## 2. Baseline commands and results (unmodified source)

| # | Command | Exit | Result |
|---|---|---|---|
| B1 | `pip install -e ".[dev]"` (Makefile `install`, CI step) | 1 | **FAIL** — setuptools flat-layout discovery error (QA-003) |
| B2 | `pytest tests -q` without PostgreSQL | 0 | 198 PASS, 19 SKIP (PostgreSQL unreachable) |
| B3 | `pytest tests -q` with PostgreSQL 16 + roles as in CI | 1 | 198 PASS, **19 ERROR** — `alembic upgrade head` fails in migration 0001 (QA-001) |
| B4 | Same after fixing QA-001 | 1 | 214 PASS, **3 FAIL** — consent inserts violate NOT NULL `event_no` (QA-002) |
| B5 | Same after fixing QA-002 | 0 | **217 PASS**, 0 FAIL, 0 SKIP |
| B6 | `ruff check .` | 1 | **FAIL** — 93 findings (23 import order, 13 unused imports, 23 B008, 1 F823 undefined-local, …) |
| B7 | `mypy packages/docx_engine/src --ignore-missing-imports` | 0 | PASS (14 files) |
| B8 | `pip-audit` on declared dependencies | 0 | PASS — no known vulnerabilities |
| B9 | `npm ci` | — | **BLOCKED** — no `package-lock.json` (CI `npm ci` cannot succeed) |
| B10 | `npm install`; `npm run audit:source`; `npm test` | 0 | PASS (source audit; 10/10 contract tests) |
| B11 | `npm run typecheck` | 2 | **FAIL** — `src/App.tsx(28,369): Cannot find name 'flash'` |
| B12 | `npm run build` | 2 | **FAIL** — same TypeScript error; no production bundle |
| B13 | `npm audit` | 0 | PASS — 0 vulnerabilities |
| B14 | Docker Compose stack | — | NOT RUN at baseline (requires `.env`; see QA-017) |
| B15 | End-to-end upload → download | — | NOT RUN at baseline: no job list, frontend does not build |

## 3. Inventory summary

* **API** (`apps/api/app`): 6 routers — auth (bootstrap, login, me, MFA setup/verify, logout), tenancy (organization, centres list/create), uploads (`POST /jobs/upload`), batches/jobs (create batch, job detail, retry, download), profiles (create, list, approve, activate), health (live, ready, meta).
* **Database:** 13 tables, 8 Alembic revisions, RLS on every tenant table, append-only hash-chained audit log, SECURITY DEFINER pre-login resolvers.
* **Worker** (`apps/worker_docx`): Redis Streams consumer, transactional outbox relay, processing leases, stale-lease recovery, operator retry, sandbox runner (unused by consumer).
* **Engine** (`packages/docx_engine`): package validation, block extraction, inventory/findings, deterministic formatter (font + size only), independent verifier (I1–I7, S1, C1).
* **AI gateway** (`apps/ai_gateway`): policy, schema gate, OpenAI-compatible provider, heuristic fallback. Not wired into the worker or API.
* **Frontend:** one 35 KB minified-style `App.tsx`, `lib/api.ts`, `styles.css`. Screens: sign-in/bootstrap/MFA, dashboard (all metrics shown as "—"), upload, job lookup **by typing a job UUID**, profiles, paper standard (static), settings.

## 4. Defect register (prioritised)

Severity: **Critical** blocks deployment or breaks a safety/security guarantee; **High** blocks a core user journey; **Medium** degrades security, reliability or usability; **Low** hygiene.

| ID | Sev | Area | Defect | Evidence | Status |
|---|---|---|---|---|---|
| QA-001 | Critical | DB | Migration 0001 builds RLS statements from the *live* model table list, so a fresh database fails (`queue_outbox` does not exist). No new install can migrate. | B3 | Fixed |
| QA-002 | Critical | DB/AI | ORM inserts NULL into `tenant_ai_consents.event_no`, ignoring the DB sequence default; consent grant/revoke always fails. | B4 | Fixed |
| QA-003 | High | Build | `pip install -e .` fails (flat-layout discovery); Makefile and CI install step broken. | B1 | Fixed (milestone 1) |
| QA-004 | Critical | Security | `POST /auth/bootstrap` is unauthenticated and unlimited: anyone who can reach the API can create organisations at any time. | Source `auth.py` | Fixed (milestone 1) |
| QA-005 | High | Jobs/RBAC | Jobs have no centre. Upload never sets a batch/centre, so centre managers can never see any job, and centre scoping is unenforceable. | Source `uploads.py`, `batches_jobs.py` | Fixed (milestone 1) |
| QA-006 | High | API | No job list, history, filtering or dashboard summary endpoint; the UI can only find a job by its UUID and shows "—" for all metrics. | Route inventory | Fixed (milestone 1) |
| QA-007 | High | Identity | No staff lifecycle: cannot invite, activate, deactivate users, change roles, reset passwords or revoke sessions. Only the bootstrap owner can ever sign in. | Route inventory | Fixed (milestone 1) |
| QA-008 | High | Worker | Outbox relay and stale-lease recovery run only for tenants listed in `EXAM_OUTBOX_TENANT_IDS` (unset in Compose). If the upload fast-path publish fails, the job is stuck forever and stale jobs are never recovered. | `consumer.py` | Fixed (milestone 1) |
| QA-009 | Medium | API | `upload_docx` is `async` but performs blocking ClamAV socket I/O, Argon2-free but heavy ZIP validation, disk writes and DB calls on the event loop; one upload stalls every other request. | Source | Fixed (milestone 1) |
| QA-010 | Medium | Security | No IP/tenant rate limiting on login or bootstrap; unknown-user logins skip Argon2 (timing-based email enumeration). | Source | Fixed (milestone 1) |
| QA-011 | Medium | API/UI | Verification report projection drops check titles and findings, so users cannot see *why* a job needs review. | `_safe_report` | Fixed (milestone 1) |
| QA-012 | Medium | RBAC | Job access logic is duplicated and wrong for multi-role users (an `org_admin` who is also `teacher` is restricted to own jobs). | `batches_jobs.py` | Fixed (milestone 1) |
| QA-013 | Medium | Audit | No API to view audit events; audit chain cannot be inspected by administrators. | Route inventory | Fixed (milestone 1) |
| QA-014 | High | Privacy | Retention not implemented: `expires_at` never set, originals and outputs kept forever; no job deletion. Tenant `retention_hours` has no effect. | Source | Fixed (milestone 1) |
| QA-015 | Medium | Profiles | Profiles can only be created at v1; no new-version workflow; creator can approve own draft. | `profiles.py` | Partly fixed: new-version workflow (M1); paper release has separation of duties (M2); profile self-approval still allowed |
| QA-016 | Critical | Frontend | TypeScript build fails; no lockfile; job lookup by UUID only; placeholder metrics; settings page has no mutations; monolithic unreadable source. | B9–B12 | Fixed (milestone 1) |
| QA-017 | Medium | Ops | Compose requires MinIO credentials for an unused service; web and API on different origins; no reverse proxy/TLS guidance; `scripts/pg_test_up.sh` never runs `initdb` or creates roles. | Compose, script | Fixed (milestone 1) |
| QA-018 | Low | Hygiene | 93 ruff findings incl. one F823 (undefined local) in tests. | B6 | Fixed (milestone 1) |
| QA-019 | Medium | Worker | Consumer runs the engine in-process; the resource-limited `runner.py` sandbox is never used. Container limits (512 MB, 1 CPU, no network) are the only guard. | `consumer.py` | Open (documented; container limits only) |
| QA-020 | Info | AI | AI gateway is not wired to any route or worker; only an OpenAI-compatible provider exists. AI is OFF. Correct for now. | Source | Documented |
| QA-021 | Medium | Upload | Filename regex rejects ordinary names (brackets, apostrophes, non-Latin letters) — staff cannot upload `Chemistry (Paper 2).docx`. | `intake.py` | Fixed (milestone 1) |
| QA-022 | Low | Config | Default `allowed_origins` omits the Vite dev port 5173. | `config.py` | Fixed (milestone 1) |

## 5. Honest position at baseline

The back-end security foundation (RLS, opaque sessions, CSRF, MFA, append-only audit chain, fail-closed verifier) is real and well tested at unit/integration level once QA-001/002 are fixed. The product was **not operational**: a fresh database could not be migrated, the frontend could not be built, only one user per organisation could ever exist, and there was no way to list jobs.

Progress, fixes and later test results are recorded in `docs/MILESTONE_REPORT_2026-12-11.md`.
| QA-023 | Critical | Storage | Found during live E2E: API created tenant folders 0700, so the worker (different uid) could not read uploads and every live job failed. Fixed with a shared group, setgid 2770 folders and 0640 files; regression test added. | Live stack | Fixed (milestone 1) |
| QA-024 | Medium | Security | Per-IP login limit 20/5 min would lock out a staff room behind one NAT address. Raised to 60/5 min; per-account limit stays 10/5 min. | Live stack | Fixed (milestone 1) |
