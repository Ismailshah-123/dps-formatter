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
| 4-5 | Answer lines | Dotted lines by marks (house style: 1 mark 2 lines, 2 marks 3, 3 marks 4, more 4+) | Matches what Dawood papers already use. **Built 2026-12-14 (engine 0.3.0)**: see below |
| 6 | Marks | `[n]` flush right at the text width. No examiner box and no added `[Total: n]` | The formatter never adds text to a paper. Existing totals stay as typed |
| 7 | MCQ layout | One option per line, A-D labels, kept together | **Built 2026-12-14 (engine 0.3.0)**: see below. Labels are kept exactly as typed (a-d stays a-d) |
| 8 | Page breaks | Kept as in the source | Nothing to build: the engine never adds or removes a page break |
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

## Built 2026-12-14 (engine 0.3.0, owner next steps item 3)
Professional method chosen by Claude where the owner left it open (owner: "decide the
professional method yourself and tell me what you chose"). Nothing here adds or changes a word.

| Topic | Built | Why this method |
|---|---|---|
| Answer lines | Only answer lines the teacher already typed under a question that ends with marks (rows of dots or underscores, underlined tabs, a leader tab) are redrawn: one paragraph of dotted lines, **1 mark 2 lines, 2 marks 3, 3 marks 4, then +1 per mark, at most 12**, 24 pt apart (30 pt in large print), full text width, 12 pt of space before the next question, kept on one page. One empty line between the question and its lines is absorbed. | Lines are never invented: blank working space, tables, "Answer ......[2]" and "Rf value = ___" lines stay exactly as typed. A line paragraph that holds any letter, digit, picture, numbering, border or section break is never touched |
| MCQ | Options typed on one line ("A. x  B. y  C. z  D. w", or "...? (a) x (b) y (c) z (d) w") start on their own lines: a line break replaces the spaces/tab before each label, inside the same paragraph. Option groups ("(a)..", "(b).." lines, or Word's lettered lists) are kept on one page with their question (2-6 options). | No character of the question or options changes; labels stay as typed. Splitting needs labels in order (A, B, C...), one style, and a tab or two spaces between them (a single space only with three or more labels after a question that ends with ? : or .) |
| Wide tables and pictures | Tables wider than the text width are scaled down: every column, cell and table width by the same factor (proportions kept). Inline pictures wider than the text width are scaled with their height (aspect ratio kept). Floating pictures, shapes and charts are not resized and stay flagged for a person. | Fixed widths copied from Letter/A4 papers stick out of Legal with 1134 margins (milestone 3: 99 papers with a wide table, 6 with a wide picture) |
| Urdu / right-to-left | Urdu text keeps its own font and size (Calibri has no Urdu letters). Highlight, shading and colour are removed from Urdu runs too. "سوال ۱", "۱۔" and "(الف)" are recognised as question/part labels for page flow. Marks are not moved in right-to-left paragraphs; answer lines under Urdu questions have no indent. | A Nastaleeq font and size for Urdu need the school's choice (open question) |
| Blank page before Q1 | Half a page or more of empty lines before the first question is reported (BLANK_PAGE_BEFORE_FIRST_QUESTION, a warning: the paper can still be downloaded); most of a page of empty lines elsewhere is reported as LONG_BLANK_GAP. Nothing is deleted. | The owner asked to flag, not remove |
| Templates | Senior, junior and large print: answer lines, MCQ and fit on. Shared template: fit only (the two rule books do not agree on answer lines and MCQ). All: Urdu cleanup on. | Profiles already stored keep their recorded hash (the new settings count only when used) |
| Verification | New checks L11 (answer lines drawn exactly from the marks, typed lines only), L12 (every option starts a line, nothing else changed), L13 (every scaled width equals the source width times one factor). The checker lines up source and output around each answer block, so any other added, missing or changed paragraph still fails I1-I4. | Independent of the formatter: every plan is recomputed from the source |

Open questions for the owner (nothing was changed for these):
1. MCQ labels: should "a-d" become "A-D"? Changing a label is changing exam text, so the engine keeps labels as typed.
2. Urdu font and size (for example Jameel Noori Nastaleeq 14 pt)?
3. Papers that need manual review cannot be downloaded (57 of 266 real papers, mostly text boxes and content controls). Should a reviewer be able to release them after checking in Word?

