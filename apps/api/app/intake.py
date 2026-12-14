"""Safe DOCX intake primitives for the Day 2 upload workflow.

Purpose: validate an untrusted upload before it can be persisted or queued.
Inputs/outputs: filename + raw bytes + a scanner implementation -> validated package metadata.
Security: extension and size are not trusted; the DOCX package validator runs before XML use;
scanner failures fail closed when scanning is required; document text is never logged or returned.
Used by: POST /api/v1/jobs/upload (api/routes/uploads.py). Tests: tests/unit/test_intake.py.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Protocol

from docx_engine.errors import PackageError
from docx_engine.package import DocxPackage, PackageLimits

# Letters/digits in any script plus common punctuation staff use in paper names, e.g.
# "Chemistry (Paper 2) - Final.docx". No path separators, control characters or leading dots.
# Total length <= 120 characters (QA-021).
_SAFE_FILENAME = re.compile(r"^\w[\w .,()\[\]&'+-]{0,114}\.docx$", re.IGNORECASE)


class ScannerUnavailable(RuntimeError):
    """The configured malware scanner could not be reached; the upload must not proceed."""


class MalwareScanner(Protocol):
    """Adapter contract for ClamAV or another approved scanner."""

    def scan(self, data: bytes) -> bool:
        """Return True only when the scanner positively reports a clean file."""


@dataclass(frozen=True)
class IntakeResult:
    """Content-free metadata emitted after package validation and malware scanning."""

    safe_filename: str
    size_bytes: int
    sha256: str
    package_parts: int
    scanner_status: str


def validate_docx_upload(
    filename: str | None,
    data: bytes,
    *,
    max_upload_bytes: int = 20 * 1024 * 1024,
    scanner: MalwareScanner | None,
    malware_scan_required: bool = True,
) -> IntakeResult:
    """Validate an upload and return safe metadata; never return document text or bytes.

    A missing scanner is acceptable only when policy explicitly disables scanning (for local
    isolated tests/development). A configured scanner that errors or returns a non-clean result
    blocks intake. The caller remains responsible for authenticated tenant authorization,
    encrypted storage, and cleanup after any later failure.
    """
    if not filename or not _SAFE_FILENAME.fullmatch(filename) or filename in {".", ".."}:
        raise PackageError("UNSAFE_FILENAME", "Use a simple .docx filename with no path")
    if not data:
        raise PackageError("EMPTY_UPLOAD", "The uploaded file is empty")
    if len(data) > max_upload_bytes:
        raise PackageError("TOO_LARGE", "File exceeds the upload size limit")

    package = DocxPackage.from_bytes(data, PackageLimits(max_upload_bytes=max_upload_bytes))

    if scanner is None:
        if malware_scan_required:
            raise ScannerUnavailable("Required malware scanner is not configured")
        scan_status = "not_required_by_development_policy"
    else:
        try:
            clean = scanner.scan(data)
        except Exception:
            # Do not chain provider details: they may include sensitive paths or payloads.
            raise ScannerUnavailable("Required malware scanner did not complete") from None
        if clean is not True:
            raise PackageError("MALWARE_SCAN_BLOCKED", "File was not cleared by malware scanning")
        scan_status = "clean"

    return IntakeResult(
        safe_filename=filename,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        package_parts=len(package.order),
        scanner_status=scan_status,
    )
