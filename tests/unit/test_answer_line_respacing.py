"""Every typed answer-line block gets room to write, not only the ones after marks.

Measured on the school's own 266 papers, the old rule redrew 163 of 2,404 typed
answer-line paragraphs — 7%. The other 93% were left exactly as typed, usually too tight
for a student to write on, because the rule only fired on lines directly below a question
ending in marks. Continuation space at the end of a question, and the lined pages at the
back of a booklet, were never touched.

The planner now covers those blocks too. Two things must stay true:

* the number of lines a teacher typed is kept EXACTLY — none invented, none removed;
* a long block may split across a page break, because forcing thirty lines onto one page
  is what leaves pages half empty.

Synthetic documents only.
"""
from __future__ import annotations

import io
from itertools import pairwise

from docx import Document
from docx_engine import LayoutMeta, process_docx
from docx_engine import answer_lines as al
from docx_engine.blocks import parse_content_parts
from docx_engine.ooxml import w
from docx_engine.package import DocxPackage
from docx_engine.templates import template_profile

META = LayoutMeta(title="Synthetic Mid-Year 2026-27 Class IX")
TEMPLATE = "dps_senior_v1"
RULE = template_profile(TEMPLATE).layout_rule("answer_lines")


def _doc(paragraphs: list[str]):
    d = Document()
    for t in paragraphs:
        d.add_paragraph(t)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _body(data: bytes):
    return parse_content_parts(DocxPackage.from_bytes(data))["word/document.xml"]


def _plan(paragraphs: list[str]):
    return al.plan(_body(_doc(paragraphs)), RULE)


DOTS = "." * 60


def test_lines_after_a_question_with_marks_still_work() -> None:
    plan = _plan(["Q1. Explain the invented process.\t[2]", DOTS, DOTS])
    assert len(plan) == 1
    assert plan[0].question >= 0, "this block is driven by the marks"
    assert plan[0].lines == 3, "2 marks -> 3 lines, from the rule table"


def test_a_block_with_no_marks_above_it_is_now_redrawn() -> None:
    """The 93% case: continuation space at the end of a question."""
    plan = _plan(["Some text with no marks on it at all.", DOTS, DOTS, DOTS])
    assert len(plan) == 1, "the old rule planned nothing here"
    assert plan[0].question == -1, "not driven by marks"


def test_the_typed_line_count_is_kept_exactly() -> None:
    """Nothing invented, nothing removed: five typed lines come back as five lines."""
    for n in (1, 2, 5, 9, 20):
        plan = _plan(["Heading with no marks."] + [DOTS] * n)
        assert len(plan) == 1
        assert plan[0].lines == n, f"{n} typed lines became {plan[0].lines}"


def test_a_long_block_may_split_across_pages() -> None:
    """Forcing a whole lined page onto one sheet is what leaves pages half empty."""
    long_block = al.Block(question=-1, start=1, end=30, lines=25, indent=None)
    short_block = al.Block(question=-1, start=1, end=4, lines=3, indent=None)
    assert not al.keep_together(long_block)
    assert al.keep_together(short_block)
    built = al.build(25, 9972, RULE, None, "Calibri", 12.0, keep=False)
    assert built.find(f"{w('pPr')}/{w('keepLines')}") is None


def test_a_marks_driven_block_is_always_kept_with_its_question() -> None:
    """Unchanged behaviour: a question and its answer space stay together."""
    big = al.Block(question=4, start=5, end=20, lines=12, indent=None)
    assert al.keep_together(big)
    built = al.build(12, 9972, RULE, None, "Calibri", 12.0, keep=True)
    assert built.find(f"{w('pPr')}/{w('keepLines')}") is not None


def test_blocks_never_overlap_and_stay_in_order() -> None:
    plan = _plan(["Q1. First question.\t[2]", DOTS, DOTS,
                  "Loose heading, no marks.", DOTS, DOTS, DOTS,
                  "Q2. Second question.\t[1]", DOTS])
    starts = [b.start for b in plan]
    assert starts == sorted(starts), "blocks must be in document order"
    for a, b in pairwise(plan):
        assert a.end <= b.start, "blocks must not overlap"


def test_the_whole_paper_still_verifies(tmp_path) -> None:
    """The independent verifier must accept the respaced blocks (L11 and the guards)."""
    data = _doc(["Q1. Explain the invented process.\t[2]", DOTS, DOTS,
                 "Continue your answer below.", DOTS, DOTS, DOTS, DOTS])
    res = process_docx(data, template_profile(TEMPLATE), meta=META)
    failed = [c.id for c in res.report.checks if not c.passed]
    assert not failed, f"verification failed: {failed}"
    assert res.report.layout_changes.get("answers.blocks", 0) >= 2


def test_paragraphs_holding_words_are_never_treated_as_answer_lines() -> None:
    """The safety line: only pure filler may be redrawn."""
    plan = _plan(["Heading.", "This sentence has words and must not be redrawn."])
    assert plan == []
