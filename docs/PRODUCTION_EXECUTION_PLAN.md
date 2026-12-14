# Production Execution Plan — Exam Centre Formatter AI

**Document date:** 15 November 2026  
**Purpose:** A practical, gated execution plan for Claude Code. This is a target specification, not evidence that the work is already complete.

## 1. Product and release target

Deliver a secure, maintainable, multi-tenant exam-centre application for a controlled school pilot. Staff must be able to sign in, access only their authorised centre, upload a DOCX, see processing status, review an independent verification report, and download an output only when every required gate passes. Administrators must manage centres and staff with auditable actions. The interface must be responsive, accessible, restrained and professional.

Do not call the system production-ready merely because it starts locally or its unit tests pass. Use the release gates in this document and `10_USER_RELEASE_GATE.md`.

## 2. Mandatory engineering rules

1. **Inspect before changing.** Read the repository, git status, migrations, OpenAPI schema, Docker Compose, CI, tests, and all current handover docs. Run baseline checks before edits.
2. **No guessed contracts.** Derive frontend API calls from actual FastAPI routes and schemas. If a required endpoint is missing, implement and test it rather than mocking it in the UI.
3. **No silent scope expansion.** Preserve working behavior. Make small changes with focused tests and update docs alongside code.
4. **Fail closed.** Unknown role, tenant, job state, file type, malware result, formatter rule, or verification result must not grant access or permit download.
5. **Immutable source.** Keep uploaded originals immutable. Never rewrite, correct, translate, paraphrase, reorder, add, remove or infer exam content.
6. **No LLM document writing.** An LLM may only perform explicitly approved, schema-constrained classification or suggestions. It must not write DOCX content or control execution. AI remains disabled by default and confidential content must not leave the centre without explicit authorisation.
7. **Synthetic tests only.** Do not put real exam papers, student details, credentials or private reference scans into tests, CI, logs, screenshots, analytics or public repositories.
8. **Evidence-based status.** Record command, environment, date, result, skipped tests and blockers. Never convert skipped/blocked into passed.
9. **No secrets in source.** Use environment/secret manager values, validate required secrets at startup, and rotate any exposed credentials.
10. **Document maintained files.** Follow `FILE_DOCUMENTATION_STANDARD.md`; update `FILE_CATALOG.md` when the tree changes.

## 3. Phase 0 — establish the true baseline

- Confirm the ZIP/repository revision and capture `git status`, commit hash if available, Python/Node versions, Docker/Compose versions and OS.
- Inventory every route, model, migration, task, worker, React route/component, API client method, environment variable, service and test.
- Run Python formatting/lint/type checks, backend unit tests, PostgreSQL integration tests, frontend source audit, TypeScript check, frontend tests and production build.
- Validate Compose config and build every image. Run the stack in a disposable environment.
- Create a baseline report: passed, failed, skipped, blocked, and not run. Do not repair tests by weakening assertions.
- Reconcile stale handovers against source. Source and executable tests outrank old prose.

**Exit gate:** reproducible baseline report and a prioritised defect list; no coding based solely on old documentation.

## 4. Phase 1 — identity, access and tenant administration

Implement only after inspecting the existing identity model:
- Secure login/logout, session rotation, expiry, revocation and CSRF protection appropriate to cookie-based sessions.
- Password hashing with a modern adaptive algorithm; password reset with single-use, expiring tokens; generic responses to avoid account enumeration; rate limiting and audit events.
- Server-side role and permission matrix for platform owner, organisation/centre administrator, reviewer and operator (final roles must match the existing domain model and owner approval).
- Staff invitation lifecycle: create, resend, expire, accept once, revoke, deactivate, reactivate where authorised.
- Centre membership and tenant scoping on every query, mutation, background task and object-storage operation.
- PostgreSQL RLS as defence in depth; test with the actual application role, not a superuser that bypasses RLS.
- Mandatory MFA for privileged roles if required by the existing security design; recovery codes and reset flow must be secure and audited.
- Prevent privilege escalation, cross-centre IDOR, mass assignment and insecure direct object references.

**Exit gate:** permission matrix tests for allow and deny cases; cross-tenant negative tests; session, CSRF, reset, invitation and rate-limit tests against PostgreSQL-backed integration environment.

## 5. Phase 2 — job history and workflow API

- Design documented, versioned API contracts for job creation/upload, job detail, paginated/filterable job history, status, verification report, retry/cancel where safe, download, and deletion/retention.
- Use stable pagination (cursor or deterministic ordering), bounded page sizes, validated filters and tenant-scoped queries.
- Model job states explicitly; define allowed transitions and idempotency behavior. Reject illegal transitions server-side.
- Persist audit events for actor, centre, action, object ID, timestamp, outcome and correlation ID; never log document text or secrets.
- Add request IDs and consistent structured error responses without leaking stack traces or sensitive data.

**Exit gate:** OpenAPI contract tests, state-transition tests, pagination tests, permission tests and frontend contract tests generated/checked against the actual API.

## 6. Phase 3 — secure document pipeline

Prove the complete synthetic flow: upload → validation → quarantine → malware scan → immutable source storage → queue/outbox → worker lease → deterministic processing → independent verification → report → authorised download → retention/deletion.

Required controls:
- Enforce upload size, extension, MIME and ZIP/OOXML structural limits; defend against ZIP bombs, malformed archives, path traversal, macros/embedded active content and decompression abuse.
- Use random server-generated object identifiers; never trust client filenames as storage paths.
- Quarantine until scanner returns a definitive clean result. Scanner unavailable, timeout or error means block, not clean.
- Use private storage, encryption in transit and at rest, least-privilege service credentials, short-lived authorised downloads and safe content-disposition headers.
- Make queue delivery and worker execution idempotent. Use atomic leases, lease expiry, heartbeat, retry limits, dead-letter handling and stale-job recovery.
- Preserve original input; write output to a separate object. Bind source/output hashes and verifier report to the job.
- Independent verifier checks required package/content invariants. Unsupported or inconclusive structures block download and require human review.
- Ensure retries cannot create duplicate outputs or bypass scan/verification gates.
- Deletion must cover source, output, temporary/quarantine objects and metadata according to approved retention policy; record deletion evidence without retaining content.

**Exit gate:** automated end-to-end synthetic DOCX tests including malformed uploads, scanner failure, duplicate queue delivery, worker crash/restart, stale lease, verifier failure, retry, authorised download, unauthorised download and deletion.

## 7. Phase 4 — formatter safety boundary (rules remain pending)

The formatter must be a deterministic, versioned engine. The only currently confirmed rule is Calibri 12 pt for the agreed body/table scope. Do not activate any other rule until the owner supplies a reference and explicitly approves a measurable rule.

- Separate observed reference facts, proposed rules, approved rules and active rules in versioned profile data.
- Each rule needs scope, exact target properties, exceptions, priority, compatibility notes, approval metadata, profile version and tests.
- Preserve text, punctuation, numbering, option order, marks, tables, equations, images, drawings, hyperlinks, fields, headers/footers and OOXML relationships unless a specifically approved formatting-only transformation proves safe.
- If a transformation risks changing content or unsupported structures, skip that region and report it; do not guess.
- Build golden synthetic fixtures and package-level diff tests. Use Word/LibreOffice render comparison as an additional visual check, never as the only preservation check.

**Exit gate:** no rule active without owner approval; independent verifier and regression suite pass for each activated rule.

## 8. Phase 5 — professional frontend

Build a coherent application, not a collection of attractive mock screens:
- Design system: restrained school/institutional blue, white and neutral surfaces; consistent typography, spacing, borders, states and responsive breakpoints.
- Navigation and screens: sign-in, password reset, MFA, dashboard, upload, job history, job detail/progress, verification report, download, staff management, centre management, profile/security settings and admin/audit views according to role.
- Every control must perform a real authorised action or be clearly disabled with an explanation. No fake data, dead buttons, pretend progress or unsupported settings.
- Use loading, empty, success, validation, network-error, permission-denied, retry and session-expired states.
- Accessible semantic HTML, keyboard navigation, visible focus, labelled controls, contrast, reduced motion and screen-reader status announcements.
- Protect routes in the UI for usability, but rely on backend authorisation for security.
- Do not store session credentials in localStorage. Use the backend's approved secure cookie/session pattern and CSRF mechanism.
- Handle upload progress honestly; poll or subscribe to real server state; avoid duplicate submission; show verification status and why downloads are blocked.
- Never display paper content in telemetry, error reporting, browser logs or analytics.

**Exit gate:** all routes connected to real APIs; no placeholder features; responsive visual QA at agreed desktop/tablet/mobile sizes; keyboard/accessibility review; frontend tests for success and failure paths.

## 9. Phase 6 — operations and deployment

- Separate local, test, staging and production configuration. Fail startup for missing/unsafe production secrets.
- Use pinned dependencies, lockfiles, reproducible builds, non-root containers, minimal images, read-only filesystems where feasible, health/readiness probes and graceful shutdown.
- Separate database migration execution from API startup; use least-privilege database roles and tested migration/rollback strategy.
- Configure TLS, secure headers, origin/CORS allowlist, rate limits, request/body/time limits, private networks and restricted admin access.
- Centralise structured logs, metrics and traces with correlation IDs; redact tokens, personal data and document content. Alert on queue backlog, worker failures, scanner unavailability, storage errors, database saturation and repeated auth failures.
- Define backup RPO/RTO, encrypted offsite backups and perform a restore drill. A backup that has not been restored is unverified.
- Define retention, deletion, incident response, key rotation, vulnerability patching, support ownership and disaster recovery runbooks.
- Use staged deployment, migration checks, smoke tests, rollback plan and release notes.

**Exit gate:** successful staging deployment, restore drill, monitoring/alert test, incident/runbook walkthrough and documented rollback.

## 10. Phase 7 — QA, security and load

- Unit tests for business logic and formatter invariants.
- Integration tests against real PostgreSQL with RLS, Redis, object storage and malware scanner services.
- End-to-end tests for all role-based workflows and denied actions.
- Security tests for authentication, authorisation, tenant isolation, CSRF, XSS, injection, SSRF where applicable, upload abuse, secrets, dependency vulnerabilities and rate limiting.
- Concurrency test with 5–10 simultaneous synthetic users doing realistic uploads, polling, history queries and downloads. Measure p50/p95 latency, error rate, queue wait, worker throughput, DB pool use, memory and CPU.
- Test duplicate requests, retries, worker restarts, Redis outage, scanner outage, DB interruption and storage interruption.
- No performance threshold may be invented after seeing results; agree target SLOs before the test and record actual measurements.

**Exit gate:** all critical/high security findings fixed or formally risk-accepted; concurrency target met; no cross-tenant leakage; no failed content-preservation checks; all release blockers closed.

## 11. Release decision and honest status

Classify each capability as:
- `implemented`: code exists;
- `unit-tested`: isolated tests pass;
- `integration-tested`: dependent services and real persistence exercised;
- `e2e-tested`: user workflow exercised end to end;
- `staging-verified`: deployed and checked in staging;
- `production-verified`: observed in production with monitoring.

Do not use one status to imply another. Do not label the application production-ready until every mandatory release gate is evidenced and signed off by the owner. A controlled pilot may have a narrower documented scope and explicit residual risks.

## 12. Required deliverables at every milestone

1. Updated source code and migration(s), if needed.
2. Focused tests and full test report with exact commands/results.
3. Updated API/OpenAPI documentation and frontend contracts.
4. Updated file-level documentation and file catalog.
5. Updated build log, known limitations and decision log.
6. Security/privacy impact notes for sensitive changes.
7. Reproducible ZIP or commit reference and change summary.
8. Explicit list of what remains untested and what the owner must do locally.

## 13. Instructions for Claude's working loop

For each task: inspect → explain intended minimal change → implement → run focused tests → run relevant full checks → inspect diff → update docs → package checkpoint → report evidence and blockers. Continue to the next highest-priority task without asking the owner to make routine engineering decisions. Ask only when a decision affects policy, data sharing, retention, role authority, school formatting, cost or irreversible production data.
