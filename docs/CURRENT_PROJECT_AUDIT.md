# Current project audit (Phase 1, 2026-12-20)

What the code really does today, checked against the source and by running it. Code checked:
commit `402623f` (end of milestone 6). No product code was changed during the audit.
Test commands and numbers: `CURRENT_TEST_RESULTS.md`. What to do next: `REMAINING_WORK.md`.

How each finding is proven:
- **Run** = shown by running the code
- **Code** = read in the source, not run
- **Earlier report** = written in an older document, not checked again

## 1. Short answer

The base is solid: sign-in, school separation, upload, virus scan, queue, worker, encrypted storage
and download work together, and 389 automated tests pass. It is **not ready for real exam use**.
Five problems come first:

1. The checker can miss a deleted sentence, because it shares code with the formatter.
2. Text and pictures in a paper's own header or footer are removed, and the paper still says "ready".
3. Papers held for review can never be downloaded or released, even when every check passed.
4. When a paper fails its checks, its page shows an error instead of the reason.
5. The program that opens uploaded files is also given the database administrator passwords.

## 2. Most serious findings

| ID | Finding | Proof | Where |
|---|---|---|---|
| A1 | **The checker is only partly independent.** It asks the formatter's own modules what was supposed to change, then removes those paragraphs from the comparison. A fault was planted in the answer-line module so that it treated a normal sentence as an answer line. The sentence was deleted, no check failed, and the status was `ready`. | Run | `verify_layout.py:27-33`; also `marks`, `mcq`, `fit`, `keep` |
| A2 | **Header and footer content is lost quietly.** A made-up paper with "Use a black pen only", a logo and "Answer ALL questions" in its header and footer came out `ready`, with all of it gone. The only sign is an `info` note. No test covers this. | Run | `inventory.py:198-207`, `layout.py:299` |
| A3 | **Held papers are a dead end.** The worker throws the formatted file away unless the status is `ready`. | Run (tests written, parked for Phase 4) | `process_job.py`, the `!= "ready"` branch |
| A4 | **A paper that fails its checks gives error 503** on its own page, because the API accepts only a two-field report for `failed`. | Run (same tests) | `batches_jobs.py:151`, `:389` |
| A5 | **Too many passwords in the API and worker.** Both containers get the whole `.env`: the database superuser and owner passwords and the set-up token. Row security does not stop a superuser, so a break-in through a bad file could reach every school's data. | Run (variable names listed in the running containers, values not read) | `docker-compose.yml:51,61,93` |

About A1: this is a weakness in the safety net. No real paper is known to have lost text this way.
A separate comparison that uses no engine code found the same letters and digits, in the same order,
in all three real papers tested.

About A3: an earlier report counted 57 of 266 real papers (about 1 in 5) as held. Not counted again.

## 3. Formatting, rule by rule

Made-up papers, senior template.

| Rule | Works | Does not work yet |
|---|---|---|
| Font Calibri 12 | Body and table text. Equations, symbols and Urdu are left alone and counted | - |
| Page, header, page numbers | Legal page, one header line, "Page N of M" | Replaces the paper's own header (A2) |
| Numbering and indentation | Nothing. Text stays as typed | No hanging indents for 1. / (a) / (i). Repeated or missing numbers are **not reported** |
| Marks | `[2]`, `[2 marks]`, `(2 marks)` at the end of a line move to the right margin | Left as typed with **no warning**: `(2)`, `[2+1]`, `[ /2]`, `2 marks`, marks alone on a line, marks in tables, marks with no space before them or a space after them |
| MCQ | Options on one line, or two per line, are put one per line | Options without a dot or bracket (`A x  B y`), and options inside tables. No rule for option indent or spacing |
| Answer lines | Typed lines are redrawn from the marks and kept on one page | Ten typed lines under a `[2]` question become three. This follows the owner's rule, but the teacher gets only an `info` note |
| Wide tables and pictures | Scaled to fit | Floating pictures are reported, not changed |
| Paragraph spacing | Not changed | Uneven spacing stays uneven |
| Urdu | Left as typed and counted | On hold until the owner confirms the font |
| Agreed warnings | Blank pages, text boxes, comments, tracked changes | Marks that do not add up, repeated labels and missing figures were agreed on 2026-12-11 but are not built |

**Real papers** (three, on this computer only, counts only): two came out `ready`, one was held for
text boxes and content controls although all 22 of its checks passed. Pictures were identical. In the
two Maths papers no marks were moved, because the teacher had already right-aligned 43 of 51 of them.
That is correct behaviour, not a fault. The other 8 were left as typed with no warning.

## 4. What the checker does well

16 kinds of damage were made on purpose to a finished paper: a changed word, mark, question number,
option or table cell; swapped options and cells; deleted and repeated paragraphs; a missing answer
line; hidden, white and struck-out text; a pushed-out indent; a changed style file. **All 16 were
caught.** Files the formatter should not touch must be byte-identical, and the same input must always
give the same output.

The gap is A1: damage that comes from a wrong decision in a shared module.

## 5. Backend, database and worker

**Good, seen in code and tests**
- Passwords use Argon2id. Sessions are stored as digests and can be revoked. Requests that change data need a CSRF token.
- Every table except the migration marker has row security. The app's database user is not a superuser and cannot bypass it.
- The audit log is append-only and hash-chained.
- Uploads are checked as untrusted files before any XML is read. If the virus scanner does not answer, the upload is refused.
- Papers are encrypted on disk, and one school's file cannot be opened as another school.
- The worker has no internet, a read-only disk, memory and time limits, and recovers from restarts.
- AI is off and not connected: nothing outside `apps/ai_gateway` uses it.

**Gaps**

| ID | Finding | Proof |
|---|---|---|
| B1 | Failed sign-ins and lockouts are not written to the audit log | Code, `auth.py` login |
| B2 | Only owners and administrators need an authenticator code. Centre managers and approvers can open a whole centre's papers with a password only | Code, `auth.py:51` |
| B3 | The same 6-digit code works again until it expires (up to about 90 seconds) | Code, `security.py` `verify_totp` |
| B4 | One secret protects both stored papers and authenticator secrets. There is no way to change it without losing access to them | Code, `local_encrypted.py`, `security.py` |
| B5 | Python packages and base images are not pinned, so two builds can differ. The CI vulnerability check can never fail (`pip-audit \|\| true`) | Code, Dockerfiles, `ci.yml` |
| B6 | The sign-in limiter lives in memory, so only one API process may run | Code, `ratelimit.py` |
| B7 | Redis has no password. It is reachable only from the internal Docker networks | Code, `docker-compose.yml` |
| B8 | The person who writes a formatting profile can also approve it | Code, `profiles.py:78,153` |
| B9 | The software says "Approve or discard the existing draft first", but nothing can discard a draft. An older profile version cannot be switched back on | Code, `profiles.py` |
| B10 | The release queue does not look at the paper's status, so expired papers may stay listed | Code, `batches_jobs.py:305` |
| B11 | Checking the audit log loads every event into memory, which will get slow | Code, `audit.py` |
| B12 | Type checking covers the engine only, not the API or worker | Code, `ci.yml`, `run_tests.py` |

Not in Git history: no Word, PDF, ZIP, key or `.env` files, and no common secret patterns.

## 6. Frontend

- All pages use real API data. No made-up statistics, dead links or "coming soon" pages were found in the pages read.
- **Some promises are too strong.** "Exam text is never changed" and "blocks the download if anything differs" are not true while A1 and A2 are open.
- Every held paper is described as "a check did not pass", even when all checks passed.
- The API can add a new version of a profile and create batches, but no screen does this.
- The school emblem is a crop from a scan. The official logo file is still needed from the school.
- The sign-in page has a 3D scene (`three`). It is decoration only. The new brief asks for a minimal design, so this is a question for Phase 5.

## 7. Conflict to settle: which rules are confirmed?

The new brief says only **Calibri 12** is confirmed. `FORMATTING_DECISIONS.md` records the owner's
approval on 2026-12-11 and 2026-12-14 of more rules: Legal page and margins, header, marks, answer
lines, MCQ, keep-together, picture fitting, equations and clean-up. Some of these were left to Claude
to decide. The templates mark all of them as confirmed.

Nothing was switched on or off. A template does nothing until an administrator creates a profile from
it, approves it and activates it. Without an active profile, uploads get Calibri 12 only.

## 8. Earlier reports compared with this audit

| Earlier statement | Now |
|---|---|
| 389 tests pass, 3 skipped (milestone 6) | Confirmed, same numbers |
| 42 Linux and LibreOffice tests pass | Confirmed |
| 0 frontend package vulnerabilities | Confirmed |
| The checker is "independent of the formatter" | **Only partly true** (A1) |
| "Exam text is never changed" | **Not true for headers and footers** (A2) |
| 10-user gate 16 of 16, live test 14 of 14, browser test 10 of 10 | Not run again in this phase |
| `README.md` (4 November) and `SECURITY.md` list login limits, invitations and password reset as missing | Out of date: these are built |

## 9. SaaS readiness

Data separation between schools is built and tested. Missing: plans, billing and usage limits;
sign-up (a new school needs the installation token); settings per school for e-mail domain and
network (today they apply to the whole installation); templates for other schools; cloud storage with
managed keys; monitoring and alerts; password reset by the user; privacy and terms documents; an
outside security test; more than one API process.

## 10. What was not inspected

Read only in part: migrations, `fit.py`, `layout_metrics.py`, `survey.py`, the AI classifier, and the
Staff, Audit, Account, Settings and Dashboard pages. Not checked: CI results on GitHub, how papers
look in Microsoft Word (not installed here), and anything on a school server.
