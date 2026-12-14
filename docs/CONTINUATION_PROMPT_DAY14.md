# Claude Code continuation prompt — Day 14

Continue from the Day 13 checkpoint. Read the master prompt, content-preservation/security docs, and `docs/DAY13_HANDOVER.md` first.

Priority:
1. Finish durable queue lifecycle: supervised tenant-scoped outbox relay/reconciliation, Redis pending-entry reclaim, bounded retries/backoff, dead-letter/terminal failure policy, idempotent job claim/lease and stale lease recovery.
2. Pin the approved profile version and hash to the job at submission. Reject profile drift and any non-active profile.
3. Fix state transition/transaction correctness in `apps/worker_docx/process_job.py`; each stage must commit safely and duplicate deliveries must not cause illegal transitions or duplicate output.
4. Install dependencies and run migrations + all tenancy/AI controls tests against real PostgreSQL. Do not skip or relabel DB failures as passes. Run Docker Compose config/build if Docker exists.
5. Add synthetic integration test for upload → queued job → processing → verifier-ready output → authorized download, plus cross-tenant denial, duplicate delivery, retry recovery, corrupt source, invalid profile, review result and output-persistence cleanup.
6. Update handover and progress docs; package a full ZIP. Report exact commands/counts and anything not verified.

Non-negotiable: never rewrite/reorder/add/remove/paraphrase/answer exam content; AI never writes DOCX; deterministic formatter + independent verifier only; only centre-approved rules; current only confirmed baseline is Calibri 12 for body/table. No confidential paper content in tests, logs, CI or AI prompts. Do not commit, push or deploy unless asked.
