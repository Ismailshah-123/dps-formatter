# Day 22 handover — operator retry guardrails

## Changes

- Added `tests/unit/test_operator_recovery.py` using synthetic source bytes and fake storage/database boundaries.
- Covered non-failed jobs, missing source, source hash mismatch, profile validation failure, reserved-output cleanup failure, attempt cap, and success with outbox + content-free audit metadata.
- Strengthened stale-lease test to ensure `processing_output_key` remains available for operator reconciliation.
- Updated `docs/DAY21_HANDOVER.md` with the Day 22 addendum.

## Verification

- `pytest -q -m 'not pg'`: 161 passed, 19 deselected (PostgreSQL-marked tests are excluded because no live PostgreSQL environment is configured).
- Frontend was inspected against actual FastAPI routes. It is still a placeholder and does not provide a working authenticated upload/status/download flow. The current login page is disabled; owner/admin use requires session cookies, CSRF protection for state-changing calls, and mandatory TOTP enrollment. Avoid presenting the frontend as integrated until those are implemented and tested together.
- Live PostgreSQL/Redis/Docker, real migrations, queue dispatch, worker execution, and upload-to-authorized-download remain unverified.

## Limits retained

- No lease heartbeat; lease duration remains 30 minutes.
- Groq remains off by default and must not receive confidential paper content without explicit centre authorization.
- Only Calibri 12 for body/table scope is confirmed. No other formatting rule is implied.
- This checkpoint is not production-certified.
