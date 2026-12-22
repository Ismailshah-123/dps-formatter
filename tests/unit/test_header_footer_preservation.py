"""Header and footer preservation (Phase 4, audit finding A2).

The Phase 1 audit built a paper whose header and footer carried "Use a black pen only", a
logo and "Answer ALL questions". The formatter replaced them with the standard header, the
paper came back ``ready``, and the only trace was an ``info`` note.

Owner decision (master instruction 18.3): preserve the paper's own headers and footers, and
never replace instructions or a logo with a standard DPS header. So the header rule now
steps aside when the paper already has content there, and the paper is held for a person to
decide. Nothing is destroyed and nothing is silently replaced.

Synthetic documents only.
"""
from __future__ import annotations

import io

from docx import Document
from docx_engine import (
    STATUS_READY,
    DocxPackage,
    LayoutMeta,
    content_guard,
    process_docx,
)
from docx_engine.templates import template_profile
from lxml import etree

from tests.fixtures_synthetic.builders import noisy_paper_docx

META = LayoutMeta(title="Synthetic Mid-Year 2026-27 Class IX")
TEMPLATE = "dps_senior_v1"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _paper_with_header() -> bytes:
    """A paper whose header and footer carry real instructions, as a teacher's would."""
    doc = Document()
    sec = doc.sections[0]
    sec.header.paragraphs[0].text = "Use a black pen only"
    sec.footer.paragraphs[0].text = "Answer ALL questions"
    doc.add_paragraph("Q1. Explain the invented process.\t[2]")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_paper_keeping_its_own_header_is_not_ready() -> None:
    """A2: it must never come back ready with the header quietly gone."""
    res = process_docx(_paper_with_header(), template_profile(TEMPLATE), meta=META)
    assert res.report.status != STATUS_READY
    assert any(f.code == "SOURCE_HEADER_HAS_CONTENT" and f.severity == "review"
               for f in res.report.findings), [f.to_dict() for f in res.report.findings]


def test_header_and_footer_survive_byte_for_byte() -> None:
    """The point of A2: the teacher's own header and footer are still there, unchanged."""
    data = _paper_with_header()
    res = process_docx(data, template_profile(TEMPLATE), meta=META)
    assert res.output is not None, "a held paper should still produce a reviewable output"
    src, out = DocxPackage.from_bytes(data), DocxPackage.from_bytes(res.output)
    names = content_guard.hf_names(src.parts)
    assert names, "fixture should have header/footer parts"
    for name in names:
        assert name in out.parts, f"{name} was dropped"
        assert out.parts[name] == src.parts[name], f"{name} was modified"


def test_i10_passes_when_nothing_is_lost() -> None:
    res = process_docx(noisy_paper_docx(), template_profile(TEMPLATE), meta=META)
    by_id = {c.id: c for c in res.report.checks}
    assert by_id["I10"].passed, by_id["I10"].detail


def test_i10_catches_lost_header_text() -> None:
    """The guard, not the finding, is the safety net: it must notice text going missing."""
    def doc(text: str):
        return etree.fromstring(
            f'<w:hdr xmlns:w="{W}"><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:hdr>')

    src = {"word/header1.xml": doc("Use a black pen only")}
    ok, detail = content_guard.header_footer_preserved(src, {"word/header1.xml": doc("Page 1 of 4")})
    assert not ok
    assert "black pen" not in detail, "report leaked exam text"


def test_i10_allows_the_standard_header_to_be_added() -> None:
    """Adding "Page N of M" alongside the original text is allowed; dropping it is not."""
    def hdr(text: str):
        return etree.fromstring(
            f'<w:hdr xmlns:w="{W}"><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:hdr>')

    src = {"word/header1.xml": hdr("Use a black pen only")}
    out = {"word/header1.xml": hdr("Use a black pen only Page 1 of 4")}
    assert content_guard.header_footer_preserved(src, out)[0]


def test_a_logo_counts_as_content_even_with_no_text() -> None:
    """A school emblem carries no words, but losing it still changes the paper."""
    empty = etree.fromstring(f'<w:hdr xmlns:w="{W}"><w:p/></w:hdr>')
    with_logo = etree.fromstring(
        f'<w:hdr xmlns:w="{W}"><w:p><w:r><w:drawing/></w:r></w:p></w:hdr>')
    assert not content_guard.carries_content(empty)
    assert content_guard.carries_content(with_logo)
