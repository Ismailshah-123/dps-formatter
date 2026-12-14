"""Formatting survey: describe how a sample paper is ACTUALLY formatted.

Purpose: turn a sample ``.docx`` into facts (page setup, effective fonts/sizes by character
count, alignment, spacing, styles in use, structure counts) so a centre's real formatting
rules can be confirmed from evidence instead of guessed. Read-only; never modifies a file.
Inputs/outputs: ``DocxPackage`` -> JSON-serialisable ``dict``.
Security: content-free by default (counts and formatting only). ``include_text`` adds a short
preview per block for LOCAL analysis only and must never be used in server logs.
Limits: effective values follow direct formatting -> character style -> paragraph style
chain -> document defaults. Table styles, conditional formatting and numbering-level fonts
are not resolved; the survey says so in ``notes``.
Used by: CLI (``python -m docx_engine inspect``), profile learning (Tier B).
"""
from __future__ import annotations

from collections import Counter
from typing import Any

from lxml import etree

from .blocks import extract_blocks, iter_runs, parse_content_parts, run_text
from .ooxml import local, w
from .package import DocxPackage
from .xmlutil import parse_xml

TWIPS_PER_PT = 20.0
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


class _Styles:
    """Minimal style resolver over word/styles.xml and the theme."""

    def __init__(self, pkg: DocxPackage) -> None:
        self.by_id: dict[str, etree._Element] = {}
        self.defaults_rpr: etree._Element | None = None
        self.defaults_ppr: etree._Element | None = None
        if "word/styles.xml" in pkg.parts:
            root = parse_xml(pkg.parts["word/styles.xml"], "word/styles.xml")
            for st in root.iter(w("style")):
                sid = st.get(w("styleId"))
                if sid:
                    self.by_id[sid] = st
            self.defaults_rpr = root.find(f"{w('docDefaults')}/{w('rPrDefault')}/{w('rPr')}")
            self.defaults_ppr = root.find(f"{w('docDefaults')}/{w('pPrDefault')}/{w('pPr')}")
        self.theme = {"major": None, "minor": None}
        for name in pkg.order:
            if name.startswith("word/theme/") and name.endswith(".xml"):
                troot = parse_xml(pkg.parts[name], name)
                for key in ("major", "minor"):
                    el = troot.find(f".//{{{A_NS}}}{key}Font/{{{A_NS}}}latin")
                    if el is not None:
                        self.theme[key] = el.get("typeface")
                break

    def chain(self, style_id: str | None) -> list[etree._Element]:
        out: list[etree._Element] = []
        seen: set[str] = set()
        while style_id and style_id in self.by_id and style_id not in seen and len(out) < 20:
            seen.add(style_id)
            st = self.by_id[style_id]
            out.append(st)
            based = st.find(w("basedOn"))
            style_id = based.get(w("val")) if based is not None else None
        return out

    def name(self, style_id: str | None) -> str:
        st = self.by_id.get(style_id or "")
        nm = st.find(w("name")) if st is not None else None
        return nm.get(w("val")) if nm is not None else (style_id or "(default)")

    def _theme_font(self, token: str) -> str | None:
        return self.theme["major" if token.startswith("major") else "minor"]

    def font_of(self, rprs: list[etree._Element | None]) -> str | None:
        for rpr in rprs:
            rf = rpr.find(w("rFonts")) if rpr is not None else None
            if rf is None:
                continue
            if rf.get(w("ascii")):
                return rf.get(w("ascii"))
            theme = rf.get(w("asciiTheme"))
            if theme:
                return self._theme_font(theme)
        return None

    def size_of(self, rprs: list[etree._Element | None]) -> float | None:
        for rpr in rprs:
            sz = rpr.find(w("sz")) if rpr is not None else None
            if sz is not None and sz.get(w("val")):
                return int(sz.get(w("val"))) / 2
        return None

    def flag_of(self, rprs: list[etree._Element | None], tag: str) -> bool:
        for rpr in rprs:
            el = rpr.find(w(tag)) if rpr is not None else None
            if el is not None:
                return (el.get(w("val")) or "1").lower() not in ("0", "false", "off")
        return False


def _pg(el: etree._Element | None, attr: str) -> int | None:
    v = el.get(w(attr)) if el is not None else None
    return int(v) if v and v.lstrip("-").isdigit() else None


def _cm(twips: int | None) -> float | None:
    return None if twips is None else round(twips / 1440 * 2.54, 2)


def survey(pkg: DocxPackage, include_text: bool = False) -> dict[str, Any]:
    """Return a JSON-serialisable description of the document's real formatting."""
    parsed = parse_content_parts(pkg)
    blocks = extract_blocks(parsed)
    styles = _Styles(pkg)
    doc = parsed["word/document.xml"]

    sections = []
    for sp in doc.iter(w("sectPr")):
        size, mar = sp.find(w("pgSz")), sp.find(w("pgMar"))
        cols = sp.find(w("cols"))
        sections.append({
            "page_width_cm": _cm(_pg(size, "w")), "page_height_cm": _cm(_pg(size, "h")),
            "orientation": (size.get(w("orient")) if size is not None else None) or "portrait",
            "margin_top_cm": _cm(_pg(mar, "top")), "margin_bottom_cm": _cm(_pg(mar, "bottom")),
            "margin_left_cm": _cm(_pg(mar, "left")), "margin_right_cm": _cm(_pg(mar, "right")),
            "header_distance_cm": _cm(_pg(mar, "header")), "footer_distance_cm": _cm(_pg(mar, "footer")),
            "columns": int(cols.get(w("num"))) if cols is not None and cols.get(w("num")) else 1,
            "page_borders": sp.find(w("pgBorders")) is not None,
            "line_numbering": sp.find(w("lnNumType")) is not None,
            "different_first_page": sp.find(w("titlePg")) is not None,
        })

    font_chars: Counter[str] = Counter()
    bold_chars = italic_chars = underline_chars = total_chars = 0
    align: Counter[str] = Counter()
    style_use: Counter[str] = Counter()
    spacing: Counter[str] = Counter()
    rows: list[dict[str, Any]] = []
    by_id = {b.block_id: b for b in blocks}

    for part, root in parsed.items():
        tree = root.getroottree()
        for p in root.iter(w("p")):
            bid = f"{part}#{tree.getpath(p)}"
            blk = by_id[bid]
            ppr = p.find(w("pPr"))
            pstyle = blk.style_id
            pchain = styles.chain(pstyle or "Normal")
            pr_rprs = [st.find(w("rPr")) for st in pchain] + [styles.defaults_rpr]
            jc = (ppr.find(w("jc")).get(w("val")) if ppr is not None and ppr.find(w("jc")) is not None else None)
            if jc is None:
                for st in pchain:
                    j = st.find(f"{w('pPr')}/{w('jc')}")
                    if j is not None:
                        jc = j.get(w("val"))
                        break
            if blk.text_len:
                align[jc or "left(default)"] += 1
                style_use[styles.name(pstyle)] += 1
                sp_el = ppr.find(w("spacing")) if ppr is not None else None
                if sp_el is not None:
                    key = {k: sp_el.get(w(k)) for k in ("before", "after", "line", "lineRule")
                           if sp_el.get(w(k)) is not None}
                    if key:
                        spacing[str(key)] += 1
            row_fonts: Counter[str] = Counter()
            for run, in_math in iter_runs(p):
                n = len(run_text(run))
                if not n or in_math:
                    continue
                rpr = run.find(w("rPr"))
                rs = rpr.find(w("rStyle")).get(w("val")) if rpr is not None and rpr.find(w("rStyle")) is not None else None
                chain = [rpr] + [st.find(w("rPr")) for st in styles.chain(rs)] + pr_rprs
                font = styles.font_of(chain) or "(unspecified)"
                size = styles.size_of(chain) or 10.0
                label = f"{font} {size:g}pt"
                font_chars[label] += n
                row_fonts[label] += n
                total_chars += n
                bold_chars += n * styles.flag_of(chain, "b")
                italic_chars += n * styles.flag_of(chain, "i")
                underline_chars += n * (styles.flag_of(chain, "u") if rpr is not None and rpr.find(w("u")) is not None else 0)
            row = {"block_id": bid, "scope": blk.scope, "style": styles.name(pstyle), "align": jc,
                   "numbered": blk.has_numbering, "chars": blk.text_len,
                   "dominant_font": row_fonts.most_common(1)[0][0] if row_fonts else None}
            if include_text:
                row["text_preview"] = blk.text[:40]
            rows.append(row)

    body_counts = Counter(b.scope for b in blocks if b.text_len)
    images = [n for n in pkg.order if n.startswith("word/media/")]
    return {
        "sections": sections,
        "defaults": {
            "font": styles.font_of([styles.defaults_rpr]),
            "size_pt": styles.size_of([styles.defaults_rpr]),
            "theme_major": styles.theme["major"], "theme_minor": styles.theme["minor"],
        },
        "text_formatting_by_chars": dict(font_chars.most_common()),
        "emphasis_share": {
            "bold": round(bold_chars / total_chars, 3) if total_chars else 0,
            "italic": round(italic_chars / total_chars, 3) if total_chars else 0,
            "underline": round(underline_chars / total_chars, 3) if total_chars else 0,
        },
        "paragraph_alignment": dict(align.most_common()),
        "paragraph_styles_used": dict(style_use.most_common()),
        "direct_spacing_used": dict(spacing.most_common(10)),
        "text_blocks_by_scope": dict(body_counts),
        "structure": {
            "tables": sum(1 for _ in doc.iter(w("tbl"))),
            "images": len(images),
            "headers": sum(1 for n in pkg.order if n.startswith("word/header")),
            "footers": sum(1 for n in pkg.order if n.startswith("word/footer")),
            "has_numbering_part": "word/numbering.xml" in pkg.parts,
            "has_footnotes": "word/footnotes.xml" in pkg.parts,
            "equations": sum(1 for el in doc.iter() if isinstance(el.tag, str) and local(el) == "oMath"),
        },
        "blocks": rows,
        "notes": [
            "Effective values: direct formatting, then character style, paragraph style chain, "
            "document defaults. Table styles, conditional formatting and list-number fonts are "
            "not resolved.",
            "Sizes of 10pt appear when no size is defined anywhere (Word's default).",
            "Visual layout (pagination) depends on fonts installed; compare against the printed copy.",
        ],
    }
