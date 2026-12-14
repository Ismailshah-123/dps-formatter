"""Block extraction: reading-order paragraphs with stable IDs and text hashes.

Purpose: turn a package into an ordered list of ``Block`` records (one per paragraph,
including table cells, headers/footers, footnotes, text boxes). The ID is
``<part>#<xpath>`` and does not change when only formatting changes, so source and output
blocks can be matched one-to-one. Text is hashed (SHA-256) for comparison.
Inputs/outputs: ``DocxPackage`` -> parsed parts + ``list[Block]``.
Security: ``Block.text`` is excluded from ``repr`` so it cannot leak into logs by
accident; never log ``text``. Used by: formatter, verify, inventory, survey, AI layer.
"""
from __future__ import annotations

import hashlib
from collections.abc import Iterator
from dataclasses import dataclass, field

from lxml import etree

from .ooxml import M, W, local, m, ns_of, w
from .package import DocxPackage
from .xmlutil import parse_xml

W_P, W_R, W_T = w("p"), w("r"), w("t")
_BR_TYPES = {"page": "\f", "column": "\v"}


@dataclass(frozen=True)
class Block:
    """One paragraph in reading order. ``text`` is deliberately hidden from ``repr``."""

    block_id: str
    part: str
    xpath: str
    scope: str  # body|tables|headers|footers|footnotes|endnotes|textboxes
    text_hash: str
    text_len: int
    style_id: str | None
    has_numbering: bool
    alignment: str | None
    run_count: int
    text: str = field(default="", repr=False, compare=False)


def parse_content_parts(pkg: DocxPackage) -> dict[str, etree._Element]:
    """Parse every content part into a FRESH tree (callers may mutate the result)."""
    return {name: parse_xml(pkg.parts[name], name) for name in pkg.content_part_names()}


def block_scope(p: etree._Element, part: str) -> str:
    """Profile scope a paragraph belongs to (textbox > table > part-based)."""
    in_table = False
    for anc in p.iterancestors():
        if anc.tag == w("txbxContent"):
            return "textboxes"
        if anc.tag == w("tc"):
            in_table = True
    base = part.rsplit("/", 1)[-1]
    if base.startswith("header"):
        return "headers"
    if base.startswith("footer"):
        return "footers"
    if base == "footnotes.xml":
        return "footnotes"
    if base == "endnotes.xml":
        return "endnotes"
    return "tables" if in_table else "body"


def iter_runs(p: etree._Element) -> Iterator[tuple[etree._Element, bool]]:
    """Yield ``(w:r, in_math)`` for runs that belong to paragraph ``p``.

    Nested paragraphs (text-box content) are separate blocks and are skipped here.
    """

    def walk(el: etree._Element, in_math: bool) -> Iterator[tuple[etree._Element, bool]]:
        for ch in el:
            tag = ch.tag
            if not isinstance(tag, str) or tag == W_P:
                continue
            if tag == W_R:
                yield ch, in_math
            elif tag == w("pPr"):
                continue
            else:
                is_math = in_math or (ns_of(ch) == M and local(ch) in ("oMath", "oMathPara"))
                yield from walk(ch, is_math)

    yield from walk(p, False)


def run_text(run: etree._Element) -> str:
    """Raw text of one run (including deleted text) used for script detection."""
    out: list[str] = []
    for ch in run.iter(w("t"), w("delText")):
        out.append(ch.text or "")
    return "".join(out)


def paragraph_text(p: etree._Element) -> str:
    """Raw reading-order text of a paragraph (nested text-box paragraphs excluded).

    Non-text objects contribute fixed placeholders so moving or removing a drawing,
    field-result break, footnote reference or tab changes the hash.
    """
    out: list[str] = []

    def walk(el: etree._Element) -> None:
        for ch in el:
            tag = ch.tag
            if not isinstance(tag, str) or tag == W_P or tag == w("pPr"):
                continue
            ns, name = ns_of(ch), local(ch)
            if ns == W:
                if name == "t":
                    out.append(ch.text or "")
                    continue
                if name == "tab" and el.tag == W_R:
                    out.append("\t")
                    continue
                if name == "br":
                    out.append(_BR_TYPES.get(ch.get(w("type")) or "", "\n"))
                    continue
                if name == "cr":
                    out.append("\n")
                    continue
                if name == "noBreakHyphen":
                    out.append("\u2011")
                    continue
                if name == "softHyphen":
                    out.append("\u00ad")
                    continue
                if name == "ptab":
                    out.append("\t")
                    continue
                if name == "sym":
                    out.append(f"\ue000sym:{ch.get(w('font'))}:{ch.get(w('char'))}")
                    continue
                if name in ("drawing", "pict", "object"):
                    out.append("\ue001obj")
                    continue
                if name in ("footnoteReference", "endnoteReference"):
                    out.append(f"\ue002{name}:{ch.get(w('id'))}")
                    continue
                if name in ("delText", "instrText", "fldChar"):
                    continue
            elif ns == M and name == "t":
                out.append(ch.text or "")
                continue
            walk(ch)

    walk(p)
    return "".join(out)


def _style_id(p: etree._Element) -> str | None:
    ps = p.find(f"{w('pPr')}/{w('pStyle')}")
    return ps.get(w("val")) if ps is not None else None


def _alignment(p: etree._Element) -> str | None:
    jc = p.find(f"{w('pPr')}/{w('jc')}")
    return jc.get(w("val")) if jc is not None else None


def extract_blocks(parsed: dict[str, etree._Element]) -> list[Block]:
    """Build the ordered block list for already-parsed content parts."""
    blocks: list[Block] = []
    for part, root in parsed.items():
        tree = root.getroottree()
        for p in root.iter(W_P):
            text = paragraph_text(p)
            xpath = tree.getpath(p)
            blocks.append(
                Block(
                    block_id=f"{part}#{xpath}",
                    part=part,
                    xpath=xpath,
                    scope=block_scope(p, part),
                    text_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    text_len=len(text),
                    style_id=_style_id(p),
                    has_numbering=p.find(f"{w('pPr')}/{w('numPr')}") is not None,
                    alignment=_alignment(p),
                    run_count=sum(1 for _ in iter_runs(p)),
                    text=text,
                )
            )
    return blocks


def paragraph_index(parsed: dict[str, etree._Element]) -> dict[str, etree._Element]:
    """Map ``block_id`` -> paragraph element for already-parsed parts."""
    index: dict[str, etree._Element] = {}
    for part, root in parsed.items():
        tree = root.getroottree()
        for p in root.iter(W_P):
            index[f"{part}#{tree.getpath(p)}"] = p
    return index


__all__ = [
    "Block",
    "block_scope",
    "extract_blocks",
    "iter_runs",
    "m",
    "paragraph_index",
    "paragraph_text",
    "parse_content_parts",
    "run_text",
]
