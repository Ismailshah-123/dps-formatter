# Milestone 5 report: local run, browser test, remaining formatting, premium motion (2026-12-15)

Scope (owner brief, steps 1-3 plus the frontend motion request):
1. Run the full test suite and the Docker stack (api, worker-docx, web) on the school build computer.
2. Run a full upload -> process -> verify -> download test in a real browser.
3. Build the remaining formatting: dotted answer lines by marks, MCQ one option per line, wide tables
   and pictures, Urdu/right-to-left text, and a warning (never a deletion) for a page of blank lines
   before Q1.
4. (Waiting for the owner) school deployment with the real DPS e-mail domain and IP ranges.

Hard rules kept: no exam text is changed, added, removed or reordered; no examiner box, no added
[Total]; AI stays OFF and no AI model is used for formatting; every new or changed code file is
documented in `docs/FILE_CATALOG.md`. Real papers were processed **only on this computer** and are
not in the repository, tests or fixtures.

Code: <https://github.com/Ismailshah-123/dps-formatter>. Branch `main` = Milestone 4 handover plus
the local-run fixes (commit `73ed50e`); branch `milestone-5` = this milestone. Compare:
<https://github.com/Ismailshah-123/dps-formatter/compare/main...milestone-5>.

## 1. Test results (exact, run 2026-12-15 on the final code, Windows 11 + Docker Desktop)

| # | Command | Result |
|---|---|---|
| T1 | `.venv/Scripts/python -m pytest -q` with PostgreSQL 16 for the RLS/integration tests (env below) | **369 passed, 2 skipped**, 0 failed, 1 warning (70 s) |
| T1a | Skipped: `test_encrypted_storage.py:59` | POSIX file modes; Windows has none. Runs in the Linux containers/CI |
| T1b | Skipped: `test_engine_layout.py:237` (needs LibreOffice) | Run in the render container: `sh scripts/render_check.sh test` -> **1 passed** |
| T2 | `.venv/Scripts/python -m ruff check .` | All checks passed |
| T3 | `.venv/Scripts/python -m mypy packages/docx_engine/src --ignore-missing-imports` (CI gate) | Success: no issues found in 24 source files |
| T4 | `cd frontend && npm run typecheck` / `npm test` / `npm run audit:source` / `npm run build` | pass / **12 of 12** / pass (24 files) / pass |
| T5 | `cd frontend && npm audit` | found 0 vulnerabilities |
| T6 | `docker compose build api worker-docx web && docker compose up -d` | exit 0; postgres, redis, clamav, api, web healthy; worker-docx up (no healthcheck defined, see section 6); `/health/ready` = database, queue, scanner up; `/api/v1/meta` engine `0.3.0` |
| T7 | `python scripts/e2e_stack.py --base http://localhost:3000 --token $TOKEN --users 8 --papers 3 --email-domain dps.edu.pk` | **14 of 14 PASS**. 24 papers: wall 3.3 s, upload median 258 ms, upload-to-ready median 828 ms, p95 1250 ms, max 1266 ms |
| T8 | `node scripts/browser_e2e.mjs --base http://localhost:3000 --token $TOKEN --paper synth.docx --out ./browser-e2e --email-domain dps.edu.pk` | **10 of 10 PASS**, 0 browser console errors, 15 s (section 2) |
| T9 | Independent re-verification of the file the browser downloaded against the original | ready, **22 of 22** checks; answer blocks of 2, 4 and 3 lines |
| T10 | Engine on the 3 real papers on this computer x 4 DPS templates (12 runs, local only) | every check passed in all 12 runs; 9 ready, 3 needs review (section 3) |
| T11 | Visual render (LibreOffice in `infra/render`, no network) of synthetic and real outputs | Legal 612 x 1008 pt pages, header "Page N of M", answer lines, options, fitted table/picture correct |

PostgreSQL test environment used for T1 (a throw-away container `exam-test-pg` on port 5433):
```
EXAM_TEST_OWNER_URL=postgresql+psycopg://exam_owner:owner_pw@localhost:5433/exam_test
EXAM_TEST_APP_URL=postgresql+psycopg://exam_app:app_pw@localhost:5433/exam_test
TOKEN=$(grep "^EXAM_BOOTSTRAP_TOKEN=" .env | cut -d= -f2-)
```
Synthetic papers: `python scripts/make_synthetic_paper.py` (invented content only).

## 2. Browser test (step 2)

Real headless Chrome driven over the DevTools protocol (`scripts/browser_e2e.mjs`, no npm
packages), through the same pages staff use:

| Step | Result |
|---|---|
| Sign-in page draws the animated 3D backdrop (or the static fallback without WebGL) | PASS (3D scene drawn) |
| First-time setup with the installation token | PASS |
| Owner signs in and enrols the authenticator (six-digit code computed from the key shown) | PASS |
| Profile created from the DPS senior template, approved and activated | PASS |
| Teacher invited from the Staff page | PASS |
| Teacher activates the link and signs in; no staff menu | PASS |
| Teacher sees the active profile preselected on Upload | PASS (DPS senior (v1)) |
| Upload -> malware scan -> format -> verify finished as Ready | PASS |
| Paper page: every verification check passed (I1-I7, S1, C1, L1-L13) | PASS, 22 of 22 |
| Download in the browser; SHA-256 equals the server record | PASS |

**Defect found and fixed by this test.** The first browser run stopped at "Ready": every request for
the paper returned 503. Cause: the engine 0.3.0 report used the layout-change key
`answer_lines.blocks`; the API's strict, content-free report projection only accepts keys of the
form `[a-z]+.[a-z_]+`, so it refused the whole report (fail closed). Fix: keys renamed
`answers.blocks` / `answers.paragraphs_replaced`; the API catalogue gained titles for L11-L13 and
explanations for the five new finding codes. A new test
(`tests/unit/test_report_catalogue.py`, 20 cases) passes the real engine report for every template
and synthetic paper through the API projection, so this cannot recur silently.

## 3. Formatting built (step 3), engine 0.3.0

Methods chosen (the owner asked me to choose the professional method and say what I chose):

| Rule | What the engine does | What it never does |
|---|---|---|
| Answer lines | Only lines the teacher already typed under a question ending with marks (rows of dots/underscores, underlined tabs, a leader tab) are redrawn as one paragraph of dotted lines: **1 mark 2 lines, 2 marks 3, 3 marks 4**, then +1 per mark, at most 12; 24 pt apart (30 pt in large print); full text width; 12 pt before the next question; kept on one page | Invent lines where none were typed; touch working space, tables, "Answer ......[2]" lines or any line holding a letter, digit, picture, numbering, border or section break |
| MCQ | Options typed on one line ("A. x  B. y  C. z  D. w") are split so each option starts its own line (line breaks inside the same paragraph); option groups are kept together with their stem | Change a label or a word; labels stay exactly as typed (a-d stays a-d, open question 1) |
| Wide tables and pictures | Scaled by one factor to the text width; proportions kept; nested pictures scaled with their table | Crop, move or re-wrap; floating pictures are not changed (pending) |
| Urdu / right-to-left | Highlights/shading/colour cleaned like other text; Urdu question words recognised for keep-together; marks alignment skips right-to-left paragraphs; Urdu keeps its own font and size | Force Calibri on Urdu (Calibri has no Urdu letters) |
| Blank page before Q1 | Warning `BLANK_PAGE_BEFORE_FIRST_QUESTION` when the empty lines before the first question fill about half a page or more; `LONG_BLANK_GAP` for most of a page elsewhere | Delete the blank lines (warning only; download is not blocked) |

New verifier checks: **L11** answer lines drawn exactly from the marks (typed lines only),
**L12** every option starts a line and nothing else changed, **L13** every scaled width equals the
source width times one factor, aspect ratios kept. Templates: senior, junior and large print have
answer lines and MCQ on; the shared template has neither (it only fits wide content). Stored profile
hashes of existing profiles are unchanged.

Real papers on this computer (results only; no exam text is printed, logged or committed):

| Paper | senior | junior | large print | shared |
|---|---|---|---|---|
| Chemistry IX question bank 2026-27 | ready, 9 answer blocks redrawn, 4 option groups kept together | ready | ready | ready |
| Mathematics VII Paper 1 | needs review* | needs review* | needs review* | needs review* |
| Mathematics VII Paper 2 | ready, 24 equations sized | ready | ready (equations untouched in large print) | ready |

\* Paper 1 has content controls and text boxes, which always need a human look (existing rule).
All checks pass on it; it is held for review, not failed.

**Content flag (not fixed, for the teacher):** in Mathematics VII Paper 2 one numbered list runs
1, 2, 3, 4, 1, 5, 6 in the original as typed; the formatted copy keeps it exactly.

## 4. Frontend motion (owner request)

Libraries: Framer Motion 11.18.2, anime.js 4.5.0, three.js 0.171.0 (0 npm vulnerabilities).
Kept minimal and professional; all motion stops for users who ask the system for reduced motion.

| Where | What | Why this way |
|---|---|---|
| Every page | Framer Motion page transition and staggered reveals (`components/motion.tsx`) | Animation features load asynchronously (`LazyMotion`), so the first paint is not delayed |
| Sign-in (wide screens only) | three.js scene: Legal-ratio exam sheets drifting between a loose fan and an aligned stack ("formatted to standard"), soft lights, pointer parallax (`components/PaperScene.tsx`) | Lazy chunk, loaded only on screens wider than 960 px; pauses when the tab is hidden; still frame for reduced motion; plain gradient if WebGL is unavailable; GPU memory released on leave |
| Dashboard | anime.js count-up figures | Numbers are the real API figures; the count-up only animates them |
| Paper page | anime.js drawn "verified" seal on Ready papers, check list cascade | Only shown for papers that are complete and ready |
| Upload | small bounce of the drop-zone icon when files are added | Feedback that the files were picked up |

Bundle (gzip): main JS 121 KB (was 95 KB before motion), animation features 18.6 KB (async),
3D scene 119 KB (lazy, sign-in on wide screens only), CSS 7.5 KB. The CSP stays strict
(`script-src 'self'`, `style-src 'self'`): no inline style tags are used.

## 5. Other fixes in this milestone

- `apps/api/app/storage/` was missing from the handover and was restored (the API did not start).
- Teachers could not see the active profile on Upload: new `GET /profiles/active` (upload roles).
- Windows: the upload safety check now also checks the raw ZIP entry name (Python rewrites
  `\` to `/` on Windows, which hid a hostile name there); POSIX-only test skipped on Windows.
- mypy errors in `verify_layout.py` and `pipeline.py`.
- `scripts/e2e_stack.py --email-domain` so the E2E works with the production domain policy.
- Synthetic paper builder wrote a duplicate table-cell width.
- `.gitattributes` (LF everywhere; docx/png/jpg binary).
- `infra/render/Dockerfile` + `scripts/render_check.sh`: LibreOffice render check (no network for
  papers), because Word/LibreOffice are not installed on this computer.

## 6. Remaining issues and open questions

Open questions for the owner (nothing was changed for these):
1. MCQ labels: keep a-d as typed (current), or should the school standard be A-D? Changing a label
   is a content change, so it needs your decision.
2. Urdu: which font and size? (Jameel Noori Nastaleeq 14 pt is common in Pakistani schools; it
   must be installed on every printing computer.) Urdu currently keeps its own font and size.
3. Papers held as "needs manual review" cannot be downloaded (57 of 266 in the Milestone 3 corpus,
   mostly content controls and text boxes). Should an approver be able to release them after
   looking at them?

Remaining issues:
- **Step 4 is waiting for you**: the real DPS e-mail domain and the school IP ranges
  (`EXAM_ALLOWED_EMAIL_DOMAINS`, `EXAM_ALLOWED_NETWORKS`; production refuses to start without them).
- The GitHub repository is **public**. It holds no exam papers and no secrets, but it does hold the
  security design. Recommended: GitHub -> Settings -> General -> Danger zone -> Change visibility ->
  Private.
- No pull request was opened (the GitHub CLI is not installed); use the compare link above.
- Word is not installed here; visual checks used LibreOffice with Calibri/Cambria-compatible fonts.
  Line breaks can differ slightly in Word; teachers should open the file in Word before printing
  (the download message already says so).
- Page heights for the blank-gap warnings are estimated from styles (no layout engine), so the
  warning is an approximation; it never changes the paper.
- Still pending (shown on the Profiles page): numbering/indentation normalisation, section page
  breaks, Urdu typography, floating pictures.
- `worker-docx` has no Docker healthcheck (pre-existing); a stuck worker is only visible as papers
  not finishing. Recommended for deployment: a heartbeat file plus healthcheck.
