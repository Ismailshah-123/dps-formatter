# Formatting Profile

## Brief Summary
A profile is typed, versioned data describing what the engine may change for one paper format. Only `confirmed` rules can be `enabled` (enforced by the schema). Today the engine can apply font family and size; every other property below is waiting for confirmation from your sample papers.

## Detailed Summary
Each tenant has several profiles (one per paper format). A profile version is a draft until approved and then immutable (database trigger). Jobs record the profile hash and engine version so any output can be reproduced. Rule properties use `extra="forbid"`: unknown or misspelt properties fail loudly.

## Schema (current)
`Profile{name, version, rules[]}` · `Rule{id, description, status: confirmed|tbd, enabled, mandatory, scope{parts[], roles[]|null}, run_properties{font, size_pt}}`
Scopes: `body, tables, headers, footers, footnotes, endnotes, textboxes`. Roles: paper_title, school_header, instructions, section_heading, question, sub_question, mcq_option, marks, passage, table_caption, figure_caption, answer_space, footer_note, unclassified.
Print the baseline: `python -m docx_engine profile-template`.

## Rule status board
| Property | Needed from you | Engine support |
|---|---|---|
| Font + size, body and tables | **Confirmed: Calibri 12** | ✔ built |
| Same for headers / footers / footnotes / text boxes | Confirm yes/no per scope | ✔ (disabled until confirmed) |
| Headings, titles: same 12 pt or larger/bold? | Per format | Needs role rules (engine ready, rule TBD) |
| Bold/italic/underline for question numbers, marks, headings | Per format | Not yet |
| Alignment (left/justify/right for marks) | Per format | Not yet |
| Line spacing, space before/after, indents | Per format | Not yet |
| Margins, page size, orientation | Per format | Not yet (section-level) |
| Numbering style (Q1., 1., (a), (i)) and marks style ([2], (2 marks)) | Per format | Detection only, no rewriting |
| Complex-script (Urdu) font, size and direction | Per format | Currently left untouched |
| Equations | Whether to resize | Currently left untouched |
| Header/footer **content** (school name, page numbers, candidate boxes) | See note | **Adds content: out of scope** |

> **Important:** rules that require *adding* text a teacher did not write (page numbers, a school-name header, "Candidate Name: ____") change content. That conflicts with the format-only guarantee. If any of your formats need this, tell me: it would be a separate, explicit, audited "template stamp" feature, not formatting.


## Layout rules (engine 0.2.0, 2026-12-11)
Profiles may carry a `layout` block with three independently gated rules: `page`,
`header`, `cleanup`. Each has `status` (`confirmed`|`tbd`), `enabled` and a `source`
note; a `tbd` rule cannot be enabled (validation error). The only built-in template is
`dps_shared_layout_v1` (rules both owner rule books agree on). Points where the books
disagree are listed in `docs/FORMATTING_DECISIONS.md` and are not implemented.
Profiles without `layout` keep their previous content hash and behaviour.
