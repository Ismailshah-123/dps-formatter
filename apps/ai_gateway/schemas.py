"""Strict, content-minimizing schemas for AI suggestions."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

ROLES = frozenset({
    "paper_title", "school_header", "instructions", "section_heading", "question",
    "sub_question", "mcq_option", "marks", "passage", "table_caption", "figure_caption",
    "answer_space", "footer_note", "unclassified",
})


class SchemaGateError(ValueError):
    """A model response violated the exact contract."""


@dataclass(frozen=True)
class Block:
    block_id: str
    text: str
    heuristic_role: str
    scope: str = "body"


@dataclass(frozen=True)
class RoleSuggestion:
    block_id: str
    role: str
    confidence: float
    source: str
    needs_review: bool = False


def validate_role_response(
    raw: Any, known_ids: set[str], *, require_all: bool = True
) -> list[tuple[str, str, float]]:
    """Validate exact JSON shape; rejects the whole response on any violation."""
    if not isinstance(raw, list):
        raise SchemaGateError("response must be a list")
    result: list[tuple[str, str, float]] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict) or set(item) != {"block_id", "role", "confidence"}:
            raise SchemaGateError("each item must contain exactly block_id, role, confidence")
        bid, role, confidence = item["block_id"], item["role"], item["confidence"]
        if not isinstance(bid, str) or bid not in known_ids:
            raise SchemaGateError("unknown block id")
        if bid in seen:
            raise SchemaGateError("duplicate block id")
        if not isinstance(role, str) or role not in ROLES:
            raise SchemaGateError("invalid role")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise SchemaGateError("confidence must be numeric")
        if not 0.0 <= float(confidence) <= 1.0:
            raise SchemaGateError("confidence out of range")
        seen.add(bid)
        result.append((bid, role, float(confidence)))
    if require_all and seen != known_ids:
        raise SchemaGateError("missing or extra block ids")
    return result
