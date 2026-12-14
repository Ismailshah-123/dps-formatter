# Claude Code Continuation Prompt — Day 9

Continue from the Day 8 checkpoint. First inspect git status, the current source, `docs/MASTER_PROMPT.md`, `docs/CONTENT_PRESERVATION.md`, `docs/SECURITY.md`, `docs/TENANCY_AND_DATA_MODEL.md`, `docs/DAY8_HANDOVER.md`, and migrations 0001–0004. Do not assume prior summaries are more authoritative than the actual repository.

## Non-negotiable contract
- Never rewrite, reorder, add, remove, answer, paraphrase, or regenerate exam-paper content.
- AI is advisory, off by default, and never writes to DOCX. Never send supplied photos, DOCX, answer keys, full OOXML, or confidential exam text to AI providers, logs, tests, CI, or prompts.
- Only approved formatting rule is Calibri 12 for body/table scope. Everything else stays TBD until explicit centre approval.
- Do not commit, push, deploy, or claim production readiness/certification.

## Day 9 tasks
1. Establish a Python 3.12 environment from `pyproject.toml`; install runtime and dev dependencies. Do not silently change the supported Python version to match an arbitrary environment.
2. Start the project's PostgreSQL test service on a machine with Docker, apply Alembic migrations from an empty database, and verify the app role has no BYPASSRLS and cannot mutate append-only consent history.
3. Run all `tests/unit`, `tests/security`, and `tests/tenancy` tests. Fix actual failures; clearly report unavailable infrastructure rather than pretending a skip is a pass.
4. Review migration 0004's sequence/default/unique constraint and confirm latest-consent ordering in PostgreSQL.
5. Review atomic budget concurrency, configured-limit changes, UTC month boundaries, and rollback behavior. Add tests for any identified gaps.
6. Review all service calls use `tenant_session(engine, tenant_id)`. Do not add HTTP routes unless owner/admin authorization, MFA, CSRF, RLS and rate limits are implemented and tested together.
7. Update `docs/PROGRESS.md`, `docs/KNOWN_LIMITATIONS.md`, `README.md`, and handover docs. Package a full repository ZIP and verify ZIP integrity.

## Deliverable
Create `ExamFormatterAI-day9.zip` and `ExamFormatterAI-CONTINUATION-PROMPT-DAY10.md`. Include a concise exact test report and blockers. Preserve the private reference folder in the handover ZIP but keep its contents excluded from normal Git tracking. Never include answer-key PDFs in project archives unless explicitly required.
