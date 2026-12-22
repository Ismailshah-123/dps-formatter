"""Independent verification: prove (to the extent automation can) that only formatting changed.

Purpose: compare SOURCE and OUTPUT packages and decide ready / needs_manual_review / failed.
It never trusts the formatter: it re-derives block text, structure, canonical XML and
conformance itself, and re-runs the formatter to prove determinism.

Checks (all must pass for a ready output):
  I1 block count/order identical          I2 per-block raw text hash identical
  I3 structural inventory identical       I4 formatting-stripped canonical XML identical
  I5 untouched package parts byte-identical (names/order too)
  I6 source package unchanged by processing
  I7 deterministic: same inputs -> same bytes
  S1 scope integrity: runs/marks that must not be touched are byte-canonical identical
  C1 conformance: every targeted run/mark carries the profile's font/size explicitly
  L1-L13 (only when the profile has confirmed layout rules): page setup, single header,
  header text, LastPage bookmark, line rules, cleanup, package relationships, equation
  size, marks, keep-together, answer lines, MCQ options, fitted tables/pictures
  (see verify_layout). Content checks then run on ALIGNED views from which exactly the
  allowlisted layout markup is removed (answer blocks become one placeholder each side).

Security: reports contain counts, block IDs (xpaths) and hashes only -- never text.
Wording: statuses say "automated content checks passed", never "100% unchanged".
Used by: pipeline, API job report, tests.
"""
from __future__ import annotations

import copy
import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from lxml import etree

from . import content_guard  # independent of the formatter: see A1
from .blocks import block_scope, extract_blocks, paragraph_index, parse_content_parts
from .formatter import format_package, plan_paragraph, rpr_of
from .inventory import Finding, structural_inventory
from .layout import complex_target
from .ooxml import M, w
from .package import DocxPackage
from .profile import Profile
from .verify_layout import (
    HF_REL_SHORT,
    PLACEHOLDER,
    align,
    align_views,
    canonicalise_marks,
    cleaned_rpr,
    diff_parts,
    fit_plan,
    layout_checks,
    marks_key,
    normalise_cleanup,
    normalise_math,
    strip_keep,
    strip_layout,
)
from .version import ENGINE_VERSION

STATUS_READY = "ready"
STATUS_REVIEW = "needs_manual_review"
STATUS_FAILED = "failed"
STATUS_LABELS = {
    STATUS_READY: "Formatted — automated content checks passed",
    STATUS_REVIEW: "Needs manual review",
    STATUS_FAILED: "Failed — no ready output",
}
_TEXT_TAGS = {w("t"), w("delText"), w("instrText"), f"{{{M}}}t"}
_MAX_IDS = 10


@dataclass
class Check:
    id: str
    title: str
    passed: bool
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "passed": self.passed, "detail": self.detail}


@dataclass
class Report:
    status: str
    checks: list[Check]
    findings: list[Finding]
    applied: dict[str, dict[str, int]]
    skipped: dict[str, int]
    profile_name: str
    profile_version: int
    profile_hash: str
    engine_version: str = ENGINE_VERSION
    source_sha256: str = ""
    output_sha256: str = ""
    block_count: int = 0
    layout_changes: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=lambda: [
        "Automated checks are a safety net, not a guarantee: open the output in Word and "
        "inspect it before printing."
    ])

    @property
    def label(self) -> str:
        return STATUS_LABELS[self.status]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status, "label": self.label,
            "checks": [c.to_dict() for c in self.checks],
            "findings": [f.to_dict() for f in self.findings],
            "rules_applied": self.applied, "skipped_runs": self.skipped,
            "profile": {"name": self.profile_name, "version": self.profile_version,
                        "hash": self.profile_hash},
            "engine_version": self.engine_version, "source_sha256": self.source_sha256,
            "output_sha256": self.output_sha256, "block_count": self.block_count,
            "layout_changes": self.layout_changes,
            "notes": self.notes,
        }


# ------------------------------------------------------------------ normalisation
def parts_digest(pkg: DocxPackage) -> str:
    """Digest of every part (name + bytes) in order; used for the I6 immutability check."""
    h = hashlib.sha256()
    for name in pkg.order:
        h.update(name.encode())
        h.update(b"\x00")
        h.update(hashlib.sha256(pkg.parts[name]).digest())
    return h.hexdigest()


def _normalise(root: etree._Element, strip_font: bool, strip_size: bool) -> etree._Element:
    """Copy ``root`` and remove ONLY the allowlisted formatting so content can be compared."""
    tree = copy.deepcopy(root)
    for el in tree.iter():  # insignificant whitespace between elements (pretty-printing)
        if not isinstance(el.tag, str):
            continue
        if el.tag not in _TEXT_TAGS and el.text is not None and not el.text.strip():
            el.text = None
        if el.tail is not None and not el.tail.strip():
            el.tail = None
    for rpr in list(tree.iter(w("rPr"))):
        parent = rpr.getparent()
        if parent is None:
            continue
        run_level = parent.tag == w("r")
        mark_level = parent.tag == w("pPr") and (
            parent.getparent() is not None and parent.getparent().tag == w("p"))
        if not (run_level or mark_level):
            continue
        if any(a.tag in (f"{{{M}}}oMath", f"{{{M}}}oMathPara") for a in rpr.iterancestors()):
            continue
        if strip_font:
            rf = rpr.find(w("rFonts"))
            if rf is not None:
                for a in ("ascii", "hAnsi", "asciiTheme", "hAnsiTheme"):
                    rf.attrib.pop(w(a), None)
                if not rf.attrib:
                    rpr.remove(rf)
        if strip_size:
            sz = rpr.find(w("sz"))
            if sz is not None:
                rpr.remove(sz)
        if len(rpr) == 0 and not rpr.attrib:
            parent.remove(rpr)
            if mark_level and len(parent) == 0 and not parent.attrib:
                parent.getparent().remove(parent)
    return tree


def _c14n(el: etree._Element | None) -> bytes:
    return b"" if el is None else etree.tostring(el, method="c14n")


def _fmt_ids(ids: list[str]) -> str:
    shown = ", ".join(ids[:_MAX_IDS])
    more = f" (+{len(ids) - _MAX_IDS} more)" if len(ids) > _MAX_IDS else ""
    return shown + more


# ------------------------------------------------------------------ main entry
def verify(
    source: DocxPackage,
    output: DocxPackage,
    profile: Profile,
    role_map: dict[str, str] | None = None,
    findings: list[Finding] | None = None,
    applied: dict[str, dict[str, int]] | None = None,
    skipped: dict[str, int] | None = None,
    source_digest_before: str | None = None,
    output_bytes: bytes | None = None,
    meta: Any = None,
    rerun: Callable[[DocxPackage], bytes] | None = None,
) -> Report:
    """Compare ``source`` with ``output`` and return a content-free ``Report``.

    ``meta`` (``LayoutMeta``) is what staff typed at upload; ``rerun`` re-runs the whole
    transform for the determinism check (defaults to the run formatter alone).
    """
    role_map = role_map or {}
    diff = diff_parts(source, output, profile)
    rules = profile.enabled_rules()
    strip_font = any(r.run_properties.font is not None for r in rules)
    strip_size = any(r.run_properties.size_pt is not None for r in rules)
    checks: list[Check] = []

    src_parsed_full = parse_content_parts(source)
    out_parsed_full = parse_content_parts(output)
    al = None
    key = marks_key(diff, strip_font, strip_size)
    if diff.active:
        src_parsed = strip_layout(src_parsed_full, diff, set(diff.removed), is_output=False)
        out_parsed = strip_layout(out_parsed_full, diff, set(diff.added), is_output=True)
        normalise_math(src_parsed, diff)  # equation sizes only; structure still compared
        normalise_math(out_parsed, diff)
        sdoc, odoc = src_parsed_full.get("word/document.xml"), out_parsed_full.get("word/document.xml")
        al = align(sdoc, odoc, diff)
        align_views(src_parsed, out_parsed, al, diff, key, fit_plan(al, sdoc, odoc, diff))
        canonicalise_marks(src_parsed, out_parsed, diff, key)
        strip_keep(src_parsed, out_parsed, diff, output)
    else:
        src_parsed, out_parsed = src_parsed_full, out_parsed_full
    src_blocks = extract_blocks(src_parsed)
    out_blocks = extract_blocks(out_parsed)

    # I1 + I2 -----------------------------------------------------------------
    same_ids = [b.block_id for b in src_blocks] == [b.block_id for b in out_blocks]
    checks.append(Check("I1", "Block count and order identical", same_ids,
                        "" if same_ids else f"{len(src_blocks)} source vs {len(out_blocks)} output blocks"))
    bad_text: list[str] = []
    if same_ids:
        bad_text = [a.block_id for a, b in zip(src_blocks, out_blocks, strict=True) if a.text_hash != b.text_hash]
    checks.append(Check("I2", "Per-block text identical", same_ids and not bad_text,
                        _fmt_ids(bad_text) if bad_text else ""))

    # I3 ------------------------------------------------------------------------
    skip_rels = HF_REL_SHORT if diff.header is not None else frozenset()
    inv_src = structural_inventory(source, src_parsed, skip_rels)
    inv_out = structural_inventory(output, out_parsed, skip_rels)
    checks.append(Check("I3", "Structural inventory identical", inv_src == inv_out,
                        "" if inv_src == inv_out else "inventory differs"))

    # I4 ------------------------------------------------------------------------
    bad_parts: list[str] = []
    bad_blocks: list[str] = []
    for part in src_parsed:
        # cleanup markup first, so an rPr left empty is then dropped by _normalise
        sa = copy.deepcopy(src_parsed[part])
        normalise_cleanup(sa, diff)
        a = _normalise(sa, strip_font, strip_size)
        b = None
        if part in out_parsed:
            sb = copy.deepcopy(out_parsed[part])
            normalise_cleanup(sb, diff)
            b = _normalise(sb, strip_font, strip_size)
        if b is None or _c14n(a) != _c14n(b):
            bad_parts.append(part)
            if b is not None:
                pa, pb = paragraph_index({part: a}), paragraph_index({part: b})
                bad_blocks += [k for k, v in pa.items() if k in pb and _c14n(v) != _c14n(pb[k])]
    checks.append(Check("I4", "Formatting-stripped canonical XML identical", not bad_parts,
                        "" if not bad_parts else f"parts: {', '.join(bad_parts)}; blocks: {_fmt_ids(bad_blocks)}"))

    # I5 ------------------------------------------------------------------------
    allowed = set(source.content_part_names())
    if diff.header is not None:
        allowed |= {"word/_rels/document.xml.rels", "[Content_Types].xml", "word/settings.xml"}
    same_layout = ([n for n in source.order if n not in diff.removed]
                   == [n for n in output.order if n not in diff.added])
    differing = [n for n in source.order
                 if n in output.parts and n not in allowed and n not in diff.removed
                 and source.parts[n] != output.parts[n]]
    checks.append(Check("I5", "Untouched package parts byte-identical", same_layout and not differing,
                        "" if same_layout and not differing else
                        f"layout_same={same_layout}; changed: {', '.join(differing) or 'none'}"))

    # I6 ------------------------------------------------------------------------
    if source_digest_before is None:
        checks.append(Check("I6", "Source package unchanged by processing", True,
                            "no baseline supplied; storage layer verifies the stored original"))
    else:
        ok = parts_digest(source) == source_digest_before
        checks.append(Check("I6", "Source package unchanged by processing", ok))

    # I7 ------------------------------------------------------------------------
    again = (rerun(source) if rerun is not None
             else format_package(source, profile, role_map).package.to_bytes())
    current = output_bytes if output_bytes is not None else output.to_bytes()
    checks.append(Check("I7", "Deterministic (re-run gives identical bytes)", again == current))

    # I8 + I9 -- independent of the layout plan (audit finding A1) ---------------
    # Parsed fresh from the packages so the guard never sees a view that the plan has
    # already edited, and computed with no formatter module in the call path.
    guard_src = parse_content_parts(source).get("word/document.xml")
    guard_out = parse_content_parts(output).get("word/document.xml")
    ok8, detail8 = content_guard.text_preserved(guard_src, guard_out)
    checks.append(Check("I8", "Body text preserved, independent of the layout plan",
                        ok8, detail8))
    spans = [(b.start, b.end) for b in al.blocks] if al is not None else []
    ok9, detail9 = content_guard.exclusions_safe(guard_src, spans)
    checks.append(Check("I9", "Nothing carrying exam text excluded from comparison",
                        ok9, detail9))
    ok10, detail10 = content_guard.header_footer_preserved(
        parse_content_parts(source), parse_content_parts(output))
    checks.append(Check("I10", "Header and footer content preserved", ok10, detail10))

    # S1 + C1 -------------------------------------------------------------------
    s1_bad: list[str] = []
    c1_bad: list[str] = []
    c1_total = 0
    src_idx, out_idx = paragraph_index(src_parsed), paragraph_index(out_parsed)
    for block_id, sp in src_idx.items():
        op = out_idx.get(block_id)
        if op is None:
            s1_bad.append(block_id)
            continue
        if sp.get(PLACEHOLDER) and op.get(PLACEHOLDER):
            continue  # an answer block: checked by L11
        part = block_id.split("#", 1)[0]
        scope = block_scope(sp, part)
        role = role_map.get(block_id, "unclassified")
        st, ot = plan_paragraph(sp, scope, role, rules), plan_paragraph(op, scope, role, rules)
        if len(st) != len(ot):
            s1_bad.append(block_id)
            continue
        crule = diff.cleanup
        for a, b in zip(st, ot, strict=True):
            if a.props is None and crule is not None and crule.complex_script and complex_target(a):
                # Urdu/right-to-left run: only highlight/shading/colour may have gone
                if cleaned_rpr(rpr_of(a), crule) != cleaned_rpr(rpr_of(b), crule):
                    s1_bad.append(block_id)
            elif a.props is None:
                if _c14n(rpr_of(a)) != _c14n(rpr_of(b)):
                    s1_bad.append(block_id)
            else:
                c1_total += 1
                if not _conforms(rpr_of(b), a.props):
                    c1_bad.append(block_id)
    checks.append(Check("S1", "Out-of-scope text left untouched", not s1_bad,
                        _fmt_ids(sorted(set(s1_bad))) if s1_bad else ""))
    checks.append(Check("C1", "Targeted text conforms to the profile", not c1_bad,
                        f"{c1_total - len(c1_bad)}/{c1_total} targets conform"
                        + (f"; first failures: {_fmt_ids(sorted(set(c1_bad)))}" if c1_bad else "")))

    if diff.active:
        checks += layout_checks(source, output, profile, out_parsed_full, diff, meta, Check,
                                al, src_parsed_full, key)

    findings = findings or []
    if any(not c.passed for c in checks):
        status = STATUS_FAILED
    elif any(f.severity == "review" for f in findings):
        status = STATUS_REVIEW
    else:
        status = STATUS_READY
    return Report(
        status=status, checks=checks, findings=findings, applied=applied or {},
        skipped=skipped or {}, profile_name=profile.name, profile_version=profile.version,
        profile_hash=profile.content_hash(), source_sha256=source.source_sha256,
        output_sha256=hashlib.sha256(current).hexdigest(), block_count=len(src_blocks),
    )


def _conforms(rpr: etree._Element | None, props: Any) -> bool:
    """True if ``rpr`` explicitly carries the profile's font and size."""
    if rpr is None:
        return props.font is None and props.size_pt is None
    if props.font is not None:
        rf = rpr.find(w("rFonts"))
        if rf is None or rf.get(w("ascii")) != props.font or rf.get(w("hAnsi")) != props.font:
            return False
        if rf.get(w("asciiTheme")) is not None or rf.get(w("hAnsiTheme")) is not None:
            return False
    if props.size_half_points is not None:
        sz = rpr.find(w("sz"))
        if sz is None or sz.get(w("val")) != props.size_half_points:
            return False
    return True
