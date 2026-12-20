# Claude Start Here — Exam Centre Formatter AI

This is the entry point for continuing the existing product. Do not rebuild from scratch.

**Latest state (2026-12-20): read `docs/MILESTONE6_REPORT_2026-12-20.md` first** (reliability and
the 10-user release gate), then `docs/MILESTONE5_REPORT_2026-12-15.md` (engine 0.3.0, formatting).
Code: https://github.com/Ismailshah-123/dps-formatter (branch `milestone-6`).

## Understand the product first
Read `docs/PRODUCT_DEFINITION_AND_NON_NEGOTIABLES.md`. This defines the product, user journey and safety boundaries.

## Your first task
Read `docs/CLAUDE_QA_FIRST_EXECUTION_BRIEF.md` and execute its Stage 0 baseline audit. Record truthful results, create a defect register, and then continue implementing the highest-priority confirmed defects. Do not stop at a plan.

## Read the project handover
1. `docs/PROJECT_BUILD_LOG_AND_CURRENT_STATE.md` — project history and source-level status.
2. `docs/PRODUCTION_EXECUTION_PLAN.md` — phased build plan and release gates.
3. `docs/PROFESSIONAL_COMPLETION_BLUEPRINT.md` — professional completion requirements.
4. `docs/CLAUDE_PRODUCTION_EXECUTION_CONTRACT.md` — implementation and reporting contract.
5. `docs/CLAUDE_CONTINUATION_MASTER_PROMPT.md` — continuation instructions.
6. `docs/FILE_DOCUMENTATION_STANDARD.md` and `docs/FILE_CATALOG.md` — document maintained code files.
7. `docs/MASTER_PROMPT.md`, `docs/SECURITY.md`, `docs/CONTENT_PRESERVATION.md`, `docs/API.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/TEST_PLAN.md`, `docs/10_USER_RELEASE_GATE.md`.
8. Relevant frontend QA and handover files under `frontend/docs/`.

If any referenced file is missing, report it and continue from the actual source. Source code, migrations and executable tests outrank stale documentation.

## Owner priorities
- Complete and verify the full application first: backend, staff/centre management, real APIs, reliable document workflow, professional frontend, security, operations and QA.
- The initial usability target is 5–10 concurrent school staff users; prove it with tests rather than assumptions.
- Keep the UI minimal, professional, responsive and institutional blue/white. No fake statistics or nonfunctional controls.
- Formatting comes last. Only Calibri 12 pt for the approved body/table scope is confirmed. All other rules stay inactive until the owner provides and approves them one by one.
- Never alter exam content. AI is OFF by default and advisory only.

## Truthful status
This ZIP is a development handover, not a production-certified application. Claude must inspect the exact source, run QA in its environment, implement fixes and meet every release gate before recommending production deployment.
