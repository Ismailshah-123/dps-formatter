"""DOCX package validation, loading and deterministic writing.

Purpose: accept untrusted bytes, decide whether they are an acceptable ``.docx``
package (extension alone is never trusted), hold every part as raw bytes, and write a
package back deterministically so untouched parts stay byte-identical.
Inputs/outputs: ``bytes`` -> ``DocxPackage`` -> ``bytes``.
Security: ZIP signature, entry-count, declared/actual decompressed size, compression
ratio, path-traversal, duplicate-entry, encryption, legacy-OLE, macro and ActiveX checks
all run BEFORE any XML is parsed. Nothing is executed or fetched.
Used by: formatter, verify, pipeline, API upload route, worker.
"""
from __future__ import annotations

import hashlib
import io
import re
import zipfile
import zlib
from dataclasses import dataclass, field

from .errors import PackageError
from .xmlutil import parse_xml

MAIN_CT = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
_TEMPLATE_CTS = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.template.main+xml",
    "application/vnd.ms-word.template.macroEnabledTemplate.main+xml",
}
_MACRO_CTS = {
    "application/vnd.ms-word.document.macroEnabled.main+xml",
    "application/vnd.ms-word.template.macroEnabledTemplate.main+xml",
}
_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_FIXED_DATE = (1980, 1, 1, 0, 0, 0)
_CONTENT_RE = re.compile(r"^word/(document|header\d*|footer\d*|footnotes|endnotes)\.xml$")
_REQUIRED = ("[Content_Types].xml", "_rels/.rels", "word/document.xml")


@dataclass(frozen=True)
class PackageLimits:
    """Upload/processing limits. Defaults mirror ``.env.example``."""

    max_upload_bytes: int = 20 * 1024 * 1024
    max_entries: int = 2000
    max_uncompressed_bytes: int = 100 * 1024 * 1024
    max_entry_bytes: int = 50 * 1024 * 1024
    max_ratio: int = 200  # applied to entries larger than ``ratio_floor_bytes``
    ratio_floor_bytes: int = 1024 * 1024


@dataclass
class DocxPackage:
    """An in-memory DOCX package: ordered part names, raw part bytes, compression."""

    order: list[str]
    parts: dict[str, bytes]
    compress: dict[str, int]
    source_sha256: str = field(default="")

    # ---------------------------------------------------------------- loading
    @classmethod
    def from_bytes(cls, data: bytes, limits: PackageLimits | None = None) -> DocxPackage:
        """Validate ``data`` as a DOCX package and load it. Raises ``PackageError``."""
        limits = limits or PackageLimits()
        if len(data) > limits.max_upload_bytes:
            raise PackageError("TOO_LARGE", "File exceeds the upload size limit")
        if data.startswith(_OLE_MAGIC):
            raise PackageError(
                "LEGACY_OR_ENCRYPTED_OLE",
                "Legacy .doc or password-protected Word file; only plain .docx is accepted",
            )
        if not data.startswith(b"PK\x03\x04"):
            raise PackageError("NOT_ZIP", "File is not a DOCX (ZIP) package")
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
        except (zipfile.BadZipFile, OSError) as exc:
            raise PackageError("MALFORMED_ZIP", "ZIP structure is malformed") from exc

        infos = zf.infolist()
        if len(infos) > limits.max_entries:
            raise PackageError("TOO_MANY_ENTRIES", "Package has too many entries")

        order: list[str] = []
        compress: dict[str, int] = {}
        seen: set[str] = set()
        declared_total = 0
        for info in infos:
            name = info.filename
            _check_name(name)
            # zipfile rewrites "\" to "/" in ``filename`` on Windows; the raw stored name
            # must pass too, so a hostile name is refused the same way on every OS.
            _check_name(info.orig_filename)
            if name in seen or name.lower() in {s.lower() for s in seen}:
                raise PackageError("DUPLICATE_ENTRY", "Package has duplicate entry names")
            seen.add(name)
            if info.flag_bits & 0x1:
                raise PackageError("ENCRYPTED", "Encrypted package entries are not accepted")
            if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise PackageError("UNSUPPORTED_COMPRESSION", "Unsupported ZIP compression")
            declared_total += info.file_size
            if info.file_size > limits.max_entry_bytes:
                raise PackageError("ENTRY_TOO_LARGE", "A package entry is too large")
            ratio = info.file_size / max(info.compress_size, 1)
            if info.file_size > limits.ratio_floor_bytes and ratio > limits.max_ratio:
                raise PackageError("SUSPICIOUS_RATIO", "Entry compression ratio is suspicious")
            order.append(name)
            compress[name] = info.compress_type
        if declared_total > limits.max_uncompressed_bytes:
            raise PackageError("UNCOMPRESSED_TOO_LARGE", "Package expands beyond the size limit")

        parts: dict[str, bytes] = {}
        budget = limits.max_uncompressed_bytes
        try:
            for info in infos:
                if info.filename.endswith("/"):
                    parts[info.filename] = b""
                    continue
                cap = min(limits.max_entry_bytes, budget)
                with zf.open(info) as fh:
                    blob = fh.read(cap + 1)  # actual bytes, never trust declared sizes
                if len(blob) > cap:
                    raise PackageError("UNCOMPRESSED_TOO_LARGE", "Package expands beyond limit")
                budget -= len(blob)
                parts[info.filename] = blob
        except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError) as exc:
            raise PackageError("MALFORMED_ZIP", "A package entry could not be read") from exc

        pkg = cls(order, parts, compress, hashlib.sha256(data).hexdigest())
        pkg._validate_docx()
        return pkg

    def _validate_docx(self) -> None:
        for req in _REQUIRED:
            if req not in self.parts:
                raise PackageError("MISSING_PART", f"Required part {req} is missing")
        if any(n.lower().startswith("word/activex/") for n in self.order):
            raise PackageError("ACTIVEX", "ActiveX content is not accepted")
        if "word/vbaProject.bin" in self.parts or "word/vbadata.xml" in {n.lower() for n in self.order}:
            raise PackageError("MACRO_ENABLED", "Macro-enabled documents are not accepted")
        ct_root = parse_xml(self.parts["[Content_Types].xml"], "[Content_Types].xml")
        main_ct: str | None = None
        for el in ct_root:
            is_override = isinstance(el.tag, str) and el.tag.endswith("}Override")
            if is_override and el.get("PartName") == "/word/document.xml":
                main_ct = el.get("ContentType")
        if main_ct in _MACRO_CTS:
            raise PackageError("MACRO_ENABLED", "Macro-enabled documents are not accepted")
        if main_ct in _TEMPLATE_CTS:
            raise PackageError("TEMPLATE_NOT_ACCEPTED", "Word templates are not accepted")
        if main_ct != MAIN_CT:
            raise PackageError("NOT_DOCX", "Main document part has an unexpected content type")
        parse_xml(self.parts["word/document.xml"], "word/document.xml")  # must be well-formed

    # ---------------------------------------------------------------- queries
    def content_part_names(self) -> list[str]:
        """Parts that carry paragraphs, in a fixed reading order.

        Order: document, footnotes, endnotes, headers (sorted), footers (sorted).
        """
        names = [n for n in self.order if _CONTENT_RE.match(n)]

        def key(n: str) -> tuple[int, str]:
            base = n.split("/")[-1]
            if base == "document.xml":
                return (0, n)
            if base == "footnotes.xml":
                return (1, n)
            if base == "endnotes.xml":
                return (2, n)
            if base.startswith("header"):
                return (3, n)
            return (4, n)

        return sorted(names, key=key)

    # ---------------------------------------------------------------- writing
    def replace_parts(self, new_parts: dict[str, bytes]) -> DocxPackage:
        """Return a copy where only the named existing parts are replaced."""
        for name in new_parts:
            if name not in self.parts:
                raise PackageError("UNKNOWN_PART", "Attempt to replace a part that does not exist")
        merged = dict(self.parts)
        merged.update(new_parts)
        return DocxPackage(list(self.order), merged, dict(self.compress), self.source_sha256)

    def to_bytes(self) -> bytes:
        """Serialise deterministically: original entry order, fixed timestamps/attrs."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            for name in self.order:
                zi = zipfile.ZipInfo(name, date_time=_FIXED_DATE)
                zi.compress_type = self.compress.get(name, zipfile.ZIP_DEFLATED)
                zi.create_system = 3
                zi.external_attr = (0o644 << 16) | (0x10 if name.endswith("/") else 0)
                if zi.compress_type == zipfile.ZIP_DEFLATED:
                    zf.writestr(zi, self.parts[name], compress_type=zipfile.ZIP_DEFLATED,
                                compresslevel=6)
                else:
                    zf.writestr(zi, self.parts[name], compress_type=zi.compress_type)
        return buf.getvalue()


def _check_name(name: str) -> None:
    """Reject absolute paths, drive letters, backslashes, traversal and control chars."""
    if (
        not name
        or name.startswith("/")
        or "\\" in name
        or (len(name) > 1 and name[1] == ":")
        or any(ord(c) < 32 for c in name)
        or any(seg == ".." for seg in name.split("/"))
        or len(name) > 255
    ):
        raise PackageError("UNSAFE_PATH", "Package contains an unsafe entry path")
