"""Deterministic, role-aware formatter (the ONLY code that edits a document).

Purpose: apply the enabled, confirmed rules of a ``Profile`` to a COPY of a DOCX package
by editing run/paragraph-mark properties in place. It never touches text, order,
structure or package parts other than the content parts it edits; parts it does not
change keep their original bytes.
Inputs/outputs: ``DocxPackage`` + ``Profile`` (+ optional role map) -> ``FormatResult``.
Security/safety: no AI, no network, no randomness. Runs the formatter cannot safely
change (equations, symbol fonts, complex-script text) are LEFT UNTOUCHED and counted so
they surface in the report instead of being silently altered.
Used by: pipeline, verify (re-runs it to prove determinism and to plan conformance checks).
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from lxml import etree

from .blocks import block_scope, iter_runs, parse_content_parts, run_text
from .ooxml import PPR_ORDER, RPR_ORDER, W, insert_ordered, w
from .package import DocxPackage
from .profile import Profile, Rule
from .xmlutil import serialize_xml

_SYMBOL_FONTS = ("symbol", "wingdings", "webdings", "mt extra")
_CS_RANGES = ((0x0590, 0x08FF), (0x0900, 0x109F), (0xFB1D, 0xFDFF), (0xFE70, 0xFEFF))


@dataclass(frozen=True)
class EffectiveProps:
    """Merged run properties for one paragraph plus the rules that supplied them."""

    font: str | None
    size_pt: float | None
    rule_ids: tuple[str, ...]

    @property
    def size_half_points(self) -> str | None:
        return None if self.size_pt is None else str(round(self.size_pt * 2))


@dataclass
class Target:
    """A run or paragraph mark. ``props is None`` means it MUST NOT be modified."""

    kind: str  # "run" | "mark"
    owner: etree._Element
    props: EffectiveProps | None
    reason: str | None = None


@dataclass
class FormatResult:
    package: DocxPackage
    applied: dict[str, dict[str, int]] = field(default_factory=dict)
    skipped: dict[str, int] = field(default_factory=dict)
    changed_parts: list[str] = field(default_factory=list)


# ------------------------------------------------------------------ eligibility
def _flag_on(el: etree._Element) -> bool:
    return (el.get(w("val")) or "1").lower() not in ("0", "false", "off")


def has_complex_script(run: etree._Element) -> bool:
    """True if the run is marked RTL or contains Arabic/Hebrew/Indic-family characters."""
    rpr = run.find(w("rPr"))
    if rpr is not None:
        rtl = rpr.find(w("rtl"))
        if rtl is not None and _flag_on(rtl):
            return True
    return any(any(lo <= ord(c) <= hi for lo, hi in _CS_RANGES) for c in run_text(run))


def is_symbol_run(run: etree._Element) -> bool:
    """True for symbol/dingbat runs (bullets, ticks) whose font must not be replaced."""
    if run.find(w("sym")) is not None:
        return True
    rf = run.find(f"{w('rPr')}/{w('rFonts')}")
    if rf is not None:
        name = (rf.get(w("ascii")) or rf.get(w("hAnsi")) or "").lower()
        return name.startswith(_SYMBOL_FONTS)
    return False


def skip_reason(run: etree._Element, in_math: bool) -> str | None:
    """Why a run is left untouched (None = eligible)."""
    if in_math:
        return "math"
    if has_complex_script(run):
        return "complex_script"
    if is_symbol_run(run):
        return "symbol_font"
    return None


def effective_props(scope: str, role: str, rules: list[Rule]) -> EffectiveProps | None:
    """Merge enabled rules matching ``scope``/``role``; later rules win per property."""
    font: str | None = None
    size: float | None = None
    ids: list[str] = []
    for r in rules:
        if scope in r.scope.parts and (r.scope.roles is None or role in r.scope.roles):
            ids.append(r.id)
            if r.run_properties.font is not None:
                font = r.run_properties.font
            if r.run_properties.size_pt is not None:
                size = r.run_properties.size_pt
    return EffectiveProps(font, size, tuple(ids)) if ids else None


def plan_paragraph(p: etree._Element, scope: str, role: str, rules: list[Rule]) -> list[Target]:
    """List every run and the paragraph mark with the props it must receive (or None).

    Shared by the formatter (to apply) and the verifier (to check), so both agree on
    exactly what is in scope.
    """
    props = effective_props(scope, role, rules)
    targets: list[Target] = []
    runs = 0
    eligible = 0
    for run, in_math in iter_runs(p):
        runs += 1
        if props is None:
            targets.append(Target("run", run, None, "out_of_scope"))
            continue
        reason = skip_reason(run, in_math)
        if reason:
            targets.append(Target("run", run, None, reason))
        else:
            eligible += 1
            targets.append(Target("run", run, props))
    if props is None:
        targets.append(Target("mark", p, None, "out_of_scope"))
    elif runs == 0 or eligible > 0:
        targets.append(Target("mark", p, props))
    else:
        targets.append(Target("mark", p, None, "all_runs_skipped"))
    return targets


# ------------------------------------------------------------------ rPr access
def rpr_of(target: Target) -> etree._Element | None:
    """Existing ``w:rPr`` for the target (None if it has none)."""
    if target.kind == "run":
        return target.owner.find(w("rPr"))
    return target.owner.find(f"{w('pPr')}/{w('rPr')}")


def _ensure_rpr(target: Target) -> etree._Element:
    owner = target.owner
    if target.kind == "run":
        rpr = owner.find(w("rPr"))
        if rpr is None:
            rpr = etree.Element(w("rPr"))
            owner.insert(0, rpr)
        return rpr
    ppr = owner.find(w("pPr"))
    if ppr is None:
        ppr = etree.Element(w("pPr"))
        owner.insert(0, ppr)
    rpr = ppr.find(w("rPr"))
    if rpr is None:
        rpr = etree.Element(w("rPr"))
        insert_ordered(ppr, rpr, PPR_ORDER)
    return rpr


def _set(el: etree._Element, attr: str, value: str) -> bool:
    key = w(attr)
    if el.get(key) == value:
        return False
    el.set(key, value)
    return True


def _child(rpr: etree._Element, tag: str) -> tuple[etree._Element, bool]:
    found = rpr.find(w(tag))
    if found is not None:
        return found, False
    created = etree.Element(w(tag))
    insert_ordered(rpr, created, RPR_ORDER)
    return created, True


def apply_props(target: Target) -> bool:
    """Write the props onto the target. Returns True if anything changed. Idempotent."""
    props = target.props
    if props is None or (props.font is None and props.size_pt is None):
        return False
    changed = False
    had_rpr = rpr_of(target) is not None
    rpr = _ensure_rpr(target)
    changed |= not had_rpr
    if props.font is not None:
        rf, created = _child(rpr, "rFonts")
        changed |= created
        changed |= _set(rf, "ascii", props.font)
        changed |= _set(rf, "hAnsi", props.font)
        for theme_attr in ("asciiTheme", "hAnsiTheme"):  # theme attrs override ascii/hAnsi
            if rf.attrib.pop(w(theme_attr), None) is not None:
                changed = True
    if props.size_half_points is not None:
        sz, created = _child(rpr, "sz")
        changed |= created
        changed |= _set(sz, "val", props.size_half_points)
    return changed


# ------------------------------------------------------------------ main entry
def format_package(
    src: DocxPackage, profile: Profile, role_map: dict[str, str] | None = None
) -> FormatResult:
    """Return a NEW package with the profile applied. ``src`` is never modified."""
    rules = profile.enabled_rules()
    role_map = role_map or {}
    parsed = parse_content_parts(src)
    applied: dict[str, dict[str, int]] = {}
    skipped: Counter[str] = Counter()
    new_parts: dict[str, bytes] = {}
    for part, root in parsed.items():
        tree = root.getroottree()
        paragraphs = [(p, f"{part}#{tree.getpath(p)}") for p in root.iter(w("p"))]  # IDs first
        dirty = False
        for p, block_id in paragraphs:
            scope = block_scope(p, part)
            role = role_map.get(block_id, "unclassified")
            for t in plan_paragraph(p, scope, role, rules):
                if t.props is None:
                    skipped[t.reason or "unknown"] += 1
                    continue
                changed = apply_props(t)
                dirty |= changed
                for rid in t.props.rule_ids:
                    slot = applied.setdefault(rid, {"targets": 0, "changed": 0})
                    slot["targets"] += 1
                    slot["changed"] += int(changed)
        if dirty:
            new_parts[part] = serialize_xml(root, src.parts[part])
    return FormatResult(
        package=src.replace_parts(new_parts),
        applied=applied,
        skipped=dict(skipped),
        changed_parts=sorted(new_parts),
    )


__all__ = [
    "EffectiveProps",
    "FormatResult",
    "Target",
    "W",
    "apply_props",
    "effective_props",
    "format_package",
    "has_complex_script",
    "is_symbol_run",
    "plan_paragraph",
    "rpr_of",
    "skip_reason",
]
