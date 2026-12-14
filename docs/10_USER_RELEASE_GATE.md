# 5–10 Concurrent User Release Gate

This is a release checklist, not a claim that a load test has passed.

## Test setup
- Use a dedicated test deployment and synthetic DOCX fixtures only.
- Create 10 distinct test accounts; do not share one session cookie between users.
- Use at least two separate tenants to test tenant isolation.
- Keep confidential school examination papers out of test data.

## Required scenarios
1. Ten users sign in at the same time and independently load `/api/v1/auth/me`.
2. Each user uploads a different synthetic DOCX; verify each job is visible only to its owning tenant/authorized centre.
3. Refresh job status concurrently; no cross-user job mix-ups or duplicate processing.
4. Simulate one worker restart and one Redis interruption; verify safe retry/recovery and no double output.
5. Verify one user's logout/session expiry does not sign out another user.
6. Verify centre manager, teacher and organization admin permissions against direct API requests, not only hidden UI links.
7. Confirm downloads are blocked unless the job is complete, the independent report is ready, and output hash is present.
8. Record p50/p95 response times, error rate, queue wait, worker throughput and database pool saturation.

## Release decision
Do not claim concurrent-user readiness until the above run is completed and its logs are reviewed. A 10-user smoke test is a baseline only; expected peak load and production infrastructure still determine capacity.
