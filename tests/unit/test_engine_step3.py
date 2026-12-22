"""Engine 0.3.0 rules: answer lines by marks, MCQ one option per line, wide tables/pictures,
right-to-left (Urdu) text and the blank-page warning, with their verifier checks L11-L13.

All documents are synthetic (scripts/make_synthetic_paper.py and small hand-made paragraphs);
no real exam text is used.
"""
from __future__ import annotations

import io
import zipfile

import pytest
from docx_engine import DocxPackage, LayoutMeta, Profile, keep, mcq, process_docx, verify
from docx_engine import answer_lines as A
from docx_engine.blocks import paragraph_text, parse_content_parts
from docx_engine.ooxml import W, w
from docx_engine.pipeline import transform
from docx_engine.profile import AnswerLinesRule
from docx_engine.templates import template_profile
from docx_engine.xmlutil import parse_xml, serialize_xml
from lxml import etree

from scripts.make_synthetic_paper import build

META = LayoutMeta(title="Synthetic Mid-Year 2026-27 Class IX")
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"


@pytest.fixture(scope="module")
def senior() -> Profile:
    return template_profile("dps_senior_v1")


@pytest.fixture(scope="module")
def paper() -> bytes:
    return build(headers=False)


@pytest.fixture(scope="module")
def result(paper: bytes, senior: Profile):
    return process_docx(paper, senior, meta=META)


def _doc(data: bytes) -> etree._Element:
    return parse_xml(zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml"), "doc")


def _body(data: bytes) -> list[etree._Element]:
    return A.body_children(_doc(data))


def _check(report, cid: str):
    return next(c for c in report.checks if c.id == cid)


def _texts(data: bytes) -> list[str]:
    return [paragraph_text(p) for p in _body(data) if p.tag == w("p")]


def _p(xml_runs: str, ppr: str = "") -> etree._Element:
    return etree.fromstring(f'<w:p xmlns:w="{W}">{ppr}{xml_runs}</w:p>')


def _run(text: str, rpr: str = "") -> str:
    return f'<w:r>{rpr}<w:t xml:space="preserve">{text}</w:t></w:r>'


def _tamper(data: bytes, fn) -> DocxPackage:
    z = zipfile.ZipFile(io.BytesIO(data))
    root = parse_xml(z.read("word/document.xml"), "doc")
    fn(root)
    pkg = DocxPackage.from_bytes(data)
    pkg.parts["word/document.xml"] = serialize_xml(root, pkg.parts["word/document.xml"])
    return DocxPackage.from_bytes(pkg.to_bytes())


# ------------------------------------------------------------------ whole paper
def test_synthetic_paper_is_ready_with_all_new_checks(result) -> None:
    r = result.report
    assert r.status == "ready", [c.to_dict() for c in r.checks if not c.passed]
    ids = {c.id for c in r.checks}
    assert {"L11", "L12", "L13"} <= ids
    codes = {f.code for f in r.findings}
    assert {"ANSWER_LINES_DRAWN", "MCQ_OPTIONS_ONE_PER_LINE", "WIDE_CONTENT_FITTED"} <= codes
    assert "TABLE_WIDER_THAN_TEXT" not in codes and "IMAGE_WIDER_THAN_TEXT" not in codes
    assert r.engine_version == "0.3.0"


def test_shared_template_has_no_answer_lines_or_mcq(paper: bytes) -> None:
    shared = template_profile("dps_shared_layout_v1")
    assert shared.layout_rule("answer_lines") is None and shared.layout_rule("mcq") is None
    assert shared.layout_rule("fit") is not None
    res = process_docx(paper, shared, meta=META)
    assert res.report.status == "ready"
    assert not any(c.id in ("L11", "L12") for c in res.report.checks)


# ------------------------------------------------------------------ answer lines
def test_answer_lines_counted_from_marks(result, paper: bytes) -> None:
    answers = [p for p in _body(result.output) if A.is_answer_paragraph(p)]
    lines = [len(p.findall(f"{w('r')}/{w('tab')}")) for p in answers]
    assert lines == [2, 4, 3]  # Q1 [1], Q2 [3], Q3(a) [2]
    for p in answers:
        tab = p.find(f"{w('pPr')}/{w('tabs')}/{w('tab')}")
        assert (tab.get(w("val")), tab.get(w("leader")), tab.get(w("pos"))) == ("right", "dot", "9972")
        sp = p.find(f"{w('pPr')}/{w('spacing')}")
        assert (sp.get(w("line")), sp.get(w("lineRule"))) == ("480", "exact")
        assert p.find(f"{w('pPr')}/{w('keepLines')}") is not None
        assert paragraph_text(p).replace("\t", "").replace("\n", "") == ""  # no text added


def test_only_line_paragraphs_removed_everything_else_kept(result, paper: bytes) -> None:
    src = [t for t in _texts(paper) if not (t and set(t) <= A.LINE_CHARS)]
    out = [t for t in _texts(result.output) if not (t and set(t) <= set("\t\n"))]
    norm = lambda t: " ".join(t.split())  # noqa: E731 - marks gaps become one tab
    # the one blank line absorbed between nothing: compare non-empty text exactly
    assert [norm(t) for t in src if t.strip()] == [norm(t) for t in out if t.strip()]
    joined = "\n".join(_texts(result.output))
    assert "Answer ........................................" in joined  # typed answer line kept


def test_no_lines_invented_for_working_space() -> None:
    doc = etree.fromstring(
        f'<w:document xmlns:w="{W}"><w:body>'
        + etree.tostring(_p(_run("Q1. Show your working.   [3]"))).decode()
        + "<w:p/><w:p/><w:p/>"
        + etree.tostring(_p(_run("Answer ............ [3]"))).decode()
        + "</w:body></w:document>")
    assert A.plan(doc, AnswerLinesRule(status="confirmed", enabled=True)) == []


@pytest.mark.parametrize(("marks", "lines"), [(1, 2), (2, 3), (3, 4), (4, 5), (1.5, 3), (0.5, 2), (40, 12)])
def test_lines_for_marks(marks: float, lines: int) -> None:
    assert A.lines_for(marks, AnswerLinesRule(status="confirmed", enabled=True)) == lines


@pytest.mark.parametrize(("runs", "expected"), [
    (_run("." * 40), True),
    (_run("_" * 30), True),
    (_run("\u2026" * 10), True),
    (_run("...."), False),                    # too short to be a line
    (_run("Answer ........"), False),        # holds text
    (_run("2 ........"), False),             # holds a digit
    ('<w:r><w:rPr><w:u w:val="single"/></w:rPr><w:tab/><w:tab/></w:r>', True),
    ("<w:r><w:tab/><w:tab/></w:r>", False),   # plain tabs (no underline, no leader)
    ('<w:r><w:drawing/></w:r>', False),
])
def test_line_paragraph_detection(runs: str, expected: bool) -> None:
    assert A.is_line_paragraph(_p(runs)) is expected


def test_numbered_or_boxed_line_is_not_replaced() -> None:
    numbered = _p(_run("." * 40), '<w:pPr><w:numPr><w:numId w:val="3"/></w:numPr></w:pPr>')
    boxed = _p(_run("." * 40), '<w:pPr><w:pBdr><w:top w:val="single"/></w:pBdr></w:pPr>')
    assert not A.is_line_paragraph(numbered) and not A.is_line_paragraph(boxed)


def test_tampered_answer_lines_fail(result, paper: bytes, senior: Profile) -> None:
    def drop_line(root):
        p = next(q for q in root.iter(w("p")) if A.is_answer_paragraph(q))
        p.remove(p.findall(w("r"))[-1])
    out = _tamper(result.output, drop_line)
    rep = verify(DocxPackage.from_bytes(paper), out, senior, meta=META,
                 rerun=lambda s: transform(s, senior, None, META)[0].to_bytes())
    assert rep.status == "failed" and not _check(rep, "L11").passed


def test_text_written_into_answer_lines_fails(result, paper: bytes, senior: Profile) -> None:
    def write(root):
        p = next(q for q in root.iter(w("p")) if A.is_answer_paragraph(q))
        r = etree.SubElement(p, w("r"))
        etree.SubElement(r, w("t")).text = "x"
    rep = verify(DocxPackage.from_bytes(paper), _tamper(result.output, write), senior, meta=META,
                 rerun=lambda s: transform(s, senior, None, META)[0].to_bytes())
    assert rep.status == "failed"


def test_removed_question_text_still_caught(result, paper: bytes, senior: Profile) -> None:
    def drop(root):
        p = next(q for q in root.iter(w("p")) if paragraph_text(q).startswith("Q2."))
        p.getparent().remove(p)
    rep = verify(DocxPackage.from_bytes(paper), _tamper(result.output, drop), senior, meta=META,
                 rerun=lambda s: transform(s, senior, None, META)[0].to_bytes())
    assert rep.status == "failed" and not _check(rep, "I1").passed


def test_question_glued_to_its_answer_lines(result) -> None:
    kids = _body(result.output)
    for i, p in enumerate(kids):
        if A.is_answer_paragraph(p):
            prev = kids[i - 1].find(f"{w('pPr')}/{w('keepNext')}")
            assert prev is not None
            assert p.find(f"{w('pPr')}/{w('keepNext')}") is None  # never glued onward


# ------------------------------------------------------------------ MCQ
def test_mcq_options_one_per_line(result) -> None:
    p = next(q for q in _body(result.output) if paragraph_text(q).startswith("A. Zorium"))
    assert paragraph_text(p) == "A. Zorium\nB. Plumbite\nC. Ferrovane\nD. Aquasteel"
    assert p.find(f"{w('pPr')}/{w('keepLines')}") is not None
    assert _check(result.report, "L12").passed


@pytest.mark.parametrize(("text", "splits"), [
    ("A. Zorium\tB. Plumbite\tC. Ferrovane\tD. Aquasteel", 3),
    ("(a) red  (b) blue  (c) green  (d) white", 3),
    ("Which gas is invented? (a) Xenol (b) Byron (c) Corium (d) Dorin", 4),
    ("Which gas? (a) Xenol (b) Byron", None),           # inline stem needs 3+ options
    ("Use method (a) then (b) and (c) here", None),     # stem does not end a sentence
    ("(a) red (b) blue", None),                          # two options, single space
    ("(a) red  b) blue  (c) green", None),               # mixed label styles
    ("(a) only one option here", None),
    ("(\u0627\u0644\u0641) \u0627\u06cc\u06a9  (\u0628) \u062f\u0648", 1),  # Urdu labels
])
def test_mcq_split_plan(text: str, splits: int | None) -> None:
    plan = mcq.split_plan(_p(_run(text)))
    assert (len(plan) if plan else None) == splits


def test_mcq_split_keeps_every_character() -> None:
    p = _p(_run("Which? (a) one (b) two", '<w:rPr><w:b/></w:rPr>') + _run(" (c) three"))
    before = paragraph_text(p)
    assert mcq.apply(p)
    after = paragraph_text(p)
    assert after == "Which?\n(a) one\n(b) two\n(c) three"
    assert after.replace("\n", "") == before.replace(" (", "(")
    assert p.findall(w("r"))[0].find(f"{w('rPr')}/{w('b')}") is not None  # bold kept


def test_moved_option_break_fails(result, paper: bytes, senior: Profile) -> None:
    def move(root):
        p = next(q for q in root.iter(w("p")) if paragraph_text(q).startswith("A. Zorium"))
        br = p.find(f".//{w('br')}")
        br.getparent().remove(br)
    rep = verify(DocxPackage.from_bytes(paper), _tamper(result.output, move), senior, meta=META,
                 rerun=lambda s: transform(s, senior, None, META)[0].to_bytes())
    assert rep.status == "failed"


def test_option_group_kept_with_question(result) -> None:
    kids = [p for p in _body(result.output) if p.tag == w("p")]
    i = next(k for k, p in enumerate(kids) if paragraph_text(p).startswith("Q5."))
    glued = [kids[k].find(f"{w('pPr')}/{w('keepNext')}") is not None for k in range(i, i + 5)]
    assert glued == [True, True, True, True, False]  # stem, (a), (b), (c) glued; (d) ends it


def test_lettered_word_list_is_an_option_group() -> None:
    numbering = etree.fromstring(
        f'<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="1"><w:lvl w:ilvl="0">'
        '<w:numFmt w:val="upperLetter"/></w:lvl></w:abstractNum>'
        '<w:num w:numId="7"><w:abstractNumId w:val="1"/></w:num></w:numbering>')
    assert mcq.letter_lists(numbering) == {("7", "0")}
    body = etree.fromstring(f'<w:body xmlns:w="{W}"/>')
    body.append(_p(_run("Q1. Which is invented?")))
    for t in ("Zorium", "Plumbite", "Ferrovane", "Aquasteel"):
        body.append(_p(_run(t), '<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="7"/></w:numPr></w:pPr>'))
    paras = list(body)
    assert mcq.groups(paras, keep._text, mcq.letter_lists(numbering)) == [(1, 4)]


# ------------------------------------------------------------------ wide tables / pictures
def test_wide_table_scaled_proportionally(result) -> None:
    tbl = next(c for c in _body(result.output) if c.tag == w("tbl"))
    grid = [int(g.get(w("w"))) for g in tbl.iter(w("gridCol"))]
    assert grid == [2493, 2493, 2493, 2493] and sum(grid) <= 9972
    assert tbl.find(f"{w('tblPr')}/{w('tblW')}").get(w("w")) == "9972"
    assert {c.get(w("w")) for c in tbl.iter(w("tcW"))} == {"2493"}
    assert _check(result.report, "L13").passed


def test_wide_picture_scaled_aspect_kept(result, paper: bytes) -> None:
    src = next(_doc(paper).iter(f"{WP}extent"))
    out = next(_doc(result.output).iter(f"{WP}extent"))
    cx0, cy0, cx1, cy1 = (int(e.get(a)) for e in (src, out) for a in ("cx", "cy"))
    assert cx1 == 9972 * 635
    assert abs(cy1 / cx1 - cy0 / cx0) < 1e-6


def test_tampered_table_width_fails_L13(result, paper: bytes, senior: Profile) -> None:
    def widen(root):
        next(root.iter(w("gridCol"))).set(w("w"), "2600")
    rep = verify(DocxPackage.from_bytes(paper), _tamper(result.output, widen), senior, meta=META,
                 rerun=lambda s: transform(s, senior, None, META)[0].to_bytes())
    assert rep.status == "failed" and not _check(rep, "L13").passed


# ------------------------------------------------------------------ blank page, Urdu
def test_blank_page_before_q1_is_flagged_not_removed(senior: Profile) -> None:
    data = build(blank_page=True, headers=False)
    res = process_docx(data, senior, meta=META)
    assert res.report.status == "ready"  # a warning, not a block
    f = next(f for f in res.report.findings if f.code == "BLANK_PAGE_BEFORE_FIRST_QUESTION")
    assert f.severity == "warning" and f.count == 48

    def leading_blanks(d: bytes) -> int:
        n = 0
        for p in _body(d)[2:]:
            if paragraph_text(p):
                break
            n += 1
        return n
    assert leading_blanks(res.output) == leading_blanks(data) == 48


def test_no_blank_page_warning_on_normal_paper(result) -> None:
    assert not any(f.code in ("BLANK_PAGE_BEFORE_FIRST_QUESTION", "LONG_BLANK_GAP")
                   for f in result.report.findings)


def test_urdu_run_keeps_font_and_size_and_loses_highlight(paper: bytes, senior: Profile) -> None:
    def highlight(root):
        for r in root.iter(w("r")):
            if "\u0633\u0648\u0627\u0644" in paragraph_text(r.getparent()):
                rpr = r.find(w("rPr"))
                if rpr is None:
                    rpr = etree.SubElement(r, w("rPr"))
                    r.insert(0, rpr)
                etree.SubElement(rpr, w("highlight")).set(w("val"), "yellow")
    src = _tamper(paper, highlight)
    res = process_docx(src.to_bytes(), senior, meta=META)
    assert res.report.status == "ready", [c.to_dict() for c in res.report.checks if not c.passed]

    def urdu_rpr(d: bytes) -> list[bytes]:
        out = []
        for p in _doc(d).iter(w("p")):
            if "\u0633\u0648\u0627\u0644" in paragraph_text(p):
                for r in p.iter(w("r")):
                    rpr = r.find(w("rPr"))
                    out.append(b"" if rpr is None else etree.tostring(rpr))
        return out
    before, after = urdu_rpr(src.to_bytes()), urdu_rpr(res.output)
    assert all(b"highlight" in b for b in before) and not any(b"highlight" in a for a in after)
    assert [b.replace(b'<w:highlight w:val="yellow"/>', b"") for b in before] == after


@pytest.mark.parametrize(("text", "lv"), [
    ("\u0633\u0648\u0627\u0644 \u06f1: \u0644\u06a9\u06be\u06cc\u06ba", 0),
    ("\u0633\u0648\u0627\u0644 \u0646\u0645\u0628\u0631 2\u06d4 \u0644\u06a9\u06be\u06cc\u06ba", 0),
    ("\u06f1\u06d4 \u0644\u06a9\u06be\u06cc\u06ba", 0),
    ("(\u0627\u0644\u0641) \u0644\u06a9\u06be\u06cc\u06ba", 1),
    ("\u0628\u062a\u0627\u0626\u06cc\u06ba", None),
])
def test_urdu_question_labels(text: str, lv: int | None) -> None:
    assert keep.level(_p(_run(text))) == lv


def test_marks_leave_right_to_left_paragraph_alone() -> None:
    from docx_engine import marks
    p = _p(_run("Explain the invented rule.    [2]"), "<w:pPr><w:bidi/></w:pPr>")
    assert marks.candidate(p) is None


# ------------------------------------------------------------------ profile schema
def test_new_settings_do_not_change_stored_profile_hashes() -> None:
    base = template_profile("dps_shared_layout_v1").model_dump(mode="json")
    for key in ("answer_lines", "mcq", "fit"):
        base["layout"].pop(key, None)
    base["layout"]["cleanup"].pop("complex_script", None)
    old_style = Profile.model_validate(base)
    explicit = dict(base, layout=dict(base["layout"], answer_lines=None, mcq=None, fit=None,
                                      cleanup=dict(base["layout"]["cleanup"], complex_script=False)))
    assert old_style.content_hash() == Profile.model_validate(explicit).content_hash()


def test_answer_lines_rule_validation() -> None:
    with pytest.raises(ValueError):
        AnswerLinesRule(status="tbd", enabled=True)
    with pytest.raises(ValueError):
        AnswerLinesRule(status="confirmed", enabled=True, lines_by_marks={"x": 2})


def test_output_is_deterministic(paper: bytes, senior: Profile) -> None:
    a = transform(DocxPackage.from_bytes(paper), senior, None, META)[0].to_bytes()
    b = transform(DocxPackage.from_bytes(paper), senior, None, META)[0].to_bytes()
    assert a == b
    assert parse_content_parts(DocxPackage.from_bytes(a))
