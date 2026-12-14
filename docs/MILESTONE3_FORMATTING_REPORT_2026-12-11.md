# Milestone 3: formatting engine, phase 1 (shared rules) — 2026-12-11

## What the owner sent
- `EXAM_PAPER_FORMATTING_SPEC.md` (written from a Class V Geography job).
- House-style `.docx` (Co-Sci / Chemistry IX-XI; the two uploaded copies are byte-identical).
- IX Coordinated Science merge report.
- Real papers: Mid-Year 2024-25 (286 Word files) and Mid-Term 25 (Math VII). These were read
  **locally only**. None are in tests, fixtures or this ZIP.

The two rule books disagree on eight points (margins, cover page, header size, answer lines,
lines per mark, marks style, MCQ layout, page breaks). See `docs/FORMATTING_DECISIONS.md`.
Nothing on those points was built. Only the rules both books share were built.

## Built (engine 0.2.0)
| Area | Rule (profile value) | Where |
|---|---|---|
| Page | Legal 12240 × 20160, left/right 1134. Top, bottom and header distance are kept from the source (books disagree). Landscape sections are kept and flagged. | `layout.py` `_page` |
| Header | All source headers and footers replaced by one default header: `{title} Page {PAGE} of {TOTAL}`, centred, Calibri 12, no border. `titlePg` and odd/even headers removed. Numbering starts at 2, and later section restarts are removed. `{TOTAL}` = `PAGEREF LastPage` to an empty bookmark in the last paragraph (not NUMPAGES). | `layout.py` `_header` |
| Header title | Typed by staff at upload, per file (validated: ≤120 chars, no control/bidi chars, no braces). If missing or too long (>90 chars rendered), the header is left alone and a review finding is raised. | `uploads.py`, migration 0011 |
| Cleanup | Highlights, run shading and non-black colour removed on runs the font rule targets. `lineRule="auto"` written where `w:line` has none (LibreOffice image-clipping pitfall). | `layout.py` `_cleanup` |
| Font | Calibri 12 body + tables (unchanged, confirmed earlier). | `formatter.py` |
| Template | `dps_shared_layout_v1`: Profiles → Start from → "DPS shared layout". It is created as a draft and must be approved, then activated. | `templates.py`, Profiles page |

## Verification (independent of the formatter)
- The content checks I1–I7, S1 and C1 now run on views that remove exactly the allowlisted
  layout markup, so text, order, tables, images, fields and equations are still proven unchanged.
- New layout checks:
  - L1: page values.
  - L2: one default header per section, no footer, no titlePg, numbering start, no odd/even.
  - L3: header text equals the typed title plus PAGE and PAGEREF LastPage.
  - L4: LastPage bookmark appears once, in the last paragraph.
  - L5: line rules.
  - L6: no highlight, shading or colour left.
  - L7: relationships, content types and settings changed only for the header.
- Tamper tests prove each L check fails when the output is altered.

## Test results (exact)
| Run | Result |
|---|---|
| `pytest tests -q` | **280 passed**, 1 warning (Starlette/httpx deprecation) |
| `ruff check .` | All checks passed |
| Frontend typecheck / `npm test` / audit:source / build | pass / 12 of 12 / pass / pass (JS 310 KB, 95 KB gzip) |
| Live stack E2E (`scripts/e2e_stack.py`) | **14 of 14** (new: layout profile from template → upload with header title → Legal page, single header, text identical, L checks pass). Upload→ready median 698 ms, p95 911 ms |
| Browser walkthrough (Profiles template → approve → activate → upload with per-file header titles → detail → download) | 9 of 9 steps. Only console errors were the expected 401 before sign-in |
| LibreOffice render (unit test + samples) | 612 × 1008 pt pages, header on every page, "Page 2 … Page N+1 of N+1" (total equals the last page number) |
| Real papers, local only (266 readable .docx; 20 skipped as `~$` lock files or not docx) | 0 crashes, 0 failed verifications. 209 ready, 57 needs-review (content controls 55, text boxes 17, embedded objects 2, landscape 1, external ref 1) |

## Remaining issues / not built yet
1. **Owner decisions pending** (`docs/FORMATTING_DECISIONS.md`): margins top/bottom/header, cover page, header font size, ruled vs dotted lines, lines per mark, marks style/[Total: n], MCQ layout, section/subject breaks.
2. **Structure stage not built.** This includes question/part/MCQ detection, answer lines, keep-together, marks flush right at 9972 and review flags for marks arithmetic. It needs the decisions above. Today the marks keep the source's own tab stops, which may no longer sit at the right margin after the margin change (visible in the Class V sample).
3. **"large font" folder** (49 papers): the Calibri 12 rule would shrink a large-print paper. Owner to confirm whether large-print papers get their own profile (question asked).
4. Tables or pictures wider than the new text width are flagged (TABLE_WIDER_THAN_TEXT in 99 papers, IMAGE_WIDER_THAN_TEXT in 6), not resized.
5. Rendered PDF checks (spec §12 items 11–20) run in tests and locally. The worker image has no LibreOffice, so they are not yet part of every job.
6. Word itself was not available here. Fields were checked in LibreOffice; open once in Word (F9) to confirm.

## Update (same day): equations, formulae, subscripts
The owner confirmed: Legal paper, Calibri, 12 pt. They asked that maths equations, chemical
equations, physics formulae, subscripts and matrices all come out correctly.
- **Word equations** (`layout.math`, template `dps_shared_layout_v1`) are set to **12 pt**.
  - Their math font (Cambria Math) is kept on purpose: Word and LibreOffice draw fractions,
    roots, matrices and sub/superscripts only with a math font. Calibri inside an equation
    breaks them.
  - The new check L8 verifies the size. I3/I4 prove the equation structure and text are
    identical apart from size. Tamper tests: a changed equation character fails, and a font
    changed to Calibri fails.
- **Subscripts/superscripts in normal text** (H₂SO₄, cm³) are preserved: `vertAlign` is
  compared by I4. A typed label such as "B12" is never turned into a subscript. The real
  papers only showed vitamin-style labels (B1, B3, B9, B12), which proves auto-conversion
  would be wrong.
- **Old Equation Editor / MathType objects**: none found in the real papers (the 16 OLE
  objects found are Paintbrush pictures). If one appears, it is kept and raises the review
  finding OLD_EQUATION_OBJECTS.
- Real papers: 17 files hold 469 Word equations.
  - Normal papers already use 12 pt equations.
  - 14 pt and 16 pt equations are only in the "large font" papers (still an open question).
- Render check: LibreOffice Math was missing in this container (equations rendered blank
  before AND after). After installing it, a real Class X maths paper renders all equations
  identically before/after. A synthetic fraction, root, matrix, x₁, y², H₂SO₄ and cm³ all
  render correctly at 12 pt.
- Re-run: `pytest tests -q` **284 passed**. Real papers 266/266 pass the content checks
  (209 ready, 57 review). Live E2E 14/14.

## Update 2: decisions made, marks flush right, three templates (engine 0.2.0)
- Decisions recorded in `docs/FORMATTING_DECISIONS.md` (the owner delegated them).
- Templates:
  - `dps_senior_v1`: margins 1306/1152/624.
  - `dps_junior_v1`: margins 1757/1247/850.
  - `dps_large_print_v1`: Calibri only; all sizes kept; no equation resizing.
  - `dps_shared_layout_v1`: kept.
- **Marks flush right** (`marks.py`).
  - Changed: "text   [2]", "text\t\t\t[2]" and "text ( 4 marks )" become text + one tab + marks. The tab stops become one right stop at the text width. Old right stops are dropped, and inherited right-half stops are cleared.
  - Not touched: `f(2)`, marks-only lines, `[Total: n]`, right-aligned or centred lines, table cells, text boxes, and lines with symbol or Urdu runs.
  - Verified: the verifier compares a canonical form (gap removed, runs merged by formatting), so any added or changed character fails I2/I4. L9 proves the marks sit at the right stop. Tamper tests cover both.
- Real papers (local only):
  - 598 marks lines moved to the right margin in 51 papers.
  - All 266 papers pass every check (209 ready, 57 review).
  - In a Biology P2 render, the marks now sit at the right margin. The underlined-tab answer lines now fill one line instead of wrapping into a stub.
- `pytest tests -q`: **286 passed**. Ruff clean. Frontend typecheck, 12/12 tests and build pass.

## Update 3: keep questions together (`keep.py`, check L10)
- A question or part line ("Q1", "3.", "(a)", "b)", "(ii)", numbered lists, or a line ending
  in marks) gets keep-with-next and keep-lines. It is glued to the next paragraph unless
  that paragraph starts a sibling or a higher question. It also stays with an
  "Answer ..... [2]" line, with a table directly below it, and with its first three blank
  answer-space lines.
- Only `keepNext` and `keepLines` are written. The verifier strips exactly those properties
  on the planned paragraphs (planned from the SOURCE). L10 proves every planned line
  carries them, and a tamper test removes one and fails.
- Render check on 40 real papers (LibreOffice):
  - Question-start lines at the bottom of a page: **36 → 24**.
  - Any question or marks line at a page bottom: 105 → 70. This number includes answer
    lines ending in marks, which are normal.
  - Most of the remaining 24 are now followed by blank answer lines on the same page. The
    rest come from equation-only lines and from questions next to pictures; the MCQ and
    answer-line work will handle these.
- Some papers grow in pages (for example F&N IX 8 → 12). The cause is the confirmed 12 pt
  rule on papers written at 11 pt, not the keep rule: the same paper without the keep rule
  is 13 pages, and without the size change it is 8.
- `pytest tests -q`: **289 passed**. Real papers: 266/266 pass every check. Live E2E 14/14.


## Update 4 (2026-12-14): school-only access, header position, no half-empty pages
- New `apps/api/app/core/access_policy.py`. Staff e-mail domain gate (owner, invite, activate,
  login) and school-network gate (middleware, every API request; loopback allowed for health
  checks). Production start-up refuses to run without both, and the network gate needs
  `EXAM_TRUST_PROXY_HEADERS=true`. Security headers are now also set on early refusals (403/413).
- Templates: header 0.55 in, top margin 1380 (one-line gap), header space-after 0.
- keep.py: no glue to a picture taller than 4.5 in (`MAX_GLUED_PICTURE_EMU`).
- Results: `pytest tests -q` **296 passed**; ruff clean; real papers 266/266 (209 ready, 57
  review, 0 failed); live Docker E2E **14/14**; frontend 12/12 and build OK.
