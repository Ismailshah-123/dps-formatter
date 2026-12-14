# One-Week Delivery Plan (7 Days)

The deadline is aggressive. Prioritize a reliable, narrow MVP over broad features. Start with design and a sample-document spike, then implement the deterministic formatter. Do not add LLM/agent behavior to the core formatting path.

## Day 1 — Design freeze, sample analysis, repository foundation
**Goal:** Confirm the actual school rules and prove the DOCX approach on authorized sample files.
- Collect official blank template, 3–10 authorized sample papers, written staff steps, and exceptions.
- Record all confirmed rules in `docs/FORMATTING_PROFILE.md`; mark unknowns as TBD, never guess.
- Inventory sample DOCX features: tables, headers, footers, images, equations, page breaks, section settings, languages.
- Create repo, backend/frontend skeleton, formatting profile schema, `.env.example`, `.gitignore`, CI basics.
- Build a tiny prototype that opens and saves a copy of a synthetic/sample DOCX and compares text/structure.
**Deliverables:** approved requirements, architecture decision record, runnable skeleton, sample inventory, initial tests.
**Exit gate:** no formatting rule beyond Calibri 12 is implemented without confirmation.

## Day 2 — DOCX inspection and safe upload
- Implement authentication foundation and role/ownership model.
- Implement upload limits and `.docx` package validation.
- Add archive-entry count, decompressed-size, path, encrypted/macro-enabled and malformed-file checks.
- Implement isolated private storage, generated job IDs, safe filenames, cleanup-on-failure.
- Add document inspector and unsupported-feature detection.
- Add unit/security tests for malformed files and traversal attempts.
**Deliverables:** authenticated upload flow and validation tests.
**Exit gate:** anonymous and invalid uploads rejected.

## Day 3 — Deterministic formatter
- Implement versioned formatting profile.
- Apply Calibri 12 to the explicitly approved scope, including the handling of tables and headers/footers once confirmed.
- Preserve existing package content; do not rebuild document from text.
- Add formatting idempotence tests and representative fixtures.
- Document known limitations.
**Deliverables:** formatting service and unit tests.
**Exit gate:** same input + profile yields repeatable formatting and no text changes in fixtures.

## Day 4 — Verification and job lifecycle
- Implement text-sequence comparison and structural/package-part inventory.
- Block ready status on mismatches and unsupported constructs.
- Implement job state transitions, result report, authenticated download/delete, retention cleanup.
- Add audit events with redaction.
- Test failures, concurrent jobs, and partial writes.
**Deliverables:** safe end-to-end API workflow.
**Exit gate:** failed validation cannot be downloaded as a ready output.

## Day 5 — Frontend and operator experience
- Implement login, upload, processing state, report, download, delete, and minimal admin UI.
- Explain that the app formats only and does not rewrite content.
- Show completed rules, warnings, validation status, and retention message.
- Add accessible error states and basic responsive layout.
- Add frontend tests and Playwright happy-path test if time permits.
**Deliverables:** usable end-to-end UI.
**Exit gate:** a non-technical staff member can run the flow without developer help.

## Day 6 — Security hardening and integration QA
- Add rate limiting, CSRF, secure cookie configuration, safe headers, restrictive CORS.
- Verify ownership checks for every job endpoint.
- Add malware scanning integration or ensure production deployment fails closed if mandatory scanner unavailable.
- Run unit/integration/security tests, dependency audit, static analysis, formatting/linting, type checks.
- Test with authorized representative sample papers; compare in Word and LibreOffice.
- Fix issues; update threat model and known limitations.
**Deliverables:** QA report and resolved critical/high issues.
**Exit gate:** no known critical/high security issue; content checks pass on supported fixture suite.

## Day 7 — Deployment rehearsal, documentation, handover
- Deploy to a private/staging environment with TLS, private storage, protected database, no debug mode.
- Verify backup/restore policy, retention cleanup, health checks, logs, secrets, and operator access.
- Run acceptance checklist and user acceptance test with exam-centre staff.
- Create operator guide, troubleshooting guide, rollback plan, and release notes.
- Demonstrate upload → format → validate → download → print.
**Deliverables:** tagged release candidate, deployment guide, QA report, handover.
**Exit gate:** school representative confirms the formatting profile and output on real authorized samples.

## Daily reporting requirement
At the end of each day, update:
- `docs/PROGRESS.md` with completed work, tests run, blockers, and next steps.
- `docs/FILE_MAP.md` with every important file and its role.
- `docs/DECISIONS.md` for significant architecture/security choices.

## Scope control
If the schedule slips, defer admin analytics, multiple profiles, advanced preview, cloud object storage, and all nonessential features. Do not defer content preservation, authentication, ownership checks, upload validation, cleanup, or security tests.
