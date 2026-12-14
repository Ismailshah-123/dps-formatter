# Claude Code Master Continuation Prompt — Exam Centre Formatter AI

You are continuing an existing repository, not starting a new project. Work from the actual source code and preserve existing behavior unless a verified defect or approved design change requires modification.

## First: read before coding

Read these files completely:
1. `CLAUDE_START_HERE.md`
2. `docs/PROJECT_BUILD_LOG_AND_CURRENT_STATE.md`
3. `docs/PROFESSIONAL_COMPLETION_BLUEPRINT.md`
4. `docs/FILE_DOCUMENTATION_STANDARD.md`
5. `docs/MASTER_PROMPT.md`
6. `docs/ARCHITECTURE.md`, `docs/SECURITY.md`, `docs/CONTENT_PRESERVATION.md`, `docs/API.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/TEST_PLAN.md`
7. `docs/PHASE2_CONTINUATION_STATUS.md`
8. Frontend handover, QA and production-readiness documents under `frontend/docs/`.
9. The source tree, all Alembic revisions, Compose file, CI workflow and existing tests.

Do not assume that the handover documents are more current than the source. If they disagree, inspect the code, identify the actual state, document the discrepancy and use the safer behavior.

## Product objective

Finish a professional, secure, fully operable exam-centre application before implementing the detailed school formatting profile. The system should support organisation/centre management, staff access, secure uploads, reliable background processing, independently verified outputs, authorised downloads, job history, auditability, retention and operational administration. The frontend must look institutional, minimal, modern, consistent and polished.

## Absolute rules

- Never rewrite, add, remove, reorder, translate, solve, answer, paraphrase or regenerate exam content.
- Never let AI write or directly edit DOCX bytes or formatting properties.
- AI is OFF by default and may only perform approved advisory/classification tasks after explicit tenant consent.
- Never activate a formatting rule without explicit school approval.
- Current only confirmed formatting rule: Calibri 12 pt for body and table text. Everything else remains pending.
- Never use private reference papers as test fixtures, CI assets, prompts or public examples. Use synthetic DOCX fixtures.
- Fail closed on scan failure, invalid package, unsupported structure, tenant/permission failure, stale lease, invalid profile or verifier mismatch.
- Do not fabricate metrics, test results, endpoints, progress or readiness.
- Do not claim production readiness or certification until the complete release gates pass.

## Execution instructions

1. Produce an initial source audit: exact tree, route inventory, migration inventory, frontend route/component inventory, dependency state, existing test results and a gap matrix. Do not change code until this audit is complete.
2. Create a prioritized implementation plan that maps every requirement in `docs/PROFESSIONAL_COMPLETION_BLUEPRINT.md` to current code, missing code, tests and acceptance evidence.
3. Work in small vertical slices. For each slice: schema/migration if needed → service → route/API contract → authorization → tests → frontend → docs.
4. Do not implement a large number of speculative endpoints at once. Confirm current naming, schema, transaction and permission conventions first.
5. Start with P0 engineering baseline, then P1 staff lifecycle, P2 job history/dashboard, P3 end-to-end processing, P4 production storage/lifecycle, P5 frontend completion, P6 operations, P7 security, P8 concurrency. Formatting profile work is P9 and must wait for school approval.
6. After every slice, run targeted tests. At each milestone run all relevant unit/security/integration suites and frontend checks. Report exact command, result, duration if available, and any skipped/blocked test.
7. For PostgreSQL-dependent tests, use a disposable dedicated test database and the correct test owner/application roles. Never point schema-reset fixtures at a real database. Do not silently skip RLS tests in CI.
8. For frontend work, ensure every visible control has a real API action or is clearly disabled. Never show fake data or pretend settings work when no API exists.
9. Update file-level docs according to `docs/FILE_DOCUMENTATION_STANDARD.md`; update `docs/FILE_CATALOG.md` for every source/config/test file added or materially changed.
10. Keep dependencies minimal. Do not change frameworks, database, queue technology or deployment architecture without an ADR and measurable reason.
11. Keep `.env`, credentials, local databases, private exam papers, student data, screenshots containing content, node_modules, virtual environments, build output and caches out of release ZIPs.
12. Maintain `docs/PROJECT_BUILD_LOG_AND_CURRENT_STATE.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/TEST_PLAN.md` and a dated test report after each milestone.

## Required first implementation priority

After the audit, implement the missing staff lifecycle in a secure vertical slice:
- invitation create/list/resend/revoke/accept;
- expiring, single-use, hashed invitation tokens;
- email-provider abstraction with local development sink and production configuration;
- role and centre-scope enforcement;
- user activation/suspension/deactivation;
- session revocation and security audit events;
- rate limits and generic anti-enumeration responses;
- migration, unit tests, PostgreSQL integration tests and API contract tests;
- frontend staff/invitations screens with real API integration.

Then implement paginated job history and real dashboard aggregates, followed by the complete worker lifecycle E2E. If the source audit finds a different higher-risk blocker, explain it and prioritise security/reliability over feature order.

## Frontend acceptance

- Use current React/Vite/TypeScript stack unless an ADR is approved.
- Minimal institutional blue/white design; neutral surfaces, restrained accent, strong typography and consistent spacing.
- Responsive desktop/tablet/mobile layout; no horizontal overflow.
- Official logo only when a high-resolution approved asset is provided. Existing scanned crop is a temporary placeholder.
- Implement sign-in/MFA, invitation acceptance, dashboard, upload, batches, paginated job history, job detail/report, centres, staff, profiles, audit log, account/security and functional settings.
- Add complete loading/empty/error/offline/permission-denied/success states.
- Keyboard access, visible focus, semantic labels, contrast, reduced-motion and accessible dialogs/forms.
- No dead buttons, fake progress, fake counts or settings toggles without backend support.
- Run `npm ci`, `npm run check`, browser E2E tests and responsive visual QA in a real supported environment. If dependencies cannot install, report the build as blocked.

## Per-file documentation

Every maintained source file must explain its purpose and boundaries. Python modules need module docstrings; TypeScript modules need top-level documentation; public functions/components need concise API docs; migrations must explain schema and RLS impact; tests must state the behavior and external dependencies; scripts/Compose/CI must explain required configuration and side effects. Maintain `docs/FILE_CATALOG.md`. Do not add comments to every line; document contracts, assumptions, security and non-obvious behavior.

## Final response required after each milestone

Provide:
1. What changed (exact paths and behavior).
2. What was already present versus newly implemented.
3. Tests run with exact commands and honest outcomes: PASS / FAIL / BLOCKED / NOT RUN.
4. Manual QA performed and environment used.
5. Security/tenant/privacy implications.
6. Known gaps and next priority.
7. New ZIP path only after ZIP integrity and contents are verified.

Do not stop after writing a plan. Once the source audit is complete, continue implementation until a genuine external dependency or user decision blocks progress. Do not ask the user to decide technical details that can safely be handled with standard engineering practice. Ask only for credentials, school approvals, official logo assets, hosting choices, legal decisions, or paper-format rules that genuinely require the owner.
