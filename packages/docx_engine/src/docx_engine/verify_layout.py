"""Independent checks for the layout stage (page setup, header, cleanup, marks, keep,
MCQ, fit, answer lines).

Purpose: give ``verify`` (1) comparison VIEWS of source and output from which exactly the
allowlisted layout changes are removed, so the content checks I1-I4/S1/C1 still prove
the text and structure are untouched, and (2) the layout checks L1-L13 that prove the
output carries the confirmed layout. Nothing here trusts the formatter's own report: the
removed and added parts are derived by comparing the two packages, and every plan (answer
blocks, MCQ splits, fitted tables) is recomputed from the SOURCE.
Alignment (answer lines change the paragraph count): ``align`` maps each top-level source
element to its output element; every planned block of k answer-line paragraphs and its one
output answer paragraph become one empty placeholder paragraph in both views, so the views
line up one-to-one and an extra, missing or changed paragraph anywhere still fails I1-I4.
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

from . import answer_lines as answer_mod
from . import fit as fit_mod
from . import keep as keep_mod
from . import marks as marks_mod
from . import mcq as mcq_mod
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
    child_text_widths,
    complex_target,
    header_static_text,
    is_landscape,
    paragraph_text_widths,
    section_props,
)
from .ooxml import m, w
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
    mcq: McqRule | None = None
    fit: FitRule | None = None
    answers: AnswerLinesRule | None = None

    @property
    def active(self) -> bool:
        return bool(self.page or self.header or self.cleanup or self.math or self.marks
                    or self.keep or self.mcq or self.fit or self.answers)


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
                      keep if isinstance(keep, KeepRule) else None,
                      _rule(profile, "mcq", McqRule), _rule(profile, "fit", FitRule),
                      _rule(profile, "answer_lines", AnswerLinesRule))


def _rule(profile: Profile, name: str, cls: type) -> Any:
    r = profile.layout_rule(name)
    return r if isinstance(r, cls) else None


# ------------------------------------------------------------------ alignment
@dataclass
class Alignment:
    """Top-level body children of source and output and how they correspond."""

    src_kids: list[etree._Element]
    out_kids: list[etree._Element]
    blocks: list[answer_mod.Block]
    index: dict[int, int]      # source child index -> output child index
    answer_at: dict[int, int]  # block number -> output child index of its answer paragraph
    consistent: bool           # the output has exactly the expected number of children
    _pos: dict[etree._Element, int] | None = None

    def twin(self, src_el: etree._Element) -> etree._Element | None:
        """The output element at the same place as ``src_el`` (None if it was replaced)."""
        path: list[int] = []
        el = src_el
        while el.getparent() is not None and el.getparent().tag != w("body"):
            parent = el.getparent()
            path.append([c for c in parent if isinstance(c.tag, str)].index(el))
            el = parent
        if self._pos is None:
            self._pos = {k: i for i, k in enumerate(self.src_kids)}
        i = self._pos.get(el)
        if i is None or any(b.start <= i < b.end for b in self.blocks):
            return None
        j = self.index.get(i)
        if j is None or j >= len(self.out_kids):
            return None
        node = self.out_kids[j]
        for k in reversed(path):
            kids = [c for c in node if isinstance(c.tag, str)]
            if k >= len(kids):
                return None
            node = kids[k]
        return node


def align(src_doc: etree._Element | None, out_doc: etree._Element | None,
          diff: LayoutDiff) -> Alignment:
    """Map source children to output children using the answer-lines plan of the SOURCE."""
    src_kids = answer_mod.body_children(src_doc) if src_doc is not None else []
    out_kids = answer_mod.body_children(out_doc) if out_doc is not None else []
    blocks = answer_mod.plan(src_doc, diff.answers) if (diff.answers and src_doc is not None) else []
    starts = {b.start: n for n, b in enumerate(blocks)}
    index: dict[int, int] = {}
    answer_at: dict[int, int] = {}
    shift = 0
    i = 0
    while i < len(src_kids):
        if i in starts:
            n = starts[i]
            b = blocks[n]
            answer_at[n] = i - shift
            for k in range(b.start, b.end):
                index[k] = i - shift
            shift += b.end - b.start - 1
            i = b.end
            continue
        index[i] = i - shift
        i += 1
    return Alignment(src_kids, out_kids, blocks, index, answer_at,
                     len(out_kids) == len(src_kids) - shift)


def fit_plan(al: Alignment, src_doc: etree._Element | None, out_doc: etree._Element | None,
             diff: LayoutDiff) -> tuple[list[fit_mod.TablePlan], list[fit_mod.PicturePlan]]:
    """Fit plan from the SOURCE structure and the OUTPUT section widths (L1 checks those)."""
    if diff.fit is None or src_doc is None or out_doc is None:
        return [], []
    widths = child_text_widths(out_doc)

    def width_of(i: int) -> int:
        j = al.index.get(i)
        return widths.get(al.out_kids[j], 9972) if j is not None and j < len(al.out_kids) else 9972
    return fit_mod.plan(src_doc, width_of)


PLACEHOLDER = "{urn:exam-formatter:verify}answer-block"


def placeholder() -> etree._Element:
    """The empty paragraph that stands for one answer block in both views (S1/C1 skip it)."""
    p = etree.Element(w("p"))
    p.set(PLACEHOLDER, "1")
    return p


def _drop_keep_lines(p: etree._Element) -> None:
    ppr = p.find(w("pPr"))
    if ppr is not None:
        for el in ppr.findall(w("keepLines")):
            ppr.remove(el)
        if len(ppr) == 0 and not ppr.attrib:
            p.remove(ppr)


def align_views(src_view: dict[str, etree._Element], out_view: dict[str, etree._Element],
                al: Alignment, diff: LayoutDiff, key_of: Any,
                fits: tuple[list[fit_mod.TablePlan], list[fit_mod.PicturePlan]]) -> None:
    """In place: drop fitted widths, undo MCQ line breaks/separators (normal form) and turn
    every answer block and its answer paragraph into one placeholder paragraph."""
    sdoc, odoc = src_view.get("word/document.xml"), out_view.get("word/document.xml")
    if sdoc is None or odoc is None:
        return
    s_kids, o_kids = answer_mod.body_children(sdoc), answer_mod.body_children(odoc)
    if len(s_kids) != len(al.src_kids) or len(o_kids) != len(al.out_kids):
        return

    def out_at(i: int) -> etree._Element | None:
        j = al.index.get(i)
        return o_kids[j] if j is not None and j < len(o_kids) else None

    tables, pictures = fits
    for t in tables:
        fit_mod.strip_widths(s_kids[t.index])
        o = out_at(t.index)
        if o is not None:
            fit_mod.strip_widths(o)
    for pp in pictures:
        for el in (s_kids[pp.index], out_at(pp.index)):
            pics = fit_mod.inline_pictures(el) if el is not None else []
            if pp.ordinal < len(pics):
                fit_mod.strip_widths(pics[pp.ordinal])
    if diff.mcq is not None:
        for i, sp in enumerate(s_kids):
            plan = mcq_mod.split_plan(sp) if sp.tag == w("p") else None
            o = out_at(i)
            if not plan or o is None:
                continue
            a, b = mcq_mod.normal_form(sp, plan, key_of), mcq_mod.normal_form(o, None, key_of)
            _drop_keep_lines(a)
            _drop_keep_lines(b)
            sp.getparent().replace(sp, a)
            o.getparent().replace(o, b)
            s_kids[i] = a
            o_kids[o_kids.index(o)] = b
    for n in sorted(range(len(al.blocks)), reverse=True):
        b = al.blocks[n]
        j = al.answer_at[n]
        if j < len(o_kids) and answer_mod.is_answer_paragraph(o_kids[j]):
            o_kids[j].getparent().replace(o_kids[j], placeholder())
        first = s_kids[b.start]
        first.getparent().replace(first, placeholder())
        for el in s_kids[b.start + 1:b.end]:
            el.getparent().remove(el)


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


def keep_plan(output: DocxPackage, out_doc: etree._Element, diff: LayoutDiff) -> dict:
    """The keep plan of the OUTPUT document (it depends only on text, numbering and order,
    which I1-I4 prove unchanged, and on the answer paragraphs, which L11 proves)."""
    numbering = (parse_xml(output.parts["word/numbering.xml"], "word/numbering.xml")
                 if "word/numbering.xml" in output.parts else None)
    return keep_mod.plan(out_doc, numbering, mcq=diff.mcq is not None)


def strip_keep(src_view: dict[str, etree._Element], out_view: dict[str, etree._Element],
               diff: LayoutDiff, output: DocxPackage) -> None:
    """In place: drop keepNext/keepLines on paragraphs the keep rule plans (matched by xpath;
    the views are aligned, so the output paths name the same paragraphs on both sides)."""
    if diff.keep is None or "word/document.xml" not in src_view:
        return
    out_doc = parse_xml(output.parts["word/document.xml"], "word/document.xml")
    paths = {out_doc.getroottree().getpath(p) for p in keep_plan(output, out_doc, diff)}
    for view in (src_view, out_view):
        root = view.get("word/document.xml")
        if root is None:
            continue
        tree = root.getroottree()
        for p in list(root.iter(w("p"))):
            if tree.getpath(p) in paths:
                keep_mod.strip(p)


def cleaned_rpr(rpr: etree._Element | None, rule: CleanupRule) -> bytes:
    """c14n of ``rpr`` without what the cleanup rule may remove (S1 for right-to-left runs)."""
    if rpr is None:
        return b""
    r = copy.deepcopy(rpr)
    for tag, on in (("highlight", rule.remove_highlight), ("shd", rule.remove_run_shading),
                    ("color", rule.black_text)):
        if on:
            for el in r.findall(w(tag)):
                r.remove(el)
    return b"" if len(r) == 0 and not r.attrib else etree.tostring(r, method="c14n")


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
    if rule.remove_page_breaks:
        # Removed from BOTH views: the output no longer has them, so taking them out of the
        # source view is what lets I1-I4 still compare the text and structure exactly.
        for ppr in list(root.iter(w("pPr"))):
            gone = False
            for el in ppr.findall(w("pageBreakBefore")):
                ppr.remove(el)
                gone = True
            # A pPr that held nothing but the break is dropped, so that the source view
            # and the output agree element for element under c14n.
            if gone and len(ppr) == 0 and not ppr.attrib and ppr.getparent() is not None:
                ppr.getparent().remove(ppr)


# ------------------------------------------------------------------ L checks
def layout_checks(source: DocxPackage, output: DocxPackage, profile: Profile,
                  out_parsed: dict[str, etree._Element], diff: LayoutDiff,
                  meta: LayoutMeta | None, check_cls: Any, al: Alignment | None = None,
                  src_parsed: dict[str, etree._Element] | None = None,
                  key_of: Any = None) -> list[Any]:
    """L1-L13. Returns ``Check`` objects (class passed in to avoid an import cycle)."""
    C = check_cls
    if src_parsed is None:
        src_parsed = {"word/document.xml": parse_xml(source.parts["word/document.xml"],
                                                     "word/document.xml")}
    if al is None:
        al = align(src_parsed.get("word/document.xml"), out_parsed.get("word/document.xml"), diff)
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

    src_doc = src_parsed.get("word/document.xml")
    keyf = key_of or (lambda r: b"" if r is None else etree.tostring(r, method="c14n"))
    if diff.marks is not None and doc is not None and src_doc is not None:
        widths = paragraph_text_widths(doc)
        bad = total = 0
        for p in src_doc.iter(w("p")):
            if marks_mod.candidate(p) is None:
                continue
            total += 1
            twin = al.twin(p)
            if twin is not None and diff.mcq is not None and mcq_mod.split_plan(p):
                width = widths.get(twin, -1)
                twin = mcq_mod.normal_form(twin, None, keyf)  # options on their own lines
                ok = marks_mod.check(twin, width)
            else:
                ok = twin is not None and marks_mod.check(twin, widths.get(twin, -1))
            bad += not ok
        checks.append(C("L9", "Marks sit at a right tab at the text width", bad == 0,
                        f"{total - bad}/{total} marked lines"))

    if diff.keep is not None and doc is not None:
        planned = keep_plan(output, doc, diff)
        bad = sum(1 for p, g in planned.items() if not keep_mod.check(p, g))
        checks.append(C("L10", "Question lines kept with what follows", bad == 0,
                        f"{len(planned) - bad}/{len(planned)} question lines"))

    if diff.answers is not None and doc is not None:
        font, size = answer_mod.body_font(profile.enabled_rules())
        widths_c = child_text_widths(doc)
        bad = 0
        for n, blk in enumerate(al.blocks):
            j = al.answer_at.get(n)
            got = al.out_kids[j] if j is not None and j < len(al.out_kids) else None
            if got is None:
                bad += 1
                continue
            mine = copy.deepcopy(got)
            for el in list(mine.iter(w("bookmarkStart"), w("bookmarkEnd"))):
                el.getparent().remove(el)  # the LastPage bookmark may sit in the last paragraph
            want = answer_mod.build(blk.lines, widths_c.get(got, 9972), diff.answers, blk.indent,
                                    font, size, keep=answer_mod.keep_together(blk))
            bad += not answer_mod.same_xml(mine, want)
        ok = al.consistent and bad == 0
        checks.append(C("L11", "Answer lines redrawn correctly (typed lines only)", ok,
                        f"{len(al.blocks) - bad}/{len(al.blocks)} answer blocks"
                        + ("" if al.consistent else "; paragraph count differs")))

    if diff.mcq is not None and doc is not None and src_doc is not None:
        bad = total = 0
        for sp in al.src_kids:
            if sp.tag != w("p") or not mcq_mod.split_plan(sp):
                continue
            total += 1
            twin = al.twin(sp)
            bad += not (twin is not None and mcq_mod.check(sp, twin)
                        and twin.find(f"{w('pPr')}/{w('keepLines')}") is not None)
        checks.append(C("L12", "Multiple-choice options one per line", bad == 0,
                        f"{total - bad}/{total} option lines"))

    if diff.fit is not None and doc is not None and src_doc is not None:
        tables, pictures = fit_plan(al, src_doc, doc, diff)
        bad = 0
        for tp in tables:
            twin = al.twin(al.src_kids[tp.index])
            bad += not (twin is not None and fit_mod.check_scaled(al.src_kids[tp.index], twin, tp.factor))
        for pp in pictures:
            src_el = al.src_kids[pp.index]
            twin = al.twin(src_el)
            pics_s = fit_mod.inline_pictures(src_el)
            pics_o = fit_mod.inline_pictures(twin) if twin is not None else []
            bad += not (pp.ordinal < len(pics_o)
                        and fit_mod.check_scaled(pics_s[pp.ordinal], pics_o[pp.ordinal], pp.factor))
        n = len(tables) + len(pictures)
        checks.append(C("L13", "Wide tables and pictures scaled to fit, proportions kept", bad == 0,
                        f"{n - bad}/{n} resized"))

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
                    targeted = t.props is not None or (crule.complex_script and complex_target(t))
                    rpr = rpr_of(t) if targeted else None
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
