"""Printed-height estimates for paragraphs (used to measure empty space; never to edit).

``style_resolver(styles)`` returns ``height(p)`` in twips: line height (font size x line
spacing; exact/at-least spacing honoured) plus space before and after. Each value is taken from
the paragraph, then its style chain (``basedOn``), then the document defaults, then Word's
built-in defaults. ``section_text_height(doc)`` is the text height of the last (body) section.
These are estimates (no font metrics, no page breaks); callers use generous thresholds.
Used by: gaps.
"""
from __future__ import annotations

from collections.abc import Callable

from lxml import etree

from .ooxml import w

LINE_FACTOR = 1.22  # Calibri/Times line height per em (ascent + descent), close enough


def _int(el: etree._Element | None, attr: str) -> int | None:
    if el is None:
        return None
    try:
        return int(el.get(w(attr)) or "")
    except ValueError:
        return None


def style_resolver(styles: etree._Element | None) -> Callable[[etree._Element], float]:
    by_id: dict[str, etree._Element] = {}
    default_para: str | None = None
    doc_ppr = doc_rpr = None
    if styles is not None:
        for s in styles.iter(w("style")):
            sid = s.get(w("styleId"))
            if sid:
                by_id[sid] = s
            if s.get(w("type")) == "paragraph" and s.get(w("default")) in ("1", "true"):
                default_para = sid
        doc_ppr = styles.find(f"{w('docDefaults')}/{w('pPrDefault')}/{w('pPr')}")
        doc_rpr = styles.find(f"{w('docDefaults')}/{w('rPrDefault')}/{w('rPr')}")

    def chain(p: etree._Element) -> list[etree._Element]:
        ps = p.find(f"{w('pPr')}/{w('pStyle')}")
        sid = ps.get(w("val")) if ps is not None else default_para
        out: list[etree._Element] = []
        seen: set[str] = set()
        while sid and sid in by_id and sid not in seen:
            seen.add(sid)
            out.append(by_id[sid])
            based = by_id[sid].find(w("basedOn"))
            sid = based.get(w("val")) if based is not None else None
        return out

    def height(p: etree._Element) -> float:
        # size (half-points): paragraph mark, style chain, defaults
        size = _int(p.find(f"{w('pPr')}/{w('rPr')}/{w('sz')}"), "val")
        if size is None:
            for s in chain(p):
                size = _int(s.find(f"{w('rPr')}/{w('sz')}"), "val")
                if size is not None:
                    break
        if size is None:
            size = _int(doc_rpr.find(w("sz")) if doc_rpr is not None else None, "val") or 22
        vals: dict[str, str | None] = {}
        for attr in ("before", "after", "line", "lineRule"):
            v = None
            for sp in [p.find(f"{w('pPr')}/{w('spacing')}")] + [s.find(f"{w('pPr')}/{w('spacing')}") for s in chain(p)] \
                    + [doc_ppr.find(w("spacing")) if doc_ppr is not None else None]:
                if sp is not None and sp.get(w(attr)) is not None:
                    v = sp.get(w(attr))
                    break
            vals[attr] = v

        def num(key: str, default: int) -> int:
            raw = vals[key]
            try:
                return int(raw) if raw is not None else default
            except ValueError:
                return default
        natural = size / 2 * LINE_FACTOR * 20  # twips
        line, rule = num("line", 240), (vals["lineRule"] or "auto")
        if rule == "exact":
            lh = float(line)
        elif rule == "atLeast":
            lh = max(float(line), natural)
        else:
            lh = natural * line / 240
        return lh + num("before", 0) + num("after", 0)

    return height


def section_text_height(doc: etree._Element) -> int:
    """Page height minus top and bottom margins of the body's last section (twips)."""
    body = doc.find(w("body"))
    sect = body.find(w("sectPr")) if body is not None else None
    if sect is None:
        return 20160 - 1440 - 1440
    h = _int(sect.find(w("pgSz")), "h") or 15840
    top = abs(_int(sect.find(w("pgMar")), "top") or 1440)
    bottom = abs(_int(sect.find(w("pgMar")), "bottom") or 1440)
    return max(1440, h - top - bottom)
