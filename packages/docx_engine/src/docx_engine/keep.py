"""Keep-together: a question or part line is never left alone at the bottom of a page.

Purpose: both of the owner's rule books require that a question line stays on the same
page as what follows it (keep-with-next). This module decides, deterministically and from
the paragraph text/numbering alone, which body paragraphs start a question or part, and
gives them ``w:keepNext`` (glue to the next paragraph) and ``w:keepLines`` (never split);
the first blank answer-space lines after a start also get ``w:keepNext``.
Exam text is never changed: only those two paragraph properties are written.

Levels: "Q1"/"1."/"1)" = 0, "(a)"/"a)"/"a." = 1, "(i)"/"i."/"ii)" = 2; auto-numbered
paragraphs use their list level (``w:ilvl``). A start line is glued to the next paragraph
(and through up to three blank answer-space lines) unless that paragraph starts a sibling
or a higher-level item (so chains stay short and
Word can always honour them), and never to a picture taller than 4.5 in, so the rule can
never leave half a page empty (owner 2026-12-14). Questions themselves still flow across
pages; only a lone question line is prevented. Lines that end with marks such as ``[2]`` also count as
starts. Table cells and text boxes are left alone.
Urdu papers: "sawal 1" / "sawal number 1" / "1" + Urdu full stop are level 0 and the letter
labels "(alif)", "(be)" ... (in Urdu script) are level 1.
Answer lines drawn by answer_lines.py are not blank space: a question stays glued to them and
they are never glued onward. MCQ (engine 0.3.0, when the MCQ rule is on): an option group
(mcq.groups: "(a) ..", "(b) .." lines or a lettered Word list, 2-6 options) is glued
together and to the line before it, so a question never splits from its options.
Used by: layout (apply), verify_layout (view + L10).
"""
from __future__ import annotations

import re

from lxml import etree

from . import mcq as mcq_mod
from .answer_lines import is_answer_paragraph
from .marks import MARKS_RE
from .ooxml import PPR_ORDER, insert_ordered, w

_ROMAN = r"(?:i{1,3}|iv|v|vi{1,3}|ix|x)"
_UR_Q = "\u0633\u0648\u0627\u0644"            # "sawal" (question)
_UR_NO = "\u0646\u0645\u0628\u0631"           # "number"
_UR_STOP = "\u06d4"                          # Urdu full stop
_UR_PART = "(?:\u0627\u0644\u0641|\u0628|\u062c|\u062f|\u06c1|\u0648|\u0632)"  # alif, be, jeem, daal ...
MAX_OPTION_GROUP = 6
LEVELS = (
    (0, re.compile(r"^\s*(?:Q(?:uestion)?\s*\.?\s*\d{1,2}\s*[.):]?|\d{1,2}\s*[.)])(?:\s|$)", re.I)),
    (0, re.compile(rf"^\s*(?:{_UR_Q}\s*(?:{_UR_NO}\s*)?[:.]?\s*\d{{1,2}}\s*[.):{_UR_STOP}]?|\d{{1,2}}\s*{_UR_STOP})(?:\s|$)")),
    (2, re.compile(rf"^\s*(?:\(\s*{_ROMAN}\s*\)|{_ROMAN}\s*[.)])(?:\s|$)")),
    (1, re.compile(r"^\s*(?:\(\s*[a-h]\s*\)|[a-h]\s*[.)])(?:\s|$)")),
    (1, re.compile(rf"^\s*(?:\(\s*{_UR_PART}\s*\)|{_UR_PART}\s*[{_UR_STOP})])(?:\s|$)")),
)


def _text(p: etree._Element) -> str:
    out: list[str] = []
    for el in p.iter(w("t"), w("tab")):
        if el.tag == w("t"):
            out.append(el.text or "")
        elif el.getparent() is not None and el.getparent().tag == w("r"):
            out.append("\t")
    return "".join(out)


def level(p: etree._Element) -> int | None:
    """Question level of a start line, or None if ``p`` does not start a question/part."""
    ilvl = p.find(f"{w('pPr')}/{w('numPr')}/{w('ilvl')}")
    num = p.find(f"{w('pPr')}/{w('numPr')}/{w('numId')}")
    text = _text(p)
    for lv, rx in LEVELS:
        if rx.match(text):
            return lv
    if num is not None and num.get(w("val")) not in (None, "0"):
        try:
            return int(ilvl.get(w("val"))) if ilvl is not None else 0
        except (TypeError, ValueError):
            return 0
    if text.strip() and MARKS_RE.search(text.rstrip()):
        return 9  # a marks line with no label: glue it to what follows
    return None


def _body_paragraphs(doc: etree._Element) -> list[etree._Element]:
    body = doc.find(w("body"))
    if body is None:
        return []
    return [p for p in body if p.tag == w("p")]


ANSWER_SPACE_LINES = 3  # blank answer lines that travel with their question line
# Owner 2026-12-14: never leave half a page empty. A question line is NOT glued to a block
# holding a picture taller than this (a Legal text area is about 12 in tall), so keeping a
# question with its diagram can never push more than about 40% of a page to the next one.
MAX_GLUED_PICTURE_EMU = int(4.5 * 914400)
_WP_EXTENT = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent"


def _tall_picture(block: etree._Element) -> bool:
    for ext in block.iter(_WP_EXTENT):
        try:
            if int(ext.get("cy", "0")) > MAX_GLUED_PICTURE_EMU:
                return True
        except ValueError:
            return True  # unreadable size: do not glue
    return False


def _blank(p: etree._Element) -> bool:
    if is_answer_paragraph(p):
        return False  # dotted answer lines are content, not spare space
    return (not _text(p).strip() and p.find(f".//{w('drawing')}") is None
            and p.find(f".//{w('pict')}") is None and p.find(f".//{w('object')}") is None
            and p.find(f"{w('pPr')}/{w('sectPr')}") is None)


def plan(doc: etree._Element, numbering: etree._Element | None = None,
         mcq: bool = False) -> dict[etree._Element, tuple[bool, bool]]:
    """{paragraph: (keepNext, is_start)} for top-level body paragraphs.

    A question/part start is glued to the next paragraph unless that starts a sibling or
    higher item. When the start is followed by blank answer-space paragraphs, the first
    ``ANSWER_SPACE_LINES`` of them travel with it (the question never sits alone at the
    bottom of a page above its answer space)."""
    paras = _body_paragraphs(doc)
    out: dict[etree._Element, tuple[bool, bool]] = {}
    for i, p in enumerate(paras):
        if p.find(f".//{w('txbxContent')}") is not None or p.find(f"{w('pPr')}/{w('sectPr')}") is not None:
            continue
        lv = level(p)
        if lv is None:
            continue
        sib = p.getnext()
        nxt = paras[i + 1] if i + 1 < len(paras) and sib is paras[i + 1] else None
        glue = False
        if sib is not None and _tall_picture(sib):
            glue = False  # a very tall picture moves alone (no half-empty page)
        elif nxt is not None:
            nl = level(nxt)
            # glue to plain content, to a deeper part, or to an "Answer ..... [2]" line
            glue = nl is None or (nl > lv and nl != 9) or (nl == 9 and lv != 9)
        elif sib is not None and sib.tag == w("tbl"):
            glue = True  # a question line stays with the table right under it
        out[p] = (glue, True)
        if glue and nxt is not None and _blank(nxt):
            j = i + 1
            while (j + 1 < len(paras) and j - i < ANSWER_SPACE_LINES and _blank(paras[j])
                   and paras[j].getnext() is paras[j + 1] and paras[j] not in out):
                out[paras[j]] = (True, False)
                j += 1
    # Owner rule (2026-12-22): a question must never sit alone at the foot of a page above
    # its answer space. The loop above only glues paragraphs it recognises as a question or
    # part start, and on real papers it missed some. Whatever the line looks like, if a
    # block of answer lines follows it directly, the two travel together.
    for i, p in enumerate(paras):
        nxt = paras[i + 1] if i + 1 < len(paras) else None
        if nxt is None or p.getnext() is not nxt or _blank(p):
            continue
        if is_answer_paragraph(nxt):
            out[p] = (True, out.get(p, (False, False))[1])
    if mcq:
        _glue_option_groups(paras, out, numbering)
    return out


def _glue_option_groups(paras: list[etree._Element], out: dict[etree._Element, tuple[bool, bool]],
                        numbering: etree._Element | None) -> None:
    """Glue each option group together and to the paragraph before it (in place)."""
    letters = mcq_mod.letter_lists(numbering)
    groups = [(i, j) for i, j in mcq_mod.groups(paras, _text, letters)
              if j - i + 1 <= MAX_OPTION_GROUP]
    ends = {j for _, j in groups}
    for i, j in groups:
        if any(_tall_picture(paras[k]) for k in range(i, j + 1)):
            continue
        for k in range(i, j):
            out[paras[k]] = (True, out.get(paras[k], (False, False))[1])
        # the stem: the paragraph straight before the group (over at most two blank lines)
        k = i - 1
        chain = []
        while k >= 0 and paras[k].getnext() is paras[k + 1]:
            chain.append(paras[k])
            if not _blank(paras[k]) or len(chain) > 2:
                break
            k -= 1
        if not chain or _blank(chain[-1]) or k in ends or _tall_picture(chain[-1]) \
                or chain[-1].find(f"{w('pPr')}/{w('sectPr')}") is not None \
                or chain[-1].find(f".//{w('txbxContent')}") is not None:
            continue
        for q in chain:
            out[q] = (True, out.get(q, (False, False))[1])


def apply(doc: etree._Element, numbering: etree._Element | None = None, mcq: bool = False) -> int:
    """Write keepNext/keepLines per ``plan``. Returns the number of paragraphs changed."""
    changed = 0
    for p, (glue, is_start) in plan(doc, numbering, mcq).items():
        before = etree.tostring(p.find(w("pPr"))) if p.find(w("pPr")) is not None else b""
        ppr = p.find(w("pPr"))
        if ppr is None:
            ppr = etree.Element(w("pPr"))
            p.insert(0, ppr)
        props = (("keepNext", glue), ("keepLines", True)) if is_start else (("keepNext", True),)
        for tag, on in props:
            for el in ppr.findall(w(tag)):
                ppr.remove(el)
            if on:
                insert_ordered(ppr, etree.Element(w(tag)), PPR_ORDER)
        if etree.tostring(ppr) != before:
            changed += 1
    return changed


def strip(p: etree._Element) -> None:
    """Verifier view: drop the two properties this rule may write."""
    ppr = p.find(w("pPr"))
    if ppr is None:
        return
    for tag in ("keepNext", "keepLines"):
        for el in ppr.findall(w(tag)):
            ppr.remove(el)
    if len(ppr) == 0 and not ppr.attrib:
        p.remove(ppr)


def check(p: etree._Element, planned: tuple[bool, bool]) -> bool:
    """L10: the paragraph carries exactly the planned keep properties."""
    glue, is_start = planned
    ppr = p.find(w("pPr"))
    has = lambda tag: ppr is not None and any(  # noqa: E731
        (el.get(w("val")) or "1") not in ("0", "false", "off") for el in ppr.findall(w(tag)))
    return has("keepNext") == glue and (has("keepLines") or not is_start)
