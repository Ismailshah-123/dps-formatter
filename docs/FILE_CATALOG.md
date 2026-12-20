# Maintained File Catalog

This catalog is a navigation aid for the current source checkpoint. It describes the responsibility suggested by the current file path/name and repository architecture; Claude must verify each implementation before relying on it. Update this catalog whenever files are added, removed or materially changed.

## Root and project configuration

| Path | Responsibility |
|---|---|
| `README.md` | Product overview, setup, current status and documentation entry points. |
| `INTEGRATED_PROJECT_README.md` | Integrated-project handover and combined setup context. |
| `CLAUDE_START_HERE.md` | Ordered reading instructions and owner priorities for the next developer. |
| `pyproject.toml` | Python package metadata, dependencies, pytest configuration and Ruff rules. |
| `Makefile` | Common developer task shortcuts; verify each target before use. |
| `.env.example` | Names and example placeholders for runtime configuration; never put real secrets here. |
| `.gitignore` | Excludes local secrets, caches and generated artifacts from version control. |
| `docker-compose.yml` | Local multi-service development topology, volumes, networks and health dependencies. |
| `.github/workflows/ci.yml` | CI workflow definition; verify PostgreSQL and frontend gates are not silently skipped. |

## AI gateway — `apps/ai_gateway/`

| Path | Responsibility |
|---|---|
| `__init__.py` | Python package marker. |
| `classify.py` | Optional document-block classification/advisory orchestration; must never mutate DOCX. |
| `copilot.py` | Optional user-facing AI assistance/proposal logic; enforce consent and advisory-only behavior. |
| `policy.py` | AI enablement, tenant consent and policy gate decisions. |
| `schemas.py` | Strict schemas for model inputs/outputs; reject unknown or unsafe output. |

## API service — `apps/api/`

| Path | Responsibility |
|---|---|
| `Dockerfile` | Builds the API runtime image with explicit dependencies and non-root execution. |
| `alembic.ini` | Alembic migration configuration. |
| `app/main.py` | FastAPI application construction, middleware and router registration. |
| `app/api/routes/auth.py` | Authentication, bootstrap, login, MFA, current-user/session and logout routes. |
| `app/api/routes/batches_jobs.py` | Batch/job status, retry and download route boundary. Holds the fixed, content-free catalogue of check titles (I1-I7, S1, C1, L1-L13) and finding explanations; a report the strict projection cannot validate is refused (503), so every engine change must keep `tests/unit/test_report_catalogue.py` green. |
| `app/api/routes/health.py` | Health and readiness endpoints. |
| `app/api/routes/profiles.py` | Formatting-profile lifecycle API. |
| `app/api/routes/tenancy.py` | Organisation and centre operations. |
| `app/api/routes/uploads.py` | Authenticated upload and intake API. |
| `app/auth/dependencies.py` | Request authentication, current-user and permission dependencies. |
| `app/auth/security.py` | Password, session, MFA, CSRF and related security primitives. |
| `app/core/audit_chain.py` | Append-only/tamper-evident audit-chain operations. |
| `app/core/config.py` | Typed application settings and environment configuration. |
| `app/core/errors.py` | Safe API error types and response mapping. |
| `app/core/logging.py` | Structured, privacy-conscious logging configuration and redaction. |
| `app/db/ai_controls.py` | Persistence/service logic for tenant AI consent and budgets. |
| `app/db/models.py` | SQLAlchemy persistence models. |
| `app/db/rls.py` | PostgreSQL tenant/role session context and RLS integration. |
| `app/db/session.py` | Database engine, session and transaction setup. |
| `app/intake.py` | Upload intake validation and secure staging coordination. |
| `app/jobs/profile_validation.py` | Validation of profile references and approved profile constraints. |
| `app/jobs/recovery.py` | Job/outbox recovery support. |
| `app/jobs/service.py` | Audited job lifecycle service and trusted state transitions. |
| `app/jobs/state_machine.py` | Legal job states and transition rules. |
| `app/profiles/__init__.py` | Profile package marker/exports. |
| `app/storage/backend.py` | Storage interface/abstraction used by API and worker. |
| `app/storage/local_encrypted.py` | Encrypted local development storage adapter; not production KMS storage. |
| `migrations/env.py` | Alembic environment and database URL selection. |
| `migrations/script.py.mako` | Template for new Alembic migration revisions. |
| `migrations/versions/0001_initial_schema.py` | Initial application schema migration. |
| `migrations/versions/0002_auth_sessions.py` | Authentication/session schema migration. |
| `migrations/versions/0003_tenant_ai_controls.py` | Tenant AI-control persistence migration. |
| `migrations/versions/0004_consent_ordering.py` | AI consent ordering/correctness migration. |
| `migrations/versions/0005_queue_outbox.py` | Transactional queue/outbox schema migration. |
| `migrations/versions/0006_outbox_retry_schedule.py` | Outbox retry scheduling migration. |
| `migrations/versions/0007_job_processing_leases.py` | Worker processing lease migration. |
| `migrations/versions/0008_processing_output_reservation.py` | Output reservation/idempotency migration. |

## DOCX worker — `apps/worker_docx/`

| Path | Responsibility |
|---|---|
| `Dockerfile` | Builds the isolated worker image and runtime dependencies. |
| `__init__.py` | Worker package marker. |
| `consumer.py` | Consumes queue events and dispatches processing. |
| `leases.py` | Claims/renews/releases processing leases and fences stale workers. |
| `operator_recovery.py` | Guarded operator recovery/retry operations. |
| `process_job.py` | Coordinates a job's document-processing lifecycle. |
| `queueing.py` | Queue/outbox event publishing and consumption helpers. |
| `runner.py` | Executes DOCX processing within the worker safety boundary. |

## Deterministic DOCX engine — `packages/docx_engine/src/docx_engine/`

| Path | Responsibility |
|---|---|
| `__init__.py` | Public package exports/version surface. |
| `__main__.py` | Command-line entry point. |
| `blocks.py` | Stable block extraction/identification and role inventory. |
| `errors.py` | Engine-specific validation and processing errors. |
| `formatter.py` | Deterministic application of approved formatting rules. |
| `inventory.py` | Document/package inventory and structural inspection. |
| `ooxml.py` | WordprocessingML/OOXML-specific operations. |
| `package.py` | DOCX ZIP package validation and safe package handling. |
| `pipeline.py` | High-level deterministic inspect/format/verify orchestration. |
| `profile.py` | Formatting profile schema, validation and rule representation. |
| `survey.py` | Inspection/survey output for document structures. |
| `verify.py` | Independent post-format content/structure verification (I1-I7, S1, C1; runs L1-L13 when layout rules are active, on views aligned around answer blocks). |
| `layout.py` | Layout stage: page size/margins, single header "title Page N of M" with PAGE + PAGEREF LastPage, numbering start, footer removal, highlight/colour cleanup (Urdu runs too when enabled), lineRule fix, then marks, MCQ, fit, answer lines, keep, blank-gap findings. Only confirmed rules. |
| `answer_lines.py` | Engine 0.3.0: typed answer lines after a question with marks redrawn as dotted lines counted from the marks (1->2, 2->3, 3->4, +1, max 12); never invents lines. Shared by formatter and verifier (L11). |
| `mcq.py` | Engine 0.3.0: MCQ options typed on one line put one per line (line break replaces the separator; text and labels unchanged); option groups and lettered lists for keep; verifier normal form and L12. |
| `fit.py` | Engine 0.3.0: tables and inline pictures wider than the text width scaled down proportionally; verifier width stripping and L13. |
| `gaps.py` | Engine 0.3.0: reports a page of empty lines before Q1 (BLANK_PAGE_BEFORE_FIRST_QUESTION) or a long empty gap (LONG_BLANK_GAP); never removes anything. |
| `layout_metrics.py` | Printed-height estimates of paragraphs (size, line spacing, space before/after through styles) used by gaps.py. |
| `keep.py` | Keep-together: question/part lines (English and Urdu labels) kept with what follows, answer paragraphs never glued onward, MCQ option groups kept with their question; L10. |
| `marks.py` | Marks flush right at a right tab at the text width (left-to-right paragraphs only); L9. |
| `verify_layout.py` | Comparison views that remove exactly the allowlisted layout markup, source/output alignment around answer blocks, plus checks L1-L13 (page, header, header text, LastPage bookmark, line rules, cleanup, package relationships, equations, marks, keep, answer lines, MCQ, fit). |
| `templates.py` | Built-in profile templates from the owner's rule books (senior, junior, large print, shared). Creating from a template makes a DRAFT that still needs approval and activation. |
| `version.py` | Engine version metadata. |
| `xmlutil.py` | Safe XML parsing and utility functions. |

## Frontend — `frontend/`

| Path | Responsibility |
|---|---|
| `package.json` | Frontend scripts and npm dependencies. |
| `index.html` | Vite HTML entry document and metadata. |
| `vite.config.ts` | Vite development/build configuration. |
| `tsconfig.json` | TypeScript project references/base compiler settings. |
| `tsconfig.app.json` | Application TypeScript compiler settings. |
| `tailwind.config.js` | Tailwind theme/content configuration. |
| `postcss.config.js` | PostCSS plugin configuration. |
| `components.json` | UI component tooling configuration. |
| `Dockerfile` | Frontend build/runtime image. |
| `nginx.conf` | Static frontend serving and SPA routing configuration. |
| `.env.example` | Frontend public environment variable placeholders; never expose secrets. |
| `.gitignore` | Frontend generated/dependency exclusions. |
| `README.md` | Frontend setup and implementation notes. |
| `src/App.tsx` | Main application routes, workspace shell and page composition. |
| `src/main.tsx` | React application bootstrap and root rendering. |
| `src/styles.css` | Global styles, design tokens and shared visual rules. |
| `src/lib/api.ts` | Browser API client, credentials, CSRF and typed request helpers. |
| `src/vite-env.d.ts` | Vite environment type declarations. |
| `scripts/source-audit.mjs` | Static source audit for frontend safety/conventions. |
| `tests/frontend-contract.test.mjs` | Node-based frontend/API contract and source behavior tests. |

### Frontend documentation — `frontend/docs/`

| Path | Responsibility |
|---|---|
| `API_CONTRACT_TEMPLATE.md` | Template for documenting frontend-consumed API contracts. |
| `CLAUDE_BACKEND_INTEGRATION_PROMPT.md` | Instructions for connecting frontend to backend APIs. |
| `CLAUDE_NEXT_PHASE_PROMPT.md` | Frontend next-phase execution prompt. |
| `DEVILS_ADVOCATE_REVIEW.md` | Critical review of frontend assumptions and gaps. |
| `FORMAT_RULE_MATRIX.md` | Frontend-visible formatting rule approval matrix. |
| `FRONTEND_HANDOFF_FOR_CLAUDE.md` | Frontend implementation handover. |
| `FRONTEND_VISUAL_QA_REPORT.md` | Visual QA findings and limitations. |
| `NEXT_PHASE_ACCEPTANCE_MATRIX.md` | Acceptance criteria for next frontend phase. |
| `NEXT_PHASE_BACKEND_HANDOFF.md` | Backend dependencies needed by frontend. |
| `PRODUCTION_READINESS_GATES.md` | Frontend production/release gate list. |
| `QA_BASELINE.md` | Existing frontend QA baseline. |
| `QA_CHECKLIST.md` | Manual and automated frontend QA checklist. |
| `REFERENCE_DESIGN_REVIEW.md` | Design reference assessment. |
| `REVERSE_ENGINEERED_DAWOOD_FORMAT.md` | Observational reference notes; not permission to activate rules. |
| `ROUTE_MAP.md` | Frontend route/navigation map. |
| `SEO_GEO_AEO_POLICY.md` | Public-facing metadata/content policy, if public pages are used. |
| `VITE_FRONTEND_HANDOFF.md` | React/Vite frontend technical handover. |

## Profiles and infrastructure

| Path | Responsibility |
|---|---|
| `profiles/dawood_public_school/reference_layout_spec.json` | Dawood reference observations and pending/approved status; not itself an active formatter profile. |
| `infra/postgres/init-roles.sh` | Shell entry point for PostgreSQL role/database initialisation. |
| `infra/postgres/init-roles.sql` | SQL role/database initialisation definitions. |
| `scripts/dev.ps1` | Windows PowerShell development helper. |
| `scripts/pg_test_up.sh` | PostgreSQL test environment helper. |
| `scripts/verify_local_stack.ps1` | Windows local Compose/readiness/test verification helper. |

## Tests

| Path | Responsibility |
|---|---|
| `tests/fixtures_synthetic/builders.py` | Builds synthetic DOCX fixtures; do not add real examination papers. |
| `tests/integration/test_job_access_asgi.py` | API-level job access/authorisation integration tests. |
| `tests/integration/test_retry_asgi_security.py` | API-level retry security tests. |
| `tests/security/test_worker_runner.py` | Worker runner hostile-input and sandbox boundary tests. |
| `tests/tenancy/conftest.py` | PostgreSQL tenant-test fixtures and database setup. |
| `tests/tenancy/test_ai_controls.py` | Tenant isolation and AI-control persistence tests. |
| `tests/tenancy/test_rls.py` | PostgreSQL row-level security and audit boundary tests. |
| `tests/unit/test_ai_controls.py` | Unit tests for AI policy controls. |
| `tests/unit/test_ai_gateway.py` | AI schema, policy and fallback tests. |
| `tests/unit/test_api_basics.py` | API middleware, error, headers and configuration tests. |
| `tests/unit/test_auth_security.py` | Password/session/MFA/CSRF security tests. |
| `tests/unit/test_dawood_reference_layout_spec.py` | Ensures reference observations remain distinct and unapproved rules inactive. |
| `tests/unit/test_encrypted_storage.py` | Local encrypted storage adapter tests. |
| `tests/unit/test_engine_formatter.py` | Deterministic formatter behavior tests. |
| `tests/unit/test_engine_layout.py` | Layout stage + L checks: happy path, determinism, missing/too-long title, tamper detection, LibreOffice render of "Page N of M". Synthetic only. |
| `profiles/dawood_public_school/shared_layout_v1.json` | JSON copy of the `dps_shared_layout_v1` template (must equal the engine template; unit-tested). |
| `apps/api/migrations/versions/0011_job_header_title.py` | jobs.header_title typed at upload. |
| `tests/unit/test_engine_package.py` | DOCX package validation/security tests. |
| `tests/unit/test_engine_profile.py` | Profile schema and rule validation tests. |
| `tests/unit/test_engine_survey_cli.py` | Inspection/survey CLI tests. |
| `tests/unit/test_engine_verify.py` | Independent verification and fail-closed tests. |
| `tests/unit/test_intake.py` | Upload intake validation tests. |
| `tests/unit/test_job_state_machine.py` | Job state transition tests. |
| `tests/unit/test_operator_recovery.py` | Operator recovery guardrail tests. |
| `tests/unit/test_outbox_retry.py` | Outbox retry scheduling tests. |
| `tests/unit/test_process_job_helpers.py` | Worker job-processing helper tests. |
| `tests/unit/test_process_job_lifecycle.py` | Worker job lifecycle tests. |
| `tests/unit/test_processing_leases.py` | Lease, expiry and stale-worker fencing tests. |
| `tests/unit/test_queue_consumer.py` | Queue consumer behavior tests. |
| `tests/unit/test_retry_route.py` | Retry route/service behavior tests. |
| `tests/unit/test_storage_backend.py` | Storage interface and adapter contract tests. |

## Documentation

The remaining files under `docs/` are project specifications, decisions, handovers, architecture, security, content-preservation, test plans and historical prompts. Their filenames are intentionally descriptive. Read `docs/PROJECT_BUILD_LOG_AND_CURRENT_STATE.md` and the relevant handover before changing an area. Historical day prompts are historical records, not necessarily the current source of truth.

## Added or rewritten in milestone 1 (2026-12-11)
| File | Purpose |
|---|---|
| apps/api/app/auth/access.py | Central role matrix and job visibility (see ROLE_PERMISSION_MATRIX.md) |
| apps/api/app/core/ratelimit.py | In-memory sliding-window limiter for login/bootstrap/activation |
| apps/api/app/core/access_policy.py | School-only access: staff e-mail domain gate and school-network (CIDR) gate; both required in production |
| scripts/demo_setup.ps1, scripts/demo_setup.sh | One-command local demo: random secrets in .env, start the stack, print the setup token |
| tests/unit/test_access_policy.py | Domain matching, network matching, 403 outside school network, production validation |
| apps/api/app/api/routes/users.py | Staff invite, edit, disable, access links, session revoke, MFA reset |
| apps/api/app/api/routes/audit.py | Audit log listing and hash-chain verification |
| apps/api/app/jobs/retention.py | Job file deletion and retention expiry |
| apps/api/migrations/versions/0009_staff_lifecycle_and_job_scope.py | Activation columns, job centre, indexes, tenant helper functions |
| apps/worker_docx/consumer.py | Worker loop plus maintenance cycle (outbox relay, lease recovery, expiry) |
| frontend/src/** | Rebuilt React app: pages Auth, Dashboard, Upload, Jobs, JobDetail, Staff, Profiles, Audit, Settings |
| frontend/nginx.conf, frontend/Dockerfile | Single-origin web server, proxies /api and /health, security headers |
| docker-compose.yml, docker-compose.proxy-ca.yml | Deployment stack; optional build CA overlay for proxied networks |
| scripts/e2e_stack.py | Live stack end-to-end and concurrency check (synthetic papers) |
| scripts/backup.sh, scripts/restore.sh | Backup and restore (OPERATIONS_RUNBOOK.md) |
| tests/conftest.py, tests/integration/test_api_pg.py, tests/unit/test_ratelimit.py, test_access_matrix.py, test_frontend_api_contract.py | New tests |
| docs/QA_BASELINE_2026-12-11.md, MILESTONE_REPORT_2026-12-11.md, ROLE_PERMISSION_MATRIX.md, OPERATIONS_RUNBOOK.md | Audit, results, permissions, operations |

## Added or rewritten in milestone 2 (2026-12-11)
| File | Purpose |
|---|---|
| apps/api/app/notifications.py | In-app notifications and e-mail outbox (dispatch_pending_emails) |
| apps/api/app/mail_dispatch.py | API background thread that sends queued e-mails when SMTP is set |
| apps/api/app/core/mailer.py | SMTP client (STARTTLS/SSL), no-op when not configured |
| apps/api/app/api/routes/notifications.py | GET notifications, POST mark read |
| apps/api/migrations/versions/0010_release_notifications_sessions.py | Release columns, notifications table, session device info |
| frontend/src/components/Topbar.tsx | Command palette, notification bell, theme and user menus |
| frontend/src/components/motion.tsx, motionFeatures.ts | Framer Motion primitives: page transitions, reveal, staggered cards/lists; honours reduce-motion; features loaded after first paint |
| frontend/src/components/effects.tsx | anime.js effects: dashboard count-up, verified seal, cascading check rows, drop-zone bounce |
| frontend/src/components/PaperScene.tsx | three.js sign-in backdrop (exam sheets settling into a stack); lazy-loaded on wide screens only; still frame for reduce-motion |
| scripts/make_synthetic_paper.py | Synthetic test paper exercising every rule (answer lines, MCQ, wide table/picture, Urdu, equation, optional blank page); used by tests |
| scripts/browser_e2e.mjs | Headless Chrome (DevTools protocol) end-to-end: sign-in backdrop (3D scene or fallback), setup, MFA, profile, invite teacher, upload, verify, download + SHA-256, settled paper page and dashboard screenshots |
| apps/api/app/storage/* | Encrypted local storage backend (AES-GCM per tenant; restored 2026-12-14) |
| tests/unit/test_engine_step3.py | Engine 0.3.0 rules and checks L11-L13, Urdu, blank-page warning (synthetic only) |
| infra/render/Dockerfile | QA-only image: LibreOffice + poppler + Calibri/Cambria-compatible and Noto fonts to render .docx -> PDF -> PNG; not part of the product |
| scripts/render_check.sh | Builds the render image; `render <dir> <file.docx>` (no network) or `test` (runs the tests Windows has to skip) |
| docs/MILESTONE5_REPORT_2026-12-15.md | Milestone 5: exact commands and results, methods chosen, open questions, remaining issues |
| tests/unit/test_report_catalogue.py | Every DPS template x synthetic paper: the real engine report passes the API's strict report projection, and every check id / finding code has a fixed API title or explanation |
| .gitattributes | LF line endings for every text file |
| frontend/src/pages/Releases.tsx, Account.tsx | Release queue; My account |
| docker-compose.https.yml, infra/tls/*, scripts/make_selfsigned_cert.sh | HTTPS front door |
| tests/unit/test_mailer.py; new tests in test_api_pg.py and test_access_matrix.py | Milestone 2 tests |

## Added or rewritten in milestone 6 (2026-12-20)
| File | Purpose |
|---|---|
| apps/worker_docx/heartbeat.py | Worker heartbeat (file for the container healthcheck, Redis key for `/health/ready`) and the hard time limit of one paper |
| apps/worker_docx/consumer.py | Worker loop: reconnects after a Redis outage, finishes the current paper on stop, renews the heartbeat |
| apps/worker_docx/queueing.py | Outbox relay plus `requeue_stranded`: papers whose queue message was lost are queued again, or failed with a notice |
| apps/api/app/core/bounded.py | Time limit for calls to side services, name lookup included |
| apps/api/app/api/routes/health.py | Readiness with worker state; answers in time while side services are down |
| frontend/nginx.conf, infra/tls/nginx-tls.conf | Look the next container up again after an upgrade replaced it |
| scripts/run_tests.py | Every check at the same time in independent parts (one test database per API part) |
| scripts/release_gate.py | The 10-user release gate on a disposable stack: load, isolation, roles, restarts, crashes, outages |
| tests/unit/test_worker_heartbeat.py, test_bounded.py; new tests in test_queue_consumer.py, test_processing_leases.py, test_api_pg.py | Milestone 6 tests |
| docs/MILESTONE6_REPORT_2026-12-20.md | Milestone 6: defects found, exact commands and results, open questions |

## Added in Phase 1 of the master plan (2026-12-20)

| Path | Responsibility |
|---|---|
| docs/CURRENT_PROJECT_AUDIT.md | What the code really does today: findings with proof, compared with earlier reports |
| docs/CURRENT_TEST_RESULTS.md | Baseline test results, the audit's extra checks, and what was not run |
| docs/REMAINING_WORK.md | Work left per phase, with "done when" conditions and questions for the owner |
