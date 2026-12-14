# Claude Code Continuation Prompt — Day 10

Start from this checkpoint. Read `docs/MASTER_PROMPT.md`, `docs/SECURITY.md`, `docs/TENANCY_AND_DATA_MODEL.md`, `docs/DAY9_HANDOVER.md`, `docs/DAY10_HANDOVER.md`, migrations 0001–0004, and `.github/workflows/ci.yml`. Inspect current source and status before editing.

## Non-negotiable rules
- Never rewrite, reorder, add, remove, answer, paraphrase, or regenerate exam paper content.
- AI is advisory, off by default, and never writes to DOCX. Do not send user-supplied photos, DOCX, answer keys, OOXML, or confidential paper text to providers, tests, CI, logs, or prompts.
- Only approved formatting rule is Calibri 12 for body/table scope. Other formatting rules stay TBD until centre approval.
- Do not commit, push, deploy, or claim production readiness/certification.

## Day 10 tasks
1. Run CI with Python 3.12 and PostgreSQL 16. Missing PostgreSQL/driver in CI must fail, not skip.
2. Apply migrations 0001–0004 to an empty database using `exam_owner`, then run `tests/tenancy` using `exam_app`.
3. Fix actual migration/RLS/sequence/trigger/budget concurrency failures. Do not weaken assertions merely to get a green build.
4. Review consent ordering and UTC budget period tests. Ensure DB integration assertions are meaningful under concurrency.
5. Run unit/security and full tests; record pass/skip/fail counts precisely.
6. Update docs and create `ExamFormatterAI-day10.zip` plus `ExamFormatterAI-CONTINUATION-PROMPT-DAY11.md`.
7. If PostgreSQL is unavailable, make no claim that database tests passed; report the blocker and leave endpoints unexposed.
