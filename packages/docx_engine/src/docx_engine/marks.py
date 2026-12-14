"""Marks flush right: "question text <whitespace> [2]" -> "question text<TAB>[2]" + right tab.

Purpose: put the marks of a question or part at the right margin, the way both of the
owner's rule books require ("marks in square brackets at a right tab at the text width").
Exam text is never changed. The only edits in an eligible paragraph are:
  * the run of spaces/tabs between the text and the marks becomes exactly one tab;
  * the paragraph's tab stops: right-side stops are dropped, inherited style stops on the
    right half are cleared, one right stop is set at the text width.
Eligibility is deliberately narrow (see ``candidate``): the paragraph ends with a
SQUARE-bracket mark such as ``[2]``, ``[1.5]``, ``[ 4 marks ]``, or a round-bracket one
that says "mark(s)"; there is whitespace before it; the paragraph holds only plain runs
(text, tabs); it is left-aligned/justified, in the body (not a table cell, header or text
box). ``f(2)`` or ``Fig (1)`` are never touched.
Inputs/outputs: lxml paragraphs. ``canonical`` gives the verifier a view in which exactly
these edits are invisible (character-level formatting and text are still compared).
Used by: layout (apply), verify_layout (I4 view + L9).
"""
from __future__ import annotations

import contextlib
import copy
import re
from dataclasses import dataclass

from lxml import etree

from .formatter import skip_reason
from .ooxml import PPR_ORDER, insert_ordered, w

MARKS_RE = re.compile(
    r"(\[\s*\d{1,3}(?:\.\d)?\s*(?:marks?)?\s*\]|\(\s*\d{1,3}(?:\.\d)?\s*marks?\s*\))\.?$", re.I)
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
_RUN_CHILDREN = {w("rPr"), w("t"), w("tab")}
_P_CHILDREN = {w("pPr"), w("r"), w("proofErr"), w("bookmarkStart"), w("bookmarkEnd")}


@dataclass
class Unit:
    """One character of a paragraph: a text char (``el`` = w:t, ``i`` = offset) or a tab."""

    ch: str
    el: etree._Element
    i: int
    run: etree._Element


def units(p: etree._Element) -> list[Unit] | None:
    """Character units of a plain paragraph, or None if it holds anything else."""
    out: list[Unit] = []
    for child in p:
        if not isinstance(child.tag, str):
            continue
        if child.tag not in _P_CHILDREN:
            return None
        if child.tag != w("r"):
            continue
        for el in child:
            if el.tag not in _RUN_CHILDREN:
                return None
            if el.tag == w("t"):
                out.extend(Unit(c, el, i, child) for i, c in enumerate(el.text or ""))
            elif el.tag == w("tab"):
                out.append(Unit("\t", el, -1, child))
        if skip_reason(child, False) is not None:  # symbol / complex-script runs: hands off
            return None
    return out


def candidate(p: etree._Element) -> tuple[list[Unit], int, int] | None:
    """(units, gap_start, marks_start) when ``p`` is eligible, else None."""
    if any(a.tag in (w("tc"), w("txbxContent")) for a in p.iterancestors()):
        return None
    jc = p.find(f"{w('pPr')}/{w('jc')}")
    if jc is not None and jc.get(w("val")) in ("right", "end", "center"):
        return None
    bidi = p.find(f"{w('pPr')}/{w('bidi')}")
    if bidi is not None and (bidi.get(w("val")) or "1").lower() not in ("0", "false", "off"):
        return None  # right-to-left paragraph: tab stops run from the right; leave as typed
    us = units(p)
    if not us:
        return None
    text = "".join(u.ch for u in us)
    end = len(text.rstrip(" "))
    m = MARKS_RE.search(text[:end])
    if not m:
        return None
    pre = text[:m.start()]
    core = pre.rstrip(" \t")
    if not core.strip() or core == pre:  # needs real text and some whitespace before marks
        return None
    if end != len(text):  # trailing spaces after the marks: leave the paragraph alone
        return None
    return us, len(core), m.start()


def _strip_gap(us: list[Unit], gap_start: int, marks_start: int) -> None:
    """Remove the whitespace units in [gap_start, marks_start) from the XML."""
    by_t: dict[etree._Element, set[int]] = {}
    for u in us[gap_start:marks_start]:
        if u.el.tag == w("tab"):
            u.run.remove(u.el)
        else:
            by_t.setdefault(u.el, set()).add(u.i)
    for t, idx in by_t.items():
        t.text = "".join(c for i, c in enumerate(t.text or "") if i not in idx)
    for u in us[gap_start:marks_start]:
        run = u.run
        if run.getparent() is not None and not any(
                c.tag in (w("tab"),) or (c.tag == w("t") and c.text) for c in run):
            run.getparent().remove(run)


def canonical(p: etree._Element, key_of=None) -> etree._Element:
    """Copy of an eligible paragraph with the gap removed, tabs dropped from pPr and runs
    merged when ``key_of(rPr)`` is equal (default: exact rPr). Two paragraphs that differ
    only by the marks edit (and by rules whose markup ``key_of`` ignores) have identical
    canonical forms."""
    q = copy.deepcopy(p)
    found = candidate_detached(q)
    if found is None:
        return q
    us, gap_start, marks_start = found
    _strip_gap(us, gap_start, marks_start)
    for pr in q.findall(w("proofErr")):
        q.remove(pr)
    ppr = q.find(w("pPr"))
    if ppr is not None:
        for tabs in ppr.findall(w("tabs")):
            ppr.remove(tabs)
        if len(ppr) == 0 and not ppr.attrib:
            q.remove(ppr)
    # merge: rebuild runs from (rPr, piece) pairs
    pieces: list[tuple[bytes, etree._Element | None, str]] = []
    for run in q.findall(w("r")):
        rpr = run.find(w("rPr"))
        key = key_of(rpr) if key_of is not None else (
            b"" if rpr is None else etree.tostring(rpr, method="c14n"))
        for el in run:
            if el.tag == w("t") and el.text:
                pieces.append((key, rpr, el.text))
            elif el.tag == w("tab"):
                pieces.append((key, rpr, "\t"))
        q.remove(run)
    merged: list[list] = []
    for key, rpr, s in pieces:
        if merged and merged[-1][0] == key:
            merged[-1][2] += s
        else:
            merged.append([key, rpr, s])
    for _key, rpr, s in merged:
        run = etree.SubElement(q, w("r"))
        if rpr is not None:
            run.append(copy.deepcopy(rpr))
        etree.SubElement(run, w("t")).text = s
    return q


def candidate_detached(p: etree._Element) -> tuple[list[Unit], int, int] | None:
    """``candidate`` for a copied paragraph (ancestor checks already done on the original)."""
    jc = p.find(f"{w('pPr')}/{w('jc')}")
    if jc is not None and jc.get(w("val")) in ("right", "end", "center"):
        return None
    bidi = p.find(f"{w('pPr')}/{w('bidi')}")
    if bidi is not None and (bidi.get(w("val")) or "1").lower() not in ("0", "false", "off"):
        return None  # right-to-left paragraph: tab stops run from the right; leave as typed
    us = units(p)
    if not us:
        return None
    text = "".join(u.ch for u in us)
    m = MARKS_RE.search(text)
    if not m:
        return None
    core = text[:m.start()].rstrip(" \t")
    if not core.strip() or len(core) == m.start():
        return None
    return us, len(core), m.start()


def style_tab_positions(styles: etree._Element | None, style_id: str | None) -> list[int]:
    """Tab stop positions a paragraph inherits through its style chain (basedOn)."""
    if styles is None:
        return []
    by_id = {s.get(w("styleId")): s for s in styles.iter(w("style"))}
    if style_id is None:
        default = next((s for s in styles.iter(w("style"))
                        if s.get(w("type")) == "paragraph" and s.get(w("default")) in ("1", "true")), None)
        style_id = default.get(w("styleId")) if default is not None else None
    out: list[int] = []
    seen: set[str] = set()
    while style_id and style_id in by_id and style_id not in seen:
        seen.add(style_id)
        st = by_id[style_id]
        for tab in st.iterfind(f"{w('pPr')}/{w('tabs')}/{w('tab')}"):
            with contextlib.suppress(ValueError):
                out.append(int(tab.get(w("pos")) or 0))
        based = st.find(w("basedOn"))
        style_id = based.get(w("val")) if based is not None else None
    return out


def apply(p: etree._Element, text_width: int, styles: etree._Element | None) -> bool:
    """Edit an eligible paragraph in place. Returns True if it changed."""
    found = candidate(p)
    if found is None:
        return False
    us, gap_start, marks_start = found
    before = etree.tostring(p)
    marks_unit = us[marks_start]
    _strip_gap(us, gap_start, marks_start)
    # split the run that holds the marks so a tab run can sit right before them
    run, t = marks_unit.run, marks_unit.el
    idx = marks_unit.i - sum(1 for u in us[gap_start:marks_start] if u.el is t and u.i < marks_unit.i)
    rpr = run.find(w("rPr"))
    tab_run = etree.Element(w("r"))
    if rpr is not None:
        tab_run.append(copy.deepcopy(rpr))
    etree.SubElement(tab_run, w("tab"))
    head = etree.Element(w("r"))
    if rpr is not None:
        head.append(copy.deepcopy(rpr))
    for el in list(run):
        if el is t:
            break
        if el.tag != w("rPr"):
            head.append(el)  # moves the element out of ``run``
    if idx > 0:
        ht = etree.SubElement(head, w("t"))
        ht.text = (t.text or "")[:idx]
        if ht.text != ht.text.strip():
            ht.set(XML_SPACE, "preserve")
        t.text = (t.text or "")[idx:]
    if len(head) > (0 if rpr is None else 1):
        run.addprevious(head)
    run.addprevious(tab_run)
    # tab stops: keep left stops on the left half, clear inherited right-half stops
    ppr = p.find(w("pPr"))
    if ppr is None:
        ppr = etree.Element(w("pPr"))
        p.insert(0, ppr)
    half = text_width // 2
    kept: list[tuple[str, int, str | None]] = []
    old = ppr.find(w("tabs"))
    if old is not None:
        for tab in old.findall(w("tab")):
            try:
                pos = int(tab.get(w("pos")) or 0)
            except ValueError:
                continue
            if tab.get(w("val")) in ("left", "start", "num", "bar") and pos < half:
                kept.append((tab.get(w("val")) or "left", pos, tab.get(w("leader"))))
        ppr.remove(old)
    sid_el = ppr.find(w("pStyle"))
    clears = sorted({pos for pos in style_tab_positions(styles, sid_el.get(w("val")) if sid_el is not None else None)
                     if pos >= half and pos != text_width})
    tabs = etree.Element(w("tabs"))
    entries = [(pos, "left" if v == "start" else v, ld) for v, pos, ld in kept]
    entries += [(pos, "clear", None) for pos in clears]
    entries.append((text_width, "right", None))
    for pos, val, leader in sorted(entries):
        tab = etree.SubElement(tabs, w("tab"))
        tab.set(w("val"), val)
        if leader:
            tab.set(w("leader"), leader)
        tab.set(w("pos"), str(pos))
    insert_ordered(ppr, tabs, PPR_ORDER)
    return etree.tostring(p) != before


def check(p: etree._Element, text_width: int) -> bool:
    """L9: one tab right before the marks, and a right stop at the text width."""
    us = units(p)
    if not us:
        return False
    text = "".join(u.ch for u in us)
    m = MARKS_RE.search(text)
    if not m or m.start() == 0 or text[m.start() - 1] != "\t" or (
            m.start() > 1 and text[m.start() - 2] in " \t"):
        return False
    stops = p.findall(f"{w('pPr')}/{w('tabs')}/{w('tab')}")
    right = [s for s in stops if s.get(w("val")) in ("right", "end")]
    return (len(right) == 1 and right[0].get(w("pos")) == str(text_width)
            and all(int(s.get(w("pos")) or 0) <= text_width for s in stops if s.get(w("val")) != "clear"))
