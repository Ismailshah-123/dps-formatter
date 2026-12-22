"""Page-level layout stage: page setup, single header with page numbering, markup cleanup.

Purpose: apply the ``layout`` block of a ``Profile`` (only rules the owner confirmed) to a
package that the run formatter has already processed. It changes LAYOUT ONLY:
  * page: ``w:pgSz`` / ``w:pgMar`` on portrait sections (landscape sections are kept and
    flagged);
  * header: every source header and footer is replaced by one new default header
    ("{title} Page {PAGE} of {TOTAL}"), ``titlePg`` is removed, numbering starts at the
    profile value, and an empty ``LastPage`` bookmark is added at the end of the last
    paragraph so ``{TOTAL}`` is the number of the last page (``PAGEREF LastPage``);
  * math: every Word equation run is set to the profile size (Cambria Math font kept, so
    fractions, roots, matrices, sub/superscripts still draw correctly);
  * marks: "text   [2]" -> "text<TAB>[2]" with one right tab stop at the text width
    (whitespace and tab stops only; see marks.py);
  * mcq: options typed on one line are put one per line (a line break replaces the spaces
    before each label; mcq.py);
  * fit: tables and inline pictures wider than the text width are scaled down
    proportionally (fit.py);
  * answer_lines: answer lines the teacher typed after a question with marks are redrawn as
    dotted lines counted from the marks (answer_lines.py);
  * keep: question/part lines get keep-with-next and keep-lines (keep.py);
  * cleanup: highlight, run shading and non-black colour are removed from runs the font
    rule targets (and, when ``complex_script`` is on, from Urdu/right-to-left runs, whose
    font and size are never changed), and ``lineRule="auto"`` is written where ``w:line``
    has no rule.
Long runs of empty lines (a page of blank lines before Q1) are reported, never removed
(gaps.py). The text of the paper is never changed: no character is added, removed or
altered except the whitespace the marks and MCQ rules replace with a tab or line break, and
the line-only paragraphs the answer-lines rule redraws. The independent verifier proves it.
Every change is counted in ``LayoutResult.changes``.
Inputs/outputs: ``DocxPackage`` + ``Profile`` + ``LayoutMeta`` -> ``LayoutResult``.
Security: deterministic, no network, no AI; the header title is typed by staff at upload
and is length-checked; no exam text is logged.
Used by: pipeline (format stage 2) and verify (determinism re-run).
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

from lxml import etree

from . import answer_lines as answer_mod
from . import content_guard
from . import fit as fit_mod
from . import keep as keep_mod
from . import marks as marks_mod
from . import mcq as mcq_mod
from .blocks import block_scope, parse_content_parts
from .formatter import has_complex_script, plan_paragraph, rpr_of
from .gaps import blank_gap_findings
from .inventory import Finding
from .ooxml import RPR_ORDER, R, W, insert_ordered, local, m, w
from .package import DocxPackage
from .profile import (
    AnswerLinesRule,
    CleanupRule,
    FitRule,
    HeaderRule,
    KeepRule,
    MarksRule,
    MathRule,
    McqRule,
    PageSetupRule,
    Profile,
)
from .xmlutil import parse_xml, serialize_xml

PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
REL_HEADER = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/header"
REL_FOOTER = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer"
CT_HEADER = "application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"
DOC_RELS = "word/_rels/document.xml.rels"
SETTINGS = "word/settings.xml"
CONTENT_TYPES = "[Content_Types].xml"
LASTPAGE = "LastPage"
HEADER_REL_ID = "rIdExamHeader1"
EMU_PER_TWIP = 635
_HDR_RE = re.compile(r"^word/header(\d*)\.xml$")

# Child order of CT_SectPr (ECMA-376 Part 1, 17.6.17).
SECT_ORDER: list[str] = [
    "headerReference", "footerReference", "footnotePr", "endnotePr", "type", "pgSz", "pgMar",
    "paperSrc", "pgBorders", "lnNumType", "pgNumType", "cols", "formProt", "vAlign",
    "noEndnote", "titlePg", "textDirection", "bidi", "rtlGutter", "docGrid",
    "printerSettings", "sectPrChange",
]


@dataclass(frozen=True)
class LayoutMeta:
    """Per-paper values typed by staff at upload (never derived from exam text)."""

    title: str | None = None


@dataclass
class LayoutResult:
    package: DocxPackage
    changes: dict[str, int] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)
    removed_parts: list[str] = field(default_factory=list)
    added_parts: list[str] = field(default_factory=list)
    header_text: str | None = None  # the static text of the new header (no field values)


# ------------------------------------------------------------------ helpers
def _int(el: etree._Element | None, attr: str) -> int | None:
    if el is None:
        return None
    raw = el.get(w(attr))
    try:
        return int(raw) if raw is not None else None
    except ValueError:
        return None


def section_props(doc: etree._Element) -> list[etree._Element]:
    """All ``w:sectPr`` of the main document in document order (excluding change records)."""
    return [s for s in doc.iter(w("sectPr")) if s.getparent() is not None
            and local(s.getparent()) != "sectPrChange"]


def is_landscape(sect: etree._Element) -> bool:
    pg = sect.find(w("pgSz"))
    if pg is None:
        return False
    wd, ht = _int(pg, "w"), _int(pg, "h")
    return pg.get(w("orient")) == "landscape" or (wd is not None and ht is not None and wd > ht)


def header_runs_text(template: str, title: str | None) -> list[tuple[str, str]]:
    """Split the template into ("text", s) and ("field", PAGE|TOTAL) tokens."""
    out: list[tuple[str, str]] = []
    pos = 0
    for mt in re.finditer(r"\{(title|PAGE|TOTAL)\}", template):
        if mt.start() > pos:
            out.append(("text", template[pos:mt.start()]))
        tok = mt.group(1)
        out.append(("text", title or "") if tok == "title" else ("field", tok))
        pos = mt.end()
    if pos < len(template):
        out.append(("text", template[pos:]))
    merged: list[tuple[str, str]] = []
    for kind, val in out:
        if merged and kind == "text" and merged[-1][0] == "text":
            merged[-1] = ("text", merged[-1][1] + val)
        elif kind == "field" or val:
            merged.append((kind, val))
    return merged


def header_static_text(rule: HeaderRule, title: str | None) -> str:
    """Header text with fields shown as {PAGE}/{TOTAL} (used for checks and reports)."""
    return "".join(v if k == "text" else "{" + v + "}"
                   for k, v in header_runs_text(rule.template, title))


def build_header_xml(rule: HeaderRule, title: str | None) -> bytes:
    """The single header part: one centred paragraph, no border, PAGE + PAGEREF fields."""
    sz = str(round(rule.size_pt * 2))
    font = escape(rule.font, {'"': "&quot;"})
    rpr = (f'<w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}" '
           f'w:eastAsia="{font}"/>' + ("<w:b/>" if rule.bold else "")
           + f'<w:color w:val="000000"/><w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/></w:rPr>')

    def text_run(t: str) -> str:
        return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(t)}</w:t></w:r>'

    def field(instr: str, cached: str) -> str:
        return (f'<w:r>{rpr}<w:fldChar w:fldCharType="begin"/></w:r>'
                f'<w:r>{rpr}<w:instrText xml:space="preserve"> {instr} </w:instrText></w:r>'
                f'<w:r>{rpr}<w:fldChar w:fldCharType="separate"/></w:r>'
                f'<w:r>{rpr}<w:t>{cached}</w:t></w:r>'
                f'<w:r>{rpr}<w:fldChar w:fldCharType="end"/></w:r>')

    body = []
    for kind, val in header_runs_text(rule.template, title):
        if kind == "text":
            body.append(text_run(val))
        elif val == "PAGE":
            body.append(field("PAGE", str(rule.page_start)))
        else:
            body.append(field(f"PAGEREF {LASTPAGE} \\h", str(rule.page_start)))
    xml = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
           f'<w:hdr xmlns:w="{W}" xmlns:r="{R}"><w:p><w:pPr>'
           f'<w:spacing w:before="0" w:after="{rule.space_after}" w:line="240" '
           f'w:lineRule="auto"/><w:jc w:val="center"/>{rpr}'
           f'</w:pPr>{"".join(body)}</w:p></w:hdr>')
    return xml.encode("utf-8")


# ------------------------------------------------------------------ stage parts
def _cleanup(parsed: dict[str, etree._Element], profile: Profile, rule: CleanupRule,
             changes: Counter[str]) -> set[str]:
    dirty: set[str] = set()
    rules = profile.enabled_rules()
    for part, root in parsed.items():
        for p in list(root.iter(w("p"))):
            for t in plan_paragraph(p, block_scope(p, part), "unclassified", rules):
                if t.props is None and not (rule.complex_script and complex_target(t)):
                    continue
                rpr = rpr_of(t)
                if rpr is None:
                    continue
                if rule.remove_highlight:
                    for el in rpr.findall(w("highlight")):
                        rpr.remove(el)
                        changes["cleanup.highlight_removed"] += 1
                        dirty.add(part)
                if rule.remove_run_shading:
                    for el in rpr.findall(w("shd")):
                        rpr.remove(el)
                        changes["cleanup.run_shading_removed"] += 1
                        dirty.add(part)
                if rule.black_text:
                    for el in rpr.findall(w("color")):
                        val = (el.get(w("val")) or "auto").upper()
                        if val not in {"AUTO", "000000"} or el.get(w("themeColor")):
                            rpr.remove(el)
                            changes["cleanup.colour_removed"] += 1
                            dirty.add(part)
        if rule.line_rule_auto:
            for sp in root.iter(w("spacing")):
                if sp.get(w("line")) is not None and sp.get(w("lineRule")) is None:
                    sp.set(w("lineRule"), "auto")
                    changes["cleanup.line_rule_auto"] += 1
                    dirty.add(part)
        if rule.remove_page_breaks and part == "word/document.xml":
            for n in _strip_page_breaks(root):
                changes["cleanup.page_breaks_removed"] += n
                dirty.add(part)
    return dirty


def _strip_page_breaks(root: etree._Element):
    """Remove ``w:pageBreakBefore`` from the body so the text flows on and fills the page.

    Only this one. A ``w:br type="page"`` sits INSIDE a run, in the text stream: removing it
    changes the extracted text and the structural inventory, so I2 and I3 rightly refuse it.
    ``pageBreakBefore`` is a paragraph property, nothing to do with the text, so taking it
    away is pure formatting -- which is the only thing this rule is allowed to touch.
    """
    removed = 0
    for ppr in list(root.iter(w("pPr"))):
        gone = False
        for el in ppr.findall(w("pageBreakBefore")):
            ppr.remove(el)
            removed += 1
            gone = True
        if gone and len(ppr) == 0 and not ppr.attrib and ppr.getparent() is not None:
            ppr.getparent().remove(ppr)   # it held nothing but the break
    if removed:
        yield removed


def complex_target(t) -> bool:
    """A right-to-left (Urdu/Arabic) run left out of the font rule; the cleanup rule may
    still remove its highlight/shading/colour when ``complex_script`` is on."""
    return t.kind == "run" and t.reason == "complex_script" and has_complex_script(t.owner)


def _page(doc: etree._Element, rule: PageSetupRule, changes: Counter[str],
          findings: list[Finding], report_wide: bool = True) -> bool:
    dirty = False
    landscape = 0
    narrowest: int | None = None
    for sect in section_props(doc):
        if is_landscape(sect):
            landscape += 1
            continue
        pg = sect.find(w("pgSz"))
        if pg is None:
            pg = etree.Element(w("pgSz"))
            insert_ordered(sect, pg, SECT_ORDER)
        mar = sect.find(w("pgMar"))
        if mar is None:
            mar = etree.Element(w("pgMar"))
            insert_ordered(sect, mar, SECT_ORDER)
        before = (etree.tostring(pg), etree.tostring(mar))
        for attr, val in (("w", rule.width), ("h", rule.height)):
            if val is not None:
                pg.set(w(attr), str(val))
        if pg.get(w("orient")) is not None:
            del pg.attrib[w("orient")]
        for attr in ("top", "bottom", "left", "right", "header", "footer"):
            val = getattr(rule, attr)
            if val is not None:
                mar.set(w(attr), str(val))
        for attr in ("gutter",):
            if mar.get(w(attr)) is None or rule.left is not None:
                mar.set(w(attr), "0")
        if (etree.tostring(pg), etree.tostring(mar)) != before:
            changes["page.sections_set"] += 1
            dirty = True
        tw = (_int(pg, "w") or 0) - (_int(mar, "left") or 0) - (_int(mar, "right") or 0)
        narrowest = tw if narrowest is None else min(narrowest, tw)
    if landscape:
        findings.append(Finding("LANDSCAPE_SECTION_KEPT", "review",
                                "A landscape section was kept as it is; check its page size.",
                                landscape))
    if narrowest and report_wide:
        wide_tables = 0
        for tbl in doc.iter(w("tbl")):
            tw_el = tbl.find(f"{w('tblPr')}/{w('tblW')}")
            if tw_el is not None and tw_el.get(w("type")) == "dxa" and (_int(tw_el, "w") or 0) > narrowest:
                wide_tables += 1
        if wide_tables:
            findings.append(Finding("TABLE_WIDER_THAN_TEXT", "warning",
                                    "A table is wider than the text width; it was not resized.",
                                    wide_tables))
        wp = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
        wide_imgs = sum(1 for ext in doc.iter(f"{{{wp}}}extent")
                        if int(ext.get("cx") or 0) > narrowest * EMU_PER_TWIP)
        if wide_imgs:
            findings.append(Finding("IMAGE_WIDER_THAN_TEXT", "warning",
                                    "A picture is wider than the text width; it was not resized.",
                                    wide_imgs))
    return dirty


def _header(pkg_parts: dict[str, bytes], order: list[str], doc: etree._Element,
            rule: HeaderRule, meta: LayoutMeta, changes: Counter[str],
            findings: list[Finding]) -> tuple[list[str], list[str], str | None] | None:
    """Replace headers/footers. Returns (removed, added, header_text) or None if skipped."""
    # A2: the paper's own header/footer must never be thrown away. Owner decision
    # (master instruction 18.3): preserve them, never replace instructions or a logo with
    # the standard header. If anything is there, leave the paper exactly as it is and let a
    # reviewer decide -- a standard header needs its own approved, non-destructive rule.
    occupied = [n for n in content_guard.hf_names(pkg_parts)
                if content_guard.carries_content(parse_xml(pkg_parts[n], n))]
    if occupied:
        findings.append(Finding(
            "SOURCE_HEADER_HAS_CONTENT", "review",
            "The paper has its own header or footer content (instructions, a notice or a "
            "logo). It was left exactly as it was and the standard header was not added, so "
            "nothing was lost. A reviewer should decide what this paper needs.",
            len(occupied)))
        return None
    needs_title = "{title}" in rule.template
    title = (meta.title or "").strip() or None
    if needs_title and not title:
        findings.append(Finding("HEADER_TITLE_MISSING", "review",
                                "No header title was entered at upload, so the header was not "
                                "changed.", 0))
        return None
    text = header_static_text(rule, title)
    sample = text.replace("{PAGE}", "99").replace("{TOTAL}", "99")
    if len(sample) > rule.max_chars:
        findings.append(Finding("HEADER_TOO_LONG", "review",
                                f"The header would be {len(sample)} characters (limit "
                                f"{rule.max_chars}) and could wrap; it was not changed.", len(sample)))
        return None
    if any(b.get(w("name")) == LASTPAGE for b in doc.iter(w("bookmarkStart"))):
        findings.append(Finding("LASTPAGE_BOOKMARK_EXISTS", "review",
                                "The document already has a LastPage bookmark; header not changed.", 1))
        return None
    if DOC_RELS not in pkg_parts:
        return None

    rels = parse_xml(pkg_parts[DOC_RELS], DOC_RELS)
    removed: list[str] = []
    drop_types = {REL_HEADER} | ({REL_FOOTER} if rule.remove_footers else set())
    kept_hf_ids: set[str] = set()
    for rel in list(rels):
        if not isinstance(rel.tag, str):
            continue
        if rel.get("Type") in drop_types and rel.get("TargetMode") != "External":
            target = "word/" + (rel.get("Target") or "").lstrip("/").removeprefix("word/")
            rels.remove(rel)
            for name in (target, target.replace("word/", "word/_rels/", 1) + ".rels"):
                if name in pkg_parts and name not in removed:
                    removed.append(name)
        elif rel.get("Type") in (REL_HEADER, REL_FOOTER):
            kept_hf_ids.add(rel.get("Id") or "")
    n = 1
    while f"word/header{n}.xml" in pkg_parts and f"word/header{n}.xml" not in removed:
        n += 1
    new_part = f"word/header{n}.xml"
    ids = {r.get("Id") for r in rels if isinstance(r.tag, str)}
    rid = HEADER_REL_ID
    k = 1
    while rid in ids:
        k += 1
        rid = f"rIdExamHeader{k}"
    etree.SubElement(rels, f"{{{PKG_REL}}}Relationship",
                     Id=rid, Type=REL_HEADER, Target=new_part.removeprefix("word/"))

    for i, sect in enumerate(section_props(doc)):
        for ref in sect.findall(w("headerReference")):
            sect.remove(ref)
        if rule.remove_footers:
            for ref in sect.findall(w("footerReference")):
                sect.remove(ref)
        href = etree.Element(w("headerReference"))
        href.set(w("type"), "default")
        href.set(f"{{{R}}}id", rid)
        sect.insert(0, href)
        for tp in sect.findall(w("titlePg")):
            sect.remove(tp)
            changes["header.first_page_header_removed"] += 1
        num = sect.find(w("pgNumType"))
        if i == 0:
            if num is None:
                num = etree.Element(w("pgNumType"))
                insert_ordered(sect, num, SECT_ORDER)
            num.set(w("start"), str(rule.page_start))
        elif num is not None and num.get(w("start")) is not None:
            del num.attrib[w("start")]
            changes["header.section_restart_removed"] += 1
    changes["header.sections"] = len(section_props(doc))

    # LastPage bookmark at the end of the last paragraph of the body
    body = doc.find(w("body"))
    paras = [p for p in body.iter(w("p"))] if body is not None else []
    if not paras:
        return None
    last = paras[-1]
    ids_used = [_int(b, "id") or 0 for b in doc.iter(w("bookmarkStart"))]
    bid = str(max(ids_used, default=0) + 1)
    bs = etree.SubElement(last, w("bookmarkStart"))
    bs.set(w("id"), bid)
    bs.set(w("name"), LASTPAGE)
    be = etree.SubElement(last, w("bookmarkEnd"))
    be.set(w("id"), bid)

    # Content types: drop overrides of removed parts, add the new header
    ct = parse_xml(pkg_parts[CONTENT_TYPES], CONTENT_TYPES)
    for el in list(ct):
        if isinstance(el.tag, str) and el.get("PartName", "").lstrip("/") in removed:
            ct.remove(el)
    etree.SubElement(ct, f"{{{CT_NS}}}Override", PartName="/" + new_part, ContentType=CT_HEADER)

    for name in removed:
        del pkg_parts[name]
        order.remove(name)
    pkg_parts[DOC_RELS] = serialize_xml(rels, pkg_parts[DOC_RELS])
    pkg_parts[CONTENT_TYPES] = serialize_xml(ct, pkg_parts[CONTENT_TYPES])
    pkg_parts[new_part] = build_header_xml(rule, title)
    order.append(new_part)
    if SETTINGS in pkg_parts:
        st = parse_xml(pkg_parts[SETTINGS], SETTINGS)
        eo = st.findall(w("evenAndOddHeaders"))
        if eo:
            for el in eo:
                st.remove(el)
            pkg_parts[SETTINGS] = serialize_xml(st, pkg_parts[SETTINGS])
            changes["header.even_odd_removed"] += 1
    changes["header.parts_removed"] = len([r for r in removed if not r.endswith(".rels")])
    changes["header.added"] = 1
    changes["header.lastpage_bookmark"] = 1
    return removed, [new_part], text


def paragraph_text_widths(doc: etree._Element) -> dict[etree._Element, int]:
    """Text width (twips) of the section each body paragraph belongs to."""
    body = doc.find(w("body"))
    if body is None:
        return {}
    out: dict[etree._Element, int] = {}
    pending: list[etree._Element] = []

    def width(sect: etree._Element | None) -> int:
        if sect is None:
            return 9972
        pg, mar = sect.find(w("pgSz")), sect.find(w("pgMar"))
        return max(1440, (_int(pg, "w") or 12240) - (_int(mar, "left") or 0) - (_int(mar, "right") or 0))

    for child in body:
        if child.tag == w("sectPr"):
            for p in pending:
                out[p] = width(child)
            pending = []
            continue
        pending.extend(child.iter(w("p")) if child.tag != w("p") else [child])
        sect = child.find(f"{w('pPr')}/{w('sectPr')}") if child.tag == w("p") else None
        if sect is not None:
            for p in pending:
                out[p] = width(sect)
            pending = []
    for p in pending:
        out[p] = 9972
    return out


def child_text_widths(doc: etree._Element) -> dict[etree._Element, int]:
    """Text width (twips) of the section each top-level body element belongs to."""
    body = doc.find(w("body"))
    if body is None:
        return {}
    by_para = paragraph_text_widths(doc)
    out: dict[etree._Element, int] = {}
    for child in body:
        if not isinstance(child.tag, str) or child.tag == w("sectPr"):
            continue
        first = child if child.tag == w("p") else next(child.iter(w("p")), None)
        out[child] = by_para.get(first, 9972) if first is not None else 9972
    return out


def _still_wide(doc: etree._Element, widths: dict[etree._Element, int]) -> list[Finding]:
    """After fitting: what is still wider than the text (anchored pictures, shapes, tables
    with no room left); flagged for a person, never changed."""
    body = doc.find(w("body"))
    if body is None:
        return []
    tables = pictures = 0
    for child in body:
        if not isinstance(child.tag, str):
            continue
        avail = widths.get(child, 9972)
        if child.tag == w("tbl"):
            width, ind = fit_mod.table_width(child)
            tables += width + ind > avail + fit_mod.TOLERANCE
        for ext in child.iter(f"{{{fit_mod.WP}}}extent"):
            try:
                cx = int(ext.get("cx") or 0)
            except ValueError:
                cx = 0
            pictures += cx > (avail + fit_mod.TOLERANCE) * EMU_PER_TWIP
    out: list[Finding] = []
    if tables:
        out.append(Finding("TABLE_WIDER_THAN_TEXT", "warning",
                           "A table is still wider than the text width (it could not be narrowed "
                           "safely); check it in Word.", tables))
    if pictures:
        out.append(Finding("IMAGE_WIDER_THAN_TEXT", "warning",
                           "A floating picture or shape is wider than the text width; it was not "
                           "resized. Check it in Word.", pictures))
    return out


def _marks(doc: etree._Element, styles: etree._Element | None, changes: Counter[str]) -> bool:
    dirty = False
    for p, tw in paragraph_text_widths(doc).items():
        if marks_mod.apply(p, tw, styles):
            changes["marks.aligned_right"] += 1
            dirty = True
    return dirty


_OLE_EQUATION = ("equation", "mathtype", "dsmt")


def _math(parsed: dict[str, etree._Element], rule: MathRule, changes: Counter[str],
          findings: list[Finding]) -> set[str]:
    """Set the size of every equation run (``m:r``) and equation control; font untouched."""
    dirty: set[str] = set()
    sz = str(round(rule.size_pt * 2))
    old_objects = 0
    for part, root in parsed.items():
        for om in root.iter(m("oMath")):
            for el in om.iter(m("r"), m("ctrlPr")):
                rpr = el.find(w("rPr"))
                if rpr is None:
                    if el.tag == m("ctrlPr"):
                        continue  # do not invent control properties
                    rpr = etree.Element(w("rPr"))
                    mrpr = el.find(m("rPr"))
                    el.insert(0 if mrpr is None else list(el).index(mrpr) + 1, rpr)
                changed = False
                for tag in ("sz", "szCs"):
                    node = rpr.find(w(tag))
                    if node is None:
                        node = etree.Element(w(tag))
                        insert_ordered(rpr, node, RPR_ORDER)
                    if node.get(w("val")) != sz:
                        node.set(w("val"), sz)
                        changed = True
                if changed:
                    changes["math.runs_sized"] += 1
                    dirty.add(part)
        for ole in root.iter("{urn:schemas-microsoft-com:office:office}OLEObject"):
            if (ole.get("ProgID") or "").lower().startswith(_OLE_EQUATION):
                old_objects += 1
    if old_objects:
        findings.append(Finding("OLD_EQUATION_OBJECTS", "review",
                                "Old Equation Editor / MathType objects were kept as pictures; "
                                "their size cannot be changed safely. Check them in Word.",
                                old_objects))
    return dirty


# ------------------------------------------------------------------ main entry
def apply_layout(pkg: DocxPackage, profile: Profile, meta: LayoutMeta | None = None) -> LayoutResult:
    """Return a NEW package with the confirmed layout rules applied (``pkg`` untouched)."""
    meta = meta or LayoutMeta()
    page = profile.layout_rule("page")
    header = profile.layout_rule("header")
    cleanup = profile.layout_rule("cleanup")
    math = profile.layout_rule("math")
    marks = profile.layout_rule("marks")
    keep = profile.layout_rule("keep")
    mcq = profile.layout_rule("mcq")
    fit = profile.layout_rule("fit")
    answers = profile.layout_rule("answer_lines")
    if not (page or header or cleanup or math or marks or keep or mcq or fit or answers):
        return LayoutResult(pkg)
    changes: Counter[str] = Counter()
    findings: list[Finding] = []
    parsed = parse_content_parts(pkg)
    dirty: set[str] = set()
    if isinstance(cleanup, CleanupRule):
        dirty |= _cleanup(parsed, profile, cleanup, changes)
    if isinstance(math, MathRule):
        dirty |= _math(parsed, math, changes, findings)
    doc = parsed["word/document.xml"]
    styles = (parse_xml(pkg.parts["word/styles.xml"], "word/styles.xml")
              if "word/styles.xml" in pkg.parts else None)
    numbering = (parse_xml(pkg.parts["word/numbering.xml"], "word/numbering.xml")
                 if "word/numbering.xml" in pkg.parts else None)
    if isinstance(page, PageSetupRule) and _page(doc, page, changes, findings,
                                                 report_wide=not isinstance(fit, FitRule)):
        dirty.add("word/document.xml")
    if isinstance(marks, MarksRule) and _marks(doc, styles, changes):
        dirty.add("word/document.xml")
    if isinstance(mcq, McqRule):
        n = sum(1 for p in mcq_mod.candidates(doc) if mcq_mod.apply(p))
        if n:
            changes["mcq.options_one_per_line"] += n
            findings.append(Finding("MCQ_OPTIONS_ONE_PER_LINE", "info",
                                    "Multiple-choice options typed on one line now start on "
                                    "their own lines (wording and labels unchanged).", n))
            dirty.add("word/document.xml")
    if isinstance(fit, FitRule):
        widths = child_text_widths(doc)
        kids = answer_mod.body_children(doc)
        tables, pictures = fit_mod.apply(doc, lambda i: widths.get(kids[i], 9972))
        if tables or pictures:
            changes["fit.tables"] += tables
            changes["fit.pictures"] += pictures
            findings.append(Finding("WIDE_CONTENT_FITTED", "info",
                                    f"{tables} table(s) and {pictures} picture(s) were narrowed "
                                    "to fit the page width (proportions kept).", tables + pictures))
            dirty.add("word/document.xml")
        findings.extend(_still_wide(doc, widths))
    if isinstance(answers, AnswerLinesRule):
        font, size = answer_mod.body_font(profile.enabled_rules())
        widths = child_text_widths(doc)
        blocks, removed_paras = answer_mod.apply(doc, answers, widths, font, size)
        if blocks:
            changes["answers.blocks"] += blocks
            changes["answers.paragraphs_replaced"] += removed_paras
            findings.append(Finding("ANSWER_LINES_DRAWN", "info",
                                    "Answer lines typed under questions were redrawn as dotted "
                                    "lines counted from the marks (1 mark: 2 lines, 2 marks: 3, "
                                    "3 marks: 4).", blocks))
            dirty.add("word/document.xml")
    if isinstance(keep, KeepRule):
        n = keep_mod.apply(doc, numbering, mcq=isinstance(mcq, McqRule))
        if n:
            changes["keep.question_lines"] += n
            dirty.add("word/document.xml")
    if isinstance(page, PageSetupRule):
        findings.extend(blank_gap_findings(doc, styles))
    parts = dict(pkg.parts)
    order = list(pkg.order)
    removed: list[str] = []
    added: list[str] = []
    header_text: str | None = None
    if isinstance(header, HeaderRule):
        res = _header(parts, order, doc, header, meta, changes, findings)
        if res is not None:
            removed, added, header_text = res
            dirty.add("word/document.xml")
    for part in dirty:
        if part in parts and part not in removed:
            parts[part] = serialize_xml(parsed[part], pkg.parts[part])
    compress = {k: v for k, v in pkg.compress.items() if k in parts}
    out = DocxPackage(order, parts, compress, pkg.source_sha256)
    return LayoutResult(out, dict(sorted(changes.items())), findings, removed, added, header_text)


__all__ = [
    "LASTPAGE",
    "SECT_ORDER",
    "LayoutMeta",
    "LayoutResult",
    "apply_layout",
    "build_header_xml",
    "child_text_widths",
    "complex_target",
    "header_static_text",
    "is_landscape",
    "section_props",
]
