"""Versioned formatting profile schema (what the engine is allowed to change).

Purpose: describe formatting rules as typed, validated data. A rule can only be enabled
when its status is ``confirmed`` -- unconfirmed (``tbd``) rules are never applied, which
enforces the "do not invent rules" non-negotiable in code.
Inputs/outputs: JSON <-> ``Profile``. A stable ``content_hash`` pins a job to the exact rules.
Security: ``extra="forbid"`` everywhere so unknown/misspelt properties fail loudly instead
of being silently ignored. Used by: formatter, verify, pipeline, profile API (Day 4).
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .errors import ProfileError

Scope = Literal["body", "tables", "headers", "footers", "footnotes", "endnotes", "textboxes"]
ALL_SCOPES: tuple[str, ...] = (
    "body", "tables", "headers", "footers", "footnotes", "endnotes", "textboxes",
)

Role = Literal[
    "paper_title", "school_header", "instructions", "section_heading", "question",
    "sub_question", "mcq_option", "marks", "passage", "table_caption", "figure_caption",
    "answer_space", "footer_note", "unclassified",
]


class RunProps(BaseModel):
    """Run-level properties the engine can currently apply."""

    model_config = ConfigDict(extra="forbid")
    font: str | None = Field(default=None, min_length=1, max_length=64)
    size_pt: float | None = Field(default=None, gt=0, le=400)

    @field_validator("size_pt")
    @classmethod
    def _half_points(cls, v: float | None) -> float | None:
        if v is not None and abs(v * 2 - round(v * 2)) > 1e-9:
            raise ValueError("size_pt must be a multiple of 0.5 (Word stores half-points)")
        return v


class RuleScope(BaseModel):
    """Where a rule applies: document scopes and (optionally) detected roles."""

    model_config = ConfigDict(extra="forbid")
    parts: list[Scope] = Field(min_length=1)
    roles: list[Role] | None = None  # None = every role (including unclassified)


class Rule(BaseModel):
    """One formatting rule. Only ``confirmed`` rules may be ``enabled``."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[A-Z0-9][A-Z0-9_.-]{1,63}$")
    description: str = Field(min_length=1, max_length=300)
    status: Literal["confirmed", "tbd"]
    enabled: bool = False
    mandatory: bool = True
    scope: RuleScope
    run_properties: RunProps = Field(default_factory=RunProps)

    @model_validator(mode="after")
    def _no_unconfirmed_enabled(self) -> Rule:
        if self.enabled and self.status != "confirmed":
            raise ValueError(f"rule {self.id}: an unconfirmed (tbd) rule cannot be enabled")
        return self


class _Gated(BaseModel):
    """Common status/enabled gate: only ``confirmed`` layout rules may be enabled."""

    model_config = ConfigDict(extra="forbid")
    status: Literal["confirmed", "tbd"]
    enabled: bool = False
    source: str = Field(default="", max_length=200)  # where the owner approved it

    @model_validator(mode="after")
    def _gate(self) -> _Gated:
        if self.enabled and self.status != "confirmed":
            raise ValueError(f"{type(self).__name__}: an unconfirmed (tbd) rule cannot be enabled")
        return self


_TW = Field(default=None, ge=0, le=31680)  # twips; 0..22 in


class PageSetupRule(_Gated):
    """Page size and margins in twips. ``None`` keeps the source value."""

    width: int | None = Field(default=None, ge=1440, le=31680)
    height: int | None = Field(default=None, ge=1440, le=31680)
    top: int | None = _TW
    bottom: int | None = _TW
    left: int | None = _TW
    right: int | None = _TW
    header: int | None = _TW
    footer: int | None = _TW

    @model_validator(mode="after")
    def _fits(self) -> PageSetupRule:
        if self.width is not None and (self.left or 0) + (self.right or 0) >= self.width - 1440:
            raise ValueError("left + right margins leave less than one inch of text width")
        return self

    def text_width(self, src_width: int, src_left: int, src_right: int) -> int:
        return ((self.width or src_width) - (self.left if self.left is not None else src_left)
                - (self.right if self.right is not None else src_right))


class HeaderRule(_Gated):
    """One centred header line on every page; replaces all source headers and footers.

    ``template`` tokens: ``{title}`` (typed per paper at upload), ``{PAGE}`` (PAGE field),
    ``{TOTAL}`` (PAGEREF to a ``LastPage`` bookmark = number of the last page).
    """

    template: str = Field(min_length=1, max_length=200)
    font: str = Field(default="Calibri", min_length=1, max_length=64)
    size_pt: float = Field(default=12, gt=0, le=72)
    bold: bool = False
    page_start: int = Field(default=1, ge=0, le=9999)
    space_after: int = Field(default=0, ge=0, le=1440)
    remove_footers: bool = True
    max_chars: int = Field(default=90, ge=10, le=300)  # longer titles fail instead of wrapping

    @field_validator("template")
    @classmethod
    def _tokens(cls, v: str) -> str:
        tokens = set(re.findall(r"\{([A-Za-z_]+)\}", v))
        if not tokens <= {"title", "PAGE", "TOTAL"}:
            raise ValueError("header template may only use {title}, {PAGE} and {TOTAL}")
        if "PAGE" not in tokens:
            raise ValueError("header template must contain {PAGE}")
        return v


class CleanupRule(_Gated):
    """Markup-only cleanup on text the font rule targets (never text changes)."""

    remove_highlight: bool = True
    remove_run_shading: bool = True
    black_text: bool = True
    line_rule_auto: bool = True  # add lineRule="auto" where w:line has no lineRule
    # Manual page breaks the teacher typed. Removing them lets the text flow and fill the
    # page; a question is still never stranded at the foot of a page, because the keep rule
    # glues a question line to what follows it. Markup only: no text is added or removed.
    remove_page_breaks: bool = False
    # Also remove highlight / shading / colour on Urdu and other right-to-left runs. Their
    # font and size are never changed (Calibri has no Urdu letters; see formatter.py).
    complex_script: bool = False


class MathRule(_Gated):
    """Size of Word equations (OMML). The math font (Cambria Math) is never changed:
    Word draws fractions, roots, matrices and sub/superscripts only with a math font."""

    size_pt: float = Field(default=12, gt=0, le=72)

    @field_validator("size_pt")
    @classmethod
    def _half_points(cls, v: float) -> float:
        if abs(v * 2 - round(v * 2)) > 1e-9:
            raise ValueError("size_pt must be a multiple of 0.5")
        return v


class MarksRule(_Gated):
    """Marks such as [2] at a right tab at the text width (see ``marks.py``)."""


class KeepRule(_Gated):
    """Keep a question/part line on the same page as what follows (see ``keep.py``)."""


class AnswerLinesRule(_Gated):
    """Answer lines the teacher already typed after a question with marks (dots,
    underscores, underlined tabs) are redrawn as dotted lines, counted from the marks
    (see ``answer_lines.py``). Questions without answer lines are never given any."""

    lines_by_marks: dict[str, int] = Field(default_factory=lambda: {"1": 2, "2": 3, "3": 4})
    extra_lines_per_mark: int = Field(default=1, ge=0, le=4)  # above the largest listed mark
    max_lines: int = Field(default=12, ge=1, le=40)
    leader: Literal["dot", "underscore", "hyphen", "middleDot"] = "dot"
    line_pitch: int = Field(default=480, ge=240, le=1440)  # twips per line (exact): 480 = 24 pt

    @field_validator("lines_by_marks")
    @classmethod
    def _table(cls, v: dict[str, int]) -> dict[str, int]:
        if not v:
            raise ValueError("lines_by_marks needs at least one entry")
        for k, n in v.items():
            if not k.isdigit() or not 1 <= int(k) <= 100 or not 1 <= n <= 40:
                raise ValueError("lines_by_marks maps whole marks 1-100 to 1-40 lines")
        return v


class McqRule(_Gated):
    """Multiple-choice options typed on one line are put one per line (a line break
    replaces the spaces/tab before each label; the text is unchanged) and an option group is
    kept on one page with its question (see ``mcq.py`` and ``keep.py``)."""


class FitRule(_Gated):
    """Tables and pictures wider than the text width are scaled down proportionally to fit
    (column widths, picture width and height); text and images are not changed (``fit.py``)."""


class Layout(BaseModel):
    """Page-level rules. Each block is gated independently."""

    model_config = ConfigDict(extra="forbid")
    page: PageSetupRule | None = None
    header: HeaderRule | None = None
    cleanup: CleanupRule | None = None
    math: MathRule | None = None
    marks: MarksRule | None = None
    keep: KeepRule | None = None
    answer_lines: AnswerLinesRule | None = None
    mcq: McqRule | None = None
    fit: FitRule | None = None

    def active(self, name: str) -> _Gated | None:
        rule = getattr(self, name)
        return rule if rule is not None and rule.enabled else None


class Profile(BaseModel):
    """A named, versioned set of rules for one paper format."""

    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1
    name: str = Field(min_length=1, max_length=120)
    version: int = Field(ge=1)
    rules: list[Rule]
    layout: Layout | None = None

    def layout_rule(self, name: str) -> _Gated | None:
        """The enabled, confirmed layout rule ``name`` (page, header, cleanup, math, marks,
        keep, answer_lines, mcq, fit) or None."""
        return None if self.layout is None else self.layout.active(name)

    @model_validator(mode="after")
    def _unique_ids(self) -> Profile:
        ids = [r.id for r in self.rules]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate rule ids")
        return self

    def enabled_rules(self) -> list[Rule]:
        """Enabled rules in declaration order (later rules override earlier ones)."""
        return [r for r in self.rules if r.enabled]

    def covered_scopes(self) -> set[str]:
        """Scopes touched by at least one enabled rule."""
        return {s for r in self.enabled_rules() for s in r.scope.parts}

    def content_hash(self) -> str:
        """Stable SHA-256 over the canonical JSON; recorded on every job."""
        data = self.model_dump(mode="json")
        if data.get("layout") is None:  # keeps hashes of pre-layout profiles stable
            data.pop("layout", None)
        else:
            # Settings added after profiles were first stored count only when they are used,
            # so a stored profile still matches its recorded hash (no PROFILE_HASH_MISMATCH).
            layout = data["layout"]
            for key in _LATER_LAYOUT_BLOCKS:
                if layout.get(key) is None:
                    layout.pop(key, None)
            cleanup = layout.get("cleanup")
            if isinstance(cleanup, dict) and cleanup.get("complex_script") is False:
                cleanup.pop("complex_script")
        blob = json.dumps(data, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(blob.encode()).hexdigest()

    @classmethod
    def from_json(cls, raw: str | bytes) -> Profile:
        """Parse a profile from JSON, mapping validation errors to ``ProfileError``."""
        try:
            return cls.model_validate_json(raw)
        except ValueError as exc:
            raise ProfileError("INVALID_PROFILE", str(exc)[:500]) from exc


_LATER_LAYOUT_BLOCKS = ("answer_lines", "mcq", "fit")  # engine 0.3.0


def baseline_calibri_12() -> Profile:
    """The only confirmed rule so far: Calibri 12 pt.

    Scope is deliberately limited to body text and tables. Headers, footers, footnotes,
    endnotes and text boxes are ``tbd`` (see docs/FORMATTING_PROFILE.md) and therefore
    disabled until a tenant admin confirms them.
    """
    def tbd(rule_id: str, description: str, scope: str) -> Rule:
        return Rule(
            id=rule_id, description=description, status="tbd", enabled=False,
            scope=RuleScope(parts=[scope]),  # type: ignore[list-item]
            run_properties=RunProps(font="Calibri", size_pt=12),
        )

    return Profile(
        name="Calibri 12 baseline",
        version=1,
        rules=[
            Rule(
                id="FONT.CALIBRI-12.BODY",
                description="Body and table text: Calibri, 12 pt",
                status="confirmed",
                enabled=True,
                scope=RuleScope(parts=["body", "tables"]),
                run_properties=RunProps(font="Calibri", size_pt=12),
            ),
            tbd("FONT.CALIBRI-12.HEADERS", "Header text (scope TBD)", "headers"),
            tbd("FONT.CALIBRI-12.FOOTERS", "Footer text (scope TBD)", "footers"),
            tbd("FONT.CALIBRI-12.FOOTNOTES", "Footnote text (scope TBD)", "footnotes"),
            tbd("FONT.CALIBRI-12.ENDNOTES", "Endnote text (scope TBD)", "endnotes"),
            tbd("FONT.CALIBRI-12.TEXTBOXES", "Text-box text (scope TBD)", "textboxes"),
        ],
    )
