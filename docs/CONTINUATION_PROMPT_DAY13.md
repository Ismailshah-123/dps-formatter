# Claude Code continuation prompt — Day 13

Continue the Exam Centre Formatter AI backend from this repository. First read `CLAUDE_ENTERPRISE_SAAS_MASTER_PROMPT.md` if present, `docs/CONTENT_PRESERVATION.md`, `docs/SECURITY.md`, `docs/DAY11_HANDOVER.md`, and `docs/DAY12_HANDOVER.md`.

## Immediate goal
Finish Day 1 and Day 2 sprint priorities: durable queue-driven processing and real PostgreSQL integration testing. Do not just add documentation or another checkpoint; implement and test the workflow.

## Non-negotiable constraints
- Never rewrite, reorder, add, remove, answer, paraphrase, or regenerate exam content.
- Only approved/active profile rules can apply. The only baseline rule confirmed so far is Calibri 12 for body text and tables; all other scopes remain TBD.
- AI never writes to DOCX. Deterministic formatter and independent verifier only.
- Tenant isolation is enforced in database queries and PostgreSQL RLS; never trust browser-supplied tenant IDs.
- Never log paper text, include it in audit metadata, or use confidential paper contents in tests/CI/AI prompts.
- Do not claim production readiness until real integration/security tests pass.

## Required work
1. Inspect `apps/worker_docx/process_job.py`, state machine, upload route, output download route, storage adapter, compose file, migrations, and current tests. Fix any correctness issues found.
2. Implement a durable queue consumer with atomic job claiming/leases, bounded retries/backoff, duplicate-delivery safety, and explicit terminal failure handling. Use a queue mechanism already declared in the repository; if none is wired, add the smallest maintainable Redis-backed approach and health checks.
3. Ensure queue messages carry only tenant/job identifiers, never document bytes or extracted text. Re-fetch the job under tenant context before processing.
4. Connect upload acceptance to queue enqueueing without creating orphaned jobs. Prefer transactional outbox or another design that avoids DB-commit/queue-publish race conditions; document any limitations.
5. Ensure profile version is pinned at upload/queue time and cannot silently change between submission and processing. Reject non-active or hash-mismatched profiles.
6. Ensure job status transitions reflect actual stages and failures/retries do not create illegal transitions. Add stale-lease recovery.
7. Install project dependencies and run unit/security tests, then run PostgreSQL migrations and tenancy/AI-controls integration tests against real PostgreSQL. Do not skip them to make the suite green.
8. Add integration coverage for upload → processing → verifier-ready output → authorized download, plus cross-tenant access denial, duplicate queue delivery, retry recovery, invalid profile, corrupt source, verifier review, and cleanup on failed output persistence. Use synthetic documents only.
9. Validate `docker compose config` and build the worker/API images if Docker is available. Record anything not run.
10. Update handover/progress docs and package a complete ZIP. Provide exact test counts and clearly identify unverified items. Do not commit, push, or deploy unless asked.

Start by inspecting existing code and tests, then implement the highest-risk gaps. Do not assume the previous handover is flawless; verify it against the code.
