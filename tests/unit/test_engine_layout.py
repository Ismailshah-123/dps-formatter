"""Layout stage (page setup, single header + numbering, cleanup) and its verifier checks.

All documents are synthetic (tests/fixtures_synthetic); no real exam text is used.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from docx_engine import (
    STATUS_FAILED,
    DocxPackage,
    LayoutMeta,
    Profile,
    baseline_calibri_12,
    process_docx,
    verify,
)
from docx_engine.blocks import parse_content_parts
from docx_engine.layout import LASTPAGE, section_props
from docx_engine.ooxml import R, w
from docx_engine.pipeline import transform
from docx_engine.xmlutil import parse_xml, serialize_xml
from lxml import etree

from tests.fixtures_synthetic.builders import noisy_paper_docx, simple_docx

ROOT = Path(__file__).resolve().parents[2]
SHARED = ROOT / "profiles" / "dawood_public_school" / "shared_layout_v1.json"
META = LayoutMeta(title="Synthetic Mock Exam 2026-27 Class X")


@pytest.fixture(scope="module")
def profile() -> Profile:
    return Profile.model_validate_json(SHARED.read_text())


def _checks(report) -> dict[str, bool]:
    return {c.id: c.passed for c in report.checks}


def _doc(data: bytes) -> etree._Element:
    return parse_content_parts(DocxPackage.from_bytes(data))["word/document.xml"]


# ------------------------------------------------------------------ profile schema
def test_shared_profile_is_valid_and_gated(profile: Profile) -> None:
    assert profile.layout_rule("page") and profile.layout_rule("header")
    raw = json.loads(SHARED.read_text())
    raw["layout"]["header"]["status"] = "tbd"
    with pytest.raises(ValueError, match="unconfirmed"):
        Profile.model_validate(raw)


def test_header_template_tokens_are_restricted(profile: Profile) -> None:
    raw = json.loads(SHARED.read_text())
    raw["layout"]["header"]["template"] = "{title} {school} Page {PAGE}"
    with pytest.raises(ValueError, match="only use"):
        Profile.model_validate(raw)
    raw["layout"]["header"]["template"] = "{title} without page"
    with pytest.raises(ValueError, match="PAGE"):
        Profile.model_validate(raw)


def test_profile_hash_unchanged_without_layout() -> None:
    base = baseline_calibri_12()
    dumped = base.model_dump(mode="json")
    dumped.pop("layout")
    blob = json.dumps(dumped, sort_keys=True, separators=(",", ":"))
    import hashlib
    assert base.content_hash() == hashlib.sha256(blob.encode()).hexdigest()


# ------------------------------------------------------------------ happy path
def test_noisy_paper_gets_shared_layout(profile: Profile) -> None:
    res = process_docx(noisy_paper_docx(headers=False), profile, meta=META)
    checks = _checks(res.report)
    assert res.report.status != STATUS_FAILED, [c.to_dict() for c in res.report.checks if not c.passed]
    for cid in ("I1", "I2", "I3", "I4", "I5", "I7", "S1", "C1", "L1", "L2", "L3", "L4", "L5", "L6", "L7"):
        assert checks[cid], cid
    out = DocxPackage.from_bytes(res.output)
    doc = parse_content_parts(out)["word/document.xml"]
    sects = section_props(doc)
    portrait = sects[0]
    assert portrait.find(w("pgSz")).get(w("w")) == "12240"
    assert portrait.find(w("pgSz")).get(w("h")) == "20160"
    assert portrait.find(w("pgMar")).get(w("left")) == "1134"
    assert portrait.find(w("pgNumType")).get(w("start")) == "2"
    # landscape section kept and flagged; its restart removed so numbering continues
    assert sects[1].find(w("pgSz")).get(w("orient")) == "landscape"
    assert sects[1].find(w("pgNumType")).get(w("start")) is None
    assert any(f.code == "LANDSCAPE_SECTION_KEPT" for f in res.report.findings)
    # exactly one header, no footer parts, no first-page header
    names = [n for n in out.order if n.startswith("word/header") or n.startswith("word/footer")]
    assert len(names) == 1
    for s in sects:
        assert s.find(w("titlePg")) is None and not s.findall(w("footerReference"))
    hdr = parse_xml(out.parts[names[0]])
    instr = [t.text.split() for t in hdr.iter(w("instrText"))]
    assert ["PAGE"] in instr and ["PAGEREF", LASTPAGE, "\\h"] in instr
    assert "NUMPAGES" not in out.parts[names[0]].decode()
    # LastPage bookmark lives in the last paragraph
    marks = [b for b in doc.iter(w("bookmarkStart")) if b.get(w("name")) == LASTPAGE]
    assert len(marks) == 1 and marks[0].getparent() is list(doc.iter(w("p")))[-1]
    # cleanup: no highlight / shading / red text; every w:line has a lineRule
    xml = out.parts["word/document.xml"].decode()
    assert "w:highlight" not in xml and "FF0000" not in xml and 'w:fill="FFFF00"' not in xml
    assert all(sp.get(w("lineRule")) for sp in doc.iter(w("spacing")) if sp.get(w("line")))
    assert res.report.layout_changes["cleanup.highlight_removed"] == 1


def test_output_is_deterministic(profile: Profile) -> None:
    data = noisy_paper_docx(headers=False)
    a = process_docx(data, profile, meta=META).output
    b = process_docx(data, profile, meta=META).output
    assert a == b


def test_missing_title_leaves_header_and_flags(profile: Profile) -> None:
    res = process_docx(noisy_paper_docx(headers=False), profile, meta=LayoutMeta(title="  "))
    assert res.report.status != STATUS_FAILED
    assert any(f.code == "HEADER_TITLE_MISSING" for f in res.report.findings)
    out = DocxPackage.from_bytes(res.output)
    assert not [n for n in out.parts
               if n.startswith(("word/header", "word/footer"))]  # none added


def test_too_long_title_is_refused_not_wrapped(profile: Profile) -> None:
    res = process_docx(noisy_paper_docx(headers=False), profile, meta=LayoutMeta(title="X" * 120))
    assert any(f.code == "HEADER_TOO_LONG" for f in res.report.findings)


def test_existing_lastpage_bookmark_is_not_duplicated(profile: Profile) -> None:
    from tests.fixtures_synthetic.builders import mutate_part

    def add(root):
        p = root.find(f".//{w('p')}")
        b = etree.SubElement(p, w("bookmarkStart"))
        b.set(w("id"), "7")
        b.set(w("name"), LASTPAGE)
        e = etree.SubElement(p, w("bookmarkEnd"))
        e.set(w("id"), "7")
    res = process_docx(mutate_part(simple_docx(), "word/document.xml", add), profile, meta=META)
    assert any(f.code == "LASTPAGE_BOOKMARK_EXISTS" for f in res.report.findings)


# ------------------------------------------------------------------ tamper detection
def _tamper(profile: Profile, part: str, fn) -> dict[str, bool]:
    src = DocxPackage.from_bytes(noisy_paper_docx(headers=False))
    out, _, _ = transform(src, profile, None, META)
    root = parse_xml(out.parts[part], part)
    fn(root)
    bad = DocxPackage(list(out.order), {**out.parts, part: serialize_xml(root, out.parts[part])},
                      dict(out.compress), out.source_sha256)
    rep = verify(src, bad, profile, meta=META,
                 rerun=lambda s: transform(s, profile, None, META)[0].to_bytes())
    assert rep.status == STATUS_FAILED
    return _checks(rep)


def _header_name(profile: Profile) -> str:
    src = DocxPackage.from_bytes(noisy_paper_docx(headers=False))
    out, _, lay = transform(src, profile, None, META)
    return lay.added_parts[0]


def test_tampered_header_text_fails_L3(profile: Profile) -> None:
    name = _header_name(profile)
    checks = _tamper(profile, name, lambda r: setattr(next(r.iter(w("t"))), "text", "Wrong title"))
    assert not checks["L3"]


def test_removed_lastpage_bookmark_fails(profile: Profile) -> None:
    def fn(root):
        for b in list(root.iter(w("bookmarkStart"))):
            if b.get(w("name")) == LASTPAGE:
                b.getparent().remove(b)
    assert not _tamper(profile, "word/document.xml", fn)["L4"]


def test_changed_body_text_fails_I2(profile: Profile) -> None:
    def fn(root):
        t = next(root.iter(w("t")))
        t.text = t.text + " extra"
    assert not _tamper(profile, "word/document.xml", fn)["I2"]


def test_footer_reference_put_back_fails_L2(profile: Profile) -> None:
    def fn(root):
        s = section_props(root)[0]
        ref = etree.Element(w("footerReference"))
        ref.set(w("type"), "default")
        ref.set(f"{{{R}}}id", "rIdExamHeader1")
        s.insert(1, ref)
    assert not _tamper(profile, "word/document.xml", fn)["L2"]


def test_wrong_margin_fails_L1(profile: Profile) -> None:
    def fn(root):
        section_props(root)[0].find(w("pgMar")).set(w("left"), "1440")
    assert not _tamper(profile, "word/document.xml", fn)["L1"]


def test_highlight_left_on_target_fails_L6(profile: Profile) -> None:
    def fn(root):
        rpr = next(r for r in root.iter(w("rPr")) if r.getparent().tag == w("r"))
        etree.SubElement(rpr, w("highlight")).set(w("val"), "yellow")
    assert not _tamper(profile, "word/document.xml", fn)["L6"]


def test_extra_relationship_fails(profile: Profile) -> None:
    def fn(root):
        etree.SubElement(root, "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship",
                         Id="rIdX", Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                         Target="https://example.invalid", TargetMode="External")
    checks = _tamper(profile, "word/_rels/document.xml.rels", fn)
    assert not checks["L7"] or not checks["I3"]


def test_template_matches_json_copy() -> None:
    from docx_engine import template_list, template_profile
    assert template_profile("dps_shared_layout_v1") == Profile.model_validate_json(SHARED.read_text())
    assert [t["id"] for t in template_list()] == ["dps_senior_v1", "dps_junior_v1", "dps_large_print_v1", "dps_shared_layout_v1"]


def test_baseline_profile_unchanged_behaviour() -> None:
    """Profiles without layout keep the exact previous behaviour (no L checks)."""
    res = process_docx(noisy_paper_docx(), baseline_calibri_12())
    assert not any(c.id.startswith("L") for c in res.report.checks)
    out = DocxPackage.from_bytes(res.output)
    assert "word/footer1.xml" in out.parts


# ------------------------------------------------------------------ rendered check
@pytest.mark.skipif(shutil.which("soffice") is None or shutil.which("pdftotext") is None,
                    reason="LibreOffice/poppler not installed")
def test_rendered_pdf_numbering(tmp_path: Path, profile: Profile) -> None:
    res = process_docx(noisy_paper_docx(pages=3, headers=False), profile, meta=META)
    src = tmp_path / "paper.docx"
    src.write_bytes(res.output)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(tmp_path),
                    str(src)], check=True, capture_output=True, timeout=180)
    pdf = tmp_path / "paper.pdf"
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    pages = int(next(line.split()[-1] for line in info.splitlines() if line.startswith("Pages")))
    assert "612 x 1008" in info  # Legal on the first page
    last = pages + 1  # numbering starts at 2
    for n in range(1, pages + 1):
        text = subprocess.run(["pdftotext", "-f", str(n), "-l", str(n), "-layout", str(pdf), "-"],
                              capture_output=True, text=True).stdout
        first_line = next(x for x in text.splitlines() if x.strip())
        assert " ".join(first_line.split()) == f"Synthetic Mock Exam 2026-27 Class X Page {n + 1} of {last}"


# ------------------------------------------------------------------ equations and formulae
def _science():
    from tests.fixtures_synthetic.builders import science_paper_docx
    return science_paper_docx()


def test_equations_sized_font_and_structure_kept(profile: Profile) -> None:
    from docx_engine.ooxml import m
    data = _science()
    res = process_docx(data, profile, meta=META)
    checks = _checks(res.report)
    assert res.report.status != STATUS_FAILED, [c.to_dict() for c in res.report.checks if not c.passed]
    assert checks["L8"] and checks["I3"] and checks["I4"] and checks["I2"]
    src, out = _doc(data), _doc(res.output)
    # every equation run is 12 pt; math font untouched
    for r in out.iter(m("r")):
        assert r.find(f"{w('rPr')}/{w('sz')}").get(w("val")) == "24"
    fonts = lambda d: [f.get(w("ascii")) for f in d.iter(w("rFonts")) if any(a.tag == m("oMath") for a in f.iterancestors())]  # noqa: E731
    assert fonts(src) == fonts(out) and set(fonts(out)) == {"Cambria Math"}
    # structure (fraction, root, matrix, sub/superscript) and equation text identical
    for tag in ("f", "rad", "m", "mr", "sSub", "sSup", "d"):
        assert len(list(src.iter(m(tag)))) == len(list(out.iter(m(tag)))) > 0
    assert [t.text for t in src.iter(m("t"))] == [t.text for t in out.iter(m("t"))]
    assert any(f.code == "EQUATIONS_SIZED" for f in res.report.findings)


def test_chemical_subscripts_preserved_and_typed_text_not_converted(profile: Profile) -> None:
    data = _science()
    res = process_docx(data, profile, meta=META)
    va = lambda d: [(v.getparent().getparent().findtext(w("t")), v.get(w("val"))) for d_ in [d] for v in d_.iter(w("vertAlign"))]  # noqa: E731
    assert va(_doc(data)) == va(_doc(res.output)) == [("2", "subscript"), ("4", "subscript"), ("3", "superscript")]
    assert "vitamin B12 is a label." in "".join(t.text for t in _doc(res.output).iter(w("t")))


def test_tampered_equation_text_fails(profile: Profile) -> None:
    from docx_engine.ooxml import m
    src = DocxPackage.from_bytes(_science())
    out, _, _ = transform(src, profile, None, META)
    root = parse_xml(out.parts["word/document.xml"])
    next(root.iter(m("t"))).text = "5x"
    bad = DocxPackage(list(out.order), {**out.parts, "word/document.xml": serialize_xml(root, out.parts["word/document.xml"])},
                      dict(out.compress), out.source_sha256)
    rep = verify(src, bad, profile, meta=META, rerun=lambda s: transform(s, profile, None, META)[0].to_bytes())
    c = _checks(rep)
    assert rep.status == STATUS_FAILED and not (c["I3"] and c["I4"])


def test_tampered_equation_font_or_size_fails(profile: Profile) -> None:
    from docx_engine.ooxml import m
    src = DocxPackage.from_bytes(_science())
    out, _, _ = transform(src, profile, None, META)
    for mutate, cid in ((lambda f: f.set(w("ascii"), "Calibri"), "I4"), (None, "L8")):
        root = parse_xml(out.parts["word/document.xml"])
        r = next(root.iter(m("r")))
        if mutate:
            mutate(r.find(f"{w('rPr')}/{w('rFonts')}"))
        else:
            r.find(f"{w('rPr')}/{w('sz')}").set(w("val"), "32")
        bad = DocxPackage(list(out.order), {**out.parts, "word/document.xml": serialize_xml(root, out.parts["word/document.xml"])},
                          dict(out.compress), out.source_sha256)
        rep = verify(src, bad, profile, meta=META, rerun=lambda s: transform(s, profile, None, META)[0].to_bytes())
        assert rep.status == STATUS_FAILED and not _checks(rep)[cid], cid


# ------------------------------------------------------------------ marks flush right
def _text(p) -> str:
    out = []
    for el in p.iter(w("t"), w("tab")):
        if el.tag == w("t"):
            out.append(el.text or "")
        elif el.getparent().tag == w("r"):  # a typed tab, not a tab stop
            out.append("\t")
    return "".join(out)


def test_marks_flush_right(profile: Profile) -> None:
    from tests.fixtures_synthetic.builders import marks_paper_docx
    data = marks_paper_docx()
    res = process_docx(data, profile, meta=META)
    checks = _checks(res.report)
    assert res.report.status != STATUS_FAILED, [c.to_dict() for c in res.report.checks if not c.passed]
    assert checks["L9"] and checks["I2"] and checks["I4"]
    assert res.report.layout_changes["marks.aligned_right"] == 4
    paras = [p for p in _doc(res.output).iter(w("p"))]
    texts = [_text(p) for p in paras]
    assert texts[0] == "Q1. Explain the invented process in one line.\t[2]"
    assert texts[1] == "(a) Name the imaginary gas.\t[1.5]"
    assert texts[2] == "(b) State the made-up law in bold\t( 4 marks )"
    assert texts[3] == "Evaluate f(2)" and texts[4] == "[3]" and texts[5] == "Total [Total: 10]"
    assert texts[6] == "Answer ............ [2]"
    assert texts[7] == "(c) Give a fictional reason.\t[1]"
    for p in (paras[0], paras[1], paras[2], paras[7]):
        stops = [(t.get(w("val")), t.get(w("pos"))) for t in p.iter(w("tab")) if t.getparent().tag == w("tabs")]
        assert stops == [("right", "9972")], stops
    bold = [r for r in paras[2].iter(w("r")) if r.find(f"{w('rPr')}/{w('b')}") is not None]
    assert [_text(r) for r in bold] == ["in bold"]  # formatting of the words kept


def test_text_added_in_marks_gap_fails(profile: Profile) -> None:
    from tests.fixtures_synthetic.builders import marks_paper_docx
    src = DocxPackage.from_bytes(marks_paper_docx())
    out, _, _ = transform(src, profile, None, META)

    def run(fn):
        root = parse_xml(out.parts["word/document.xml"])
        fn(next(root.iter(w("p"))))
        bad = DocxPackage(list(out.order), {**out.parts, "word/document.xml": serialize_xml(root, out.parts["word/document.xml"])},
                          dict(out.compress), out.source_sha256)
        rep = verify(src, bad, profile, meta=META, rerun=lambda s: transform(s, profile, None, META)[0].to_bytes())
        assert rep.status == STATUS_FAILED
        return _checks(rep)

    def add_word(p):
        tab_run = next(r for r in p.iter(w("r")) if r.find(w("tab")) is not None)
        new = etree.Element(w("r"))
        etree.SubElement(new, w("t")).text = "x"
        tab_run.addprevious(new)
    assert not run(add_word)["I2"]

    def move_stop(p):
        next(t for t in p.iter(w("tab")) if t.getparent().tag == w("tabs")).set(w("pos"), "9000")
    assert not run(move_stop)["L9"]


# ------------------------------------------------------------------ keep-together
def test_question_lines_kept_with_next(profile: Profile) -> None:
    data = simple_docx(["Q1. Read the invented passage.", "(a) Name the made-up river. [2]", "",
                        "(b) Give one fictional reason. [1]", "2. Second invented question.",
                        "i. First sub-part", "ii. Second sub-part", "Plain closing text."])
    res = process_docx(data, profile, meta=META)
    checks = _checks(res.report)
    assert res.report.status != STATUS_FAILED and checks["L10"] and checks["I2"] and checks["I4"]
    paras = list(_doc(res.output).iter(w("p")))

    def keep(p, tag):
        return p.find(f"{w('pPr')}/{w(tag)}") is not None
    glue = [keep(p, "keepNext") for p in paras]
    lines = [keep(p, "keepLines") for p in paras]
    # Q1 -> (a) child: glued; (a) -> empty answer line: glued (and that line too);
    # (b) -> "2." top level: not glued
    # "2." -> i. child: glued; i. -> ii. sibling: not glued; ii. -> plain text: glued
    assert glue == [True, True, True, False, True, False, True, False]  # blank answer line travels too
    assert lines == [True, True, False, True, True, True, True, False]


def test_removed_keep_next_fails_L10(profile: Profile) -> None:
    src = DocxPackage.from_bytes(simple_docx(["Q1. Invented question.", "(a) Invented part. [2]", "Answer space"]))
    out, _, _ = transform(src, profile, None, META)
    root = parse_xml(out.parts["word/document.xml"])
    kn = next(root.iter(w("keepNext")))
    kn.getparent().remove(kn)
    bad = DocxPackage(list(out.order), {**out.parts, "word/document.xml": serialize_xml(root, out.parts["word/document.xml"])},
                      dict(out.compress), out.source_sha256)
    rep = verify(src, bad, profile, meta=META, rerun=lambda s: transform(s, profile, None, META)[0].to_bytes())
    assert rep.status == STATUS_FAILED and not _checks(rep)["L10"]


def test_question_glued_to_answer_line_and_table(profile: Profile) -> None:
    import io as _io

    from docx import Document
    doc = Document()
    doc.add_paragraph("(i) Name the invented variable.")
    doc.add_paragraph("Answer ................ [2]")
    doc.add_paragraph("3. Complete the invented table.")
    doc.add_table(rows=1, cols=2)
    doc.add_paragraph("After the table.")
    buf = _io.BytesIO()
    doc.save(buf)
    res = process_docx(buf.getvalue(), profile, meta=META)
    assert _checks(res.report)["L10"]
    body = _doc(res.output).find(w("body"))
    paras = [p for p in body if p.tag == w("p")]
    kn = [p.find(f"{w('pPr')}/{w('keepNext')}") is not None for p in paras]
    assert kn[:3] == [True, False, True]  # question->answer line, answer line alone, question->table


def test_question_not_glued_to_very_tall_picture(profile: Profile) -> None:
    """Owner 2026-12-14: no half-empty pages. A question line stays with a normal diagram
    but not with a picture taller than 4.5 in (that would push most of a page over)."""
    import io as _io

    from docx import Document
    from docx.shared import Inches

    from tests.fixtures_synthetic.builders import tiny_png
    doc = Document()
    doc.add_paragraph("Q1. Look at the invented diagram.")
    doc.add_picture(_io.BytesIO(tiny_png()), height=Inches(2))
    doc.add_paragraph("Q2. Look at the invented chart.")
    doc.add_picture(_io.BytesIO(tiny_png()), height=Inches(6))
    doc.add_paragraph("Closing text.")
    buf = _io.BytesIO()
    doc.save(buf)
    res = process_docx(buf.getvalue(), profile, meta=META)
    assert _checks(res.report)["L10"] and _checks(res.report)["I2"]
    body = _doc(res.output).find(w("body"))
    paras = [p for p in body if p.tag == w("p")]
    kn = [p.find(f"{w('pPr')}/{w('keepNext')}") is not None for p in paras]
    assert kn[0] is True and kn[2] is False
