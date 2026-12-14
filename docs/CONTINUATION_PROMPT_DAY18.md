# Continuation prompt — Day 18

Continue from the exact Day 17 checkpoint. Read `docs/MASTER_PROMPT.md`, `docs/CONTENT_PRESERVATION.md`, `docs/DAY17_HANDOVER.md`, `docs/DAY17_MATH_IMAGE_READINESS.md`, `docs/DAY14_DAY16_HANDOVER.md`, and `docs/KNOWN_LIMITATIONS.md` first.

## Immediate priorities
1. Fix the shared-storage API/worker mismatch with a single private storage abstraction. Local encrypted storage may remain development-only; never use public URLs.
2. Finish outbox relay supervision/reconciliation and make dispatch state observable without leaking document content.
3. Implement atomic job claim/lease and stale lease recovery; test duplicate delivery and terminal-state idempotency.
4. Add explicit approved profile selection at upload/job creation only if it can be validated against the current tenant, centre scope, and active/approved status; store the immutable profile version ID and hash on the job. If this cannot be done safely, document it as a blocker instead of guessing.
5. Add integration tests using synthetic DOCX for upload -> queue -> worker -> verification -> authorized download, cross-tenant denial, duplicate delivery, transient retry, corrupt source, invalid/retired pinned profile, manual review, and output storage failure cleanup.
6. Make the equation/image test coverage stronger without modifying math/image content. When new centre rules arrive, add only explicitly approved scopes. Use visual regression/manual Word review for image anchors and equations; never claim pixel-perfect layout from XML tests alone.
7. Run all tests and migrations against real PostgreSQL/Redis/Docker where available. Missing infrastructure must be reported as unverified, not skipped as passed.
8. Update docs and create a full ZIP checkpoint.

## Non-negotiable
- Never rewrite, reorder, add, remove, answer, paraphrase, or regenerate exam content.
- AI never writes DOCX. Deterministic formatter + independent verifier only.
- Only confirmed rule: Calibri 12 for body/table scope. Do not infer other rules from photos or sample papers.
- No confidential exam content in tests, CI, logs, or AI prompts; use synthetic fixtures only.
- Fail closed on scanner failure, tenant mismatch, profile hash mismatch, verifier review, or unsafe storage failure.
- No commit, push, deploy, or production-readiness claim unless explicitly requested and supported by evidence.
