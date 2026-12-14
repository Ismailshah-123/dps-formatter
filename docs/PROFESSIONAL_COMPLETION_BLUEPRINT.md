# Professional Completion Blueprint — Exam Centre Formatter AI

**Goal:** finish the application as a polished, reliable, secure and maintainable product before enabling detailed Dawood paper-formatting rules. This is a requirements and acceptance document. It does not assert that the listed work is already implemented.

## 1. Definition of “complete”

The system is complete for a controlled production pilot only when all of the following are true:

- Every user-facing workflow has a real backend contract and works end to end.
- Every role and tenant boundary is enforced server-side and tested against a real PostgreSQL database with RLS enabled.
- Upload, scan, queue, worker, format, verify, report, download, retry and deletion workflows are reliable and auditable.
- The frontend has no fake metrics, dead buttons, placeholder pages presented as finished, or unsupported settings toggles.
- Security, privacy, monitoring, backups, recovery, deployment and support runbooks exist and have been exercised.
- The application has passed the agreed synthetic-document QA suite and measured 5–10-user concurrency test.
- The school has approved the actual formatting profile rules separately. Until that happens, only Calibri 12 pt body/table text may be active.

“Production pilot ready” is not the same as SOC 2/ISO certification or a guarantee of zero defects.

## 2. Delivery principles and architecture guardrails

1. Keep the current React + Vite + TypeScript frontend unless an architecture decision record (ADR) proves a migration is necessary. Do not casually replace it with Next.js or another framework.
2. Keep FastAPI as the API boundary and the DOCX worker as a separate process/container.
3. Keep `packages/docx_engine` deterministic and independent from network, database and AI dependencies.
4. Treat PostgreSQL as the authority for durable workflow state and tenant scoping. Redis is a delivery/queue mechanism, not the only record of a job.
5. Use a transactional outbox and idempotent consumers. Duplicate queue delivery must not duplicate side effects or create multiple authoritative outputs.
6. Treat all uploaded files as hostile input. Enforce size limits, content-type/extension/package validation, malware scanning, timeouts and isolated processing.
7. Do not expose raw paper text in logs, analytics, traces, error messages or ordinary audit metadata.
8. AI OFF by default. Explicit tenant-level consent, purpose, provider, data class, retention, budget and revocation must be enforced before any content is sent externally.
9. No feature is “done” until tests, documentation, permissions, failure paths and UI states are included.

## 3. Priority roadmap

### P0 — Establish a reliable engineering baseline

**Tasks**
- Inspect all source, migration revisions, route registration, Compose services, frontend routes and current tests.
- Identify dead code, duplicate components, undocumented routes, inconsistent API contracts and security-sensitive TODOs.
- Confirm Python/Node versions and dependency lock strategy. Add/verify a committed npm lockfile and deterministic CI installs.
- Ensure CI runs lint, Python tests, frontend source audit, frontend tests, TypeScript and production build. PostgreSQL tests must run in a dedicated PostgreSQL CI service; they must not be silently skipped.
- Add coverage reporting for critical modules and enforce a practical minimum for newly added code; do not game coverage by writing shallow tests.
- Add migration upgrade tests from an empty database and from the prior supported schema. Add a rollback/forward-recovery policy.

**Acceptance**
- Clean checkout can install dependencies and run documented commands.
- CI result clearly separates unit, integration, security, frontend and build stages.
- A failing database service produces a failed/blocked CI job, not a green build.

### P1 — Identity, organisation and staff lifecycle

**Build**
- Staff invitation flow: owner/admin enters email, chooses organisation/centre scope and allowed role; system creates single-use, expiring invitation token; send email through a provider abstraction; user accepts and sets password; invitation is consumed atomically.
- Resend, revoke, expire and audit invitation actions.
- User lifecycle: pending, active, suspended, deactivated; prevent deactivated users from creating sessions or using existing sessions.
- Role assignment and centre membership management with least privilege.
- Session management: list current user's sessions, revoke one/all, rotate session identifiers after privilege changes and MFA changes.
- Password reset using single-use expiring tokens; email verification; generic responses that do not reveal account existence.
- MFA recovery codes, one-time display, hashed storage, single-use consumption, regeneration and audit. Keep MFA mandatory for organisation owners/admins.
- Rate limits for bootstrap, login, MFA verify, password reset, invitation acceptance and other sensitive endpoints. Add account/IP/device abuse telemetry without logging secrets.
- Optional SSO only after core local identity is stable; treat it as a later phase.

**Required API contract design**
- `GET /api/v1/users` with pagination, filters and centre scope.
- `POST /api/v1/invitations`.
- `GET /api/v1/invitations`.
- `POST /api/v1/invitations/{id}/resend` and `/revoke`.
- `POST /api/v1/invitations/accept`.
- `PATCH /api/v1/users/{id}` for permitted status/role/scope changes.
- `GET /api/v1/sessions` and `DELETE /api/v1/sessions/{id}`.

These are proposed contracts, not claims that routes exist. Inspect conventions and avoid breaking existing API compatibility. Add OpenAPI schemas, permission matrix and contract tests before frontend use.

**Acceptance**
- An owner can invite staff into the correct tenant and centre.
- Expired, reused, revoked and cross-tenant invitation tokens fail.
- Centre managers cannot promote themselves or create organisation owners.
- Suspended/deactivated users lose access immediately or within a documented short session-revocation bound.
- All actions create privacy-safe audit records.

### P2 — Job history, batch management and dashboard APIs

**Build**
- Paginated `GET /api/v1/jobs` with cursor or stable page pagination, centre scope, status filters, date range, search by safe metadata, sort and deterministic ordering.
- `GET /api/v1/dashboard/summary` with real counts derived from authorised tenant/centre data; no invented metrics.
- Batch detail/list APIs, batch progress derived from durable jobs, retry eligibility and partial failure reporting.
- Job status timestamps, stage history, safe failure code, retry count, source filename only if policy permits, and output readiness metadata.
- Idempotency keys for upload/batch creation and safe duplicate submission behavior.
- Polling strategy with backoff; later consider SSE/WebSocket only if measured need justifies it.

**Acceptance**
- Pagination stable under concurrent inserts; filters cannot escape tenant/centre scope.
- Metrics match database queries and are permission-filtered.
- A job is not shown as downloadable until completed, report ready, output hash matches and user is authorised.

### P3 — Complete the paper processing lifecycle

**Workflow**
1. Authenticate and authorise upload.
2. Validate request, file size, extension, MIME hints and quota.
3. Store in private quarantine under tenant-scoped object key.
4. Scan with ClamAV or approved malware service; required scanner outage fails closed.
5. Validate DOCX package safely (ZIP bombs, path traversal, duplicate entries, macros/OLE/ActiveX/unsafe content types, XML entity attacks, malformed relationships).
6. Create job and transactional outbox event atomically.
7. Worker claims a durable lease with fencing token and heartbeat.
8. Worker downloads input from private storage into isolated temporary workspace; no public network access.
9. Inspect blocks and profile version; deterministic formatter applies approved rules only.
10. Independent verifier compares source/output invariants and checks profile scope.
11. If any check fails or unsupported content exists, discard output and mark manual review/failed; never expose partial output.
12. If ready, store output privately, record SHA-256, engine version, profile version and report metadata.
13. Download route rechecks current user, tenant, centre, job state, report readiness and output digest.
14. Retention scheduler expires/deletes objects and writes deletion receipts.

**Reliability work**
- Prove duplicate event delivery is idempotent.
- Prove worker crash before/after output reservation is recoverable.
- Prove lease expiry, fencing and operator retry do not allow stale workers to overwrite newer results.
- Prove outbox relay retries with bounded exponential backoff and dead-letter/operator visibility.
- Add queue age, retry, failure and worker-heartbeat metrics.
- Add per-tenant concurrency and file-size quotas.
- Add cleanup for orphaned temp files and reserved output objects.

**Acceptance**
- Synthetic DOCX completes the entire lifecycle in Compose and in CI integration environment.
- Forced scanner outage, malformed DOCX, worker crash, Redis restart, DB disconnect and verifier mismatch all fail safely and recover as designed.
- Only one authoritative output exists for each successful job.

### P4 — Production storage and data lifecycle

**Build**
- Private S3-compatible storage adapter; no public bucket/object ACLs.
- Per-tenant envelope encryption with KMS-managed key-encryption keys; tenant-scoped data-encryption keys; key rotation and rewrap strategy.
- Separate input/output namespaces and strict object ownership metadata.
- Short-lived signed downloads only if the authorization and expiry design is reviewed; otherwise stream through the API.
- Retention policy per tenant and document class; scheduled expiry; user-initiated deletion; legal hold only if required and explicitly designed.
- Deletion workflow covering DB rows, object versions, replicas/backups according to documented retention guarantees, caches and temporary workspaces.
- Auditable deletion receipt with object identifiers/hashes but no paper content.

**Acceptance**
- Cross-tenant object access is denied even with guessed object keys.
- KMS outage/rotation errors fail closed without plaintext fallback.
- Deletion is tested and the actual backup-retention limitations are documented honestly.

### P5 — Complete professional frontend

**Visual direction**
- Minimal, calm, school/institutional blue-and-white palette; neutral surfaces; consistent spacing; restrained borders and shadows; no rainbow dashboards, unnecessary gradients or clutter.
- Use a consistent type scale, readable body text, strong page titles, clear section hierarchy and accessible contrast.
- Use the official Dawood Public School logo asset supplied by the school. The current scanned emblem is low resolution; do not upscale it and call it official. Request a transparent SVG/PNG master before final branding.
- Desktop-first staff workspace but fully responsive on tablet/mobile. No horizontal overflow at common widths.
- Consistent empty, loading, success, warning, error, offline and permission-denied states.

**Required screens**
1. Sign in, invitation acceptance, password reset, MFA setup/verify/recovery.
2. Dashboard with real summary metrics, recent jobs and clear actions.
3. Upload: drag/drop, file validation, file size, progress, retry, batch grouping, clear privacy notice.
4. Job history: pagination, filters, search, status, created by, centre, date, batch and safe failure information.
5. Job details: processing timeline, report summary, verification status, warnings, profile/engine versions, retry if authorised, download only when ready.
6. Centres and staff: invite, resend, revoke, role, centre scope, deactivate/reactivate, audit trail.
7. Formatting profiles: view current active version, draft/approval history, pending rules clearly marked; no unapproved toggles.
8. Audit log: searchable, paginated, read-only, scoped.
9. Settings: only show controls with working backend contracts; clearly distinguish organisation settings from centre settings.
10. Account/security: MFA, sessions, password change, recovery status.
11. Help/status page with supported file type, upload limits, known limitations and support contact configured by deployment.

**Interaction requirements**
- Every button, menu, filter, link and toggle must perform its stated action or be visibly disabled with an explanation.
- Avoid fake progress percentages; show real server stages and indeterminate progress when exact progress is unavailable.
- Do not fabricate dashboard metrics or display demo content as real data.
- Use optimistic updates only when rollback/error handling is implemented.
- Prevent accidental double submissions; show idempotent retry behavior.
- Confirm destructive actions and explain their scope.
- Never put confidential paper text in browser console logs, analytics or client error telemetry.

**Accessibility and quality**
- Keyboard-operable navigation and dialogs, visible focus, semantic landmarks, labels, accessible validation messages and sufficient contrast.
- Test screen-reader labels and reduced-motion preference.
- Use responsive table-to-card behavior where needed.
- Include error boundaries and a non-sensitive fallback UI.

**Acceptance**
- Every screen maps to a real API contract and permission.
- Browser tests cover owner/admin/centre manager/staff denied/allowed states.
- No dead controls or fake values.
- Full TypeScript check, production build and browser QA pass.

### P6 — Audit, monitoring and operations

**Build**
- Structured JSON logs with request ID, tenant ID only where safe, actor ID, job ID, stage and error code; never include document text, credentials, session tokens, MFA secrets or full request bodies.
- Metrics: API latency/error rate, auth failures, upload size/latency, queue depth/age, worker throughput, lease expiry, retries, scanner failures, verification outcomes, storage/KMS errors, DB pool pressure.
- Distributed tracing with content-free attributes and redaction review.
- Alerts for queue backlog, worker heartbeat loss, repeated failures, DB saturation, storage errors, scanner outage and auth abuse.
- Health endpoints that distinguish liveness from readiness and do not leak secrets.
- Backup schedule, encrypted backups, point-in-time recovery where supported, restore drills and RPO/RTO targets approved by the operator.
- Incident response, security incident, data breach, credential rotation, tenant offboarding and service recovery runbooks.
- Deployment strategy: migration gate, readiness checks, graceful worker shutdown, rolling update, rollback and compatibility policy.

**Acceptance**
- A restore drill is completed and timed.
- Alerts are tested, not merely configured.
- Operator can identify a failed job without reading exam content.

### P7 — Security and release readiness

- Threat model covering hostile DOCX, ZIP/XML attacks, tenant escape, IDOR, SSRF, CSRF, XSS, SQL injection, auth/session theft, invitation abuse, queue poisoning, prompt injection, data exfiltration, denial of wallet, insider access and supply-chain compromise.
- Dependency lockfiles and automated dependency/container/image scanning.
- Secret scanning in CI and repository history review.
- Least-privilege service accounts and network segmentation; worker has no outbound internet unless explicitly required and approved.
- Rate limits and abuse monitoring at edge and application layers.
- Security headers, strict CORS, TLS, secure cookies, trusted host configuration, production debug disabled.
- Penetration test by a qualified independent party before handling high-sensitivity production papers.
- Document incident notification and data-processing terms before external AI or storage providers process confidential documents.

**Acceptance**
- All critical/high findings resolved or formally risk-accepted by the school/operator.
- No default credentials, exposed admin endpoints, public storage objects or unsafe test configuration.

### P8 — Measured 5–10 concurrent-user readiness

Use at least two synthetic tenants and separate test accounts representing different roles. Run concurrent sign-in, MFA, uploads, polling, job processing, downloads, retries, session expiry and tenant-boundary attacks. Use synthetic DOCX files only.

Record:
- exact environment and resource limits;
- number of virtual users and test duration;
- request count, success/error count and error classes;
- p50/p95/p99 latency for login, upload, job list, status, and download;
- queue wait time, worker throughput, processing duration;
- DB pool saturation, CPU/memory, storage throughput;
- retry/duplicate delivery behavior;
- cross-tenant and role-isolation test outcomes.

Do not claim “supports 10 users” without the report. Agree service targets with the school before testing; do not invent performance SLAs.

### P9 — Formatting configuration (deliberately last)

Formatting is a separate controlled project after the application is operational. For each paper family, collect an authorised reference and explicit written rules. Build a rule matrix with scope, value, examples, exceptions, approval identity/date and profile version.

Possible families include MCQ, structured/long-answer, Urdu/Arabic/RTL, mathematics, science equations, diagrams, tables and mixed-language papers. Do not assume one template fits all.

For each approved rule:
1. Capture the exact rule in plain language and machine-readable schema.
2. Identify exact Word OOXML scope and exclusions.
3. Create synthetic regression fixtures reproducing the structural pattern without confidential exam text.
4. Add deterministic formatter tests and independent verifier checks.
5. Render in Word/LibreOffice and compare visual output.
6. Have the school reviewer approve the result.
7. Activate only through versioned approval workflow with rollback.

Do not enable a rule merely because a sample appears to use it. Keep uncertain structures unchanged and report for human review.

## 4. Backend code quality requirements

- Type all public functions and API schemas.
- Keep route handlers thin: parse/authenticate/authorise, call service, map result.
- Put business logic in services with explicit transaction boundaries.
- Make tenant/centre scope explicit in service methods; never rely only on frontend filtering.
- Centralise permission checks and test both positive and negative cases.
- Use idempotency and unique constraints for retryable operations.
- Use UTC timestamps in storage; render local time only in UI.
- Use explicit enums/state transitions; reject illegal transitions.
- Avoid broad exception swallowing; return safe error codes and log trace IDs.
- Use migrations for every schema change; never modify an already-applied migration.
- Avoid N+1 queries; add indexes based on query patterns and explain plans.
- Do not add unnecessary microservices or abstractions without a measurable reason.

## 5. DOCX-specific quality requirements

- Validate package before parsing; treat OOXML as hostile.
- Preserve package parts/relationships not explicitly targeted.
- Never rebuild a DOCX from extracted plain text.
- Keep formatting changes narrowly scoped to approved roles/properties.
- Maintain stable block IDs and a traceable role map.
- Protect tables, nested tables, numbering, styles, section properties, headers/footers, hyperlinks, fields, drawings, equations, footnotes/endnotes, comments, content controls, embedded objects and RTL properties.
- If unsupported content could be damaged, skip and require review.
- Compare content/structure invariants independently after formatting.
- Store source and output hashes, engine version and approved profile version.
- Visual inspection in Word remains mandatory for new rule families.

## 6. Required release documentation

Maintain:
- architecture diagram and ADRs;
- API/OpenAPI contract and role-permission matrix;
- data model and migration guide;
- environment variable/secrets guide;
- local development and deployment guide;
- backup/restore and incident runbooks;
- threat model and security controls/evidence matrix;
- test plan and latest test report;
- operator guide and user guide;
- release notes and rollback plan;
- per-file documentation inventory;
- formatting-rule approval register.

## 7. Definition of Done for every feature

A feature is not complete until:
- code and schema are implemented;
- authentication, authorisation, tenant/centre scoping and abuse controls are considered;
- validation and failure paths are implemented;
- unit and integration tests cover success and failure cases;
- frontend states and accessibility are complete if user-facing;
- OpenAPI/API docs and per-file documentation are updated;
- logs/audit/metrics are privacy-safe;
- migration and deployment effects are documented;
- targeted tests and relevant full suites pass;
- no secrets, private papers, generated caches or local machine files enter the release ZIP;
- exact verification evidence and limitations are recorded.
