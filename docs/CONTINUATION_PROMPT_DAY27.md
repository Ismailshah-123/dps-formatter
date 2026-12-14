# Day 27 continuation prompt — report schema and tenant isolation

Continue from the Day 26 checkpoint in this repository. First inspect `docs/MASTER_PROMPT.md`, `docs/CONTENT_PRESERVATION.md`, `docs/DAY26_HANDOVER.md`, current route code, migrations, and tests. Do not assume prior checkpoint claims without running verification.

## Priorities
1. Audit `Job.report_json` end-to-end: identify every producer, consumer, API response and persisted field. Define a strict Pydantic response schema that allows only content-free verifier metadata. Reject unknown keys and prevent question/document/student text from entering API responses. Do not silently redact a report and then call it verified; fail closed and log only safe metadata.
2. Add synthetic tests for report-schema allowlisting, unexpected keys, nested arbitrary strings, and API response serialization. Never use real exam papers or confidential source text.
3. Add centre-manager scope tests for status and download, including jobs without a batch and jobs assigned to another centre. Confirm 404 behavior where scope is absent.
4. Add tests for missing storage object and storage backend errors, confirming safe response codes and no leakage of object keys, filesystem paths, or exception text.
5. Inspect the SQL RLS policies and add live PostgreSQL tests only if TEST_DATABASE_URL and TEST_ADMIN_DATABASE_URL are available. Otherwise document them as unverified; do not simulate RLS and claim it passed.
6. Review API error envelopes and logs for content, object-key, path, token, and PII leakage.

## Hard constraints
- Preserve document content byte/logical invariance; AI never writes to DOCX.
- Do not invent centre formatting rules. Calibri 12 is the only confirmed rule; everything else remains TBD.
- Use synthetic fixtures only. Do not send confidential paper content to Groq or another hosted model without recorded centre authorization.
- Do not claim production readiness or “100% unchanged.”

## Verification and delivery
Run `pytest -q -m 'not pg'`, `python -m compileall -q apps packages tests`, and Ruff if installed. If PostgreSQL tests cannot run, say so explicitly. Inspect test output, generate offline migration SQL only if migrations changed, verify ZIP integrity, update `docs/DAY27_HANDOVER.md`, and package a Day 27 ZIP plus this prompt. Do not claim tests passed unless actually run.
