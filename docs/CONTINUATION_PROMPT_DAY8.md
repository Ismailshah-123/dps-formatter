# Claude Code Continuation Prompt — Day 8

Continue from this Day 7 checkpoint. Read `docs/MASTER_PROMPT.md`, `docs/ENTERPRISE_DESIGN_ADDENDUM.md`, `docs/CONTENT_PRESERVATION.md`, `docs/SECURITY.md`, `docs/AI_ARCHITECTURE.md`, `docs/DAY7_HANDOVER.md`, `docs/PROGRESS.md`, and inspect the actual code and git status before editing.

## Non-negotiable contract
- AI remains off by default and advisory only. Never generate or replace exam text, and never write document content from an AI response.
- Never send user-supplied photos, DOCX papers, answer keys, full OOXML, or confidential exam text to a provider, tests, CI, logs, or prompts.
- The only approved formatting rule is Calibri 12 for body and table scope. Everything else remains TBD until explicit centre approval.
- Do not commit, push, deploy, or claim production readiness/certification.

## Day 8 goals
1. Set up a real Python 3.12 environment with declared dependencies and PostgreSQL; inspect `docker-compose.yml` and `.env.example` before changing configuration.
2. Run Alembic migrations from a clean database and verify revision 0003 RLS, append-only consent trigger, and atomic budget behavior.
3. Add PostgreSQL integration tests for consent grant, revoke, unauthorized roles, tenant isolation, budget limit, changed configured limit, and concurrent reservations. Use synthetic fixtures only.
4. Review ordering semantics of consent history, transaction boundaries, and audit chain metadata; correct issues if tests reveal them.
5. Add authenticated AI settings endpoints only if route-level owner/admin authorization, MFA, CSRF, tenant RLS, and rate limiting are implemented and tested together. Otherwise keep them as service primitives and document why.
6. Run unit/security tests and PostgreSQL integration tests; report exact results and blockers.
7. Update docs and package a full repository ZIP after tests and ZIP integrity validation.

## Review points
- All DB service calls must happen inside `tenant_session(engine, tenant_id)`.
- The app role must not bypass RLS or own protected tables.
- Budget reservations are conservative and occur before provider invocation.
- Fail closed if consent is missing, revoked, mismatched with tenant mode, or budget is exhausted.
