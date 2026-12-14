# Claude Code continuation prompt — Day 12

Continue from the full `exam-formatter-ai` repository. Read `CLAUDE_ENTERPRISE_SAAS_MASTER_PROMPT.md`, `README.md`, `docs/PROGRESS.md`, `docs/KNOWN_LIMITATIONS.md`, and `docs/DAY11_HANDOVER.md` first. Do not assume older checkpoint status is current.

## Goal
Complete the backend integration path as quickly as safely possible. Work in small verified steps, update tests/docs, and produce a full project ZIP at the end. Do not deploy, commit, or push unless explicitly requested.

## First tasks
1. Inspect the Day 11 diff and run unit/security tests.
2. Implement a private shared object storage abstraction appropriate for API + worker; do not pretend API-only tmpfs is shared. Prefer S3-compatible MinIO for local Compose with server-side/private bucket settings and tenant-scoped object keys. Do not log bytes, text, credentials, or signed URLs.
3. Add a Redis queue adapter that carries only opaque job ID + tenant ID + idempotency key; add bounded retries and a dead-letter state. Worker must re-fetch tenant/job metadata safely, validate ownership, and never trust tenant identifiers embedded in document content.
4. Wire the trusted worker pipeline: claim job -> decrypt/read source -> legal state transitions -> run deterministic `process_docx` with the approved immutable profile snapshot -> independently verify -> store output atomically -> persist content-free report/hash/status. Never send document bytes or private reference papers to AI. Fail closed; no output download unless verification status is ready and digest matches.
5. Add synthetic integration tests for duplicate delivery/idempotency, retry, failure cleanup, output integrity, cross-tenant isolation, and download denied before ready. Keep PostgreSQL/RLS tests as mandatory CI gates.
6. Add retention cleanup and deletion audit receipts only if the scope can be completed and tested safely; otherwise clearly document as blocked.
7. Run compileall, unit/security suite, web build, Ruff/mypy if installed, and full PostgreSQL integration suite if a database is available. Report exact commands/results. Do not claim tests passed if they did not run.

## Non-negotiable rules
- Do not rewrite, reorder, add, remove, paraphrase, answer, or regenerate exam content.
- AI is optional and defaults OFF. It may classify blocks or draft suggestions only; it never writes DOCX bytes.
- The deterministic engine and independent verifier own all document modifications.
- Only the currently approved Calibri 12 body/table rule is confirmed. Other visual observations remain TBD until centre approval.
- Keep private supplied exam papers/photos out of tests, CI, prompts, and AI-provider requests.
- No secrets, paper content, extracted text, or object keys in logs/reports.
- Do not mark a job complete/ready unless independent verification passed. If blocked, explain exact reason and deliver the safest tested checkpoint.
