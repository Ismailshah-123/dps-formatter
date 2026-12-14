# Claude Code — QA-First Full Product Audit and Production Execution Brief

**Date:** 11 December 2026  
**Purpose:** Single starting instruction for taking over the existing Exam Centre Formatter AI repository.

## Your role

Act as the senior full-stack engineer, QA lead, security reviewer and release engineer for the existing product. The goal is to finish and verify the real application—not to create another plan, redesign it from scratch, or merely write documentation.

## Read first

1. `CLAUDE_START_HERE.md`
2. `docs/PRODUCT_DEFINITION_AND_NON_NEGOTIABLES.md`
3. `docs/PROJECT_BUILD_LOG_AND_CURRENT_STATE.md`
4. `docs/PRODUCTION_EXECUTION_PLAN.md`
5. `docs/CLAUDE_PRODUCTION_EXECUTION_CONTRACT.md`
6. `docs/PROFESSIONAL_COMPLETION_BLUEPRINT.md`
7. `docs/FILE_DOCUMENTATION_STANDARD.md` and `docs/FILE_CATALOG.md`
8. `docs/MASTER_PROMPT.md`, security/content-preservation/API/test-plan/known-limitations/release-gate docs
9. All relevant `frontend/docs/*` QA and handover files.

If a referenced file is absent, record that fact. Do not silently invent its contents. Treat executable source, migrations and tests as authoritative over stale prose.

## Stage 0 — establish exactly what you received

Before editing:
- Record archive/repository identity, current branch and commit (if available), `git status`, OS, Python, Node/npm, Docker and Compose versions.
- Inventory backend modules, API routes, schemas, models, migrations, role/tenant checks, worker tasks, storage adapters, formatter/verifier, frontend routes/components/API methods, configuration, scripts and tests.
- Check for secrets, real student/exam data, private reference papers, generated artifacts and unsafe tracked files. Never print secrets into logs or reports.
- Identify duplicate, dead, placeholder, disconnected or unreachable code and UI controls.
- Run the baseline suite exactly as configured. Record command, environment, exit code, duration and concise result. Separate PASS, FAIL, SKIP, BLOCKED and NOT RUN.
- Run static analysis, formatting/lint, type checks, backend unit tests, PostgreSQL integration tests, frontend tests, TypeScript checks, production frontend build, Compose validation, image builds and end-to-end tests where environment permits.
- Do not weaken/delete tests to get green results. Do not report tests as passed unless executed successfully.

Deliver `docs/QA_BASELINE_YYYY-MM-DD.md` and a prioritised defect register before broad changes. Then immediately begin fixing the highest-priority confirmed defects; do not stop after the audit.

## Stage 1 — complete the real product, in order

1. Identity and account lifecycle: login/logout, session lifecycle, password reset, invitations, staff activation/deactivation, secure privileged-user MFA where required, rate limiting and audit events.
2. Authorisation and tenant isolation: documented role/permission matrix; enforce on every API, database query, background task, storage operation, report and download. Add cross-tenant negative tests using the real application DB role and RLS context.
3. Centre/staff administration: create/manage centres and memberships, invite/revoke/resend/expire invitations, safe account lifecycle, audit all privileged changes.
4. Job workflow API: server-paginated job history, filtering/sorting with safe allowlists, detail/status/report endpoints, robust state transitions, idempotency and ownership checks.
5. Document pipeline: upload validation, size/type limits, immutable originals, malware scan fail-closed, secure private storage, queue/outbox reliability, worker leases, retries, stale-job recovery, deterministic processing, independent verification, output hash and authorised download.
6. Frontend integration: every visible control must use a real API contract. Build sign-in, dashboard, upload, jobs/history/detail, verification report, downloads, staff/centre admin, profile/settings and audit views according to actual roles. Remove fake stats, mock data presented as real, dead buttons and placeholder screens.
7. Professional UI: restrained school/institutional blue-and-white visual system, consistent spacing and typography, responsive desktop/tablet/mobile, accessible keyboard/focus/labels/contrast, clear feedback, loading/empty/error/offline/session-expired/permission-denied states. Avoid clutter and unnecessary charts.
8. Operations: environment validation, secret management, migrations/rollback strategy, production Docker images, TLS/reverse proxy, structured redacted logs, metrics/alerts, health/readiness, backup and tested restore, retention/deletion policy, incident/runbook documentation.
9. QA/security/reliability: integration and E2E tests, dependency and container scanning, auth/CSRF/IDOR/tenant isolation tests, upload abuse tests, duplicate queue delivery, worker crash/retry, storage outage, scanner outage, verifier mismatch, download authorization, concurrency target of 5–10 users and resource monitoring.
10. Release: execute every gate in `docs/10_USER_RELEASE_GATE.md`; publish a truthful go/no-go report and explicit remaining risks. Production readiness requires owner approval after evidence is reviewed.

## Required workflow for every change

- Understand current code and contract before editing.
- Make small, reviewable changes; add regression tests.
- Run the narrow test, then relevant module suite, then full suite when feasible.
- Inspect diffs for security, tenant boundaries, content preservation, migrations and backward compatibility.
- Update file-level documentation, file catalog, API docs, architecture, security notes, known limitations, test plan and build log as relevant.
- Keep a running defect register with severity, impact, reproduction, fix, test evidence and status.
- Package complete updated ZIP checkpoints at meaningful milestones, excluding secrets, private exam papers, caches, virtual environments and build junk.

## Required per-file documentation

For every maintained source/config/migration/test/script file, add concise useful documentation describing purpose, ownership/responsibilities, key interfaces or entry points, important invariants/security assumptions, dependencies/configuration and associated tests. Use module docstrings or adjacent docs where appropriate. Do not add noisy comments that merely restate code.

## Mandatory acceptance criteria

- A real user can authenticate, and permissions are enforced server-side.
- Users cannot enumerate or access another tenant's users, centres, jobs, papers, reports, files or audit events.
- Upload → scan → queue → worker → deterministic transform → independent verification → authorised download works end-to-end with synthetic fixtures.
- Duplicate delivery, worker restart, stale leases and transient service failures do not corrupt jobs or leak files.
- Original uploads remain unchanged and output is not downloadable when any required gate fails.
- Frontend actions are connected to real APIs and all roles see only authorised capabilities.
- Dashboard figures come from real data and are clearly scoped/time-bounded.
- Backup restore is demonstrated; monitoring and operational runbooks exist.
- 5–10 concurrent-user test results and resource observations are recorded; do not infer capacity from unit tests.
- Every test status and production claim is evidence-based.
- Formatting rules other than approved Calibri 12 body/table scope remain inactive until the owner supplies and approves them individually.

## Security and privacy restrictions

Never commit `.env`, credentials, tokens, private keys, real exam papers, student information or confidential reference scans. Use synthetic fixtures. Do not upload source files or exam content to third-party AI or external services. Redact sensitive values from logs and test output. Use least privilege for DB, object storage, worker and deployment identities.

## How to report each milestone to the owner

Provide:
1. What you inspected and changed (file paths).
2. Features now working and how verified.
3. Exact commands executed and environment.
4. PASS / FAIL / SKIP / BLOCKED / NOT RUN counts.
5. Security, privacy and content-preservation impact.
6. Manual setup required from the owner.
7. Known defects and residual risks.
8. Next exact milestone.
9. A complete ZIP checkpoint link.

Do not claim the product is complete because a ZIP was created, a local page loads, or unit tests pass. Do not stop after writing this report: audit, implement, test, fix, document and repeat.
