"""Long runs of empty lines: flagged, never removed (owner instruction 2026-12-14).

A source paper sometimes has most of a page of empty paragraphs before Q1 (space a teacher left
while drafting); printed, that is an empty page. The formatter must not delete anything, so this
module only measures: it estimates the printed height of each run of consecutive empty
top-level paragraphs (line height from size and line spacing, plus space before/after, resolved
through the paragraph, its style chain and the document defaults) and compares it with the
text height of the page (page height minus top and bottom margins).
Findings (severity "warning": shown on the paper, download not blocked):
  BLANK_PAGE_BEFORE_FIRST_QUESTION  >= 50% of a page of empty lines before the first question
  LONG_BLANK_GAP                     >= 75% of a page of empty lines anywhere else
Empty paragraphs inside a bordered box (working space by design), page/column breaks and
section breaks are not counted. Text is never logged; findings carry counts only.
Used by: layout (after page setup, on the formatted document).
"""
from __future__ import annotations

from lxml import etree

from .inventory import Finding
from .keep import level
from .layout_metrics import section_text_height, style_resolver
from .ooxml import w

BEFORE_Q1_SHARE = 0.5
ELSEWHERE_SHARE = 0.75


_VISIBLE = frozenset(w(x) for x in ("tab", "ptab", "drawing", "pict", "object", "sym", "br",
                                     "fldChar", "fldSimple", "instrText", "footnoteReference"))


def _empty(p: etree._Element) -> bool:
    """An empty top-level paragraph: no visible text, tab, picture, break, field or equation,
    no box border (working space) and no section break."""
    if p.tag != w("p"):
        return False
    for e in p.iter():
        if not isinstance(e.tag, str):
            continue
        if e.tag in _VISIBLE or e.tag.endswith("}oMath"):
            return False
        if e.tag == w("t") and (e.text or "").strip():
            return False
    ppr = p.find(w("pPr"))
    return ppr is None or (ppr.find(w("sectPr")) is None and ppr.find(w("pBdr")) is None)


def blank_gap_findings(doc: etree._Element, styles: etree._Element | None) -> list[Finding]:
    body = doc.find(w("body"))
    if body is None:
        return []
    kids = [c for c in body if isinstance(c.tag, str)]
    height_of = style_resolver(styles)
    text_height = section_text_height(doc)
    first_q = next((i for i, c in enumerate(kids) if c.tag == w("p") and level(c) == 0), None)
    before_q1: tuple[int, float] | None = None
    elsewhere = 0
    i = 0
    while i < len(kids):
        if not _empty(kids[i]):
            i += 1
            continue
        j = i
        total = 0.0
        while j < len(kids) and _empty(kids[j]):
            total += height_of(kids[j])
            j += 1
        share = total / text_height if text_height else 0.0
        if first_q is not None and j <= first_q and share >= BEFORE_Q1_SHARE:
            before_q1 = (j - i, share)
        elif share >= ELSEWHERE_SHARE:
            elsewhere += j - i
        i = j
    out: list[Finding] = []
    if before_q1:
        n, share = before_q1
        out.append(Finding(
            "BLANK_PAGE_BEFORE_FIRST_QUESTION", "warning",
            f"About {round(share * 100)}% of a page of empty lines comes before the first "
            "question and may print as an empty page. It was kept; delete it in Word if it is "
            "not needed.", n))
    if elsewhere:
        out.append(Finding(
            "LONG_BLANK_GAP", "warning",
            "Most of a page (or more) of empty lines was found inside the paper. It was kept; "
            "check that the space is intended.", elsewhere))
    return out
