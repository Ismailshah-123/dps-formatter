"""Synthetic tests for the safe intake boundary; never use real exam papers here."""
from __future__ import annotations

import pytest
from app.intake import ScannerUnavailable, validate_docx_upload
from docx import Document
from docx_engine.errors import PackageError


def synthetic_docx() -> bytes:
    import io
    out = io.BytesIO()
    doc = Document()
    doc.add_paragraph("SYNTHETIC EXAM FIXTURE - NOT A REAL PAPER")
    doc.save(out)
    return out.getvalue()


class CleanScanner:
    def scan(self, data: bytes) -> bool:
        assert data.startswith(b"PK")
        return True


class InfectedScanner:
    def scan(self, data: bytes) -> bool:
        return False


class BrokenScanner:
    def scan(self, data: bytes) -> bool:
        raise OSError("private scanner endpoint detail")


def test_accepts_synthetic_docx_when_scanner_says_clean() -> None:
    result = validate_docx_upload("paper.docx", synthetic_docx(), scanner=CleanScanner())
    assert result.scanner_status == "clean"
    assert result.sha256 and len(result.sha256) == 64
    assert result.package_parts > 0
    assert not hasattr(result, "text")


@pytest.mark.parametrize("name", ["../paper.docx", "C:\\paper.docx", "/tmp/paper.docx", "paper.pdf", "x" * 121 + ".docx"])
def test_rejects_unsafe_filenames(name: str) -> None:
    with pytest.raises(PackageError):
        validate_docx_upload(name, synthetic_docx(), scanner=CleanScanner())


def test_rejects_non_docx_bytes() -> None:
    with pytest.raises(PackageError):
        validate_docx_upload("paper.docx", b"not a zip", scanner=CleanScanner())


def test_required_scanner_missing_fails_closed() -> None:
    with pytest.raises(ScannerUnavailable):
        validate_docx_upload("paper.docx", synthetic_docx(), scanner=None)


def test_scanner_error_fails_closed_without_leaking_provider_message() -> None:
    with pytest.raises(ScannerUnavailable) as exc:
        validate_docx_upload("paper.docx", synthetic_docx(), scanner=BrokenScanner())
    assert "private scanner endpoint detail" not in str(exc.value)


def test_scanner_non_clean_result_blocks_upload() -> None:
    with pytest.raises(PackageError) as exc:
        validate_docx_upload("paper.docx", synthetic_docx(), scanner=InfectedScanner())
    assert exc.value.code == "MALWARE_SCAN_BLOCKED"


def test_scan_may_only_be_skipped_when_explicitly_disabled() -> None:
    result = validate_docx_upload(
        "paper.docx", synthetic_docx(), scanner=None, malware_scan_required=False
    )
    assert result.scanner_status == "not_required_by_development_policy"


@pytest.mark.parametrize("name", ["Chemistry (Paper 2) - Final.docx", "Class 9 Maths [A].docx",
                                  "O'Level English.docx", "اردو پرچہ.docx"])
def test_accepts_ordinary_staff_filenames(name: str) -> None:
    assert validate_docx_upload(name, synthetic_docx(), scanner=CleanScanner()).safe_filename == name


@pytest.mark.parametrize("name", [".hidden.docx", "a/b.docx", "tab\there.docx", "paper.docx.exe"])
def test_rejects_path_hidden_and_control_filenames(name: str) -> None:
    with pytest.raises(PackageError):
        validate_docx_upload(name, synthetic_docx(), scanner=CleanScanner())
