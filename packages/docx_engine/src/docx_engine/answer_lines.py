"""Dotted answer lines, counted from the marks (owner decision 4-5, built 2026-12-14).

What it does: when a question or part ends with marks such as ``[2]`` and is followed straight
away by answer lines the teacher typed (a paragraph of dots or underscores, or of underlined
tabs/spaces, or a leader tab), that block of answer-line paragraphs is replaced by ONE
paragraph holding N dotted lines, where N comes from the marks (default 1 mark -> 2 lines,
2 -> 3, 3 -> 4, then one more line per mark, at most 12).
What it never does:
  * it never adds answer lines to a question that has none (working space left blank, a
    table, a picture, "Answer ........ [2]" or "Rf value = ____" lines stay exactly as typed);
  * it never removes a paragraph that holds a letter, digit, picture, equation, field,
    bookmark, numbering or a section break: only dots, underscores, dashes, spaces and tabs;
  * it never changes the question paragraph.
The new paragraph has no text: each line is a tab with a dot leader to a right tab stop at the
text width, separated by line breaks; exact line height ``line_pitch`` (24 pt by default),
12 pt of space after the block, keep-lines so a block never splits across pages, indented like
the first replaced line.
Right-to-left (Urdu) blocks get the same full-width lines without the indent.
Inputs/outputs: lxml ``w:document`` root, ``AnswerLinesRule`` -> plan / in-place edit.
Verification (verify_layout): the planned source blocks and the output answer paragraphs are
removed from both comparison views (so I1-I4 still prove every other paragraph unchanged), and
L11 rebuilds each expected answer paragraph and requires an exact match.
Used by: layout (apply), keep (recognises answer paragraphs), verify_layout (align + L11).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from lxml import etree

from .blocks import paragraph_text
from .marks import MARKS_RE
from .ooxml import PPR_ORDER, RPR_ORDER, insert_ordered, w
from .profile import AnswerLinesRule

LINE_CHARS = frozenset("._-\u2010\u2011\u2012\u2013\u2014\u2026\u00b7\u2024\u2025 \t\u00a0")
RULING_CHARS = frozenset("._\u2026\u00b7\u2024\u2025-\u2013\u2014")
MIN_RULING = 5  # at least five dots/underscores make a typed line
SPACE_AFTER = 240  # twips (12 pt) between the last answer line and the next question
_P_CHILDREN = {w("pPr"), w("r"), w("proofErr")}
_RUN_CHILDREN = {w("rPr"), w("t"), w("tab")}
_LEADERS = ("dot", "underscore", "hyphen", "middleDot", "heavy")
_MARK_NUM = re.compile(r"\d{1,3}(?:\.\d)?")


@dataclass(frozen=True)
class Block:
    """A planned replacement: body-children indices ``[start, end)`` follow ``question``."""

    question: int
    start: int
    end: int
    lines: int
    indent: int | None


def body_children(doc: etree._Element) -> list[etree._Element]:
    body = doc.find(w("body"))
    return [] if body is None else [c for c in body if isinstance(c.tag, str)]


def _flag(el: etree._Element | None) -> bool:
    return el is not None and (el.get(w("val")) or "1").lower() not in ("0", "false", "off", "none")


def _plain(p: etree._Element) -> bool:
    """Only runs of text/tabs (and spelling marks); no section break, numbering or border."""
    if p.tag != w("p"):
        return False
    for child in p:
        if not isinstance(child.tag, str):
            continue
        if child.tag not in _P_CHILDREN:
            return False
        if child.tag == w("r") and any(isinstance(e.tag, str) and e.tag not in _RUN_CHILDREN for e in child):
            return False
    ppr = p.find(w("pPr"))
    return ppr is None or all(ppr.find(w(t)) is None for t in ("sectPr", "numPr", "pBdr", "framePr"))


def is_blank(p: etree._Element) -> bool:
    """An empty plain paragraph (no characters at all)."""
    return _plain(p) and paragraph_text(p) == ""


def is_line_paragraph(p: etree._Element) -> bool:
    """A plain paragraph that only draws an answer line (no letters, digits or objects)."""
    if not _plain(p):
        return False
    text = paragraph_text(p)
    if not text or any(c not in LINE_CHARS for c in text):
        return False
    if sum(1 for c in text if c in RULING_CHARS) >= MIN_RULING:
        return True
    for run in p.iter(w("r")):  # underlined tabs/spaces
        u = run.find(f"{w('rPr')}/{w('u')}")
        if u is not None and (u.get(w("val")) or "single") != "none" and any(
                e.tag == w("tab") or (e.tag == w("t") and (e.text or "").strip(" \u00a0") == "" and e.text)
                for e in run):
            return True
    tabs = p.findall(f"{w('pPr')}/{w('tabs')}/{w('tab')}")
    return "\t" in text and any((t.get(w("leader")) or "none") in _LEADERS for t in tabs)


def is_answer_paragraph(p: etree._Element) -> bool:
    """True for a paragraph drawn as answer lines with leader tabs (ours or the teacher's):
    no characters, only tabs and line breaks, and a right tab stop with a leader."""
    if p.tag != w("p") or paragraph_text(p).replace("\t", "").replace("\n", ""):
        return False
    runs = p.findall(w("r"))
    if not runs or not any(r.find(w("tab")) is not None for r in runs):
        return False
    if any(isinstance(e.tag, str) and e.tag not in (w("rPr"), w("tab"), w("br")) for r in runs for e in r):
        return False
    return any(t.get(w("val")) in ("right", "end") and (t.get(w("leader")) or "none") in _LEADERS
               for t in p.findall(f"{w('pPr')}/{w('tabs')}/{w('tab')}"))


def marks_value(p: etree._Element) -> float | None:
    """The marks a question line ends with (``[2]``, ``[1.5]``, ``( 4 marks )``), or None."""
    if p.tag != w("p"):
        return None
    text = paragraph_text(p).rstrip(" \t\u00a0")
    m = MARKS_RE.search(text)
    if not m or not text[:m.start()].strip(" \t\u00a0.") or is_line_paragraph(p):
        return None
    n = _MARK_NUM.search(m.group(1))
    if n is None:
        return None
    try:
        value = float(n.group(0))
    except ValueError:  # pragma: no cover - the regex only matches digits
        return None
    return value if value > 0 else None


def lines_for(marks: float, rule: AnswerLinesRule) -> int:
    """Number of dotted lines for ``marks`` under ``rule`` (whole marks, rounded up)."""
    n = max(1, math.ceil(marks - 1e-9))
    table = {int(k): v for k, v in rule.lines_by_marks.items()}
    if n in table:
        lines = table[n]
    else:
        top = max(table)
        lines = table[top] + (n - top) * rule.extra_lines_per_mark if n > top else table[min(table)]
    return max(1, min(lines, rule.max_lines))


def _indent(p: etree._Element) -> int | None:
    ppr = p.find(w("pPr"))
    if ppr is None or _flag(ppr.find(w("bidi"))):
        return None
    ind = ppr.find(w("ind"))
    if ind is None:
        return None
    raw = ind.get(w("left")) or ind.get(w("start"))
    try:
        val = int(raw) if raw is not None else 0
    except ValueError:
        return None
    return val if val > 0 else None


def plan(doc: etree._Element, rule: AnswerLinesRule) -> list[Block]:
    """Blocks to replace, in document order (computed from text and structure only)."""
    kids = body_children(doc)
    out: list[Block] = []
    i = 0
    while i < len(kids):
        mv = marks_value(kids[i])
        if mv is None:
            i += 1
            continue
        start = i + 1
        k = start
        if k < len(kids) and is_blank(kids[k]) and k + 1 < len(kids) and is_line_paragraph(kids[k + 1]):
            k += 1  # one empty line between the question and its lines
        if k >= len(kids) or not is_line_paragraph(kids[k]):
            i += 1
            continue
        first_line = kids[k]
        end = k
        while end < len(kids) and (is_line_paragraph(kids[end]) or (
                is_blank(kids[end]) and end + 1 < len(kids) and is_line_paragraph(kids[end + 1]))):
            end += 1
        out.append(Block(i, start, end, lines_for(mv, rule), _indent(first_line)))
        i = end

    # Lines the teacher typed that follow no question ending in marks: the continuation
    # space at the end of a question, and the lined pages at the back of a booklet. The
    # rule used to ignore these entirely, so they stayed exactly as typed -- usually too
    # tight to write on. They are redrawn at the profile's line pitch with EXACTLY the
    # number of lines that were typed: nothing is invented and nothing is taken away.
    covered = {j for b in out for j in range(b.start, b.end)}
    i = 0
    while i < len(kids):
        if i in covered or not is_line_paragraph(kids[i]):
            i += 1
            continue
        end, count = i, 0
        while end < len(kids) and end not in covered:
            if is_line_paragraph(kids[end]):
                count += 1
                end += 1
            elif (is_blank(kids[end]) and end + 1 < len(kids) and end + 1 not in covered
                    and is_line_paragraph(kids[end + 1])):
                end += 1        # one empty line inside the block
            else:
                break
        if count:
            out.append(Block(-1, i, end, count, _indent(kids[i])))
        i = max(end, i + 1)
    out.sort(key=lambda b: b.start)
    return out


#: A block of this many lines or fewer is kept on one page with its question. A longer
#: block (a continuation block, a lined page at the back of a booklet) is allowed to split
#: across a page break: forcing thirty lines onto one page is what leaves pages half empty.
KEEP_TOGETHER_MAX = 6


def keep_together(block: Block) -> bool:
    """Whether this block must stay on one page. Derived from the block alone, so the
    formatter and the independent verifier always reach the same answer."""
    return block.question >= 0 or block.lines <= KEEP_TOGETHER_MAX


def build(lines: int, text_width: int, rule: AnswerLinesRule, indent: int | None,
          font: str | None, size_pt: float | None, keep: bool = True) -> etree._Element:
    """The answer paragraph: ``lines`` dotted lines, nothing else."""
    def rpr() -> etree._Element:
        r = etree.Element(w("rPr"))
        if font:
            rf = etree.Element(w("rFonts"))
            rf.set(w("ascii"), font)
            rf.set(w("hAnsi"), font)
            insert_ordered(r, rf, RPR_ORDER)
        if size_pt:
            sz = etree.Element(w("sz"))
            sz.set(w("val"), str(round(size_pt * 2)))
            insert_ordered(r, sz, RPR_ORDER)
        return r

    p = etree.Element(w("p"))
    ppr = etree.SubElement(p, w("pPr"))
    if keep:
        insert_ordered(ppr, etree.Element(w("keepLines")), PPR_ORDER)
    tabs = etree.Element(w("tabs"))
    tab = etree.SubElement(tabs, w("tab"))
    tab.set(w("val"), "right")
    tab.set(w("leader"), rule.leader)
    tab.set(w("pos"), str(text_width))
    insert_ordered(ppr, tabs, PPR_ORDER)
    sp = etree.Element(w("spacing"))
    for k, v in (("before", "0"), ("after", str(SPACE_AFTER)), ("line", str(rule.line_pitch)), ("lineRule", "exact")):
        sp.set(w(k), v)
    insert_ordered(ppr, sp, PPR_ORDER)
    if indent:
        ind = etree.Element(w("ind"))
        ind.set(w("left"), str(indent))
        insert_ordered(ppr, ind, PPR_ORDER)
    mark = rpr()
    if len(mark):
        insert_ordered(ppr, mark, PPR_ORDER)
    for n in range(lines):
        run = etree.SubElement(p, w("r"))
        r = rpr()
        if len(r):
            run.append(r)
        if n:
            etree.SubElement(run, w("br"))
        etree.SubElement(run, w("tab"))
    return p


def apply(doc: etree._Element, rule: AnswerLinesRule, widths: dict[etree._Element, int],
          font: str | None, size_pt: float | None) -> tuple[int, int]:
    """Replace every planned block in place. Returns (blocks replaced, paragraphs removed)."""
    kids = body_children(doc)
    blocks = plan(doc, rule)
    removed = 0
    for b in blocks:
        first = kids[b.start]
        tw = widths.get(first, 9972)
        first.addprevious(build(b.lines, tw, rule, b.indent, font, size_pt,
                                keep=keep_together(b)))
        for el in kids[b.start:b.end]:
            el.getparent().remove(el)
            removed += 1
    return len(blocks), removed


def same_xml(a: etree._Element, b: etree._Element) -> bool:
    """Structural equality (tag, attributes, text, children): namespace prefixes ignored."""
    if a.tag != b.tag or dict(a.attrib) != dict(b.attrib) or (a.text or "") != (b.text or ""):
        return False
    ka = [c for c in a if isinstance(c.tag, str)]
    kb = [c for c in b if isinstance(c.tag, str)]
    return len(ka) == len(kb) and all(same_xml(x, y) for x, y in zip(ka, kb, strict=True))


def body_font(rules: list) -> tuple[str | None, float | None]:
    """Font and size the confirmed body rule gives text (used for the dotted lines)."""
    font = size = None
    for r in rules:
        if "body" in r.scope.parts and r.scope.roles is None:
            font = r.run_properties.font or font
            size = r.run_properties.size_pt or size
    return font, size
