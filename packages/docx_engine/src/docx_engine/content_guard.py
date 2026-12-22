"""Independent content guard (Phase 4, audit finding A1).

Purpose: prove that no exam text left the paper WITHOUT asking the formatter what it
intended to change. Everything here reads the DOCX XML directly.

Why this module exists
----------------------
``verify_layout`` recomputes the formatter's plans in order to subtract the allowed
layout changes before comparing source and output. It recomputes them with the
formatter's OWN modules, so a fault inside one of those modules produces the same wrong
answer twice: the verifier excludes exactly the paragraphs the formatter damaged, and the
comparison never sees them. The Phase 1 audit demonstrated this -- a fault planted in the
answer-line module caused a normal sentence to be deleted while every check passed and
the status was ``ready``.

This module closes that hole with two checks that share no code with the formatter:

* ``text_preserved``  -- every letter and digit in the body, in order, must survive.
* ``exclusions_safe`` -- a paragraph may only be dropped from the comparison if it
  carries no letter or digit at all.

Hard rule: this module must NEVER import ``answer_lines``, ``marks``, ``mcq``, ``fit``,
``keep``, ``layout``, ``formatter`` or ``profile``. Importing any of them re-opens A1.
Even the namespace helpers are redeclared here so that the guard stands alone.

Security: every detail string carries counts and positions only, never exam text.
Used by: verify.
"""
from __future__ import annotations

import re

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"

#: Text the reader can see. ``instrText`` is deliberately excluded: it holds field
#: instructions such as the page-number field the header rule legitimately adds.
TEXT_TAGS = (f"{{{W}}}t", f"{{{M}}}t", f"{{{W}}}delText")

_BODY = f"{{{W}}}body"
_P = f"{{{W}}}p"


def visible_text(root: etree._Element | None) -> str:
    """Every character the reader can see under ``root``, in document order."""
    if root is None:
        return ""
    out: list[str] = []
    for el in root.iter():
        if el.tag in TEXT_TAGS and el.text:
            out.append(el.text)
    return "".join(out)


def content_chars(root: etree._Element | None) -> str:
    """Letters and digits only -- the part of a paper that may never change.

    Answer-line filler (dots, underscores, dashes), spacing and punctuation are dropped,
    because redrawing answer lines is an approved layout change. Anything a teacher wrote
    as words or numbers survives this filter in any script, Urdu included.
    """
    return "".join(ch for ch in visible_text(root) if ch.isalnum())


def body_elements(doc: etree._Element | None) -> list[etree._Element]:
    """Top-level children of ``w:body`` -- our own traversal, not the formatter's."""
    if doc is None:
        return []
    body = doc.find(_BODY)
    return [] if body is None else [c for c in body if isinstance(c.tag, str)]


def _first_difference(a: str, b: str) -> int:
    limit = min(len(a), len(b))
    for i in range(limit):
        if a[i] != b[i]:
            return i
    return limit


def text_preserved(src_doc: etree._Element | None,
                   out_doc: etree._Element | None) -> tuple[bool, str]:
    """Check I8: every letter and digit of the body survives, in the same order.

    Independent of the layout plan, the alignment and every formatter module. A deleted,
    added or reworded sentence fails this even when the plan excluded it.
    """
    src, out = content_chars(src_doc), content_chars(out_doc)
    if src == out:
        return True, ""
    at = _first_difference(src, out)
    return False, (f"{len(src)} source vs {len(out)} output characters; "
                   f"first difference at character {at}")


def exclusions_safe(src_doc: etree._Element | None,
                    spans: list[tuple[int, int]]) -> tuple[bool, str]:
    """Check I9: nothing carrying exam text may be dropped from the comparison.

    ``spans`` are the ``[start, end)`` body-child ranges the verifier is about to replace
    with a single placeholder (the planned answer blocks). A span may only contain
    filler: if any paragraph in it holds a letter or digit, the plan has claimed real
    exam text and the comparison would go blind to it.
    """
    if not spans:
        return True, ""
    kids = body_elements(src_doc)
    bad: list[int] = []
    for start, end in spans:
        for i in range(max(0, start), min(end, len(kids))):
            if content_chars(kids[i]):
                bad.append(i)
    if not bad:
        return True, ""
    shown = ", ".join(str(i) for i in bad[:10])
    more = f" (+{len(bad) - 10} more)" if len(bad) > 10 else ""
    return False, (f"{len(bad)} excluded paragraph(s) carry exam text; "
                   f"body child index: {shown}{more}")


# ------------------------------------------------- headers and footers (finding A2)
#: Header and footer parts of a package, by name.
HF_PART = re.compile(r"^word/(?:header|footer)\d*\.xml$")

_DRAWING = f"{{{W}}}drawing"
_PICT = f"{{{W}}}pict"
_OBJECT = f"{{{W}}}object"


def hf_names(names) -> list[str]:
    """The header and footer part names among ``names``, in a stable order."""
    return sorted(n for n in names if HF_PART.match(n))


def carries_content(root: etree._Element | None) -> bool:
    """True if this header/footer holds anything a teacher put there.

    Words and numbers count, and so does a logo, picture or embedded object: a school
    emblem carries no text but losing it still changes the paper.
    """
    if root is None:
        return False
    if content_chars(root):
        return True
    return any(el.tag in (_DRAWING, _PICT, _OBJECT) for el in root.iter())


def _is_subsequence(needle: str, haystack: str) -> bool:
    it = iter(haystack)
    return all(ch in it for ch in needle)


def header_footer_preserved(src_parsed: dict[str, etree._Element],
                            out_parsed: dict[str, etree._Element]) -> tuple[bool, str]:
    """Check I10: nothing written in a header or footer is lost.

    The approved header rule may ADD a line such as "Page N of M", so the output is allowed
    to carry more than the source. What it may never do is drop what was already there, so
    the source characters must still appear, in order, somewhere in the output's headers and
    footers.
    """
    src = "".join(content_chars(src_parsed[n]) for n in hf_names(src_parsed))
    out = "".join(content_chars(out_parsed[n]) for n in hf_names(out_parsed))
    if _is_subsequence(src, out):
        return True, ""
    return False, (f"{len(src)} source vs {len(out)} output header/footer characters; "
                   "source text is not all present in the output")
