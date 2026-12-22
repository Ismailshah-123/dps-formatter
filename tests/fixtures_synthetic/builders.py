"""Synthetic DOCX fixtures (no real exam content, no real student data).

Purpose: build documents with the constructs that are hard to preserve: tables, images,
headers/footers, hyperlinks, equations, RTL text, symbol runs, theme fonts, tracked
changes, text boxes, page/section breaks, meaningful whitespace.
Used by: tests/unit/*, tests/security/*.
"""
from __future__ import annotations

import io
import struct
import zipfile
import zlib
from collections.abc import Callable

from docx import Document
from docx.enum.text import WD_BREAK
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Emu, Pt
from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NSDECL = f'xmlns:w="{W}" xmlns:m="{M}" xmlns:r="{R}"'


def _frag(xml: str) -> etree._Element:
    return etree.fromstring(xml.replace("<w:", "<w:", 1).replace(">", f" {NSDECL}>", 1)
                            if NSDECL not in xml else xml)


def tiny_png() -> bytes:
    """A valid 2x2 PNG, built by hand (no Pillow needed)."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\xff\x00\x00\x00\xff\x00" for _ in range(2))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def rich_docx() -> bytes:
    """A synthetic paper exercising many constructs. All text is invented filler."""
    doc = Document()
    doc.add_heading("Synthetic Mock Paper", level=1)
    p = doc.add_paragraph()
    r = p.add_run("Section A  ")
    r.font.name = "Arial"
    r.font.size = Pt(11)
    r.bold = True
    r2 = p.add_run("Answer all questions.")
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(10)
    doc.add_paragraph("Q1. What is 2 + 2?  [2 marks]")
    doc.add_paragraph("   leading and trailing spaces   ").runs[0].font.size = Pt(9)
    doc.add_paragraph("")  # empty paragraph (meaningful layout)
    t = doc.add_table(rows=2, cols=2)
    t.cell(0, 0).text = "A"
    t.cell(0, 1).text = "B"
    t.cell(1, 0).text = "C"
    t.cell(1, 1).text = "D"
    doc.add_picture(io.BytesIO(tiny_png()))
    pb = doc.add_paragraph("before break")
    pb.add_run().add_break(WD_BREAK.PAGE)
    pb.add_run("after break")
    sec = doc.sections[0]
    sec.header.paragraphs[0].text = "Synthetic header"
    sec.footer.paragraphs[0].text = "Synthetic footer"
    # hyperlink (external)
    hp = doc.add_paragraph("See ")
    rid = doc.part.relate_to("https://example.invalid/never-fetched", RT.HYPERLINK, is_external=True)
    link = etree.fromstring(
        f'<w:hyperlink {NSDECL} r:id="{rid}"><w:r><w:t>this link</w:t></w:r></w:hyperlink>')
    hp._p.append(link)
    # equation
    ep = doc.add_paragraph("Equation: ")
    ep._p.append(etree.fromstring(
        f'<m:oMath {NSDECL}><m:r><w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/>'
        f'<w:sz w:val="26"/></w:rPr><m:t>x+1=2</m:t></m:r></m:oMath>'))
    # symbol run + theme font run + RTL run
    sp = doc.add_paragraph()
    sp._p.append(etree.fromstring(
        f'<w:r {NSDECL}><w:rPr><w:rFonts w:ascii="Wingdings"/></w:rPr><w:sym w:font="Wingdings" w:char="F0FC"/></w:r>'))
    sp._p.append(etree.fromstring(
        f'<w:r {NSDECL}><w:rPr><w:rFonts w:asciiTheme="minorHAnsi" w:hAnsiTheme="minorHAnsi"/></w:rPr>'
        f'<w:t xml:space="preserve"> themed </w:t></w:r>'))
    up = doc.add_paragraph()
    up._p.append(etree.fromstring(
        f'<w:r {NSDECL}><w:rPr><w:rFonts w:cs="Arial"/><w:szCs w:val="28"/><w:rtl/></w:rPr>'
        f'<w:t>\u0627\u0631\u062f\u0648 \u0633\u0648\u0627\u0644</w:t></w:r>'))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def simple_docx(paragraphs: list[str] | None = None) -> bytes:
    doc = Document()
    for text in paragraphs or ["Hello world", "Second paragraph"]:
        doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def mutate_part(data: bytes, part: str, fn: Callable[[etree._Element], None]) -> bytes:
    """Return a copy of ``data`` with ``fn`` applied to the parsed XML of ``part``."""
    zin = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            blob = zin.read(info.filename)
            if info.filename == part:
                root = etree.fromstring(blob)
                fn(root)
                blob = (b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                        + etree.tostring(root, encoding="UTF-8"))
            zout.writestr(info, blob)
    return out.getvalue()


def with_tracked_change(data: bytes) -> bytes:
    def fn(root: etree._Element) -> None:
        body = root.find(f"{{{W}}}body")
        p = etree.fromstring(
            f'<w:p {NSDECL}><w:ins w:id="1" w:author="x" w:date="2026-01-01T00:00:00Z">'
            f'<w:r><w:t>inserted</w:t></w:r></w:ins>'
            f'<w:del w:id="2" w:author="x" w:date="2026-01-01T00:00:00Z">'
            f'<w:r><w:delText>deleted</w:delText></w:r></w:del></w:p>')
        body.insert(0, p)
    return mutate_part(data, "word/document.xml", fn)


def with_textbox(data: bytes) -> bytes:
    def fn(root: etree._Element) -> None:
        body = root.find(f"{{{W}}}body")
        p = etree.fromstring(
            f'<w:p {NSDECL}><w:r><w:pict><w:txbxContent><w:p><w:r><w:t>boxed text</w:t></w:r></w:p>'
            f'</w:txbxContent></w:pict></w:r></w:p>')
        body.insert(0, p)
    return mutate_part(data, "word/document.xml", fn)


def add_zip_entry(data: bytes, name: str, blob: bytes) -> bytes:
    zin = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            zout.writestr(info, zin.read(info.filename))
        # ZipInfo() turns "\" into "/" on Windows; set the raw name afterwards so hostile
        # names such as "word\evil.xml" reach the validator on every OS.
        raw = zipfile.ZipInfo("placeholder")
        raw.filename = name
        raw.compress_type = zipfile.ZIP_DEFLATED
        zout.writestr(raw, blob)
    return out.getvalue()


def replace_zip_entry(data: bytes, name: str, fn: Callable[[bytes], bytes]) -> bytes:
    zin = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            blob = zin.read(info.filename)
            zout.writestr(info, fn(blob) if info.filename == name else blob)
    return out.getvalue()


def noisy_paper_docx(pages: int = 1, headers: bool = True) -> bytes:
    """Synthetic 'teacher draft' with drafting noise (all text invented filler).

    A4 page, different-first-page header, default header and footer, highlights,
    coloured text, run shading, ``w:line`` without ``w:lineRule``, and a second
    landscape section that restarts numbering. ``pages`` adds page breaks.

    ``headers=False`` leaves the paper without any header or footer part, so the header
    rule can still be exercised: a paper that already carries its own header/footer is
    preserved and held for review instead (finding A2).
    """
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Emu(11906 * 635), Emu(16838 * 635)
    if headers:
        sec.header.paragraphs[0].text = "Draft header text"
        sec.footer.paragraphs[0].text = "Prepared in simple language"
        sec.different_first_page_header_footer = True
        sec.first_page_header.paragraphs[0].text = "First page header"
    p = doc.add_paragraph("Q1. Name the invented colour of the sample sky.  [2]")
    p._p.append(etree.fromstring(
        f'<w:r {NSDECL}><w:rPr><w:color w:val="FF0000"/><w:highlight w:val="yellow"/>'
        f'<w:shd w:val="clear" w:fill="FFFF00"/></w:rPr><w:t xml:space="preserve"> (draft note)</w:t></w:r>'))
    sp = doc.add_paragraph("Q2. Spaced line for the invented answer.")
    sp._p.insert(0, etree.fromstring(
        f'<w:pPr {NSDECL}><w:spacing w:after="0" w:line="276"/></w:pPr>'))
    for i in range(pages - 1):
        doc.add_paragraph(f"Filler question {i + 3}.").add_run().add_break(WD_BREAK.PAGE)
    land = doc.add_section()
    land.orientation = 1  # landscape
    land.page_width, land.page_height = Emu(16838 * 635), Emu(11906 * 635)
    doc.add_paragraph("Q9. Landscape table section filler.")
    sect = land._sectPr
    sect.append(etree.fromstring(f'<w:pgNumType {NSDECL} w:start="1"/>'))
    doc.add_paragraph("End of synthetic paper.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def science_paper_docx() -> bytes:
    """Synthetic maths/science paper: Word equations (fraction, matrix, root, subscript,
    superscript) at 16 pt, chemical formulae and units with real sub/superscripts, and a
    typed label (vitamin-style "B12") that must NOT be turned into a subscript."""
    doc = Document()
    doc.add_paragraph("Q1. Simplify the invented expression.  [2]")
    rpr = '<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/><w:sz w:val="32"/></w:rPr>'

    def mr(t: str) -> str:
        return f'<m:r>{rpr}<m:t>{t}</m:t></m:r>'
    eq = doc.add_paragraph()
    eq._p.append(etree.fromstring(
        f'<m:oMath {NSDECL}><m:f><m:fPr><m:ctrlPr>{rpr}</m:ctrlPr></m:fPr><m:num>{mr("3x")}</m:num>'
        f'<m:den>{mr("4")}</m:den></m:f>{mr("+")}<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/>'
        f'<m:e>{mr("9")}</m:e></m:rad>{mr("+")}<m:sSub><m:e>{mr("x")}</m:e><m:sub>{mr("1")}</m:sub></m:sSub>'
        f'{mr("+")}<m:sSup><m:e>{mr("y")}</m:e><m:sup>{mr("2")}</m:sup></m:sSup></m:oMath>'))
    mx = doc.add_paragraph()
    mx._p.append(etree.fromstring(
        f'<m:oMath {NSDECL}><m:d><m:e><m:m><m:mr><m:e>{mr("1")}</m:e><m:e>{mr("2")}</m:e></m:mr>'
        f'<m:mr><m:e>{mr("3")}</m:e><m:e><m:r><m:t>4</m:t></m:r></m:e></m:mr></m:m></m:e></m:d></m:oMath>'))
    chem = doc.add_paragraph("Q2. The invented reaction: H")
    for text, va in (("2", "subscript"), ("SO", None), ("4", "subscript"), (" in 100 cm", None),
                     ("3", "superscript"), (" of solution; vitamin B12 is a label.", None)):
        run = chem.add_run(text)
        if va:
            run._r.get_or_add_rPr().append(etree.fromstring(f'<w:vertAlign {NSDECL} w:val="{va}"/>'))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def marks_paper_docx() -> bytes:
    """Synthetic paper with marks typed in the usual messy ways (invented text)."""
    doc = Document()
    doc.add_paragraph("Q1. Explain the invented process in one line.          [2]")   # spaces
    doc.add_paragraph("(a) Name the imaginary gas.\t\t\t\t[1.5]")                     # many tabs
    p = doc.add_paragraph()
    p.add_run("(b) State the made-up law ")
    p.add_run("in bold").bold = True
    p.add_run("   ")
    p.add_run("( 4 marks )")                                                          # own run
    doc.add_paragraph("Evaluate f(2)")                                                 # not marks
    doc.add_paragraph("[3]")                                                           # marks only
    doc.add_paragraph("Total [Total: 10]")                                             # not a mark token
    r = doc.add_paragraph("Answer ............ [2]")
    r.alignment = 2                                                                    # right: untouched
    p2 = doc.add_paragraph("(c) Give a fictional reason.\t[1]")
    p2.paragraph_format.tab_stops.add_tab_stop(Emu(9360 * 635), 2)                    # old right stop
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
