# Exam Centre Formatter AI — Day 21 continuation prompt

Continue from Day 20 and read `docs/MASTER_PROMPT.md`, `docs/CONTENT_PRESERVATION.md`, `docs/DAY20_HANDOVER.md`, `docs/KNOWN_LIMITATIONS.md`, and `docs/API.md` before editing.

## Priority 1 — stale output cleanup and safe retry design
- Design tenant-scoped output-object reconciliation for crashes between storage write and DB commit. Never automatically retry a stale job until output cleanup has been verified.
- Add explicit, audited operator retry semantics that revalidate source SHA-256 and immutable profile hash, reset state/attempt metadata safely, and cap total attempts.
- Consider lease renewal/heartbeat if the measured DOCX processing timeout requires it; keep leases bounded and fence finalization by owner/token.

## Priority 2 — integration tests
- Add tests around the worker claim and finalization path with synthetic DOCX bytes, including duplicate messages, competing claimants, stale owner fencing, source hash mismatch, profile hash mismatch, manual-review outcome, and output cleanup.
- Keep real exam papers/photos/answer keys out of tests and provider prompts.
- Keep PostgreSQL-only tests marked `pg`; do not claim they passed without a live configured database.

## Priority 3 — live infra if available
- Check Docker, PostgreSQL and Redis availability. If available, apply migration 0007, test RLS, duplicate delivery/concurrent claims, relay restart, stale recovery and full synthetic upload-to-authorized-download. If unavailable, record exact blockers.

## Priority 4 — API/frontend contract and demo
- Compare actual FastAPI endpoints/auth/error schemas with the Next.js client; make integration changes only against existing real routes.
- Groq integration remains OFF by default and must be an optional classification/rule-suggestion adapter only. No model output may directly mutate a DOCX. Do not send confidential paper content to hosted inference without explicit centre authorization.

## Non-negotiable safety
- Never rewrite, reorder, add, remove, answer, paraphrase, or regenerate exam paper content.
- Deterministic formatter and independent verifier alone own DOCX changes; fail closed on uncertainty.
- Only Calibri 12 body/table is confirmed. All equation/image/layout rules remain TBD pending centre approval.
- Do not commit, push, deploy, or claim production readiness without explicit request and evidence.
