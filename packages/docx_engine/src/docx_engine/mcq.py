"""Multiple-choice options one per line (owner decision 7, built 2026-12-14).

Split: a paragraph whose options are typed on one line, for example
    "A. Zorium<TAB>B. Plumbite<TAB>C. Ferrovane<TAB>D. Aquasteel"   or
    "Q1. Which gas do plants absorb? (a) Oxygen (b) Carbon dioxide (c) Nitrogen (d) Helium"
becomes one option per line. Only the spaces/tab typed before each option label are taken out
and a line break (``w:br``) is put in their place, inside the SAME paragraph: no character of
the question or the options changes, labels stay as typed (A. / a) / (a) / Urdu (الف)), and
the paragraph count does not change. Labels must run in order (A, B, C, D ...), have the same
style, and follow a tab or two spaces (a single space is accepted only for three or more
labels). When the question text comes first it must end with "?", ":" or "." and the options
must start at A/a. Paragraphs with pictures, equations, fields, line breaks, symbol fonts or
more than 600 characters are left alone.
Groups (for keep.py): three or more consecutive short paragraphs typed "(a) ...", "(b) ...",
"(c) ..." or two or more consecutive items of a lettered Word list (A., B., C. ...) are an
option group and are kept on one page with their question.
Verification (verify_layout): ``normal_form`` removes the planned separators from the source
paragraph and the line breaks from the output paragraph, then merges runs, so I2/I4 compare
the text exactly; L12 checks each option now starts a line.
Used by: layout (apply), keep (groups), verify_layout (views + L12).
"""
from __future__ import annotations

import copy
import re
from collections.abc import Callable
from dataclasses import dataclass

from lxml import etree

from .formatter import is_symbol_run
from .marks import MARKS_RE
from .ooxml import PPR_ORDER, insert_ordered, w

XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
URDU_LABELS = ("\u0627\u0644\u0641", "\u0628", "\u062c", "\u062f", "\u06c1", "\u0648")
_LABEL = re.compile(
    r"\(\s*(?P<p>[A-Fa-f]|\u0627\u0644\u0641|\u0628|\u062c|\u062f|\u06c1|\u0648)\s*\)"      # (a) (A) (الف)
    r"|(?P<d>[A-Fa-f])\s*(?P<ds>[.)])(?=\s)")          # a. a) A. A)
_RUN_OK = {w("rPr"), w("t"), w("tab")}
_NODE_OK = {w("bookmarkStart"), w("bookmarkEnd")}
MAX_CHARS = 600
GROUP_MAX_CHARS = 150


@dataclass(frozen=True)
class Label:
    pos: int     # index in the paragraph text
    rank: int    # 0 for A/a/الف, 1 for B/b/ب ...
    style: str   # "(a)", "(A)", "a.", "A)", "(ur)" ...


def _labels(text: str) -> list[Label]:
    out: list[Label] = []
    for m in _LABEL.finditer(text):
        if m.start() > 0 and text[m.start() - 1] not in " \t\u00a0":
            continue
        if m.group("p"):
            ch = m.group("p")
            if ch in URDU_LABELS:
                out.append(Label(m.start(), URDU_LABELS.index(ch), "(ur)"))
            else:
                out.append(Label(m.start(), ord(ch.lower()) - 97, "(A)" if ch.isupper() else "(a)"))
        else:
            ch = m.group("d")
            out.append(Label(m.start(), ord(ch.lower()) - 97,
                             ("A" if ch.isupper() else "a") + m.group("ds")))
    return out


def _chain(labels: list[Label]) -> list[Label]:
    """Longest run of labels with one style and consecutive ranks, in text order."""
    best: list[Label] = []
    for i, first in enumerate(labels):
        chain = [first]
        for nxt in labels[i + 1:]:
            if nxt.style == first.style and nxt.rank == chain[-1].rank + 1:
                chain.append(nxt)
        if len(chain) > len(best):
            best = chain
    return best


# ------------------------------------------------------------------ paragraph model
def items(p: etree._Element) -> list[tuple] | None:
    """Character model of a plain paragraph: ("c", ch, rPr) / ("tab", "\\t", rPr) /
    ("br", "\\n", rPr) / ("node", el, None). None if it holds anything else."""
    out: list[tuple] = []
    for child in p:
        if not isinstance(child.tag, str) or child.tag == w("pPr") or child.tag == w("proofErr"):
            continue
        if child.tag in _NODE_OK:
            out.append(("node", child, None))
            continue
        if child.tag != w("r") or is_symbol_run(child):
            return None
        rpr = child.find(w("rPr"))
        for el in child:
            if not isinstance(el.tag, str) or el.tag == w("rPr"):
                continue
            if el.tag == w("t"):
                out.extend(("c", ch, rpr) for ch in (el.text or ""))
            elif el.tag == w("tab"):
                out.append(("tab", "\t", rpr))
            elif el.tag == w("br") and el.get(w("type")) in (None, "textWrapping"):
                out.append(("br", "\n", rpr))
            else:
                return None
    return out


def _text(model: list[tuple]) -> str:
    return "".join(it[1] for it in model if it[0] != "node")


def split_plan(p: etree._Element) -> list[tuple[int, int]] | None:
    """[(separator_start, label_pos)] in text positions, or None if ``p`` is not eligible."""
    if any(a.tag == w("txbxContent") for a in p.iterancestors()):
        return None
    model = items(p)
    if not model or any(it[0] == "br" for it in model):
        return None
    text = _text(model)
    if len(text) > MAX_CHARS or not text.strip():
        return None
    chain = _chain(_labels(text))
    if len(chain) < 2:
        return None
    first = chain[0]
    stem = text[:first.pos].rstrip(" \t\u00a0")
    if stem and (len(chain) < 3 or first.rank != 0 or stem[-1] not in "?:.؟"):
        return None
    out: list[tuple[int, int]] = []
    for lab in (chain if stem else chain[1:]):
        start = lab.pos
        while start > 0 and text[start - 1] in " \t\u00a0":
            start -= 1
        gap = text[start:lab.pos]
        if not gap or (gap.count("\t") == 0 and len(gap) < 2 and len(chain) < 3):
            return None
        out.append((start, lab.pos))
    return out


def candidates(doc: etree._Element) -> list[etree._Element]:
    """Top-level body paragraphs whose options can be split (tables/text boxes excluded)."""
    body = doc.find(w("body"))
    if body is None:
        return []
    return [p for p in body if p.tag == w("p") and split_plan(p)]


def _rebuild(p: etree._Element, model: list[tuple]) -> None:
    """Replace the runs of ``p`` with runs rebuilt from ``model`` (consecutive characters with
    the same run properties share one run)."""
    for child in list(p):
        if isinstance(child.tag, str) and child.tag != w("pPr"):
            p.remove(child)
    run: etree._Element | None = None
    run_key: bytes | None = None
    t: etree._Element | None = None

    def key(rpr: etree._Element | None) -> bytes:
        return b"" if rpr is None else etree.tostring(rpr, method="c14n")

    for kind, val, rpr in model:
        if kind == "node":
            p.append(val)
            run = t = None
            continue
        k = key(rpr)
        if run is None or k != run_key:
            run = etree.SubElement(p, w("r"))
            if rpr is not None:
                run.append(copy.deepcopy(rpr))
            run_key, t = k, None
        if kind == "c":
            if t is None:
                t = etree.SubElement(run, w("t"))
                t.text = ""
            t.text = (t.text or "") + val
            if t.text != t.text.strip():
                t.set(XML_SPACE, "preserve")
        else:
            etree.SubElement(run, w("tab" if kind == "tab" else "br"))
            t = None


def _char_index(model: list[tuple]) -> list[int]:
    """Model index of every text position."""
    return [i for i, it in enumerate(model) if it[0] != "node"]


def apply(p: etree._Element) -> bool:
    """Split ``p`` in place when eligible. Returns True if it changed."""
    plan = split_plan(p)
    if not plan:
        return False
    model = items(p)
    assert model is not None
    idx = _char_index(model)
    drop: set[int] = set()
    brk: dict[int, etree._Element | None] = {}
    for start, pos in plan:
        drop.update(idx[k] for k in range(start, pos))
        brk[idx[pos]] = model[idx[pos]][2]
    new: list[tuple] = []
    for i, it in enumerate(model):
        if i in brk:
            new.append(("br", "\n", brk[i]))
        if i not in drop:
            new.append(it)
    _rebuild(p, new)
    ppr = p.find(w("pPr"))
    if ppr is None:
        ppr = etree.Element(w("pPr"))
        p.insert(0, ppr)
    if ppr.find(w("keepLines")) is None:  # the options never split across two pages
        insert_ordered(ppr, etree.Element(w("keepLines")), PPR_ORDER)
    return True


def normal_form(p: etree._Element, plan: list[tuple[int, int]] | None, key_of: Callable) -> etree._Element:
    """Verifier view of a planned paragraph: separators (source side, ``plan`` given) or line
    breaks (output side, ``plan`` None) removed, runs merged by ``key_of(rPr)``."""
    q = copy.deepcopy(p)
    model = items(q)
    if model is None:
        return q
    if plan is not None:
        idx = _char_index(model)
        drop = {idx[k] for start, pos in plan for k in range(start, pos)}
        model = [it for i, it in enumerate(model) if i not in drop]
    else:
        model = [it for it in model if it[0] != "br"]
    merged: list[tuple] = []
    for it in model:
        if it[0] == "node":
            merged.append(it)
            continue
        k = key_of(it[2])
        if merged and merged[-1][0] == "run" and merged[-1][1] == k and it[0] == "c" == merged[-1][3]:
            merged[-1] = ("run", k, merged[-1][2], "c", merged[-1][4] + it[1])
        else:
            merged.append(("run", k, it[2], it[0], it[1]))
    for child in list(q):
        if isinstance(child.tag, str) and child.tag != w("pPr"):
            q.remove(child)
    for it in merged:
        if it[0] == "node":
            q.append(it[1])
            continue
        _, _k, rpr, kind, s = it
        run = etree.SubElement(q, w("r"))
        if rpr is not None:
            run.append(copy.deepcopy(rpr))
        if kind == "c":
            etree.SubElement(run, w("t")).text = s
        else:
            etree.SubElement(run, w("tab"))
    return q


def check(src: etree._Element, out: etree._Element) -> bool:
    """L12: every planned option label of ``src`` starts a line in ``out`` and no other line
    break was added (whitespace before the marks may differ: the marks rule owns it)."""
    plan = split_plan(src)
    model_s, model_o = items(src), items(out)
    if not plan or model_s is None or model_o is None:
        return False
    text_s = _text(model_s)
    want = text_s
    for start, pos in sorted(plan, reverse=True):
        want = want[:start] + "\n" + want[pos:]

    def tidy(t: str) -> str:
        m = MARKS_RE.search(t.rstrip(" "))
        return t if not m else t[:m.start()].rstrip(" \t") + t[m.start():].rstrip(" ")
    return tidy(_text(model_o)) == tidy(want)


# ------------------------------------------------------------------ option groups (keep)
def letter_lists(numbering: etree._Element | None) -> set[tuple[str, str]]:
    """(numId, ilvl) pairs whose list numbers are letters (A. B. C. / a) b) c))."""
    if numbering is None:
        return set()
    abstract: dict[str, dict[str, str]] = {}
    for a in numbering.iter(w("abstractNum")):
        fmts = {}
        for lvl in a.findall(w("lvl")):
            fmt = lvl.find(w("numFmt"))
            fmts[lvl.get(w("ilvl")) or "0"] = fmt.get(w("val")) if fmt is not None else ""
        abstract[a.get(w("abstractNumId")) or ""] = fmts
    out: set[tuple[str, str]] = set()
    for num in numbering.iter(w("num")):
        aid = num.find(w("abstractNumId"))
        fmts = dict(abstract.get(aid.get(w("val")) if aid is not None else "", {}))
        for ov in num.findall(w("lvlOverride")):
            lvl = ov.find(w("lvl"))
            fmt = lvl.find(w("numFmt")) if lvl is not None else None
            if fmt is not None:
                fmts[ov.get(w("ilvl")) or "0"] = fmt.get(w("val")) or ""
        for ilvl, fmt in fmts.items():
            if fmt in ("upperLetter", "lowerLetter"):
                out.add((num.get(w("numId")) or "", ilvl))
    return out


def _num_key(p: etree._Element) -> tuple[str, str] | None:
    num = p.find(f"{w('pPr')}/{w('numPr')}/{w('numId')}")
    if num is None or num.get(w("val")) in (None, "0"):
        return None
    ilvl = p.find(f"{w('pPr')}/{w('numPr')}/{w('ilvl')}")
    return num.get(w("val")) or "", (ilvl.get(w("val")) if ilvl is not None else "0") or "0"


def _short(text: str) -> bool:
    return bool(text.strip()) and len(text) <= GROUP_MAX_CHARS and not MARKS_RE.search(text.rstrip())


def groups(paras: list[etree._Element], text_of: Callable[[etree._Element], str],
           letters: set[tuple[str, str]]) -> list[tuple[int, int]]:
    """[(first, last)] indices into ``paras`` of option groups (see module docstring)."""
    out: list[tuple[int, int]] = []
    i = 0
    while i < len(paras):
        key = _num_key(paras[i])
        if key is not None and key in letters and _short(text_of(paras[i])):
            j = i
            while (j + 1 < len(paras) and _num_key(paras[j + 1]) == key
                   and _short(text_of(paras[j + 1])) and paras[j].getnext() is paras[j + 1]):
                j += 1
            if j > i:
                out.append((i, j))
                i = j + 1
                continue
        labs = _labels(text_of(paras[i]))
        if labs and labs[0].pos == len(text_of(paras[i])) - len(text_of(paras[i]).lstrip()) \
                and labs[0].rank == 0 and _short(text_of(paras[i])):
            style = labs[0].style
            j = i
            while j + 1 < len(paras) and paras[j].getnext() is paras[j + 1]:
                t = text_of(paras[j + 1])
                nl = _labels(t)
                if not (nl and nl[0].pos == len(t) - len(t.lstrip()) and nl[0].style == style
                        and nl[0].rank == j + 1 - i and _short(t)):
                    break
                j += 1
            if j - i >= 2:
                out.append((i, j))
                i = j + 1
                continue
        i += 1
    return out
