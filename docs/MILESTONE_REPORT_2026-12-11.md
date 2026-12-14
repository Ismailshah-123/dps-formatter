# Milestone 1 report: full product (2026-12-11)

Scope: make the application operational end to end (frontend, backend, database, login,
authorisation, security, operations). Formatting rules were **not** changed: only the confirmed
Calibri 12 pt body/table rule exists; every other rule stays inactive until the owner approves it.
No exam text is added, removed, rewritten or reordered. All test papers are synthetic.

## Test results (exact, run 2026-12-11 on the final code)
| # | Command | Result |
|---|---|---|
| T1 | `pytest tests -q` (with PostgreSQL 16 for the RLS/integration tests) | **249 passed**, 0 failed, 0 skipped, 1 warning (Starlette TestClient deprecation) |
| T2 | `ruff check .` | All checks passed (baseline: 93 findings) |
| T3 | `mypy packages/docx_engine/src --ignore-missing-imports` (CI gate) | Success, 14 files |
| T4 | `mypy app` in `apps/api` (not a CI gate, informational) | 26 typing findings in 6 files; reviewed, no runtime bug found (Optional narrowing, variable reuse) |
| T5 | `npm run audit:source` / `npm test` / `npm run typecheck` / `npm run build` | pass / 9 of 9 pass / pass / pass (JS 249 KB, 78 KB gzip) |
| T6 | `npm audit` | 0 vulnerabilities |
| T7 | `pip-audit` | no known vulnerabilities (local package itself not on PyPI, skipped) |
| T8 | `scripts/e2e_stack.py` against the live Docker stack | **12 of 12 PASS** (see below) |
| T9 | Headless-Chrome UI walk-through (setup, MFA, upload, verify, download, staff invite, audit, settings, mobile, teacher view) | pass; only console message is the expected 401 from the signed-out session probe |
| T10 | Backup -> damage -> restore round trip | pass: job digest and SHA-256 of all 152 stored files identical; E2E 12/12 after restore |

### Live stack E2E (T8)
Stack: PostgreSQL 16, Redis 7, real ClamAV, API, worker, nginx web, all healthy
(`/health/ready` = database, queue, scanner up).
Checks: bootstrap refused without token; bootstrap with token; owner MFA enrolment; 8 teachers
invited, activated, signed in; non-DOCX rejected (400); EICAR inside a DOCX blocked by real ClamAV
(MALWARE_SCAN_BLOCKED); 8 concurrent users x 3 papers upload -> format -> verify -> download with
identical text, Calibri 12 and matching hash; teacher cannot see or download another teacher's
paper; dashboard ready = 24; audit chain intact; logout ends session.
Timing (24 papers): wall 3.2 s, upload median 208 ms, upload-to-ready median 765 ms, p95 1032 ms.

## What changed
Defects QA-003..QA-024 are tracked in `docs/QA_BASELINE_2026-12-11.md`; 19 fixed, QA-015 partly,
QA-019 open (documented). Main additions: staff lifecycle with activation links, central role
matrix (`docs/ROLE_PERMISSION_MATRIX.md`), token-gated bootstrap, rate limits and timing-safe login,
centre-scoped jobs, paper list/search/summary/delete, readable verification findings, retention
expiry, audit log viewer with integrity check, rebuilt frontend, single-origin nginx proxy,
health probes, backup/restore scripts (`docs/OPERATIONS_RUNBOOK.md`).

## Owner setup steps
See `docs/OPERATIONS_RUNBOOK.md` section 2: fill `.env`, `docker compose up -d --build`,
set up organisation with the bootstrap token, enrol MFA, add centres, invite staff.

## Remaining issues (not production-ready claims)
1. Formatting: only font/size rules exist; per-paper rules are the next phase.
2. No e-mail delivery: admins pass activation links by hand.
3. Rate limiter is in-memory per API process (fine for one API container).
4. Worker runs the engine in-process; isolation relies on container limits (QA-019).
5. Approval workflow for `approver` missing; profile authors can self-approve (QA-015).
6. Storage is local encrypted disk; no KMS/object store. Key loss = data loss (back up .env).
7. No TLS in Compose; a front HTTPS proxy is required (runbook section 1).
8. ClamAV signature updates could not be tested here (outbound blocked); DB was the bundled one.
9. AI gateway exists but is not wired; AI stays OFF.
10. No monitoring/alerting beyond health endpoints and JSON logs.

## Next milestone
Formatting phase, one paper at a time: owner supplies a paper and the instruction, we encode it
as an approved rule with tests that prove text is unchanged.
