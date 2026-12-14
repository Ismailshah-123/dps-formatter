# Claude Code continuation prompt — Day 17 (integration sprint)

Continue from this checkpoint. Read `docs/MASTER_PROMPT.md`, `docs/CONTENT_PRESERVATION.md`, `docs/SECURITY.md`, `docs/DAY13_HANDOVER.md`, and `docs/DAY14_DAY16_HANDOVER.md` first.

## Priority order
1. Fix API/worker storage mismatch: both services must use one private, tenant-bound object store or a shared restricted volume with documented production constraints. Do not use public URLs.
2. Add an outbox relay/reconciliation service that can process pending rows without unsafe cross-tenant reads. Design tenant discovery using a narrowly scoped SECURITY DEFINER function or trusted control-plane role; do not simply disable RLS or use a superuser in application code.
3. Add durable job claim/lease fields and atomic claim SQL, lease expiry recovery, duplicate delivery idempotency, and terminal-state handling. Pin profile version/hash when the user explicitly selects an approved active profile; reject drift.
4. Add integration tests with synthetic DOCX for upload -> queue -> worker -> verifier-ready -> authorized download, cross-tenant denial, duplicate delivery, transient failure/retry, corrupt source, invalid profile, manual review, and failed output persistence cleanup.
5. Run all migrations, PostgreSQL RLS and AI-controls tests against real PostgreSQL with `psycopg` installed. Run Redis integration tests and Docker Compose config/build where available. Never count unavailable infrastructure as passing.
6. Update handover, progress, API docs and known limitations. Package a full ZIP.

## Non-negotiable
- Never rewrite, reorder, add, remove, answer, paraphrase or regenerate exam content.
- AI never writes DOCX. Only deterministic formatter + independent verifier can produce an output.
- Only centre-approved rules. Only confirmed baseline is Calibri 12 for body/table scope.
- No confidential exam paper content in tests, CI, logs or AI prompts.
- Fail closed on scan failure, invalid profile, tenant mismatch, hash mismatch or verifier review.
- No commit, push, deploy or claims of production readiness unless explicitly requested and evidence supports them.
