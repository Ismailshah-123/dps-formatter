"""Verifier: it must catch every kind of content/scope tampering and fail closed."""

from docx_engine import (
    STATUS_FAILED,
    STATUS_READY,
    STATUS_REVIEW,
    DocxPackage,
    baseline_calibri_12,
    format_package,
    process_docx,
    verify,
)
from docx_engine.blocks import parse_content_parts
from docx_engine.formatter import format_package as fmt
from docx_engine.ooxml import w
from docx_engine.xmlutil import serialize_xml
from lxml import etree

from tests.fixtures_synthetic.builders import (
    rich_docx,
    simple_docx,
    with_textbox,
    with_tracked_change,
)

PROFILE = baseline_calibri_12()


def _tampered(data: bytes, mutate) -> tuple[DocxPackage, DocxPackage]:
    """Return (source, tampered-output): format normally, then corrupt the output."""
    src = DocxPackage.from_bytes(data)
    out = format_package(src, PROFILE).package
    root = parse_content_parts(out)["word/document.xml"]
    mutate(root)
    bad = out.replace_parts({"word/document.xml": serialize_xml(root, out.parts["word/document.xml"])})
    return src, bad


def _failed_ids(src, bad) -> set[str]:
    rep = verify(src, bad, PROFILE)
    return {c.id for c in rep.checks if not c.passed}


def test_clean_run_is_ready_with_all_checks_passing():
    res = process_docx(simple_docx(["Alpha", "Beta"]), PROFILE)
    assert res.report.status == STATUS_READY
    assert res.output is not None
    assert all(c.passed for c in res.report.checks), [c.to_dict() for c in res.report.checks]
    assert {c.id for c in res.report.checks} == {"I1", "I2", "I3", "I4", "I5", "I6", "I7", "I8", "I9", "I10", "S1", "C1"}


def test_rich_document_passes_and_reports_untouched_content_as_warnings():
    res = process_docx(rich_docx(), PROFILE)
    assert res.report.status == STATUS_READY, [c.to_dict() for c in res.report.checks if not c.passed]
    codes = {f.code for f in res.report.findings}
    assert {"COMPLEX_SCRIPT_RUNS", "EQUATIONS_UNTOUCHED"} <= codes
    assert "SCOPE_NOT_COVERED.headers" in codes and "SCOPE_NOT_COVERED.footers" in codes


def test_changed_text_is_detected_I2_and_I4():
    def mutate(root):
        t = next(root.iter(w("t")))
        t.text = (t.text or "") + "!"
    src, bad = _tampered(simple_docx(["Alpha", "Beta"]), mutate)
    assert {"I2", "I4"} <= _failed_ids(src, bad)


def test_deleted_paragraph_detected_I1():
    def mutate(root):
        body = root.find(w("body"))
        body.remove(body.findall(w("p"))[0])
    src, bad = _tampered(simple_docx(["Alpha", "Beta"]), mutate)
    assert "I1" in _failed_ids(src, bad)


def test_reordered_paragraphs_detected():
    def mutate(root):
        body = root.find(w("body"))
        ps = body.findall(w("p"))
        body.remove(ps[0])
        body.insert(list(body).index(ps[1]) + 1, ps[0])
    src, bad = _tampered(simple_docx(["Alpha", "Beta"]), mutate)
    assert "I2" in _failed_ids(src, bad)


def test_removed_table_row_detected_I3():
    def mutate(root):
        tbl = root.find(f".//{w('tbl')}")
        tbl.remove(tbl.findall(w("tr"))[-1])
    src, bad = _tampered(rich_docx(), mutate)
    assert "I3" in _failed_ids(src, bad)


def test_formatting_an_untouchable_run_is_caught_S1():
    def mutate(root):
        for run in root.iter(w("r")):
            if run.find(w("sym")) is not None:
                run.find(w("rPr")).find(w("rFonts")).set(w("ascii"), "Calibri")
    src, bad = _tampered(rich_docx(), mutate)
    assert "S1" in _failed_ids(src, bad)


def test_touching_equation_run_is_caught():
    def mutate(root):
        for el in root.iter("{http://schemas.openxmlformats.org/officeDocument/2006/math}r"):
            el.find(w("rPr")).find(w("sz")).set(w("val"), "40")
    src, bad = _tampered(rich_docx(), mutate)
    assert "I4" in _failed_ids(src, bad)


def test_missing_formatting_is_caught_C1():
    def mutate(root):
        for sz in list(root.iter(w("sz"))):
            sz.set(w("val"), "22")
    src, bad = _tampered(simple_docx(["Alpha"]), mutate)
    assert "C1" in _failed_ids(src, bad)


def test_changed_media_part_caught_I5():
    src = DocxPackage.from_bytes(rich_docx())
    out = format_package(src, PROFILE).package
    media = next(n for n in out.order if n.startswith("word/media/"))
    bad = out.replace_parts({media: out.parts[media] + b"\x00"})
    assert "I5" in _failed_ids(src, bad)


def test_non_deterministic_output_caught_I7():
    src = DocxPackage.from_bytes(simple_docx(["Alpha"]))
    out = format_package(src, PROFILE).package
    rep = verify(src, out, PROFILE, output_bytes=out.to_bytes() + b"junk")
    assert "I7" in {c.id for c in rep.checks if not c.passed}


def test_failed_verification_returns_no_output(monkeypatch):
    from docx_engine import pipeline

    def broken_format(src, profile, role_map=None):
        res = fmt(src, profile, role_map)
        root = parse_content_parts(res.package)["word/document.xml"]
        next(root.iter(w("t"))).text = "CHANGED"
        res.package = res.package.replace_parts(
            {"word/document.xml": serialize_xml(root, res.package.parts["word/document.xml"])})
        return res

    monkeypatch.setattr(pipeline, "format_package", broken_format)
    res = pipeline.process_docx(simple_docx(["Alpha"]), PROFILE)
    assert res.report.status == STATUS_FAILED
    assert res.output is None  # fail closed


def test_tracked_changes_force_manual_review_but_content_checks_pass():
    res = process_docx(with_tracked_change(simple_docx(["Alpha"])), PROFILE)
    assert res.report.status == STATUS_REVIEW
    assert any(f.code == "TRACKED_CHANGES" and f.severity == "review" for f in res.report.findings)
    assert all(c.passed for c in res.report.checks)


def test_textboxes_outside_profile_scope_need_review():
    res = process_docx(with_textbox(simple_docx(["Alpha"])), PROFILE)
    assert res.report.status == STATUS_REVIEW
    assert any(f.code == "TEXT_BOXES" for f in res.report.findings)


def test_report_never_contains_document_text():
    marker = "CANARY-7f3a9c-do-not-leak"
    res = process_docx(simple_docx([marker, "other"]), PROFILE)
    assert marker not in repr(res.report.to_dict())
    assert marker not in repr(res.report)


def test_block_repr_hides_text():
    from docx_engine import extract_blocks
    src = DocxPackage.from_bytes(simple_docx(["CANARY-text-1234"]))
    blocks = extract_blocks(parse_content_parts(src))
    assert all("CANARY-text-1234" not in repr(b) for b in blocks)


def test_pretty_printed_source_does_not_cause_false_failures():
    """Whitespace-only differences between elements must not trip the verifier."""
    data = simple_docx(["Alpha", "Beta"])
    from tests.fixtures_synthetic.builders import mutate_part

    def pretty(root):
        etree.indent(root, space="  ")
    res = process_docx(mutate_part(data, "word/document.xml", pretty), PROFILE)
    assert res.report.status == STATUS_READY, [c.to_dict() for c in res.report.checks if not c.passed]


def test_images_and_equations_are_preserved_byte_for_byte_in_parts():
    """Formatting body text must not rewrite image binaries or math markup."""
    from docx_engine.inventory import structural_inventory

    source = DocxPackage.from_bytes(rich_docx())
    parsed_source = parse_content_parts(source)
    source_inventory = structural_inventory(source, parsed_source)
    result = process_docx(source.to_bytes(), PROFILE)
    assert result.report.status == STATUS_READY
    assert result.output is not None

    output = DocxPackage.from_bytes(result.output)
    parsed_output = parse_content_parts(output)
    output_inventory = structural_inventory(output, parsed_output)
    assert source_inventory["digests"]["equations"] == output_inventory["digests"]["equations"]
    source_media = {name: blob for name, blob in source.parts.items() if name.startswith("word/media/")}
    output_media = {name: blob for name, blob in output.parts.items() if name.startswith("word/media/")}
    assert source_media == output_media


def test_picture_and_equation_relationships_are_not_recreated_or_removed():
    """The drawing and relationship inventory must remain identical after formatting."""
    from docx_engine.inventory import structural_inventory

    source = DocxPackage.from_bytes(rich_docx())
    result = process_docx(source.to_bytes(), PROFILE)
    assert result.output is not None
    output = DocxPackage.from_bytes(result.output)
    before = structural_inventory(source, parse_content_parts(source))
    after = structural_inventory(output, parse_content_parts(output))
    assert before["counts"] == after["counts"]
    assert before["digests"]["relationships"] == after["digests"]["relationships"]
