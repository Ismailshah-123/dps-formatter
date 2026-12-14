# Exam Centre Formatter AI — Day 22 continuation prompt

Read `docs/MASTER_PROMPT.md`, `docs/CONTENT_PRESERVATION.md`, `docs/DAY21_HANDOVER.md`, `docs/API.md`, and `docs/KNOWN_LIMITATIONS.md` before changes.

1. Add tests for `operator_retry_failed_job`: wrong status, missing source, source SHA mismatch, profile hash mismatch, output cleanup failure, attempt cap, audit metadata, and transactional outbox creation. Use synthetic DOCX only.
2. Add tests for worker reserved output key lifecycle: successful promotion, manual-review cleanup, exception cleanup success/failure, and stale recovery preserving the reserved key.
3. Check whether the frontend readiness ZIP provides API expectations, but treat actual FastAPI routes/schemas as authoritative. Implement a typed Next.js API client and minimal upload/status/download UI only after aligning cookie/CSRF/MFA handling; never fabricate routes.
4. Add a configurable lease heartbeat only if it can be implemented atomically and tested; otherwise document the limit.
5. Generate Alembic offline SQL through `0008`; run live PostgreSQL/Redis/Docker integration only if available, and record exact blockers if unavailable.
6. Groq stays OFF by default, classification/rule-suggestion only, and no confidential content goes to hosted inference without explicit centre authorization.

Safety contract: never rewrite, reorder, add, remove, answer, paraphrase, or regenerate exam content. Deterministic formatter and independent verifier alone modify DOCX. Only Calibri 12 for body/table is confirmed. No production-readiness claims without live evidence. Do not commit, push, or deploy without explicit request.
