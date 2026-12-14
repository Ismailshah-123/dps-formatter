# Exam Centre Formatter — Continuation Handover (2026-11-05)

## Work completed in this checkpoint
- Re-reviewed the Dawood-branded integrated source package.
- Re-ran backend Python compilation and the non-PostgreSQL suite: **195 passed, 19 deselected**.
- Re-ran frontend source audit and Node contract suite.
- Fixed a browser download lifecycle issue: the frontend previously revoked the temporary object URL immediately after clicking the download link. It now appends/removes the anchor and delays object-URL revocation for 60 seconds so the browser has time to consume the blob.
- Added a frontend contract test for that download lifecycle.

## Current verified results
- `python -m compileall -q apps packages tests`: passed.
- `python -m pytest -q -p no:cacheprovider -m 'not pg'`: 195 passed, 19 deselected.
- `cd frontend && npm run audit:source`: passed.
- `cd frontend && npm test`: 10 passed.
- ZIP integrity: checked after packaging.

## Not verified in this environment
- npm dependency installation, `npm run typecheck`, and production Vite build.
- PostgreSQL-marked tests, live Docker Compose, Redis/worker/ClamAV integration.
- Browser QA and 5–10 concurrent authenticated users.

## Important missing capability
There is no user invitation/account-management API or screen in this checkpoint. Do not simulate invitations in the frontend. Implement account provisioning as a backend feature first, with tenant-scoped membership, role policy, invitation expiry, one-time token hashing, audit events, rate limits and tests. Then build its UI against the real API.

## Product safety constraints
- Never send confidential exam content to hosted AI; AI defaults off.
- AI must not write to DOCX.
- Only confirmed rule is Calibri 12 pt; all other formatting rules need centre approval.
- Use synthetic DOCX fixtures for tests and concurrency checks.
- Downloads stay blocked unless job is complete, report is ready and output hash exists.
