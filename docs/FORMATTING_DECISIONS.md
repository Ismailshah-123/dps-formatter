# Formatting decisions needed (2026-12-11)

You sent two rule books. They agree on a lot, but on eight points they say different things.
The app will not guess. Until you choose, each of these stays switched off.

## What both rule books agree on (will be built now)
- Legal page, portrait, 12240 x 20160 twips; left and right margins 1134 (text width 9972).
- Calibri 12 pt body text; no coloured text, no highlights.
- One header line, centred, with "Page N of M"; numbering starts at 2; M counts the last page.
- Content is never rewritten; uncertain problems (marks that do not add up, duplicate labels,
  missing figures) are flagged to the teacher, not fixed.
- Marks in square brackets flush right at 9972; question line kept with its answer lines.

## Where they disagree
| # | Topic | Markdown spec (Geography job) | House-style .docx (Co-Sci / Chemistry) |
|---|---|---|---|
| 1 | Top / bottom margin, header distance | 1757 / 1247 / 850 | 1306 / 1152 / 624 |
| 2 | Blank cover page | Not in the file; cover printed separately; page 1 of file reads "Page 2" | Blank page 1 inside the file, its header hidden |
| 3 | Header font | Calibri 12, not bold | "small" (merge report used Arial 9.5) |
| 4 | Answer lines | Solid ruled lines | Dotted lines |
| 5 | Lines per mark | 1→3, 1.5→4, 2→5, 2.5→6, 3→6, 5→12 | 1→1-2, 2→3, 3→4, longer → 4+ |
| 6 | Marks style | `[ ____ / N ]` box on main questions, `[n]` on parts | `[n]` on parts, bold `[Total: n]` after each question |
| 7 | MCQ layout | Vertical options with `[    ]` tick box, a. b. c. d. | Each question in a one-cell table, options A-D |
| 8 | Page breaks | Section B on a new page | Chemistry on a new page (Co-Sci merges) |

Evidence from your 2024-25 folder (286 Word files, read locally only): most finished papers
are Legal with page numbering starting at 2 and no blank cover page inside the file.

## Recommended
Use **two profiles**: the house-style .docx for Classes IX-XI science and Chemistry papers,
and the Markdown spec for junior and general papers (Class V-VIII). The teacher picks the
profile at upload.

## Other open questions (Markdown spec section 17)
1. Which class goes in the header when title and file name disagree (V vs VI)?
2. Does the answer key also start at page 2?
3. Lines for 4, 6, 8 and 10 marks?
4. Examiner box `[ ____ / N ]` on every main question, or only on written sections?
5. Do teachers remove duplicate or answer-leaking questions before upload? (The app only flags.)
6. Templates named in the house style (Class IX Co-Sci P1/P2, Class XI Chem P2) were not in the
   folders. Please send them if you want their exact page setup copied.
7. The 2024-25 folder has a "large font" set (49 papers). Calibri 12 would shrink these. Should
   large-print papers get their own profile (and what size), or be left out of formatting?

## Decided (2026-12-11)
The owner wrote: "don't ask me anything, you know the professional formatting method", and
handed these choices to Claude. Confirmed by the owner directly: Legal paper, Calibri, 12 pt,
and equations, formulas, subscripts and matrices must come out correctly.

| # | Point | Decision | Why |
|---|---|---|---|
| — | Rule book | Two profiles: **Senior IX-XI** (house-style values) and **Junior I-VIII** (formatting spec values), plus **Large print** | Each book was written for that kind of paper |
| 1 | Margins | Senior 1306/1152, header 624. Junior 1757/1247, header 850. Side margins 1134 in both | Copied from each book |
| 2 | Cover page | Printed separately. No blank page inside the file, and page 1 of the file reads "Page 2" | Matches the school's own 2024-25 papers (numbering already starts at 2, no blank page); fewer pages to print |
| 3 | Header font | Calibri 12, not bold | Owner: "Calibri, 12 is the size" |
| 4-5 | Answer lines | Dotted lines by marks (house style: 1 mark 2 lines, 2 marks 3, 3 marks 4, more 4+) | Matches what Dawood papers already use. **Not built yet** |
| 6 | Marks | `[n]` flush right at the text width. No examiner box and no added `[Total: n]` | The formatter never adds text to a paper. Existing totals stay as typed |
| 7 | MCQ layout | One option per line, A-D labels, kept together | **Not built yet** |
| 8 | Page breaks | Kept as in the source | **Not built yet** |
| — | Large print | Font becomes Calibri; every size (text and equations) stays as the teacher set it | Large print is an accessibility arrangement; shrinking it would hurt the student |
| — | Equations | 12 pt, Cambria Math kept | Calibri breaks fractions, roots and matrices inside Word equations |
| — | Typed formulas ("H2O" typed without subscript) | Not converted automatically | Real papers contain labels such as "B12" (vitamin) that must not become subscripts |


## Owner instructions 2026-12-14
| Topic | Owner said | Built |
|---|---|---|
| Header position | Header 0.5-0.6 in from the top, one line of space to the text | Header distance 792 twips (0.55 in) in senior, junior and large print. Top margin 1380 = header + one Calibri 12 header line + one blank line, so the text starts one line below the header (measured in PDF: header 39.6 pt, text 69 pt). Header paragraph space-after 0. Footer distance = header distance; no footer is printed |
| No half-empty pages | Use the full page; a question may continue on the next page | Questions flow across pages. Only a lone question line at a page bottom is prevented. A question is never glued to a picture taller than 4.5 in. Rendered check, 40 real papers: keep added no page and no page over 40% empty, except one question kept with its 3 in diagram (40% gap) and one source paper that has a page of blank lines before Q1 |
| Login | Only DPS e-mail addresses, no personal e-mail | EXAM_ALLOWED_EMAIL_DOMAINS: owner set-up, invitations, activation and sign-in refuse other domains. Required in production |
| Network | Only from the school network | EXAM_ALLOWED_NETWORKS (CIDR): every API request from outside is refused (403 NETWORK_NOT_ALLOWED). Required in production |
