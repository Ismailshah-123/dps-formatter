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

### I10 — Header and footer content preserved (finding A2)

Everything written in a header or footer must still be there afterwards.

The approved header rule may ADD a line such as "Page N of M", so the output is allowed to
carry more than the source. What it may never do is drop what was already there, so the
source characters must still appear, in order, somewhere in the output's headers and
footers. A logo counts as content even though it carries no words: `carries_content` also
looks for `w:drawing`, `w:pict` and `w:object`.

The formatter side was fixed too. `_header()` now steps aside when the paper already has
header or footer content: it leaves the parts untouched and raises
`SOURCE_HEADER_HAS_CONTENT` (`review`), so the paper is held for a person instead of being
silently restyled. Owner decision, master instruction 18.3: preserve the paper's own
headers and footers, and never replace instructions or a logo with a standard DPS header.

The two work as defence in depth. Measured on a paper whose header reads "Use a black pen
only" and whose footer reads "Answer ALL questions":

| | Header text kept | Status | Failed checks |
|---|---|---|---|
| Formatter fix disabled | no | `failed` | I10 |
| Formatter fix enabled | yes | `needs_manual_review` | none |

The first row matters: even if some future change starts destroying header content again,
I10 catches it on its own and the paper cannot go out as ready.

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

- I8 covers `word/document.xml`; headers and footers are covered separately by I10, which
  allows additions and forbids losses. Finding A2 is closed.
- **Holding every paper that has its own header has a cost.** Most DPS papers carry a
  header, so many will now be held for review rather than coming back ready. That is the
  safe direction, but the volume is an owner decision: a non-destructive header rule that
  keeps the original content AND adds the page number would cut the holds sharply. That
  rule needs the owner's approval of exactly where the page number goes, so it has not
  been invented here.
- The guard proves text survived. It does not prove the paper *looks* right; that is what
  L1-L13 are for, and they still share modules with the formatter.
- No automated check replaces opening the output in Microsoft Word before printing.
- Nothing here justifies claiming 100% content preservation, and the product must not claim it.
