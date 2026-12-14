"""docx_engine: deterministic DOCX inspection, formatting and verification.

Pure library: no network, no database, no AI imports. See docs/ARCHITECTURE.md.
"""
from .blocks import Block, extract_blocks, parse_content_parts
from .errors import EngineError, PackageError, ProfileError
from .formatter import FormatResult, format_package
from .inventory import Finding, detect_findings, structural_inventory
from .layout import LayoutMeta, LayoutResult, apply_layout
from .package import DocxPackage, PackageLimits
from .pipeline import ProcessResult, process_docx
from .profile import (
    CleanupRule,
    HeaderRule,
    Layout,
    PageSetupRule,
    Profile,
    Rule,
    RuleScope,
    RunProps,
    baseline_calibri_12,
)
from .templates import template_list, template_profile
from .verify import STATUS_FAILED, STATUS_READY, STATUS_REVIEW, Report, verify
from .version import ENGINE_VERSION

__all__ = [
    "ENGINE_VERSION",
    "STATUS_FAILED",
    "STATUS_READY",
    "STATUS_REVIEW",
    "Block",
    "CleanupRule",
    "DocxPackage",
    "EngineError",
    "Finding",
    "FormatResult",
    "HeaderRule",
    "Layout",
    "LayoutMeta",
    "LayoutResult",
    "PackageError",
    "PackageLimits",
    "PageSetupRule",
    "ProcessResult",
    "Profile",
    "ProfileError",
    "Report",
    "Rule",
    "RuleScope",
    "RunProps",
    "apply_layout",
    "baseline_calibri_12",
    "detect_findings",
    "extract_blocks",
    "format_package",
    "parse_content_parts",
    "process_docx",
    "structural_inventory",
    "template_list",
    "template_profile",
    "verify",
]
