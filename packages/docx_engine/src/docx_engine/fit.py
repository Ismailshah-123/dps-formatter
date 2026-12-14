"""Wide tables and pictures fit the text width (built 2026-12-14).

Owner papers were written on narrower margins or Letter/A4 paper; on Legal with 1134-twip side
margins (text width 9972 twips = 6.93 in) some tables and pictures stuck out into the margin
(milestone 3: 99 papers with a wide table, 6 with a wide picture).
Tables (top-level body tables): when the grid (sum of ``w:gridCol``) or a ``dxa`` table width,
plus a positive indent, is wider than the text width, every width in twips inside the table
(``gridCol``, ``tblW``, ``tcW``, ``wBefore``/``wAfter`` of type dxa, nested tables included) and
every inline picture inside it is multiplied by the same factor, so columns keep their
proportions. Percent/auto widths, cell margins, row heights and all text stay as they are.
Pictures (inline ``pic:pic`` drawings in body paragraphs outside tables and text boxes): when
wider than the text width minus the paragraph's left indent, width and height are scaled by
the same factor (aspect ratio kept). Floating (anchored) pictures, charts, shapes and groups
are not resized; they stay flagged (IMAGE_WIDER_THAN_TEXT) for a person to check.
Inputs/outputs: lxml ``w:document`` root + per-paragraph text widths -> plan / in-place edit.
Verification (verify_layout): the comparison views drop exactly the scaled width attributes of
planned tables and pictures; L13 recomputes every expected value from the source and the factor.
Used by: layout (apply + remaining findings), verify_layout (views + L13).
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from lxml import etree

from .ooxml import w

WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
EMU_PER_TWIP = 635
TOLERANCE = 15  # twips; Word rounding
MIN_WIDTH = 1440
_DXA_WIDTHS = ("tblW", "tcW", "wBefore", "wAfter")


@dataclass(frozen=True)
class TablePlan:
    index: int        # body-children index
    factor: float


@dataclass(frozen=True)
class PicturePlan:
    index: int        # body-children index of the paragraph
    ordinal: int      # n-th inline picture inside that paragraph
    factor: float


def _int(el: etree._Element | None, attr: str) -> int | None:
    if el is None:
        return None
    try:
        return int(el.get(attr) or "")
    except ValueError:
        return None


def _children(doc: etree._Element) -> list[etree._Element]:
    body = doc.find(w("body"))
    return [] if body is None else [c for c in body if isinstance(c.tag, str)]


def table_width(tbl: etree._Element) -> tuple[int, int]:
    """(width, positive indent) of a table in twips."""
    grid = sum(_int(g, w("w")) or 0 for g in tbl.findall(f"{w('tblGrid')}/{w('gridCol')}"))
    tw_el = tbl.find(f"{w('tblPr')}/{w('tblW')}")
    dxa = _int(tw_el, w("w")) if tw_el is not None and tw_el.get(w("type")) == "dxa" else 0
    ind_el = tbl.find(f"{w('tblPr')}/{w('tblInd')}")
    ind = _int(ind_el, w("w")) if ind_el is not None and ind_el.get(w("type")) in (None, "dxa") else 0
    return max(grid, dxa or 0), max(0, ind or 0)


def inline_pictures(el: etree._Element) -> list[etree._Element]:
    """``wp:inline`` elements that hold a picture (not charts, shapes or groups)."""
    return [i for i in el.iter(f"{{{WP}}}inline") if i.find(f".//{{{PIC}}}pic") is not None]


def _left_indent(p: etree._Element) -> int:
    ind = p.find(f"{w('pPr')}/{w('ind')}")
    val = _int(ind, w("left")) if ind is not None else None
    if val is None and ind is not None:
        val = _int(ind, w("start"))
    return max(0, val or 0)


def plan(doc: etree._Element, width_of: Callable[[int], int]) -> tuple[list[TablePlan], list[PicturePlan]]:
    """What to scale, from structure only. ``width_of(i)``: text width (twips) of the section
    holding body child ``i`` (the formatter reads its own document, the verifier the output's)."""
    tables: list[TablePlan] = []
    pictures: list[PicturePlan] = []
    for i, child in enumerate(_children(doc)):
        if child.tag == w("tbl"):
            avail = width_of(i)
            width, ind = table_width(child)
            room = avail - ind
            if width and width + ind > avail + TOLERANCE and room >= MIN_WIDTH:
                tables.append(TablePlan(i, room / width))
        elif child.tag == w("p"):
            if child.find(f".//{w('txbxContent')}") is not None:
                continue
            room = width_of(i) - _left_indent(child)
            for n, inline in enumerate(inline_pictures(child)):
                ext = inline.find(f"{{{WP}}}extent")
                cx = _int(ext, "cx") or 0
                if cx > room * EMU_PER_TWIP + TOLERANCE * EMU_PER_TWIP and room >= MIN_WIDTH:
                    pictures.append(PicturePlan(i, n, room * EMU_PER_TWIP / cx))
    return tables, pictures


def scaled(value: int, factor: float) -> int:
    return int(value * factor)


def _scale_inline(inline: etree._Element, factor: float) -> None:
    ext = inline.find(f"{{{WP}}}extent")
    for el in [ext] + [x for x in inline.iter(f"{{{A}}}ext") if x.getparent() is not None
                       and x.getparent().tag == f"{{{A}}}xfrm"
                       and x.getparent().getparent() is not None
                       and x.getparent().getparent().tag == f"{{{PIC}}}spPr"]:
        if el is None:
            continue
        for attr in ("cx", "cy"):
            v = _int(el, attr)
            if v is not None:
                el.set(attr, str(scaled(v, factor)))


def scale_table(tbl: etree._Element, factor: float) -> None:
    for g in tbl.iter(w("gridCol")):
        v = _int(g, w("w"))
        if v is not None:
            g.set(w("w"), str(scaled(v, factor)))
    for name in _DXA_WIDTHS:
        for el in tbl.iter(w(name)):
            v = _int(el, w("w"))
            if v is not None and el.get(w("type")) == "dxa":
                el.set(w("w"), str(scaled(v, factor)))
    for inline in inline_pictures(tbl):
        _scale_inline(inline, factor)


def apply(doc: etree._Element, width_of: Callable[[int], int]) -> tuple[int, int]:
    """Scale every planned table and picture in place. Returns (tables, pictures)."""
    kids = _children(doc)
    tables, pictures = plan(doc, width_of)
    for t in tables:
        scale_table(kids[t.index], t.factor)
    for pp in pictures:
        _scale_inline(inline_pictures(kids[pp.index])[pp.ordinal], pp.factor)
    return len(tables), len(pictures)


# ------------------------------------------------------------------ verifier helpers
def width_attrs(el: etree._Element) -> list[tuple[etree._Element, str]]:
    """Every (element, attribute) the fit rule may scale inside a table or picture."""
    out: list[tuple[etree._Element, str]] = []
    if el.tag == w("tbl"):
        out += [(g, w("w")) for g in el.iter(w("gridCol"))]
        out += [(x, w("w")) for name in _DXA_WIDTHS for x in el.iter(w(name)) if x.get(w("type")) == "dxa"]
        for inline in inline_pictures(el):
            out += width_attrs(inline)
        return out
    ext = el.find(f"{{{WP}}}extent")
    if ext is not None:
        out += [(ext, "cx"), (ext, "cy")]
    for x in el.iter(f"{{{A}}}ext"):
        par = x.getparent()
        if par is not None and par.tag == f"{{{A}}}xfrm" and par.getparent() is not None \
                and par.getparent().tag == f"{{{PIC}}}spPr":
            out += [(x, "cx"), (x, "cy")]
    return out


def check_scaled(src: etree._Element, out: etree._Element, factor: float) -> bool:
    """L13: every scalable value of ``out`` equals the source value times ``factor``."""
    a, b = width_attrs(src), width_attrs(out)
    if len(a) != len(b):
        return False
    for (ea, attr), (eb, attr_b) in zip(a, b, strict=True):
        if attr != attr_b:
            return False
        va, vb = _int(ea, attr), _int(eb, attr_b)
        if va is None or vb is None or vb != scaled(va, factor):
            return False
    return True


def strip_widths(el: etree._Element) -> None:
    """Verifier view: drop the values the fit rule may change."""
    for node, attr in width_attrs(el):
        node.attrib.pop(attr, None)
