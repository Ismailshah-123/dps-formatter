"""Formatter behaviour on a rich synthetic paper."""
import io

from docx import Document
from docx_engine import DocxPackage, baseline_calibri_12, format_package, process_docx
from docx_engine.blocks import extract_blocks, parse_content_parts
from docx_engine.ooxml import RPR_ORDER, w
from lxml import etree

from tests.fixtures_synthetic.builders import rich_docx, simple_docx


def _doc_xml(pkg: DocxPackage) -> etree._Element:
    return parse_content_parts(pkg)["word/document.xml"]


def test_body_and_table_text_become_calibri_12():
    src = DocxPackage.from_bytes(rich_docx())
    out = format_package(src, baseline_calibri_12()).package
    doc = Document(io.BytesIO(out.to_bytes()))
    for para in doc.paragraphs:
        for run in para.runs:
            txt = run.text
            if not txt or "\u0627" in txt or run._r.find(w("sym")) is not None:
                continue
            assert run.font.name == "Calibri", txt
            assert run.font.size.pt == 12, txt
    for row in doc.tables[0].rows:
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    assert (run.font.name, run.font.size.pt) == ("Calibri", 12.0)


def test_theme_font_attributes_are_removed_so_calibri_wins():
    src = DocxPackage.from_bytes(rich_docx())
    out = format_package(src, baseline_calibri_12()).package
    for rf in _doc_xml(out).iter(w("rFonts")):
        if rf.get(w("ascii")) == "Calibri":
            assert rf.get(w("asciiTheme")) is None and rf.get(w("hAnsiTheme")) is None


def test_untouched_runs_symbol_rtl_math_are_left_alone():
    src = DocxPackage.from_bytes(rich_docx())
    result = format_package(src, baseline_calibri_12())
    assert result.skipped.get("complex_script", 0) >= 1
    assert result.skipped.get("symbol_font", 0) >= 1
    out_root = _doc_xml(result.package)
    # Wingdings run keeps its font; Urdu run keeps cs font/size and gets no Calibri.
    for run in out_root.iter(w("r")):
        rf = run.find(f"{w('rPr')}/{w('rFonts')}")
        if run.find(w("sym")) is not None:
            assert rf.get(w("ascii")) == "Wingdings"
        if run.find(f"{w('rPr')}/{w('rtl')}") is not None:
            assert rf.get(w("ascii")) is None and rf.get(w("cs")) == "Arial"
            assert run.find(f"{w('rPr')}/{w('sz')}") is None


def test_headers_and_footers_untouched_until_rules_confirmed():
    src = DocxPackage.from_bytes(rich_docx())
    out = format_package(src, baseline_calibri_12()).package
    for name in src.order:
        if name.startswith(("word/header", "word/footer")) and name.endswith(".xml"):
            assert out.parts[name] == src.parts[name]


def test_only_content_parts_change_everything_else_byte_identical():
    src = DocxPackage.from_bytes(rich_docx())
    res = format_package(src, baseline_calibri_12())
    assert set(res.changed_parts) <= set(src.content_part_names())
    for name in src.order:
        if name not in res.changed_parts:
            assert res.package.parts[name] == src.parts[name]


def test_source_package_is_never_mutated():
    data = rich_docx()
    src = DocxPackage.from_bytes(data)
    snapshot = dict(src.parts)
    format_package(src, baseline_calibri_12())
    assert src.parts == snapshot


def test_text_and_order_preserved_per_block():
    src = DocxPackage.from_bytes(rich_docx())
    out = format_package(src, baseline_calibri_12()).package
    a = [(b.block_id, b.text_hash) for b in extract_blocks(parse_content_parts(src))]
    b = [(b.block_id, b.text_hash) for b in extract_blocks(parse_content_parts(out))]
    assert a == b


def test_idempotent_second_pass_changes_nothing():
    src = DocxPackage.from_bytes(rich_docx())
    once = format_package(src, baseline_calibri_12()).package
    twice = format_package(once, baseline_calibri_12())
    assert twice.changed_parts == []
    assert twice.package.to_bytes() == once.to_bytes()


def test_deterministic_same_input_same_bytes():
    src = DocxPackage.from_bytes(rich_docx())
    a = format_package(src, baseline_calibri_12()).package.to_bytes()
    b = format_package(src, baseline_calibri_12()).package.to_bytes()
    assert a == b


def test_rpr_children_are_in_schema_order():
    src = DocxPackage.from_bytes(rich_docx())
    out = format_package(src, baseline_calibri_12()).package
    rank = {n: i for i, n in enumerate(RPR_ORDER)}
    for rpr in _doc_xml(out).iter(w("rPr")):
        if rpr.getparent().tag in (w("r"), w("pPr")):
            ranks = [rank.get(etree.QName(c).localname, 999) for c in rpr]
            assert ranks == sorted(ranks)


def test_paragraph_mark_gets_props_even_for_empty_paragraph():
    src = DocxPackage.from_bytes(simple_docx(["", "x"]))
    out = format_package(src, baseline_calibri_12()).package
    first = _doc_xml(out).find(f".//{w('p')}")
    sz = first.find(f"{w('pPr')}/{w('rPr')}/{w('sz')}")
    assert sz is not None and sz.get(w("val")) == "24"


def test_opens_with_python_docx_after_formatting():
    out = process_docx(rich_docx(), baseline_calibri_12()).output
    assert out is not None
    Document(io.BytesIO(out))  # must not raise


def test_role_scoped_rule_only_formats_matching_block():
    """Role maps may select rules, but never supply document text or rewrite content."""
    from docx_engine import Profile
    from docx_engine.profile import Rule, RuleScope, RunProps

    src = DocxPackage.from_bytes(simple_docx(["Question one", "Question two"]))
    blocks = extract_blocks(parse_content_parts(src))
    profile = Profile(
        name="Question-only profile",
        version=1,
        rules=[Rule(
            id="ROLE.QUESTION.ARIAL14",
            description="Approved question font for test fixture",
            status="confirmed",
            enabled=True,
            scope=RuleScope(parts=["body"], roles=["question"]),
            run_properties=RunProps(font="Arial", size_pt=14),
        )],
    )
    out = format_package(src, profile, {blocks[0].block_id: "question"}).package
    doc = Document(io.BytesIO(out.to_bytes()))
    assert doc.paragraphs[0].runs[0].font.name == "Arial"
    assert doc.paragraphs[0].runs[0].font.size.pt == 14
    # The second block has no matching role and must not receive the role-only rule.
    assert doc.paragraphs[1].runs[0].font.name != "Arial"
    assert doc.paragraphs[0].text == "Question one"
    assert doc.paragraphs[1].text == "Question two"


def test_no_enabled_rules_does_not_modify_package_parts():
    from docx_engine import Profile

    src = DocxPackage.from_bytes(rich_docx())
    profile = Profile(name="No-op", version=1, rules=[])
    result = format_package(src, profile)
    assert result.changed_parts == []
    assert result.package.parts == src.parts
    assert result.package.to_bytes() == src.to_bytes()
