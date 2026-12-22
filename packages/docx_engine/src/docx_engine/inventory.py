"""Structural inventory and findings (what the document contains, content-free).

Purpose: (1) count/hash every construct that must survive formatting (tables, drawings,
fields, equations, section/page breaks, relationships, ...) so verify can prove nothing was
added or removed; (2) raise ``Finding`` objects for constructs that need human attention.
Inputs/outputs: parsed parts + package -> ``dict`` inventory / ``list[Finding]``.
Security: output contains counts, hashes and IDs only -- never paragraph text.
Used by: verify (I3), pipeline (findings on the source), survey, API reports.
"""
from __future__ import annotations

import hashlib
from collections import Counter
from dataclasses import dataclass
from typing import Any

from lxml import etree

from .blocks import Block, extract_blocks
from .formatter import has_complex_script, is_symbol_run
from .ooxml import M, W, local, ns_of, w
from .package import DocxPackage
from .profile import ALL_SCOPES, Profile
from .xmlutil import parse_xml

_COUNT_W = {
    "p", "tbl", "tr", "tc", "drawing", "pict", "object", "hyperlink", "fldSimple", "sectPr",
    "bookmarkStart", "commentReference", "footnoteReference", "endnoteReference", "sdt",
    "txbxContent", "ins", "del", "moveFrom", "moveTo", "rPrChange", "pPrChange",
    "sectPrChange", "tblPrChange", "trPrChange", "tcPrChange", "sym", "lastRenderedPageBreak",
}
_TRACKED = ("ins", "del", "moveFrom", "moveTo", "rPrChange", "pPrChange", "sectPrChange",
            "tblPrChange", "trPrChange", "tcPrChange")
_SEVERITY_ORDER = {"info": 0, "warning": 1, "review": 2}


@dataclass(frozen=True)
class Finding:
    """Something a human should know about. ``review`` blocks a 'ready' status."""

    code: str
    severity: str  # info | warning | review
    message: str
    count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "severity": self.severity,
                "message": self.message, "count": self.count}


def _digest(items: list[str]) -> str:
    return hashlib.sha256("\x00".join(items).encode("utf-8")).hexdigest()


def _rels_for(pkg: DocxPackage, part: str) -> list[tuple[str, str, str, str]]:
    """Normalised relationship tuples for a content part (sorted)."""
    base, name = part.rsplit("/", 1)
    rels_name = f"{base}/_rels/{name}.rels"
    if rels_name not in pkg.parts:
        return []
    root = parse_xml(pkg.parts[rels_name], rels_name)
    out = []
    for el in root:
        if isinstance(el.tag, str):
            out.append((el.get("Id") or "", (el.get("Type") or "").rsplit("/", 1)[-1],
                        el.get("Target") or "", el.get("TargetMode") or "Internal"))
    return sorted(out)


def structural_inventory(pkg: DocxPackage, parsed: dict[str, etree._Element],
                         skip_rel_types: frozenset[str] = frozenset()) -> dict[str, Any]:
    """Counts and digests of every preservation-relevant construct.

    ``skip_rel_types`` (short names such as ``header``) leaves relationships out of the
    digest; the verifier uses it only when a confirmed header rule replaced them and
    checks those relationships separately.
    """
    counts: Counter[str] = Counter()
    instr: list[str] = []
    omml: list[str] = []
    rels: list[str] = []
    for part, root in parsed.items():
        for el in root.iter():
            if not isinstance(el.tag, str):
                continue
            ns, name = ns_of(el), local(el)
            if ns == W:
                if name in _COUNT_W:
                    counts[f"{part}:w:{name}"] += 1
                elif name == "br":
                    counts[f"{part}:w:br[{el.get(w('type')) or 'text'}]"] += 1
                elif name == "fldChar":
                    counts[f"{part}:w:fldChar[{el.get(w('fldCharType'))}]"] += 1
                elif name == "instrText":
                    instr.append(f"{part}|{el.text or ''}")
                if name == "fldSimple":
                    instr.append(f"{part}|{el.get(w('instr')) or ''}")
            elif ns == M and name == "oMath":
                omml.append(hashlib.sha256(etree.tostring(el, method="c14n")).hexdigest())
                counts[f"{part}:m:oMath"] += 1
        rels.extend(f"{part}|{'|'.join(r)}" for r in _rels_for(pkg, part)
                    if r[1] not in skip_rel_types)
    counts_dict = dict(sorted(counts.items()))
    return {
        "counts": counts_dict,
        "digests": {
            "fields": _digest(instr),
            "equations": _digest(omml),
            "relationships": _digest(rels),
        },
    }


def _total(inv: dict[str, Any], suffix: str) -> int:
    return sum(v for k, v in inv["counts"].items() if k.endswith(suffix))


def detect_findings(
    pkg: DocxPackage,
    parsed: dict[str, etree._Element],
    profile: Profile,
    blocks: list[Block] | None = None,
) -> list[Finding]:
    """Findings for the SOURCE document under ``profile`` (see docs/CONTENT_PRESERVATION)."""
    inv = structural_inventory(pkg, parsed)
    blocks = blocks if blocks is not None else extract_blocks(parsed)
    covered = profile.covered_scopes()
    findings: list[Finding] = []

    tracked = sum(_total(inv, f":w:{t}") for t in _TRACKED)
    if tracked:
        findings.append(Finding(
            "TRACKED_CHANGES", "review",
            "Tracked changes are present; they were preserved, not accepted or rejected.", tracked))
    boxes = sum(1 for b in blocks if b.scope == "textboxes" and b.text_len)
    if boxes:
        sev = "info" if "textboxes" in covered else "review"
        findings.append(Finding(
            "TEXT_BOXES", sev,
            "Text boxes are present" + ("" if sev == "info" else " and are not covered by the profile."),
            boxes))
    embedded = _total(inv, ":w:object") + sum(1 for n in pkg.order if n.startswith("word/embeddings/"))
    if embedded:
        findings.append(Finding(
            "EMBEDDED_OBJECTS", "review",
            "Embedded objects are present; they were preserved untouched and never executed.",
            embedded))
    controls = _total(inv, ":w:sdt")
    if controls:
        findings.append(Finding("CONTENT_CONTROLS", "review",
                                "Content controls are present and were preserved.", controls))
    comments = _total(inv, ":w:commentReference") + (1 if "word/comments.xml" in pkg.parts else 0)
    if comments:
        findings.append(Finding("COMMENTS", "review", "Comments are present and were preserved.",
                                comments))

    ext_links = ext_other = 0
    for part in parsed:
        for _id, rtype, _target, mode in _rels_for(pkg, part):
            if mode == "External":
                if rtype == "hyperlink":
                    ext_links += 1
                else:
                    ext_other += 1
    if ext_other:
        findings.append(Finding("EXTERNAL_REFERENCES", "review",
                                "External (non-hyperlink) references present; never fetched.",
                                ext_other))
    if ext_links:
        findings.append(Finding("EXTERNAL_HYPERLINKS", "info",
                                "External hyperlinks preserved; never fetched.", ext_links))

    cs = sym = 0
    for root in parsed.values():
        for run in root.iter(w("r")):
            if any(a.tag in (f"{{{M}}}oMath", f"{{{M}}}oMathPara") for a in run.iterancestors()):
                continue
            cs += has_complex_script(run)
            sym += is_symbol_run(run)
    if cs:
        findings.append(Finding(
            "COMPLEX_SCRIPT_RUNS", "warning",
            "Right-to-left / complex-script runs (e.g. Urdu, Arabic) were left untouched; "
            "the formatting scope for them is not confirmed yet.", cs))
    math = _total(inv, ":m:oMath")
    math_rule = profile.layout_rule("math")
    if math and math_rule is not None:
        findings.append(Finding("EQUATIONS_SIZED", "info",
                                "Equations were set to the profile size; their content, structure "
                                "and math font were left unchanged.", math))
    elif math:
        findings.append(Finding("EQUATIONS_UNTOUCHED", "info",
                                "Equations were left untouched (scope not confirmed).", math))
    if sym:
        findings.append(Finding("SYMBOL_RUNS_UNTOUCHED", "info",
                                "Symbol-font runs (bullets/ticks) were left untouched.", sym))

    header_rule = profile.layout_rule("header")
    replaced: set[str] = set()
    if header_rule is not None:
        replaced = {"headers"} | ({"footers"} if getattr(header_rule, "remove_footers", False) else set())
        # A2: a header/footer carrying content is no longer replaced at all -- the layout
        # stage leaves it alone and raises SOURCE_HEADER_HAS_CONTENT for a reviewer. The old
        # SOURCE_HEADERS_REPLACED note claimed the text had been replaced, which would now be
        # untrue. ``replaced`` is still used below to keep the scope warnings quiet.
    for scope in ALL_SCOPES:
        if scope == "textboxes" or scope in covered or scope in replaced:
            continue
        n = sum(1 for b in blocks if b.scope == scope and b.text_len)
        if n:
            findings.append(Finding(
                f"SCOPE_NOT_COVERED.{scope}", "warning",
                f"Text in '{scope}' is present but no confirmed rule covers it; left unformatted.",
                n))
    if not any(b.text_len for b in blocks):
        findings.append(Finding("EMPTY_DOCUMENT", "review", "The document contains no text.", 0))
    findings.sort(key=lambda f: (-_SEVERITY_ORDER[f.severity], f.code))
    return findings
