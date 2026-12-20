# Current test results (Phase 1 baseline, 2026-12-20)

Run on commit `402623f` with no product code changed. Computer: Windows 11, Docker Desktop.
Only results that were really run in this phase are in section 1.

## 1. Run in this phase

| # | Command | Result |
|---|---|---|
| 1 | `python scripts/run_tests.py --frontend --require-pg` | **389 passed, 0 failed, 3 skipped**, 22 s. Also passed: ruff, mypy (engine only), frontend typecheck, frontend tests, source audit, production build |
| 2 | `sh scripts/render_check.sh test` | **42 passed, 0 skipped**. Includes the 3 tests skipped in row 1, which need Linux or LibreOffice |
| 3 | `cd frontend && npm audit` | 0 vulnerabilities |
| 4 | `GET /health/ready` on the running Docker stack | `ok`: database, queue, virus scanner and worker all up |
| 5 | Row security on the running database | On for every table except `alembic_version`. The app user is not a superuser and cannot bypass it |
| 6 | Python packages inside the API and worker containers, checked against the public OSV vulnerability database | 41 package versions, 0 with known advisories. A known bad version was sent as a control and was detected. `pip-audit` itself was not run: the download was too slow here |

Row 4 shows that the services are running and connected. It is not a full upload-to-download test.

## 2. Extra checks written for this audit

These were one-time checks on made-up papers, run from the command line. They are **not** in the test
suite yet. They become permanent tests in Phases 3 and 4.

| Check | Result |
|---|---|
| 16 kinds of deliberate damage to a finished paper | All 16 caught |
| A fault planted in the shared answer-line module so that it removes a normal sentence | **Not caught.** Sentence deleted, no failed check, status `ready` (senior and junior templates) |
| The same fault on a question that ends with marks | Caught, but only because the marks check noticed the missing line |
| Instructions and a logo in the header and footer | **Removed, status `ready`**, one `info` note |
| 13 ways of writing marks | 4 aligned, 9 left as typed with no warning |
| Repeated and missing question numbers | Not reported |
| 6 MCQ layouts | 4 correct; options with no dot or bracket, and options inside a table, not split |
| Four tests for held papers and failed reports (parked for Phase 4) | 4 fail, as expected: they prove findings A3 and A4 |

## 3. Real papers

Three papers, processed only on this computer. Only counts were printed; nothing was copied or sent.

| Paper | Status | Checks | Separate text comparison | Pictures identical |
|---|---|---|---|---|
| A (senior) | ready | 22 of 22 | Same (3,789 letters and digits) | 27 of 27 |
| B (junior) | ready | 22 of 22 | Same (1,544) | 6 of 6 |
| C (junior) | held: text boxes, content controls | 22 of 22 | Same (1,651) | 8 of 8 |

The separate comparison uses no engine code. It compares the letters and digits of the paper's main
text, text boxes and equations in order. It does **not** cover headers, footers, punctuation or how
the page looks. Three papers are too few to promise anything about all papers.

## 4. Not run in this phase

| Test | Why | Last known result |
|---|---|---|
| 10-user release gate | Needs about 1.5 GB of memory and a second virus scanner; the computer had 1.0 GB free. The normal stack was not stopped without the owner's agreement | 16 of 16 in the milestone 6 report. **Not confirmed here** |
| Live upload-to-download test (`e2e_stack.py`) and browser test | They would add test data to the normal database, and a separate stack needs the same memory | 14 of 14 and 10 of 10 in the milestone 6 report. **Not confirmed here** |
| Backup and restore | Restoring replaces the current data | Described as done in older documents. **Not confirmed here** |
| CI on GitHub | Not looked up | Unknown |
| Microsoft Word | Not installed on this computer | Never tested |
| School server | Not available yet | Never tested |
