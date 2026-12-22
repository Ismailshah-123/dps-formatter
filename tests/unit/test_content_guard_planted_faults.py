"""Planted-fault regression tests for the independent content guard (audit finding A1).

The Phase 1 audit showed that the verifier could be fooled by a fault inside a module it
SHARES with the formatter: the answer-line planner mistook a normal sentence for a typed
answer line, the formatter deleted the sentence, the verifier excluded the very same
paragraph from the comparison, every check passed and the status was ``ready``.

These tests make that scenario permanent and reproducible. They plant the fault, prove it
really does destroy exam text, and require the guard to catch it. Synthetic text only.
"""
from __future__ import annotations

import ast
import io
import zipfile
from pathlib import Path

from docx import Document
from docx_engine import STATUS_READY, LayoutMeta, content_guard, process_docx
from docx_engine import answer_lines as answer_mod
from docx_engine.templates import template_profile

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
META = LayoutMeta(title="Synthetic Mid-Year 2026-27 Class IX")
TEMPLATE = "dps_senior_v1"

#: The sentence the planted fault destroys. Invented text, no real exam content.
VICTIM = "Candidates must show all working to gain full credit."


def _text(el) -> str:
    return "".join(t.text or "" for t in el.iter(f"{{{W}}}t"))


def _paper() -> bytes:
    """Question with marks, two typed answer lines, then a real sentence directly after."""
    doc = Document()
    doc.add_paragraph("Q1. Explain the invented process.\t[2]")
    doc.add_paragraph("." * 60)
    doc.add_paragraph("." * 60)
    doc.add_paragraph(VICTIM)
    doc.add_paragraph("Q2. Name the imaginary gas.\t[1]")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _plant_fault(monkeypatch) -> None:
    """Make the answer-line planner treat VICTIM as a typed answer line.

    This is the Phase 1 fault. Both the formatter and the verifier call this function, so
    both make the same wrong decision -- which is precisely why a guard that shares no code
    with the formatter is required.
    """
    real = answer_mod.is_line_paragraph

    def faulty(p) -> bool:
        return True if _text(p).strip() == VICTIM else real(p)

    monkeypatch.setattr(answer_mod, "is_line_paragraph", faulty)


# --------------------------------------------------------------- control (no fault)
def test_clean_paper_passes_the_guard() -> None:
    """Redrawing answer lines is an approved change and must NOT trip I8 or I9."""
    res = process_docx(_paper(), template_profile(TEMPLATE), meta=META)
    by_id = {c.id: c for c in res.report.checks}
    assert by_id["I8"].passed, by_id["I8"].detail
    assert by_id["I9"].passed, by_id["I9"].detail


# --------------------------------------------------------------- the planted fault
def test_planted_answer_line_fault_destroys_text_and_was_once_called_ready(monkeypatch) -> None:
    """Pin finding A1 itself: with the guard off, a paper that lost a sentence is ``ready``.

    The guard is disabled here on purpose. It proves two things at once -- that the planted
    fault really destroys exam text (so the test below is not vacuous), and that the guard
    is the thing catching it rather than some unrelated check.
    """
    _plant_fault(monkeypatch)
    monkeypatch.setattr(content_guard, "text_preserved", lambda *a: (True, ""))
    monkeypatch.setattr(content_guard, "exclusions_safe", lambda *a: (True, ""))
    res = process_docx(_paper(), template_profile(TEMPLATE), meta=META)

    assert res.output is not None, "expected an output while the guard is disabled"
    with zipfile.ZipFile(io.BytesIO(res.output)) as z:
        body = z.read("word/document.xml").decode("utf-8", "replace")
    assert VICTIM[:20] not in body, "planted fault did not delete the sentence; test is vacuous"

    # This is exactly what the Phase 1 audit reported, and why the guard exists.
    assert res.report.status == STATUS_READY
    assert all(c.passed for c in res.report.checks)


def test_planted_answer_line_fault_is_caught(monkeypatch) -> None:
    """A1: the sentence is deleted, so the paper must not come back ready."""
    _plant_fault(monkeypatch)
    res = process_docx(_paper(), template_profile(TEMPLATE), meta=META)
    failed = {c.id for c in res.report.checks if not c.passed}
    assert "I9" in failed, "the guard allowed exam text to be excluded from the comparison"
    assert "I8" in failed, "the guard did not notice the deleted sentence"
    assert res.report.status != STATUS_READY, "a paper that lost a sentence was marked ready"


# --------------------------------------------------------------- guard unit behaviour
def test_text_preserved_detects_a_deleted_sentence() -> None:
    from lxml import etree
    src = etree.fromstring(
        f'<w:document xmlns:w="{W}"><w:body>'
        f'<w:p><w:r><w:t>Alpha</w:t></w:r></w:p>'
        f'<w:p><w:r><w:t>Beta</w:t></w:r></w:p></w:body></w:document>')
    out = etree.fromstring(
        f'<w:document xmlns:w="{W}"><w:body>'
        f'<w:p><w:r><w:t>Alpha</w:t></w:r></w:p></w:body></w:document>')
    ok, detail = content_guard.text_preserved(src, out)
    assert not ok
    assert "Beta" not in detail, "report leaked exam text"


def test_filler_characters_may_change_freely() -> None:
    from lxml import etree

    def doc(line: str):
        return etree.fromstring(
            f'<w:document xmlns:w="{W}"><w:body>'
            f'<w:p><w:r><w:t>Q1 [2]</w:t></w:r></w:p>'
            f'<w:p><w:r><w:t>{line}</w:t></w:r></w:p></w:body></w:document>')

    ok, _ = content_guard.text_preserved(doc("." * 80), doc("." * 20))
    assert ok, "redrawn dotted answer lines must not count as changed content"


def test_exclusions_safe_rejects_a_span_holding_words() -> None:
    from lxml import etree
    src = etree.fromstring(
        f'<w:document xmlns:w="{W}"><w:body>'
        f'<w:p><w:r><w:t>Q1 [2]</w:t></w:r></w:p>'
        f'<w:p><w:r><w:t>............</w:t></w:r></w:p>'
        f'<w:p><w:r><w:t>{VICTIM}</w:t></w:r></w:p></w:body></w:document>')
    assert content_guard.exclusions_safe(src, [(1, 2)])[0], "filler-only span must be allowed"
    ok, detail = content_guard.exclusions_safe(src, [(1, 3)])
    assert not ok
    assert "2" in detail and VICTIM not in detail, "report leaked exam text"


# --------------------------------------------------------------- architectural guard
def test_content_guard_imports_no_formatter_module() -> None:
    """The whole point of A1: if this module is ever re-coupled, the hole re-opens."""
    banned = {"answer_lines", "marks", "mcq", "fit", "keep", "layout", "formatter", "profile",
              "verify_layout"}
    tree = ast.parse(Path(content_guard.__file__).read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            found.add((node.module or "").lstrip("."))
    assert not (found & banned), f"content_guard must stay independent; found {found & banned}"
