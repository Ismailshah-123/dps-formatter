# Milestone 6 report: reliability and the 10-user release gate (2026-12-20)

Scope: the open items of milestone 5 that did not need an answer from the owner. The formatting
engine is unchanged (0.3.0), so formatted papers come out exactly as in milestone 5, and the real
papers were not processed again.

Result: the full 10-user release gate ran for the first time and passes **16 of 16** checks. The
work found and fixed **eight defects**; in most of them a teacher would have waited for a paper,
or for the site, without being told why.

Code: <https://github.com/Ismailshah-123/dps-formatter>, branch `milestone-6`. Compare:
<https://github.com/Ismailshah-123/dps-formatter/compare/milestone-5...milestone-6>.

## 1. Defects found and fixed

| # | What went wrong | How it showed | Fix |
|---|---|---|---|
| 1 | The worker did not react to `docker stop`. It was killed after 10 s, in the middle of a paper if there was one | Old worker: exit code 137 | It finishes the current paper, then stops (idle: 1.3 s, exit code 0) |
| 2 | A paper cut off like that stayed "formatting" for 30 minutes, and its teacher was never told | Code review, then gate 4b | Reported after about 10 minutes, with a notice to the uploader |
| 3 | When Redis went away the worker crashed and relied on Docker to start it again. A long outage used up the 12 delivery attempts, and papers then stayed "uploaded" for ever | Code review, then gate 4d | The worker waits and reconnects; attempts are not used up |
| 4 | A queue message lost by Redis, or given up during a database outage, left its paper "uploaded" for ever | Code review; PostgreSQL test | Such papers are queued again after 10 minutes. If that keeps failing, the paper is marked failed and the uploader is told |
| 5 | One paper that hangs would have blocked every other paper, with no way to see it | Code review, then gate 4e | Time limit of 300 s per paper (an extreme paper of 6,000 paragraphs takes about 20 s), and a healthcheck for the worker |
| 6 | With the virus scanner stopped, the API counted as unhealthy, so the web container did not start: no site at all | Found by running the gate | The readiness check answers in under 2 s whatever is down, and now also shows the worker |
| 7 | Replacing only the API container (a normal upgrade) left the site on "502 Bad Gateway" until the web container was restarted too. The HTTPS proxy had the same fault towards the web container | Reproduced: API healthy, site 502 | Both proxies look the address up again; tested with a changed address |
| 8 | An administrator's "Retry" waited up to 15 s before anything happened | Gate: 20 s from retry to finished | Sent to the worker at once: 4 s for the same large paper |

## 2. Test results (exact, run 2026-12-20 on the final code, Windows 11 + Docker Desktop)

| # | Command | Result |
|---|---|---|
| T1 | `python scripts/run_tests.py --frontend --require-pg` (new: all parts at the same time) | **389 passed, 3 skipped**, 0 failed; ruff, mypy, frontend typecheck, tests, source audit and build pass |
| T2 | `sh scripts/render_check.sh test` (the 3 skipped tests need Linux or LibreOffice; whole files run in containers) | **42 passed**, 0 skipped |
| T3 | `python scripts/release_gate.py --email-domain dps.edu.pk` | **16 of 16** (section 3) |
| T4 | `python scripts/e2e_stack.py ... --users 8 --papers 3 --email-domain dps.edu.pk` | **14 of 14**; upload to ready median 868 ms, p95 1375 ms |
| T5 | `node scripts/browser_e2e.mjs ...` (real Chrome) | **10 of 10**, 0 console errors |
| T6 | HTTPS proxy with a self-signed certificate, before and after replacing the web container | 200 / 200 |
| T7 | `cd frontend && npm audit` | found 0 vulnerabilities |

T3 to T6 ran on a separate stack that was deleted afterwards; no test data was added to the
normal database.

The images were built from the project's Dockerfiles on the base images already on this computer.
A build with the newest Python base image was stopped because the download was too slow here. The
first build on the school server will download the newest one: run T3 there.

## 3. The release gate in numbers

Ten users in two schools, each uploading four papers, all at the same moment. The limits were
written into the script before the first run.

| Measure | Median | p95 | Limit (p95) |
|---|---|---|---|
| Sign-in | 446 ms | 473 ms | 3000 ms |
| Upload, virus scan included | 316 ms | 947 ms | 2000 ms |
| Status request | 82 ms | 138 ms | 500 ms |
| Download | 110 ms | 269 ms | 1000 ms |
| Upload to ready | 781 ms | 1625 ms | 10000 ms |
| Waiting in the queue | 181 ms | 530 ms | - |

40 papers in 4.9 s, 211 requests, 0 server errors, at most 11 database connections (limit 30).
These were short synthetic papers; long papers take longer. `10_USER_RELEASE_GATE.md` lists every
scenario.

Two earlier runs did not pass. Run 1 (14 of 15): the gate sent an invalid request in the role
check; no forbidden action was allowed. Run 2 (15 of 16): the API container got its old address
back, so the upgrade check proved nothing. Both were faults in the gate script and were corrected.

## 4. Decisions made

- **Floating pictures wider than the page stay as they are and are reported.** Labels and arrows
  drawn over a diagram would no longer line up if only the picture shrank, and that would change
  the question.
- **Section page breaks stay exactly as typed** (as already decided on 2026-12-11).
- A paper from a crashed worker is reported, not retried automatically.

## 5. Open questions for the owner

1. MCQ labels: keep a-d as typed (current), or change to A-D? This changes exam content.
2. Urdu: which font and size?
3. Should an approver be able to release papers held as "needs manual review"?
4. **New:** the role table says centre managers may not create formatting profiles, but the
   software lets them save a draft for their own centre. Only an owner or administrator can approve
   or activate it, so nothing takes effect without you. Keep this, or block it?

## 6. Remaining issues

- **Waiting for the owner:** the real DPS e-mail domain, the school IP ranges, and a certificate.
  Then install on the school server and run the gate once there.
- The GitHub repository was public when last checked (2026-12-15); private is recommended. It
  holds no exam papers and no secrets.
- Nobody is alerted automatically when something is down; `/health/ready` and
  `docker compose ps` show it.
- Not built: question numbering and indentation, Urdu typography. Both need the school's rule.
- The full list is in `KNOWN_LIMITATIONS.md`, rewritten because it still described the state
  before milestone 1.
