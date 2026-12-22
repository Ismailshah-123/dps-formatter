"""Built-in profile templates the owner has approved in writing.

Purpose: let an administrator start a profile from rules the school owner supplied, instead
of typing values. A template is only a DRAFT starting point: it still has to be approved
and activated in the app (profiles API), and every rule in it is marked with its source.
``dps_shared_layout_v1`` holds only the rules on which both of the owner's rule books
(EXAM_PAPER_FORMATTING_SPEC.md and the house-style .docx, 2026-12-11) agree; the points
where they disagree are NOT included (see docs/FORMATTING_DECISIONS.md).
Inputs/outputs: template id -> ``Profile``. The JSON copy in
``profiles/dawood_public_school/shared_layout_v1.json`` must match (unit-tested).
Used by: API profiles route, tests.
"""
from __future__ import annotations

import copy
from typing import Any

from .errors import ProfileError
from .profile import Profile

_DPS_SHARED_LAYOUT_V1: dict[str, Any] = {
    "schema_version": 1,
    "name": "DPS shared layout (both rule books agree)",
    "version": 1,
    "rules": [
        {
            "id": "FONT.CALIBRI-12.BODY",
            "description": "Body and table text: Calibri, 12 pt",
            "status": "confirmed",
            "enabled": True,
            "mandatory": True,
            "scope": {
                "parts": [
                    "body",
                    "tables"
                ]
            },
            "run_properties": {
                "font": "Calibri",
                "size_pt": 12
            }
        }
    ],
    "layout": {
        "page": {
            "status": "confirmed",
            "enabled": True,
            "source": "Owner rule books 2026-12-11: Legal portrait, side margins 1134 (both agree)",
            "width": 12240,
            "height": 20160,
            "left": 1134,
            "right": 1134
        },
        "header": {
            "status": "confirmed",
            "enabled": True,
            "source": "Owner rule books 2026-12-11: one centred line, Page N of M, start 2, M = last page",
            "template": "{title} Page {PAGE} of {TOTAL}",
            "font": "Calibri",
            "size_pt": 12,
            "bold": False,
            "page_start": 2,
            "space_after": 0,
            "remove_footers": True,
            "max_chars": 90
        },
        "cleanup": {
            "status": "confirmed",
            "enabled": True,
            "source": "Owner rule books 2026-12-11: no highlights, no coloured text; lineRule pitfall",
            "remove_highlight": True,
            "remove_run_shading": True,
            "black_text": True,
            "line_rule_auto": True,
            "complex_script": True,
            "remove_page_breaks": True
        },
        "math": {
            "status": "confirmed",
            "enabled": True,
            "source": "Owner 2026-12-11: size 12 everywhere incl. equations; math font kept so equations draw correctly",
            "size_pt": 12
        },
        "marks": {
            "status": "confirmed",
            "enabled": True,
            "source": "Both owner rule books: marks in [ ] at a right tab at the text width"
        },
        "keep": {
            "status": "confirmed",
            "enabled": True,
            "source": "Both owner rule books: a question line is never alone at the bottom of a page (keep-with-next)"
        },
        "fit": {
            "status": "confirmed",
            "enabled": True,
            "source": "Owner 2026-12-14: wide tables and pictures fit the page (scaled, proportions kept)"
        }
    }
}

# Owner 2026-12-14 (next steps, item 3): dotted answer lines counted from the marks
# (1 mark -> 2 lines, 2 -> 3, 3 -> 4) and MCQ options one per line. The two rule books do not
# agree on the details, so these are in the senior/junior/large-print profiles only (the
# owner delegated those choices), not in the shared one.
_ANSWER_LINES = {
    "status": "confirmed",
    "enabled": True,
    "source": "Owner 2026-12-14: dotted answer lines by marks (1->2, 2->3, 3->4 lines)",
    "lines_by_marks": {"1": 2, "2": 3, "3": 4},
    "extra_lines_per_mark": 1,
    "max_lines": 12,
    "leader": "dot",
    "line_pitch": 480,
}
_MCQ = {
    "status": "confirmed",
    "enabled": True,
    "source": "Owner 2026-12-14: MCQ options one per line (A-D), kept with the question",
}

def _variant(name: str, top: int | None, bottom: int | None, header: int | None,
             footer: int | None, source: str, large_print: bool = False) -> dict[str, Any]:
    """A profile derived from the shared rules (decisions recorded in
    docs/FORMATTING_DECISIONS.md; the owner delegated these choices on 2026-12-11)."""
    d = copy.deepcopy(_DPS_SHARED_LAYOUT_V1)
    d["name"] = name
    page = d["layout"]["page"]
    page.update({"top": top, "bottom": bottom, "header": header, "footer": footer,
                 "source": source})
    d["layout"]["answer_lines"] = copy.deepcopy(_ANSWER_LINES)
    d["layout"]["mcq"] = copy.deepcopy(_MCQ)
    if large_print:
        # Large-print papers are an accessibility arrangement: keep every size as the
        # teacher set it (text and equations); only the font name becomes Calibri.
        d["rules"][0]["description"] = "Body and table text: Calibri (sizes kept: large print)"
        d["rules"][0]["run_properties"] = {"font": "Calibri", "size_pt": None}
        d["layout"].pop("math")
        d["layout"]["answer_lines"]["line_pitch"] = 600  # 30 pt lines for large writing
    return d


# Owner 2026-12-14: header 0.5-0.6 inch from the top edge and only one line of space between
# the header and the paper text. Header distance 792 twips (0.55 in). Top margin = header
# distance + one Calibri 12 header line (293 twips) + one blank Calibri 12 line (293) = 1378,
# rounded to 1380, so the text starts exactly one line below the header. Footer distance
# matches the header (no footer is printed). Bottom margins stay as in each rule book.
HEADER_DISTANCE = 792
TOP_ONE_LINE_GAP = 1380
_OWNER_HEADER_NOTE = "; owner 2026-12-14: header 0.55 in from top, one-line gap to text"
_DPS_SENIOR_V1 = _variant(
    "DPS senior IX-XI (house style)", TOP_ONE_LINE_GAP, 1152, HEADER_DISTANCE, HEADER_DISTANCE,
    "House-style .docx (Co-Sci/Chemistry IX-XI): bottom 1152" + _OWNER_HEADER_NOTE)
_DPS_JUNIOR_V1 = _variant(
    "DPS junior I-VIII", TOP_ONE_LINE_GAP, 1247, HEADER_DISTANCE, HEADER_DISTANCE,
    "EXAM_PAPER_FORMATTING_SPEC.md (Class V reference paper): bottom 1247" + _OWNER_HEADER_NOTE)
_DPS_LARGE_PRINT_V1 = _variant(
    "DPS large print (sizes kept)", TOP_ONE_LINE_GAP, 1247, HEADER_DISTANCE, HEADER_DISTANCE,
    "Junior page setup; large-print sizes kept for accessibility" + _OWNER_HEADER_NOTE,
    large_print=True)

TEMPLATES: dict[str, tuple[str, dict[str, Any]]] = {
    "dps_senior_v1": (
        "Classes IX-XI: Legal, margins from the house style, header 'title Page N of M' from "
        "page 2, Calibri 12, equations 12 pt, marks flush right, dotted answer lines by marks, "
        "MCQ one option per line, wide tables/pictures fitted, cleanup", _DPS_SENIOR_V1),
    "dps_junior_v1": (
        "Classes I-VIII: Legal, margins from the formatting spec, header 'title Page N of M' "
        "from page 2, Calibri 12, equations 12 pt, marks flush right, dotted answer lines by "
        "marks, MCQ one option per line, wide tables/pictures fitted, cleanup", _DPS_JUNIOR_V1),
    "dps_large_print_v1": (
        "Large-print papers: as junior, but every text and equation size is kept; only the "
        "font becomes Calibri; answer lines 30 pt apart", _DPS_LARGE_PRINT_V1),
    "dps_shared_layout_v1": (
        "Only the rules both rule books share: Legal, side margins 1134, header from page 2, "
        "Calibri 12, equations 12 pt, marks flush right, wide tables/pictures fitted, cleanup",
        _DPS_SHARED_LAYOUT_V1),
}


def template_profile(template_id: str) -> Profile:
    """A fresh ``Profile`` for ``template_id`` (raises ``ProfileError`` if unknown)."""
    if template_id not in TEMPLATES:
        raise ProfileError("UNKNOWN_TEMPLATE", "Unknown profile template")
    return Profile.model_validate(copy.deepcopy(TEMPLATES[template_id][1]))


def template_list() -> list[dict[str, str]]:
    return [{"id": k, "name": v[1]["name"], "description": v[0]} for k, v in TEMPLATES.items()]
