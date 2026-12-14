"""OOXML namespace constants and ordered-insertion helpers.

Purpose: shared low-level helpers for the DOCX engine (namespaces, tag builders,
schema-ordered child insertion so Word never sees an out-of-order ``w:rPr``).
Inputs/outputs: lxml elements in, lxml elements out. No I/O, no network.
Security: pure functions; XML parsing lives in ``xmlutil``.
Used by: blocks, formatter, inventory, verify, survey.
"""
from __future__ import annotations

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
XML = "http://www.w3.org/XML/1998/namespace"


def w(tag: str) -> str:
    """Return the Clark-notation name for a WordprocessingML tag (``w("p")``)."""
    return f"{{{W}}}{tag}"


def m(tag: str) -> str:
    """Return the Clark-notation name for an OMML (math) tag."""
    return f"{{{M}}}{tag}"


def local(el: etree._Element) -> str:
    """Local (namespace-free) tag name; comments/PIs return an empty string."""
    tag = el.tag
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def ns_of(el: etree._Element) -> str:
    """Namespace URI of an element ('' for none / comments)."""
    tag = el.tag
    if not isinstance(tag, str) or not tag.startswith("{"):
        return ""
    return tag[1:].split("}", 1)[0]


# Child order of CT_RPr / CT_ParaRPr (ECMA-376 Part 1). Word expects this order.
RPR_ORDER: list[str] = [
    "ins", "del", "moveFrom", "moveTo",
    "rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike",
    "outline", "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish",
    "webHidden", "color", "spacing", "w", "kern", "position", "sz", "szCs", "highlight",
    "u", "effect", "bdr", "shd", "fitText", "vertAlign", "rtl", "cs", "em", "lang",
    "eastAsianLayout", "specVanish", "oMath", "rPrChange",
]

# Child order of CT_PPr.
PPR_ORDER: list[str] = [
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl",
    "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens",
    "kinsoku", "wordWrap", "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN",
    "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind", "contextualSpacing",
    "mirrorIndents", "suppressOverlap", "jc", "textDirection", "textAlignment",
    "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange",
]


def insert_ordered(parent: etree._Element, child: etree._Element, order: list[str]) -> None:
    """Insert ``child`` into ``parent`` at its schema-correct position.

    Unknown existing children sort to the end so they are never displaced.
    """
    rank = {name: i for i, name in enumerate(order)}
    new_rank = rank.get(local(child), len(order))
    for i, existing in enumerate(parent):
        if rank.get(local(existing), len(order)) > new_rank:
            parent.insert(i, child)
            return
    parent.append(child)


def get_or_create(parent: etree._Element, tag: str, order: list[str]) -> etree._Element:
    """Return the first ``w:<tag>`` child of ``parent`` or create it in schema order."""
    found = parent.find(w(tag))
    if found is not None:
        return found
    created = etree.Element(w(tag))
    insert_ordered(parent, created, order)
    return created
