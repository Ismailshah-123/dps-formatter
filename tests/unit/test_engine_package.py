"""Upload/package validation: hostile and malformed inputs must be rejected before parsing."""
import io
import zipfile

import pytest
from docx_engine import DocxPackage, PackageError, PackageLimits

from tests.fixtures_synthetic.builders import (
    add_zip_entry,
    replace_zip_entry,
    rich_docx,
    simple_docx,
)


def _code(data: bytes, limits: PackageLimits | None = None) -> str:
    with pytest.raises(PackageError) as exc:
        DocxPackage.from_bytes(data, limits)
    return exc.value.code


def test_valid_docx_loads_and_roundtrips_deterministically():
    data = rich_docx()
    pkg = DocxPackage.from_bytes(data)
    assert "word/document.xml" in pkg.parts
    out1, out2 = pkg.to_bytes(), pkg.to_bytes()
    assert out1 == out2
    again = DocxPackage.from_bytes(out1)
    assert again.parts == pkg.parts and again.order == pkg.order


def test_not_a_zip_rejected():
    assert _code(b"this is plain text, renamed to .docx") == "NOT_ZIP"


def test_legacy_ole_doc_rejected():
    assert _code(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100) == "LEGACY_OR_ENCRYPTED_OLE"


def test_truncated_zip_rejected():
    assert _code(simple_docx()[:200]) in {"MALFORMED_ZIP", "NOT_ZIP"}


def test_oversized_upload_rejected():
    assert _code(simple_docx(), PackageLimits(max_upload_bytes=1000)) == "TOO_LARGE"


def test_too_many_entries_rejected():
    assert _code(simple_docx(), PackageLimits(max_entries=3)) == "TOO_MANY_ENTRIES"


def test_zip_bomb_by_ratio_rejected():
    bomb = add_zip_entry(simple_docx(), "word/media/bomb.bin", b"\x00" * (5 * 1024 * 1024))
    limits = PackageLimits(ratio_floor_bytes=1024, max_ratio=100)
    assert _code(bomb, limits) == "SUSPICIOUS_RATIO"


def test_uncompressed_total_limit_rejected():
    big = add_zip_entry(simple_docx(), "word/media/big.bin", b"\x01\x02" * 400_000)
    assert _code(big, PackageLimits(max_uncompressed_bytes=500_000, max_ratio=10_000)) in {
        "UNCOMPRESSED_TOO_LARGE", "ENTRY_TOO_LARGE"}


@pytest.mark.parametrize("name", ["../evil.xml", "/abs/evil.xml", "word\\evil.xml",
                                  "C:/evil.xml", "word/../../evil.xml"])
def test_path_traversal_names_rejected(name):
    data = add_zip_entry(simple_docx(), name, b"x")
    assert _code(data) == "UNSAFE_PATH"


def test_duplicate_entries_rejected():
    buf = io.BytesIO()
    src = zipfile.ZipFile(io.BytesIO(simple_docx()))
    with zipfile.ZipFile(buf, "w") as z:
        for info in src.infolist():
            z.writestr(info.filename, src.read(info.filename))
        with pytest.warns(UserWarning):
            z.writestr("word/document.xml", b"<dup/>")
    assert _code(buf.getvalue()) == "DUPLICATE_ENTRY"


def _set_encrypted_flag(data: bytes, name: bytes) -> bytes:
    """Patch the general-purpose 'encrypted' bit in the central directory for one entry."""
    buf = bytearray(data)
    pos = 0
    while True:
        pos = buf.find(b"PK\x01\x02", pos)
        if pos < 0:
            raise AssertionError("entry not found")
        nlen = int.from_bytes(buf[pos + 28:pos + 30], "little")
        if bytes(buf[pos + 46:pos + 46 + nlen]) == name:
            buf[pos + 8] |= 0x01
            return bytes(buf)
        pos += 4


def test_encrypted_flag_rejected():
    assert _code(_set_encrypted_flag(simple_docx(), b"word/document.xml")) == "ENCRYPTED"


def test_macro_enabled_rejected_by_vba_part():
    assert _code(add_zip_entry(simple_docx(), "word/vbaProject.bin", b"\x00")) == "MACRO_ENABLED"


def test_macro_enabled_rejected_by_content_type():
    def patch(b: bytes) -> bytes:
        return b.replace(b"wordprocessingml.document.main+xml",
                         b"ms-word.document.macroEnabled.main+xml".replace(b"ms-word", b"X"))
    data = replace_zip_entry(simple_docx(), "[Content_Types].xml",
                             lambda b: b.replace(
                                 b"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml",
                                 b"application/vnd.ms-word.document.macroEnabled.main+xml"))
    assert _code(data) == "MACRO_ENABLED"


def test_template_rejected():
    data = replace_zip_entry(simple_docx(), "[Content_Types].xml",
                             lambda b: b.replace(
                                 b"wordprocessingml.document.main+xml",
                                 b"wordprocessingml.template.main+xml"))
    assert _code(data) == "TEMPLATE_NOT_ACCEPTED"


def test_activex_rejected():
    assert _code(add_zip_entry(simple_docx(), "word/activeX/activeX1.xml", b"<a/>")) == "ACTIVEX"


def test_missing_required_part_rejected():
    buf = io.BytesIO()
    src = zipfile.ZipFile(io.BytesIO(simple_docx()))
    with zipfile.ZipFile(buf, "w") as z:
        for info in src.infolist():
            if info.filename != "word/document.xml":
                z.writestr(info.filename, src.read(info.filename))
    assert _code(buf.getvalue()) == "MISSING_PART"


def test_doctype_entity_in_xml_rejected():
    evil = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "boom">]><w:document xmlns:w="x"/>'
    assert _code(replace_zip_entry(simple_docx(), "word/document.xml", lambda b: evil)) == "DOCTYPE_IN_XML"


def test_malformed_document_xml_rejected():
    assert _code(replace_zip_entry(simple_docx(), "word/document.xml",
                                   lambda b: b"<w:document><unclosed>")) == "MALFORMED_XML"


def test_replace_unknown_part_refused():
    pkg = DocxPackage.from_bytes(simple_docx())
    with pytest.raises(PackageError):
        pkg.replace_parts({"word/new.xml": b"x"})
