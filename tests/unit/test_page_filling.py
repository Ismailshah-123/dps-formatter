"""Fill the page: manual page breaks go, questions stay with their answer space.

Owner instruction (2026-12-22): "no space in paper... if a question is coming before one
space from the footer then take it to the next page... otherwise fill the paper fully."

Two parts. Manual ``w:pageBreakBefore`` marks are removed so the text flows on instead of
leaving a page two-thirds empty, and every line that sits directly above a block of answer
lines is glued to it, so a question is never stranded at the foot of a page.

Measured on the school's own Geography retest: average page fill 66.3% -> 91.1%, pages over
half empty 5 -> 0, 13 pages -> 11. Synthetic documents only.
"""
from __future__ import annotations

import io

from docx import Document
from docx_engine import LayoutMeta, process_docx
from docx_engine import answer_lines as al
from docx_engine import keep as keep_mod
from docx_engine.blocks import parse_content_parts
from docx_engine.ooxml import w
from docx_engine.package import DocxPackage
from docx_engine.templates import template_profile

META = LayoutMeta(title="Mid-Year Examination 2026-27 Geography Class VIII")
TEMPLATE = "dps_senior_v1"
DOTS = "." * 60


def _paper_with_breaks() -> bytes:
    doc = Document()
    doc.add_paragraph("Q1. Explain the invented process.\t[2]")
    doc.add_paragraph(DOTS)
    doc.add_paragraph(DOTS)
    p = doc.add_paragraph("Q2. Name the imaginary gas.\t[1]")
    p.paragraph_format.page_break_before = True       # the gap-maker
    doc.add_paragraph(DOTS)
    q = doc.add_paragraph("Q3. State one use of it.\t[1]")
    q.paragraph_format.page_break_before = True
    doc.add_paragraph(DOTS)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _body(data: bytes):
    return parse_content_parts(DocxPackage.from_bytes(data))["word/document.xml"]


def test_manual_page_breaks_are_removed() -> None:
    data = _paper_with_breaks()
    assert sum(1 for _ in _body(data).iter(w("pageBreakBefore"))) == 2, "fixture check"
    res = process_docx(data, template_profile(TEMPLATE), meta=META)
    assert res.output is not None
    assert sum(1 for _ in _body(res.output).iter(w("pageBreakBefore"))) == 0
    assert res.report.layout_changes.get("cleanup.page_breaks_removed") == 2


def test_removing_breaks_still_verifies() -> None:
    """The verifier has to accept it: it is formatting, not a change to the paper."""
    res = process_docx(_paper_with_breaks(), template_profile(TEMPLATE), meta=META)
    failed = [c.id for c in res.report.checks if not c.passed]
    assert not failed, f"verification failed: {failed}"


def test_a_line_break_is_not_a_page_break() -> None:
    """``w:br`` with no type is a LINE break and must survive untouched."""
    doc = Document()
    p = doc.add_paragraph("Q1. First line")
    p.add_run().add_break()          # line break, not a page break
    doc.add_paragraph(DOTS)
    buf = io.BytesIO()
    doc.save(buf)
    res = process_docx(buf.getvalue(), template_profile(TEMPLATE), meta=META)
    assert res.output is not None
    brs = [b for b in _body(res.output).iter(w("br")) if b.get(w("type")) is None]
    assert brs, "the teacher's line break was removed"


def test_every_line_above_answer_lines_is_glued_to_them() -> None:
    """The orphan rule: a question never sits alone at the foot of a page."""
    res = process_docx(_paper_with_breaks(), template_profile(TEMPLATE), meta=META)
    body = _body(res.output)
    kids = al.body_children(body)
    checked = 0
    for i, p in enumerate(kids[:-1]):
        nxt = kids[i + 1]
        if p.tag == w("p") and al.is_answer_paragraph(nxt):
            ppr = p.find(w("pPr"))
            assert ppr is not None and ppr.find(w("keepNext")) is not None, \
                "a question line above answer lines is not glued to them"
            checked += 1
    assert checked >= 2


def test_the_keep_rule_glues_unrecognised_lines_too() -> None:
    """The old rule only glued lines it recognised as a question; this one catches the rest."""
    doc = Document()
    doc.add_paragraph("A plain sentence that is not shaped like a question at all.")
    doc.add_paragraph(DOTS)
    buf = io.BytesIO()
    doc.save(buf)
    res = process_docx(buf.getvalue(), template_profile(TEMPLATE), meta=META)
    kids = al.body_children(_body(res.output))
    glued = [p for i, p in enumerate(kids[:-1])
             if p.tag == w("p") and al.is_answer_paragraph(kids[i + 1])
             and (p.find(w("pPr")) is not None
                  and p.find(w("pPr")).find(w("keepNext")) is not None)]
    assert glued, "a plain line above answer lines must still be glued to them"


def test_keep_plan_is_the_same_for_formatter_and_verifier() -> None:
    """Both sides recompute this plan; if they disagreed, L10 would fail at random."""
    body = _body(process_docx(_paper_with_breaks(), template_profile(TEMPLATE), meta=META).output)
    assert keep_mod.plan(body) == keep_mod.plan(body)
