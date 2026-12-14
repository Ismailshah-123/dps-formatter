# Content Preservation

## Brief Summary
The product only changes formatting. An independent verifier re-derives text, structure and canonical XML from source and output, re-runs the formatter to prove determinism, and refuses to release output if any check fails. Strengthens the v0 contract; never weakens it.

## Detailed Summary
Checks run on the exact bytes that would be delivered (output is re-opened and re-validated as a package first). Reports contain counts, block IDs and hashes only, never text. Automated checks reduce risk; they cannot prove visual identity, so staff must still open and inspect printed layouts.

## Checks
| ID | Check | Catches |
|---|---|---|
| I1 | Block count and order identical | Deleted/added/moved paragraphs |
| I2 | Per-block raw text hash identical | Any character change |
| I3 | Structural inventory identical (tables, rows, cells, drawings, fields, equations, breaks, relationships, comments) | Lost objects |
| I4 | Canonical XML equal after stripping ONLY the allowlisted properties (font, size) | Any non-formatting XML change |
| I5 | Untouched package parts byte-identical, same entry order | Media/relationship tampering |
| I6 | Source package unchanged by processing | Mutation bugs |
| I7 | Re-running the formatter gives identical bytes | Non-determinism |
| S1 | Runs/marks that must not be touched are canonically identical | Formatting leaking into equations, symbols, RTL text, out-of-scope parts |
| C1 | Every targeted run/mark explicitly carries the profile's font/size | Missed text; theme-font overrides |

## Left untouched on purpose (reported, never silently changed)
Equations, symbol-font runs (bullets/ticks), complex-script runs (Urdu/Arabic/Hebrew/Indic) until their rule scope is confirmed, and any part/scope not covered by a confirmed rule (headers, footers, footnotes, endnotes, text boxes).

## Findings (`needs_manual_review` blocks "ready")
Tracked changes, text boxes outside profile scope, embedded objects, content controls, comments, non-hyperlink external references, empty document. Warnings: complex-script runs, uncovered scopes. Info: equations, symbol runs, external hyperlinks (never fetched).

## Rejected before parsing
Not a ZIP, legacy `.doc`/encrypted OLE, oversized, too many entries, decompression bomb, unsafe/duplicate paths, encrypted entries, macros, ActiveX, templates, wrong content type, DOCTYPE/entity declarations, malformed XML.

## Status wording
"Formatted — automated content checks passed" · "Needs manual review" · "Failed — no ready output". Never "100% unchanged".

## What this cannot prove
Pagination and glyph rendering depend on installed fonts and the printer. Calibri may render as Carlito in LibreOffice (metric-compatible). Compare against printed samples.
