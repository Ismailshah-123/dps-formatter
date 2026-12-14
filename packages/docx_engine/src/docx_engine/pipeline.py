"""End-to-end processing: validate -> analyse -> format -> re-open -> verify.

Purpose: the single function the worker/API calls. It guarantees that a failed
verification NEVER returns output bytes (fail closed), and that verification runs on the
exact bytes that would be delivered (re-opened and re-validated as a package).
Inputs/outputs: ``bytes`` + ``Profile`` (+ role map) -> ``ProcessResult``.
Security: no network, no AI, no logging of content. Used by: worker_docx, CLI, tests.
"""
from __future__ import annotations

from dataclasses import dataclass

from .blocks import extract_blocks, parse_content_parts
from .formatter import FormatResult, format_package
from .inventory import _SEVERITY_ORDER, detect_findings
from .layout import LayoutMeta, LayoutResult, apply_layout
from .package import DocxPackage, PackageLimits
from .profile import Profile
from .verify import STATUS_FAILED, Report, parts_digest, verify


@dataclass
class ProcessResult:
    output: bytes | None  # None whenever status == failed
    report: Report


def transform(src: DocxPackage, profile: Profile, role_map: dict[str, str] | None = None,
              meta: LayoutMeta | None = None) -> tuple[DocxPackage, FormatResult, LayoutResult]:
    """Stage 1 (run formatter) then stage 2 (layout). Pure and deterministic."""
    result = format_package(src, profile, role_map)
    lay = apply_layout(result.package, profile, meta)
    return lay.package, result, lay


def process_docx(
    data: bytes,
    profile: Profile,
    role_map: dict[str, str] | None = None,
    limits: PackageLimits | None = None,
    meta: LayoutMeta | None = None,
) -> ProcessResult:
    """Format ``data`` under ``profile``. Raises ``PackageError`` for unacceptable input."""
    src = DocxPackage.from_bytes(data, limits)
    before = parts_digest(src)
    parsed = parse_content_parts(src)
    findings = detect_findings(src, parsed, profile, extract_blocks(parsed))
    pkg, result, lay = transform(src, profile, role_map, meta)
    findings = sorted(findings + lay.findings,
                      key=lambda f: (-_SEVERITY_ORDER[f.severity], f.code))
    out_bytes = pkg.to_bytes()
    out_pkg = DocxPackage.from_bytes(out_bytes, limits)  # delivered bytes must re-validate
    report = verify(
        src, out_pkg, profile, role_map, findings, result.applied, result.skipped,
        source_digest_before=before, output_bytes=out_bytes, meta=meta,
        rerun=lambda s: transform(s, profile, role_map, meta)[0].to_bytes(),
    )
    report.layout_changes = lay.changes
    return ProcessResult(None if report.status == STATUS_FAILED else out_bytes, report)
