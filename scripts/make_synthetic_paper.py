"""Write a synthetic exam paper (.docx) for browser and render checks. All text is invented.

Purpose: one realistic-looking test paper that exercises every formatting rule: questions with
marks, typed (dots/underscores) and underlined-tab answer lines, working space, MCQs with
options on one line and one option per paragraph, a table and a picture wider than the Legal
text width, an Urdu (right-to-left) question, a Word equation, and (with --blank-page) a page
of empty lines before Q1. Letter paper, 0.5 in margins and Times New Roman 11 pt, so every
rule has something to change.
Usage: python scripts/make_synthetic_paper.py OUT.docx [--blank-page]
Never put real exam papers in the repository; use this file for demos and tests.
"""
from __future__ import annotations

import argparse
import io
import struct
import zlib

from docx import Document
from docx.enum.text import WD_UNDERLINE
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt, Twips


def _png(width: int = 40, height: int = 20) -> bytes:
    """A small solid PNG built by hand (no Pillow)."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\x30\x60\xa0" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def build(blank_page: bool = False, headers: bool = True) -> bytes:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Twips(12240), Twips(15840)  # Letter
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Inches(0.5))
    if headers:
        # A paper that already carries its own header is now preserved and held for
        # review (finding A2); headers=False exercises the header rule itself.
        sec.header.paragraphs[0].text = "Old synthetic header to be replaced"
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(11)

    def para(text: str = "", underline_tabs: int = 0):
        p = doc.add_paragraph()
        if text:
            p.add_run(text)
        if underline_tabs:
            r = p.add_run("\t" * underline_tabs)
            r.underline = WD_UNDERLINE.SINGLE
        return p

    para("Synthetic Science Paper (invented content for testing)")
    para("Answer all questions. Write in the spaces provided.")
    if blank_page:
        for _ in range(48):
            para()
    para("Q1. Name the invented gas that the made-up plant releases.     [1]")
    para("_" * 90)
    para("_" * 90)
    para("Q2. Explain why the fictional river changes colour in summer.   [3]")
    para("." * 120)
    para("." * 120)
    para("")
    para("Q3. (a) Describe the imaginary experiment in two steps.\t\t[2]")
    para(underline_tabs=40)
    para("(b) Calculate the made-up ratio. Show your working.\t\t[2]")
    for _ in range(4):
        para()
    para("Answer ........................................ [2]")
    para("Q4. Which invented metal floats on the fictional lake?")
    para("A. Zorium\tB. Plumbite\tC. Ferrovane\tD. Aquasteel")
    para("Q5. Which made-up planet is closest to the invented star?")
    for opt in ("(a) Velora", "(b) Quintar", "(c) Myrrh", "(d) Selvane"):
        para(opt)
    para("Q6. Complete the invented table.   [2]")
    table = doc.add_table(rows=2, cols=4)
    table.style = "Table Grid"
    for i, txt in enumerate(("Sample", "Mass", "Volume", "Density")):
        table.cell(0, i).text = txt
    tbl = table._tbl
    grid = tbl.find(f"{{{tbl.nsmap['w']}}}tblGrid")
    for col in grid:
        col.set(f"{{{tbl.nsmap['w']}}}w", "2800")  # 11200 twips > Legal text width 9972
    w_ns = f"{{{tbl.nsmap['w']}}}"
    tblw = tbl.tblPr.find(f"{w_ns}tblW")
    if tblw is None:
        tblw = parse_xml(f'<w:tblW {nsdecls("w")}/>')
        tbl.tblPr.append(tblw)
    tblw.set(f"{w_ns}w", "11200")
    tblw.set(f"{w_ns}type", "dxa")
    for row in tbl.tr_lst:
        for tc in row.tc_lst:
            tcpr = tc.get_or_add_tcPr()
            tcw = tcpr.find(f"{w_ns}tcW")  # python-docx may already have written one
            if tcw is None:
                tcw = parse_xml(f'<w:tcW {nsdecls("w")}/>')
                tcpr.insert(0, tcw)
            tcw.set(f"{w_ns}w", "2800")
            tcw.set(f"{w_ns}type", "dxa")
    para("Q7. Study the invented diagram.")
    doc.add_picture(io.BytesIO(_png()), width=Inches(7.5))  # wider than 6.925 in
    para("Q8. The made-up formula is shown below.")
    eq = para("Equation: ")
    eq._p.append(parse_xml(
        f'<m:oMath {nsdecls("m", "w")}><m:r><w:rPr><w:rFonts w:ascii="Cambria Math" '
        f'w:hAnsi="Cambria Math"/></w:rPr><m:t>x+1=2</m:t></m:r></m:oMath>'))
    urdu = doc.add_paragraph()
    urdu.paragraph_format.alignment = 2
    urdu._p.get_or_add_pPr().append(parse_xml(f'<w:bidi {nsdecls("w")}/>'))
    run = urdu.add_run("سوال ۹: فرضی دریا کا نام لکھیں۔")  # noqa: RUF001 (Urdu sample text)
    run._r.get_or_add_rPr().append(parse_xml(f'<w:rtl {nsdecls("w")}/>'))
    para("End of synthetic paper")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--blank-page", action="store_true")
    a = ap.parse_args()
    with open(a.out, "wb") as fh:
        fh.write(build(a.blank_page))
    print(a.out)
