"""Hardened XML parsing/serialisation for untrusted OOXML parts.

Purpose: parse and re-serialise package parts without resolving entities, loading
DTDs or touching the network, and keep the original XML declaration style.
Inputs/outputs: bytes <-> lxml root element.
Security: rejects DOCTYPE/ENTITY declarations outright (XXE / billion-laughs defence),
disables network access and huge trees. Used by every module that reads XML.
"""
from __future__ import annotations

import re

from lxml import etree

from .errors import PackageError


def _parser() -> etree.XMLParser:
    return etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        huge_tree=False,
        remove_blank_text=False,
        remove_comments=False,
        remove_pis=False,
    )


_DOCTYPE = re.compile(rb"<!\s*(DOCTYPE|ENTITY)", re.IGNORECASE)
_DECL = re.compile(rb"^(\xef\xbb\xbf)?\s*<\?xml[^>]*\?>\s*")


def parse_xml(data: bytes, part: str = "?") -> etree._Element:
    """Parse untrusted XML bytes safely; raise ``PackageError`` on any problem."""
    if _DOCTYPE.search(data):
        raise PackageError("DOCTYPE_IN_XML", f"Part {part} contains a DTD/entity declaration")
    try:
        return etree.fromstring(data, _parser())
    except etree.XMLSyntaxError as exc:  # message may echo content: do not forward it
        raise PackageError("MALFORMED_XML", f"Part {part} is not well-formed XML") from exc


def serialize_xml(root: etree._Element, original: bytes) -> bytes:
    """Serialise ``root`` reusing the original XML declaration prefix verbatim."""
    match = _DECL.match(original)
    prefix = match.group(0) if match else b""
    body = etree.tostring(root, encoding="UTF-8", xml_declaration=False)
    return prefix + body
