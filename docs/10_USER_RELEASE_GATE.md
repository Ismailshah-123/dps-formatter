# 10-user release gate

The release check for 5 to 10 staff working at the same time. `scripts/release_gate.py` runs it
for real on a separate, disposable Docker stack with synthetic papers. Results of each run are in
the milestone reports (first full run: `MILESTONE6_REPORT_2026-12-20.md`).

```
docker compose stop                 # only on a small computer: the gate needs about 1.5 GB
python scripts/release_gate.py --email-domain dps.edu.pk
docker compose start
```
The script only accepts project names that start with `exam-gate`, uses its own containers and
volumes, and deletes them at the end, so it cannot touch the school's stack or papers.

| # | Scenario | How it is proven |
|---|---|---|
| 1 | Ten users sign in at the same moment | Ten separate accounts in two schools; each session returns its own user |
| 2 | Different papers, no mix-ups | 40 papers; every download is the user's own paper, text identical, hash correct. Every user tries every other user's paper by its address: refused. Owners cannot open the other school's papers |
| 3 | No duplicate processing | Database: one claim and one completion per paper |
| 4a | Worker restarted while papers wait | All finish, none twice |
| 4b, 4c | Worker killed inside a paper | Other papers finish; the uploader is told; an administrator's retry finishes it once |
| 4d | Redis outage | Uploads are accepted, wait, and finish once; the worker does not crash |
| 4e | A paper that hangs | The time limit ends it; the worker reports healthy |
| 4f | Virus scanner down | Uploads are refused |
| 4g | API container replaced (upgrade) with the scanner down | API healthy again, site and sessions work without restarting the web container |
| 5 | Sign-out and session expiry | Only that user's session ends |
| 6 | Roles on direct API requests | Teacher, centre manager and signed-out requests refused |
| 7 | Download of an unverified paper | Refused |
| 8 | Measurements | p50/p95 times, error count, queue wait, worker time and database connections, compared with limits that were set before the first run |

## What a pass means
It shows that the software handles ten simultaneous users on the computer where it ran. It says
nothing about the school's server or network: run it once there before going live.
In 4b the ten-minute lease of the killed paper is moved to "now" in the gate's own database
instead of waiting for it.
