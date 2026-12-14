"""Independent checks for the layout stage (page setup, header, cleanup).

Purpose: give ``verify`` (1) comparison VIEWS of source and output from which exactly the
allowlisted layout changes are removed, so the content checks I1-I4/S1/C1 still prove
the text and structure are untouched, and (2) the layout checks L1-L7 that prove the
output carries the confirmed layout. Nothing here trusts the formatter's own report: the
removed and added parts are derived by comparing the two packages.
Inputs/outputs: packages, parsed parts, ``Profile`` -> views / ``list[Check]``.
Security: reports carry counts and part names only, never exam text.
Used by: verify.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from typing import Any

from lxml import etree

from . import keep as keep_mod
from . import marks as marks_mod
from .blocks import block_scope
from .formatter import plan_paragraph, rpr_of
from .layout import (
    CONTENT_TYPES,
    DOC_RELS,
    LASTPAGE,
    REL_FOOTER,
    REL_HEADER,
    SETTINGS,
    LayoutMeta,
    header_static_text,
    is_landscape,
    paragraph_text_widths,
    section_props,
)
from .ooxml import m, w
from .package import DocxPackage
from .profile import (
    CleanupRule,
    HeaderRule,
    KeepRule,
    MarksRule,
    MathRule,
    PageSetupRule,
    Profile,
)
from .xmlutil import parse_xml

_HF_RE = re.compile(r"^word/(header|footer)\d*\.xml$")
_HF_RELS_RE = re.compile(r"^word/_rels/(header|footer)\d*\.xml\.rels$")
HF_REL_SHORT = frozenset({"header", "footer"})


@dataclass
class LayoutDiff:
    removed: list[str]
    added: list[str]
    page: PageSetupRule | None
    header: HeaderRule | None
    cleanup: CleanupRule | None
    math: MathRule | None = None
    marks: MarksRule | None = None
    keep: KeepRule | None = None

    @property
    def active(self) -> bool:
        return bool(self.page or self.header or self.cleanup or self.math or self.marks
                    or self.keep)


def diff_parts(source: DocxPackage, output: DocxPackage, profile: Profile) -> LayoutDiff:
    page = profile.layout_rule("page")
    header = profile.layout_rule("header")
    cleanup = profile.layout_rule("cleanup")
    math = profile.layout_rule("math")
    marks = profile.layout_rule("marks")
    keep = profile.layout_rule("keep")
    removed = [n for n in source.order if n not in output.parts]
    added = [n for n in output.order if n not in source.parts]
    # a removed and re-created header with the same name: treat as removed + added
    if isinstance(header, HeaderRule) and DOC_RELS in source.parts and DOC_RELS in output.parts:
        src_targets = _hf_targets(source)
        out_targets = _hf_targets(output)
        for name in sorted(src_targets & out_targets):
            if source.parts.get(name) != output.parts.get(name):
                removed.append(name)
                added.append(name)
    return LayoutDiff(removed, added,
                      page if isinstance(page, PageSetupRule) else None,
                      header if isinstance(header, HeaderRule) else None,
                      cleanup if isinstance(cleanup, CleanupRule) else None,
                      math if isinstance(math, MathRule) else None,
                      marks if isinstance(marks, MarksRule) else None,
                      keep if isinstance(keep, KeepRule) else None)


def _rels(pkg: DocxPackage) -> list[etree._Element]:
    if DOC_RELS not in pkg.parts:
        return []
    return [r for r in parse_xml(pkg.parts[DOC_RELS], DOC_RELS) if isinstance(r.tag, str)]


def _hf_targets(pkg: DocxPackage) -> set[str]:
    return {"word/" + (r.get("Target") or "").lstrip("/").removeprefix("word/")
            for r in _rels(pkg) if r.get("Type") in (REL_HEADER, REL_FOOTER)}


# ------------------------------------------------------------------ views
def strip_layout(parsed: dict[str, etree._Element], diff: LayoutDiff, excluded: set[str],
                 is_output: bool) -> dict[str, etree._Element]:
    """Copy of ``parsed`` without excluded parts and without allowlisted layout markup."""
    view = {k: copy.deepcopy(v) for k, v in parsed.items() if k not in excluded}
    doc = view.get("word/document.xml")
    if doc is None:
        return view
    if diff.header is not None and is_output:
        ids = {b.get(w("id")) for b in doc.iter(w("bookmarkStart")) if b.get(w("name")) == LASTPAGE}
        for el in list(doc.iter(w("bookmarkStart"), w("bookmarkEnd"))):
            if el.get(w("id")) in ids:
                el.getparent().remove(el)
    strip: set[str] = set()
    if diff.page is not None:
        strip |= {"pgSz", "pgMar"}
    if diff.header is not None:
        strip |= {"headerReference", "titlePg", "pgNumType"}
        if diff.header.remove_footers:
            strip.add("footerReference")
    for sect in section_props(doc):
        # landscape sections are never resized, so their pgSz/pgMar stay in the view
        for child in list(sect):
            name = etree.QName(child).localname
            if name in strip and not (name in ("pgSz", "pgMar") and is_landscape(sect)):
                sect.remove(child)
    return view


def normalise_math(view: dict[str, etree._Element], diff: LayoutDiff) -> None:
    """In place: drop equation run sizes (the only thing the math rule may change)."""
    if diff.math is None:
        return
    for root in view.values():
        for om in root.iter(m("oMath")):
            for el in om.iter(m("r"), m("ctrlPr")):
                rpr = el.find(w("rPr"))
                if rpr is None:
                    continue
                for tag in ("sz", "szCs"):
                    for node in rpr.findall(w(tag)):
                        rpr.remove(node)
                if len(rpr) == 0 and not rpr.attrib and el.tag == m("r"):
                    el.remove(rpr)


def marks_key(diff: LayoutDiff, strip_font: bool, strip_size: bool):
    """rPr key for merging runs in canonical marks paragraphs: ignores exactly the
    markup that active rules may change."""
    def key(rpr: etree._Element | None) -> bytes:
        if rpr is None:
            return b""
        r = copy.deepcopy(rpr)
        if strip_font:
            rf = r.find(w("rFonts"))
            if rf is not None:
                for a in ("ascii", "hAnsi", "asciiTheme", "hAnsiTheme"):
                    rf.attrib.pop(w(a), None)
                if not rf.attrib:
                    r.remove(rf)
        if strip_size:
            for el in r.findall(w("sz")):
                r.remove(el)
        if diff.cleanup is not None:
            for tag in ("highlight", "shd", "color"):
                for el in r.findall(w(tag)):
                    r.remove(el)
        return etree.tostring(r, method="c14n")
    return key


def canonicalise_marks(src_view: dict[str, etree._Element], out_view: dict[str, etree._Element],
                       diff: LayoutDiff, key_of) -> list[str]:
    """In place: replace every paragraph that is marks-eligible IN THE SOURCE (and its
    output twin, matched by xpath) with ``marks.canonical``. Returns the xpaths."""
    if diff.marks is None or "word/document.xml" not in src_view:
        return []
    src, out = src_view["word/document.xml"], out_view.get("word/document.xml")
    if out is None:
        return []
    st, ot = src.getroottree(), out.getroottree()
    out_by_path = {ot.getpath(q): q for q in out.iter(w("p"))}
    done: list[str] = []
    for p in list(src.iter(w("p"))):
        if marks_mod.candidate(p) is None:
            continue
        path = st.getpath(p)
        twin = out_by_path.get(path)
        if twin is None:
            continue
        p.getparent().replace(p, marks_mod.canonical(p, key_of))
        twin.getparent().replace(twin, marks_mod.canonical(twin, key_of))
        done.append(path)
    return done


def strip_keep(src_view: dict[str, etree._Element], out_view: dict[str, etree._Element],
               diff: LayoutDiff, source: DocxPackage) -> None:
    """In place: drop keepNext/keepLines on paragraphs the keep rule plans FROM THE SOURCE
    (matched by xpath), on both sides."""
    if diff.keep is None or "word/document.xml" not in src_view:
        return
    src_doc = parse_xml(source.parts["word/document.xml"], "word/document.xml")
    paths = {src_doc.getroottree().getpath(p) for p in keep_mod.plan(src_doc)}
    for view in (src_view, out_view):
        root = view.get("word/document.xml")
        if root is None:
            continue
        tree = root.getroottree()
        for p in list(root.iter(w("p"))):
            if tree.getpath(p) in paths:
                keep_mod.strip(p)


def normalise_cleanup(root: etree._Element, diff: LayoutDiff) -> None:
    """In place: drop markup the cleanup rule may remove (I4 view only; S1 guards scope)."""
    rule = diff.cleanup
    if rule is None:
        return
    for rpr in list(root.iter(w("rPr"))):
        for tag, on in (("highlight", rule.remove_highlight), ("shd", rule.remove_run_shading)):
            if on:
                for el in rpr.findall(w(tag)):
                    rpr.remove(el)
        if rule.black_text:
            for el in rpr.findall(w("color")):
                rpr.remove(el)
    if rule.line_rule_auto:
        for sp in root.iter(w("spacing")):
            if sp.get(w("lineRule")) == "auto":
                del sp.attrib[w("lineRule")]


# ------------------------------------------------------------------ L checks
def layout_checks(source: DocxPackage, output: DocxPackage, profile: Profile,
                  out_parsed: dict[str, etree._Element], diff: LayoutDiff,
                  meta: LayoutMeta | None, check_cls: Any) -> list[Any]:
    """L1-L7. Returns ``Check`` objects (class passed in to avoid an import cycle)."""
    C = check_cls
    checks: list[Any] = []
    doc = out_parsed.get("word/document.xml")
    sects = section_props(doc) if doc is not None else []

    if diff.page is not None:
        bad = 0
        for s in sects:
            if is_landscape(s):
                continue
            pg, mar = s.find(w("pgSz")), s.find(w("pgMar"))
            for el, attrs in ((pg, ("w", "h")), (mar, ("top", "bottom", "left", "right", "header", "footer"))):
                for a in attrs:
                    key = {"w": "width", "h": "height"}.get(a, a)
                    want = getattr(diff.page, key)
                    if want is not None and (el is None or el.get(w(a)) != str(want)):
                        bad += 1
        checks.append(C("L1", "Page size and margins match the profile", bad == 0,
                        "" if not bad else f"{bad} mismatched values"))

    if diff.header is not None:
        rule = diff.header
        hf_removed = [n for n in diff.removed if _HF_RE.match(n) or _HF_RELS_RE.match(n)]
        other_removed = [n for n in diff.removed if n not in hf_removed]
        if not diff.added and not hf_removed:  # header was skipped (see findings)
            checks.append(C("L2", "Single header, no footer, numbering start", True,
                            "header not changed (see findings)"))
        else:
            hdr_parts = [n for n in diff.added if _HF_RE.match(n)]
            problems: list[str] = []
            if other_removed or len(hdr_parts) != 1 or len(diff.added) != 1:
                problems.append("unexpected parts added/removed")
            out_hf = [r for r in _rels(output) if r.get("Type") in (REL_HEADER, REL_FOOTER)]
            rid_ok = (len(out_hf) == 1 and out_hf[0].get("Type") == REL_HEADER
                      and hdr_parts and "word/" + (out_hf[0].get("Target") or "") == hdr_parts[0])
            if not rid_ok and rule.remove_footers:
                problems.append("header/footer relationships")
            for i, s in enumerate(sects):
                refs = s.findall(w("headerReference"))
                if len(refs) != 1 or refs[0].get(w("type")) != "default":
                    problems.append("headerReference")
                if rule.remove_footers and s.findall(w("footerReference")):
                    problems.append("footerReference")
                if s.find(w("titlePg")) is not None:
                    problems.append("titlePg")
                if i == 0:
                    num = s.find(w("pgNumType"))
                    if num is None or num.get(w("start")) != str(rule.page_start):
                        problems.append("pgNumType start")
            if SETTINGS in output.parts:
                st = parse_xml(output.parts[SETTINGS], SETTINGS)
                if st.find(w("evenAndOddHeaders")) is not None:
                    problems.append("evenAndOddHeaders")
            checks.append(C("L2", "Single header, no footer, numbering start", not problems,
                            ", ".join(sorted(set(problems)))))
            # L3 header text and fields
            ok3 = False
            if hdr_parts:
                h = parse_xml(output.parts[hdr_parts[0]], hdr_parts[0])
                paras = h.findall(w("p"))
                text = static_header_text(h)
                instr = [(t.text or "").split() for t in h.iter(w("instrText"))]
                want = header_static_text(rule, meta.title if meta else None)
                ok3 = (len(paras) == 1 and h.find(f".//{w('pBdr')}") is None
                       and ["PAGE"] in instr
                       and (("{TOTAL}" not in want) or ["PAGEREF", LASTPAGE, "\\h"] in instr)
                       and text == re.sub(r"\{(PAGE|TOTAL)\}", "", want))
            checks.append(C("L3", "Header text matches the template", ok3))
            # L4 LastPage bookmark
            ok4 = False
            if doc is not None:
                marks = [b for b in doc.iter(w("bookmarkStart")) if b.get(w("name")) == LASTPAGE]
                body = doc.find(w("body"))
                paras_b = list(body.iter(w("p"))) if body is not None else []
                ok4 = len(marks) == 1 and bool(paras_b) and marks[0].getparent() is paras_b[-1]
            checks.append(C("L4", "LastPage bookmark once, in the last paragraph", ok4))
            # L7 relationships / content types / settings only changed as allowed
            checks.append(C("L7", "Package relationships changed only for the header",
                            _rels_ok(source, output) and _ct_ok(source, output)
                            and _settings_ok(source, output)))

    if diff.marks is not None and doc is not None:
        src_doc = parse_xml(source.parts["word/document.xml"], "word/document.xml")
        st = src_doc.getroottree()
        widths = {doc.getroottree().getpath(p): tw for p, tw in paragraph_text_widths(doc).items()}
        out_by_path = {doc.getroottree().getpath(q): q for q in doc.iter(w("p"))}
        bad = total = 0
        for p in src_doc.iter(w("p")):
            if marks_mod.candidate(p) is None:
                continue
            total += 1
            path = st.getpath(p)
            twin = out_by_path.get(path)
            if twin is None or not marks_mod.check(twin, widths.get(path, -1)):
                bad += 1
        checks.append(C("L9", "Marks sit at a right tab at the text width", bad == 0,
                        f"{total - bad}/{total} marked lines"))

    if diff.keep is not None and doc is not None:
        src_doc = parse_xml(source.parts["word/document.xml"], "word/document.xml")
        planned = {src_doc.getroottree().getpath(p): g for p, g in keep_mod.plan(src_doc).items()}
        out_by_path = {doc.getroottree().getpath(q): q for q in doc.iter(w("p"))}
        bad = sum(1 for path, g in planned.items()
                  if path not in out_by_path or not keep_mod.check(out_by_path[path], g))
        checks.append(C("L10", "Question lines kept with what follows", bad == 0,
                        f"{len(planned) - bad}/{len(planned)} question lines"))

    if diff.math is not None:
        want = str(round(diff.math.size_pt * 2))
        bad = total = 0
        for root in out_parsed.values():
            for om in root.iter(m("oMath")):
                for r in om.iter(m("r")):
                    total += 1
                    rpr = r.find(w("rPr"))
                    sz = rpr.find(w("sz")) if rpr is not None else None
                    cs = rpr.find(w("szCs")) if rpr is not None else None
                    if sz is None or cs is None or sz.get(w("val")) != want or cs.get(w("val")) != want:
                        bad += 1
        checks.append(C("L8", "Every equation run has the profile size (font unchanged)", bad == 0,
                        f"{total - bad}/{total} equation runs"))

    if diff.cleanup is not None:
        crule = diff.cleanup
        missing = 0
        if crule.line_rule_auto:
            for root in out_parsed.values():
                missing += sum(1 for sp in root.iter(w("spacing"))
                               if sp.get(w("line")) is not None and sp.get(w("lineRule")) is None)
        checks.append(C("L5", "Every line spacing states its rule", missing == 0,
                        "" if not missing else f"{missing} without lineRule"))
        left = 0
        rules = profile.enabled_rules()
        for part, root in out_parsed.items():
            for p in root.iter(w("p")):
                for t in plan_paragraph(p, block_scope(p, part), "unclassified", rules):
                    rpr = rpr_of(t) if t.props is not None else None
                    if rpr is None:
                        continue
                    if crule.remove_highlight and rpr.find(w("highlight")) is not None:
                        left += 1
                    if crule.remove_run_shading and rpr.find(w("shd")) is not None:
                        left += 1
                    c = rpr.find(w("color"))
                    if crule.black_text and c is not None and (
                            (c.get(w("val")) or "auto").upper() not in ("AUTO", "000000")
                            or c.get(w("themeColor"))):
                        left += 1
        checks.append(C("L6", "No highlights, shading or coloured text left", left == 0,
                        "" if not left else f"{left} remaining"))
    return checks


def static_header_text(root: etree._Element) -> str:
    """Header text without field codes and without cached field results."""
    out: list[str] = []
    in_result = False
    for el in root.iter(w("fldChar"), w("t")):
        if el.tag == w("fldChar"):
            kind = el.get(w("fldCharType"))
            in_result = kind == "separate" or (in_result and kind != "end")
            continue
        if not in_result:
            out.append(el.text or "")
    return "".join(out)


def _rels_ok(source: DocxPackage, output: DocxPackage) -> bool:
    def key(rs: list[etree._Element]) -> list[tuple[str, ...]]:
        return sorted((r.get("Id") or "", r.get("Type") or "", r.get("Target") or "",
                       r.get("TargetMode") or "") for r in rs
                      if r.get("Type") not in (REL_HEADER, REL_FOOTER))
    return key(_rels(source)) == key(_rels(output))


def _ct_ok(source: DocxPackage, output: DocxPackage) -> bool:
    def key(pkg: DocxPackage) -> list[tuple[str, str, str]]:
        root = parse_xml(pkg.parts[CONTENT_TYPES], CONTENT_TYPES)
        out = []
        for el in root:
            if not isinstance(el.tag, str):
                continue
            name = el.get("PartName", "").lstrip("/")
            if _HF_RE.match(name):
                continue
            out.append((etree.QName(el).localname, el.get("PartName") or el.get("Extension") or "",
                        el.get("ContentType") or ""))
        return sorted(out)
    return key(source) == key(output)


def _settings_ok(source: DocxPackage, output: DocxPackage) -> bool:
    if SETTINGS not in source.parts:
        return SETTINGS not in output.parts
    if source.parts[SETTINGS] == output.parts.get(SETTINGS):
        return True
    a = parse_xml(source.parts[SETTINGS], SETTINGS)
    b = parse_xml(output.parts[SETTINGS], SETTINGS)
    for el in a.findall(w("evenAndOddHeaders")):
        a.remove(el)
    return etree.tostring(a, method="c14n") == etree.tostring(b, method="c14n")
