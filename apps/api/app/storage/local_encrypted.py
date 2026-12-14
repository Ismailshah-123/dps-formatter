"""Encrypted local storage helpers (AES-GCM files under one private root folder).

Owns: encrypting, writing, reading and deleting paper objects on the shared private volume.
Object keys are opaque tenant-relative paths (``<tenant>/<random>.enc`` or a key reserved by
the worker such as ``<tenant>/job-attempts/<job>/attempt-1.enc``); user input never becomes
a path. Every key is checked to stay inside the root and inside its tenant folder.
Permissions (QA-023): the API (uid 10001) and the worker (uid 10002) share group 10001.
Folders are created 2770 (setgid keeps the group) and files 0640, set explicitly so a strict
umask cannot remove the group bits; "other" users get nothing.
Encryption: a 256-bit key derived from ``EXAM_SECRET_KEY``; the tenant id is authenticated
associated data, so an object cannot be read under another tenant.
Tests: tests/unit/test_encrypted_storage.py (the permission test is POSIX-only).
"""
from __future__ import annotations

import contextlib
import hashlib
import os
import uuid
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

DIR_MODE = 0o2770
FILE_MODE = 0o640
_POSIX = os.name == "posix"


def _key(secret_key: str) -> bytes:
    if not secret_key or len(secret_key) < 32:
        raise ValueError("Storage encryption secret is not configured safely")
    return hashlib.sha256(b"exam-formatter-upload-dev-v1:" + secret_key.encode("utf-8")).digest()


def _checked(root: Path, object_key: str, tenant_id: uuid.UUID) -> Path:
    """Absolute path for a tenant-relative key, or ValueError if it leaves root/tenant."""
    relative = Path(object_key)
    if relative.is_absolute() or ".." in relative.parts or relative.parts[:1] != (str(tenant_id),):
        raise ValueError("Invalid object key")
    base = root.resolve()
    path = (base / relative).resolve()
    if base not in path.parents:
        raise ValueError("Storage path escaped its root")
    return path


def _ensure_dirs(root: Path, folder: Path) -> None:
    """Create ``folder`` (inside ``root``) and every missing parent with DIR_MODE."""
    base = root.resolve()
    base.mkdir(parents=True, exist_ok=True)
    current = base
    for part in folder.relative_to(base).parts:
        current = current / part
        if not current.exists():
            with contextlib.suppress(FileExistsError):  # another process made it first
                current.mkdir()
            if _POSIX:
                os.chmod(current, DIR_MODE)


def _write_new(path: Path, data: bytes) -> None:
    """Write ``data`` to a brand-new file with FILE_MODE (fails if it exists)."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), FILE_MODE)
    try:
        if _POSIX:
            os.fchmod(fd, FILE_MODE)  # umask may have removed the group read bit
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        path.unlink(missing_ok=True)
        raise


def _encrypt(secret_key: str, tenant_id: uuid.UUID, data: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(_key(secret_key)).encrypt(nonce, data, str(tenant_id).encode("ascii"))


def store_encrypted(root: Path, tenant_id: uuid.UUID, data: bytes, secret_key: str) -> str:
    """Atomically persist AES-GCM ciphertext and return a new opaque tenant-relative key."""
    ciphertext = _encrypt(secret_key, tenant_id, data)
    relative = Path(str(tenant_id)) / f"{uuid.uuid4().hex}.enc"
    destination = _checked(root, relative.as_posix(), tenant_id)
    _ensure_dirs(root, destination.parent)
    temp = destination.with_name(destination.name + "." + uuid.uuid4().hex + ".tmp")
    _write_new(temp, ciphertext)
    try:
        os.replace(temp, destination)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    return relative.as_posix()


def store_encrypted_at_key(root: Path, object_key: str, tenant_id: uuid.UUID, data: bytes,
                           secret_key: str) -> str:
    """Atomically write ciphertext to a key the caller reserved in the database first.

    Reserving first lets crash recovery find and delete an orphan without listing folders.
    An existing key is never overwritten (FileExistsError): the hard link is exclusive.
    """
    destination = _checked(root, object_key, tenant_id)
    _ensure_dirs(root, destination.parent)
    ciphertext = _encrypt(secret_key, tenant_id, data)
    temp = destination.with_name(destination.name + "." + uuid.uuid4().hex + ".tmp")
    _write_new(temp, ciphertext)
    try:
        os.link(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return Path(object_key).as_posix()


def read_encrypted(root: Path, object_key: str, tenant_id: uuid.UUID, secret_key: str) -> bytes:
    """Read and decrypt an object of ``tenant_id`` (FileNotFoundError if it does not exist)."""
    path = _checked(root, object_key, tenant_id)
    if not path.is_file():
        raise FileNotFoundError("Stored object not found")
    blob = path.read_bytes()
    if len(blob) < 12 + 16:
        raise ValueError("Stored object is invalid")
    return AESGCM(_key(secret_key)).decrypt(blob[:12], blob[12:], str(tenant_id).encode("ascii"))


def delete_object(root: Path, object_key: str, tenant_id: uuid.UUID) -> None:
    """Delete one validated object of ``tenant_id``; missing objects are ignored."""
    _checked(root, object_key, tenant_id).unlink(missing_ok=True)
