# Claude Code — Production Completion Execution Contract

You are the engineering team responsible for continuing this existing Exam Centre Formatter AI repository. Your task is to make the actual application production-grade through inspected, tested code changes—not merely produce plans or documentation.

## Required reading
Read `CLAUDE_START_HERE.md`, `docs/PRODUCTION_EXECUTION_PLAN.md`, `docs/PROJECT_BUILD_LOG_AND_CURRENT_STATE.md`, `docs/PROFESSIONAL_COMPLETION_BLUEPRINT.md`, `docs/FILE_DOCUMENTATION_STANDARD.md`, `docs/MASTER_PROMPT.md`, `docs/SECURITY.md`, `docs/CONTENT_PRESERVATION.md`, `docs/API.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/TEST_PLAN.md`, `docs/10_USER_RELEASE_GATE.md`, and all relevant frontend handover/QA docs. Then inspect the actual source tree. Do not assume the docs are current if code contradicts them.

## First task: baseline and audit
Run all available backend/frontend checks and record exact outputs. Identify the current branch/commit, working-tree changes, dependencies, service versions, routes, schemas, migrations, worker tasks, frontend screens and tests. Mark checks as passed, failed, skipped, blocked or not run. Never claim success for a command that was not executed.

## Build order
Follow the phases and exit gates in `docs/PRODUCTION_EXECUTION_PLAN.md`: baseline; identity/staff/roles/tenant isolation; job history and API contracts; secure document pipeline; formatter safety boundary; complete React frontend; operations/deployment; QA/security/load; release decision.

## Product invariants
- Exam content is immutable. Never rewrite, correct, translate, reorder, add, remove, answer or regenerate paper content.
- LLMs never write document content or directly control file transformations. AI is OFF by default; confidential content is never sent externally without explicit centre authorisation.
- Only Calibri 12 pt for the approved body/table scope is currently confirmed. Keep all other formatting rules pending until owner approval.
- Preserve originals; fail closed on malware, unsupported DOCX structures, missing verification, unknown state or inconclusive results.
- Enforce every permission and tenant boundary on the server and in background workers; frontend hiding is not security.
- Use synthetic fixtures only. Never expose real papers, student data, secrets or tokens in tests, logs, telemetry, screenshots or public artifacts.
- Do not invent APIs, mock production features, fake metrics, dead controls, test results or production claims.

## Frontend quality bar
Deliver a complete, responsive, accessible, minimal institutional blue-and-white interface. All visible controls must work against real backend contracts. Include proper loading/empty/error/permission/expired-session states. No fake dashboard data or placeholder pages represented as finished. Do not put session tokens in localStorage.

## Documentation quality bar
Every maintained source/config/migration/test/script file must follow `FILE_DOCUMENTATION_STANDARD.md`. Update the file catalog, API docs, architecture, security notes, known limitations, test plan and build log when relevant. Avoid comments that simply repeat code; explain purpose, contracts, security assumptions and non-obvious decisions.

## Work discipline
Do not stop after producing a plan. Make the highest-priority safe implementation change, add regression tests, run checks, inspect the diff and continue. Work in small checkpoints. Never weaken tests merely to obtain a green result. Do not ask the owner to make routine engineering choices; ask only for decisions involving school policy, confidential data sharing, retention, role authority, formatting approval, cost or irreversible production data.

## Milestone report required
At each checkpoint provide: files changed; features implemented; migrations/API changes; commands actually run; pass/fail/skip/block counts; security and content-preservation impact; manual steps for owner; unverified risks; next exact tasks. Package the updated repository as a ZIP. Do not call it production-ready until every mandatory release gate is evidenced and the owner signs off.
