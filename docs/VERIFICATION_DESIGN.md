# Verification design

Required by the master instruction, section 14. How the independent verifier proves that a
formatted paper still carries the whole of the original exam text.

## The problem this design solves (audit finding A1)

`verify_layout` subtracts the approved layout changes before comparing source and output, so
that the content checks I1-I4 compare like with like. It works out what to subtract by
recomputing the formatter's plans — using the formatter's **own modules**
(`answer_lines`, `marks`, `mcq`, `fit`, `keep`).

That is the hole. A fault inside one of those modules produces the same wrong answer twice:

1. The formatter acts on the wrong plan and damages the paper.
2. The verifier recomputes the **same** wrong plan and removes exactly the damaged
   paragraphs from the comparison.

The Phase 1 audit demonstrated it. A fault was planted in the answer-line planner so that a
normal sentence was treated as a typed answer line. The sentence was deleted from the
output, no check failed, and the paper was reported `ready`.

Recomputing from the source is not enough. Independence has to mean *different code*.

## The guard

`packages/docx_engine/src/docx_engine/content_guard.py` shares no code with the formatter.
It imports `lxml` and nothing else — no engine module at all, not even the namespace
helpers, which are redeclared inside it. `test_content_guard_imports_no_formatter_module`
parses the module's syntax tree and fails the build if anyone ever re-couples it.

It contributes two checks.

### I8 — Body text preserved, independent of the layout plan

Every letter and digit in `word/document.xml`, in document order, must be identical in
source and output.

- Text is read directly from `w:t`, `m:t` and `w:delText`.
- `w:instrText` is excluded: it holds field instructions such as the page-number field that
  the header rule legitimately adds.
- Only characters where `str.isalnum()` is true are compared. Answer-line filler (dots,
  underscores, dashes), spacing and punctuation are dropped, because redrawing answer lines
  is an approved layout change. Words and numbers in any script, Urdu included, are kept.

A deleted, added or reworded sentence fails I8 whatever the plan claimed, because the check
never consults the plan. It is computed from a fresh parse of both packages, so it cannot see
a view that the alignment has already edited.

### I9 — Nothing carrying exam text excluded from comparison

Before the verifier replaces a planned answer block with a placeholder, every source
paragraph in that block's `[start, end)` range must be free of letters and digits.

An answer block is only ever meant to cover filler the teacher typed. If a paragraph inside
one carries words, the plan has claimed real exam text and the comparison is about to go
blind to it. I9 fails and names the body-child indices — never the text.

I9 is the structural counterpart of I8: I8 notices that text vanished, I9 notices that the
verifier was about to stop looking.

## Evidence that the guard is load-bearing

`tests/unit/test_content_guard_planted_faults.py` plants the Phase 1 fault and asserts both
halves of the result. Measured on the synthetic paper in that file:

| | Sentence deleted | Status | Failed checks |
|---|---|---|---|
| Guard disabled (Phase 1 behaviour) | yes | `ready` | none |
| Guard enabled | yes | `failed` | I8, I9 |

The first row is pinned by a test of its own, so the suite proves the fault is real and that
the guard — not some unrelated check — is what catches it. A test that only asserted the
second row could pass for the wrong reason.

The file also covers: a clean paper passing both checks (redrawn answer lines must not raise
a false alarm), filler characters changing freely, a filler-only span being allowed, a span
holding words being rejected, and both reports being free of exam text.

## Reporting rules

Every detail string carries counts, positions and part names only. I8 reports the two
character counts and the index of the first difference. I9 reports how many excluded
paragraphs carry text and their body-child indices. Neither ever includes a character of the
paper, because verification reports are stored and shown outside the encrypted boundary.

## What this does not prove

- I8 covers `word/document.xml` only. **Headers and footers are not yet covered**: audit
  finding A2 (their content is silently dropped) is still open, and extending I8 to the
  header and footer parts is the next step.
- The guard proves text survived. It does not prove the paper *looks* right; that is what
  L1-L13 are for, and they still share modules with the formatter.
- No automated check replaces opening the output in Microsoft Word before printing.
- Nothing here justifies claiming 100% content preservation, and the product must not claim it.
