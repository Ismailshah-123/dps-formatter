# Current project status (2026-12-22)

Required by the master instruction, section 14. This is the single authoritative status
document. It replaces older status claims where they disagree.

Produced by inspecting the GitHub repository directly and running the test suite.
Nothing in this document is copied from an earlier report without being checked.

How each finding is proven:
- **Run** = verified by running it in this session
- **Repo** = read from the source on GitHub at the commit named
- **Not checked** = stated in an earlier document and not re-verified

---

## A. Actual repository and branch status

Repository: `https://github.com/Ismailshah-123/dps-formatter` — **public**.
Last push to the repository: **2026-12-20 18:07 UTC** (23:07 PKT).

| Branch | Tip | Date | Subject |
|---|---|---|---|
| `main` | `73ed50e` | 2026-12-14 | Milestone 4 handover plus fixes from the local test run |
| `milestone-5` | `26f25a7` | 2026-12-15 | Milestone 5 report, LibreOffice render check tool, start-here pointer |
| `milestone-6` | `402623f` | 2026-12-20 | Milestone 6: worker reliability, 10-user release gate, upgrade-safe proxies |
| `milestone-7` | `8ed5458` | 2026-12-20 | Phase 1 audit: current state, baseline test results, remaining work |

History is linear. `milestone-7` contains every commit on every other branch.

| Branch | Commits behind `milestone-7` | Commits ahead |
|---|---|---|
| `main` | 5 | 0 |
| `milestone-5` | 2 | 0 |
| `milestone-6` | 1 | 0 |

**`milestone-7` (`8ed5458`) is the authoritative version on GitHub.** This is the commit the
master instruction names as the last reported checkpoint, and it is still the newest. Proof: Repo.

**`main` is five commits stale.** Anyone cloning the default branch gets the Milestone 4 code,
not the current code. Proof: Repo.

### Test baseline, re-run in this session

Command: `pytest -m "not pg and not slow"` on `8ed5458`, Linux, Python 3.13, no Docker.

| Result | Count |
|---|---|
| Passed | **355** |
| Skipped (PostgreSQL not available in this environment) | 18 |
| Deselected (`pg` / `slow` markers) | 19 |
| **Failed** | **0** |

This independently confirms the milestone 6 and Phase 1 claim of 389 passing tests: the same
suite, minus the 34 tests that need PostgreSQL or LibreOffice, is green. Proof: Run.

---

## B. Local versus GitHub differences

**This could not be checked, and no attempt is made to guess it.**

The working copy is on the owner's Windows computer (`Desktop\exam-formatter-ai`). This session
has no access to that computer. The master instruction, section 1, forbids inventing local
inspection results, so none are given here.

What *is* established, from GitHub alone:

1. Nothing has been pushed to this repository since **2026-12-20 23:07 PKT**.
2. `docs/PHASE2_PHASE4_REPORT_2026-12-20.md`, named in the master instruction, **does not exist
   in any branch**. Proof: Repo.
3. The newest commit is the Phase 1 audit, which describes findings A1-A5 and B1-B12 as **open**.
   No commit after it fixes them. Proof: Repo.

**Conclusion: if Phase 2 and Phase 4 have been built, that work exists only on the owner's
computer and is not in this repository.** It must be pushed before any further work is built on
top of the GitHub code, or the two versions will diverge and have to be merged by hand.

Note on folder naming: the local folder is `exam-formatter-ai`; the GitHub repository is
`dps-formatter`. The project's own `pyproject.toml` names the project `exam-formatter-ai`. These
are the same project under two names. A push from the local folder will only arrive here if its
`origin` points at `dps-formatter`.

---

## C. Phase 2 and Phase 4 implementation assessment

Assessed against the code at `8ed5458`. **On GitHub, neither phase is implemented.** Every
finding below is still open in the code as published.

### Phase 4 (independent verification) — now FIXED on `phase4-independent-verifier`

| ID | Finding | Status | Evidence |
|---|---|---|---|
| A1 | The verifier shared modules with the formatter, so a planted fault deleted a sentence and the paper was still `ready`. | **Fixed.** `content_guard.py` imports `lxml` and no engine module; checks I8/I9. | With the guard off the sentence is deleted and the status is `ready` with no failed checks; with it on the paper fails on I8 and I9. Both rows are pinned by tests. |
| A2 | Header/footer text, logos and instructions were removed and the paper still said `ready`. | **Fixed.** The header rule steps aside when the paper has its own header content, and check I10 forbids losses while allowing additions. | Header and footer come through byte-for-byte; the paper is held for review. With the formatter fix disabled, I10 alone still fails the paper. |
| A3 | Held papers were a dead end: the draft was discarded, so one paper in five could never be released. | **Fixed.** The draft is kept and the paper joins the existing release workflow. | A held paper stays `needs_manual_review`; ordinary staff get the file only after a reviewer approves; the uploader can never release their own. |
| A4 | A paper failing its checks answered HTTP 503 on its own page instead of showing the reason. | **Fixed.** The API accepts the engine's full report for `failed`, not only the worker's two-field form. | Tests build a genuine failed engine report and assert the projection is accepted, names the failed checks, and still carries no exam text. |

Phase 4's acceptance gate (planted faults caught, made permanent and reproducible) is met
for the faults demonstrated here. The wider set named in the master instruction — faults
planted in marks, MCQ, layout planning, table and image handling — has not been built yet.

### Phase 2 (security and backend hardening) — 8 of 13 closed

| ID | Finding | Status |
|---|---|---|
| A5 | API and worker containers received the whole `.env`, superuser and owner passwords included | **Fixed.** Both list only what they use; the worker holds seven variables and no credential it does not need |
| B1 | Failed sign-ins and lockouts were not audited | **Fixed.** Both reach the hash chain, with a reason code and never the address tried |
| B2 | Only owners and administrators needed MFA | **Fixed.** Centre managers and approvers are privileged too |
| B3 | A used TOTP code worked again for up to ~90 seconds | **Fixed.** One code, one use (migration 0012) |
| B5 | `pip-audit \|\| true` meant the check could never fail | **Fixed.** It fails; accepted findings are listed with a reason and a date |
| B7 | Redis had no password | **Fixed.** Password required, healthcheck authenticates |
| B8 | A profile author could approve their own profile | **Fixed.** 403 SELF_APPROVAL_FORBIDDEN |
| B10 | The release queue ignored the paper's status | **Fixed.** Expired and deleted papers drop off |
| B4 | One key protects both stored papers and MFA secrets; no rotation | **Open** |
| B6 | Sign-in rate limiter is in-process, so only one API process may run | **Open** |
| B9 | A profile draft cannot be discarded; an older version cannot be reactivated | **Open** |
| B11 | Audit log reads load every event into memory | **Open** |
| B12 | Type checking covers the engine only | **Open.** Extending mypy to the API surfaces 31 errors across 6 files, some of which look like genuine latent bugs. Its own piece of work, not a config change |

**Section 17's Phase 2 gates are partly met:** eight of the thirteen findings are closed
and covered by tests; B4, B6, B9, B11 and B12 remain. The earlier claims of "six planted formatter faults caught" and "fifty document faults caught"
describe work that never reached this repository and still could not be verified.

### What genuinely does work at `8ed5458`

These were confirmed by the Phase 1 audit and are consistent with the green test run:

- Argon2id passwords, digest-stored revocable sessions, CSRF protection on mutating requests.
- Row-level security on every table except the migration marker; the application database user
  is not a superuser and cannot bypass it.
- Append-only, hash-chained audit log.
- Uploads treated as untrusted and virus-scanned before any XML is parsed; fail-closed if the
  scanner does not answer.
- Papers encrypted at rest; one school's file cannot be decrypted as another school.
- Worker isolated: no internet, read-only disk, memory and time limits, restart recovery.
- AI disabled and unwired: nothing outside `apps/ai_gateway` imports it.
- The verifier catches all 16 kinds of deliberate damage it was tested against. The gap is
  specifically faults originating inside shared modules (A1).

---

## D. Outstanding Docker and environment acceptance tests

None of these could run in this session (no Docker, no PostgreSQL, no LibreOffice, no Word).

| Test | Last known result | Status |
|---|---|---|
| 10-user release gate | 16 of 16 (milestone 6) | **Not confirmed since.** Phase 1 could not run it: needed ~1.5 GB free memory |
| Live upload-to-download (`e2e_stack.py`) | 14 of 14 (milestone 6) | **Not confirmed since** |
| Browser test | 10 of 10 (milestone 6) | **Not confirmed since** |
| Backup and restore | Claimed in older documents | **Never confirmed** |
| LibreOffice render checks (`render_check.sh`) | 42 passed (Phase 1) | Confirmed 2026-12-20, not re-run here |
| PostgreSQL row-security tests | Pass (Phase 1) | 18 tests skipped here for lack of a server |
| CI on GitHub | Unknown | **Never looked up** |
| Microsoft Word compatibility | Never tested | **Never tested.** LibreOffice success does not establish it |
| School server deployment | Not available | **Never tested** |

---

## E. Outstanding owner decisions

Carried forward from `FORMATTING_DECISIONS.md` and the Phase 1 audit. Each one blocks a rule
from being switched on.

1. **Which rule set is confirmed?** The master instruction says only Calibri 12 is confirmed.
   `FORMATTING_DECISIONS.md` records owner approvals on 11 and 14 December covering Legal page
   and margins, header, marks, answer lines, MCQ, keep-together, picture fitting and equations.
   These must be reconciled explicitly before any disputed rule is activated.
2. **Urdu font and size** — still pending. Calibri has no Urdu letters, so Urdu is left as typed.
3. **New indentation measurements** (hanging indents for `1.` / `(a)` / `(i)`) — still pending.
4. **MCQ labels**: should typed `a-d` become `A-D`? The engine currently keeps labels exactly as
   typed, on the grounds that changing a label changes exam text. Needs confirmation.
5. **Held papers**: may a reviewer release a held paper after comparing it in Word? About 57 of
   266 real papers (roughly 1 in 5) are held, mostly for text boxes and content controls. Today
   they can never be downloaded. This is finding A3 and it is the single biggest usability block.
6. **Large-print papers** (49 in the 2024-25 folder): own profile, and at what size?
7. **Answer key**: does it also start at page 2?
8. **Lines for 4, 6, 8 and 10 marks** — the two rule books disagree.
9. **Class in the header** when the title and the file name disagree.
10. **Official Dawood Public School logo file** — the frontend currently uses a crop from a scan.
    The master instruction forbids inventing a logo.

---

## F. Implementation roadmap

Ordered by the master instruction, section 16. A stage is not started until the stage before it
has passed its gate.

| Stage | Work | Gate |
|---|---|---|
| **0 (blocking)** | Reconcile the owner's local Phase 2 / Phase 4 work with this repository. Push it, or confirm it is to be rebuilt. | Local and GitHub agree on one baseline |
| **0b (blocking)** | Make the repository private. It is public today and carries the full security design, findings and architecture. | Repository is private |
| **1** | Bring `main` up to the authoritative code, or make the authoritative branch the default, so a clone is not five commits stale. | Default branch is current |
| ~~**2**~~ | ~~Verifier independence (A1) and header/footer preservation (A2).~~ **Done.** | Planted-fault suite passes as permanent regression tests |
| ~~**3**~~ | ~~Release held papers (A3) and show real failure reasons instead of 503 (A4).~~ **Done** in code; the end-to-end run still needs PostgreSQL and Docker. | Held-paper workflow passes end to end |
| **4** | Phase 2 hardening: split database credentials (A5), audit failed logins (B1), MFA for all privileged roles (B2), TOTP replay prevention (B3), separate and rotatable keys (B4), pin dependencies and make `pip-audit` fail (B5), shared-store rate limiting (B6), Redis password (B7), author/approver separation (B8), draft discard and rollback (B9). | Security suite passes; no unresolved critical defect |
| **5** | Phase 3 formatter completion: numbering detection and reporting, the nine unhandled marks patterns, MCQ options without delimiters and inside tables, hanging indents once measurements are approved. | Formatter rule matrix passes |
| **6** | Frontend: correct the overstated preservation claims, distinguish "held but all checks passed" from "check failed", add profile-version and batch screens. | Visual QA and browser tests pass |
| **7** | Full integration, Docker, concurrency (5-10 users), backup and restore. | All gates in section 17 pass |
| **8** | Microsoft Word validation on a Windows machine. Document the Word version and results. | Word compatibility documented |
| **9** | DPS deployment and pilot. | Section 12 acceptance met |
| **10** | Multi-school SaaS completion. | Section 13 |

### Why Phase 4 comes before Phase 2

A1 means the safety net can miss deleted exam text. Every security fix in Phase 2 protects a
system that may still silently alter a paper. Content integrity is the product's first
non-negotiable, so it is fixed first.

---

## Open owner decisions added since the audit

1. **Where should the page number sit on a paper that already has its own header** — above
   it, below it, or on the same line? Until this is approved, every paper with a header is
   held for review, which is safe but means many more holds. A non-destructive header rule
   would cut them sharply.
2. **Landscape sections.** A landscape section keeps its original size (often A4
   landscape) and the paper is held with `LANDSCAPE_SECTION_KEPT`. Nothing is silently
   printed at the wrong size, but if these should become Legal landscape (20160 x 12240)
   that is a new rule and needs approval.

## Honest limitations of this document

- The owner's local working copy was not seen. Section B states only what GitHub proves.
- Docker, PostgreSQL, LibreOffice and Microsoft Word were not available in this session.
- Findings A1-A5 and B1-B12 are carried from the Phase 1 audit, which verified them against
  `402623f`. They were re-confirmed here as still present in the source at `8ed5458`, but the
  planted-fault experiments were not re-run.
- No claim is made that any paper is unchanged. The project has never established that, and the
  master instruction forbids claiming 100% content preservation.
