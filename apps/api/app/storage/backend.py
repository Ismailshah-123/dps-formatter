"""Storage contract shared by the API and the trusted worker.

Owns: the ``PrivateStorage`` interface (put / put_at_key / get / delete) and
``configured_storage``, the one place that picks the adapter from settings.
Does not own: encryption details (local_encrypted.py) or object-key bookkeeping (jobs).
Security: keys are opaque tenant-relative paths; there are no public URLs and no silent
fallback to an unencrypted store. The local AES-GCM adapter is for a single school server;
a multi-server deployment needs a private object store with per-tenant keys (KMS).
Restored 2026-12-14: this package was missing from the Milestone 4 handover folder; rebuilt
from the 2026-11-15 package plus the QA-023 shared-group permission fix.
Tests: tests/unit/test_storage_backend.py, tests/unit/test_encrypted_storage.py.
"""
from __future__ import annotations

import uuid
from pathlib import Path
from typing import Protocol

from .local_encrypted import delete_object, read_encrypted, store_encrypted, store_encrypted_at_key


class PrivateStorage(Protocol):
    """What API routes and the worker may do with stored papers."""

    def put(self, tenant_id: uuid.UUID, data: bytes) -> str: ...
    def put_at_key(self, tenant_id: uuid.UUID, object_key: str, data: bytes) -> str: ...
    def get(self, tenant_id: uuid.UUID, object_key: str) -> bytes: ...
    def delete(self, tenant_id: uuid.UUID, object_key: str) -> None: ...


class LocalEncryptedStorage:
    """Encrypted filesystem adapter (AES-GCM, tenant id bound as associated data)."""

    def __init__(self, root: Path | str, secret_key: str) -> None:
        self.root = Path(root)
        self.secret_key = secret_key

    def put(self, tenant_id: uuid.UUID, data: bytes) -> str:
        """Store ``data`` under a new random key and return the key."""
        return store_encrypted(self.root, tenant_id, data, self.secret_key)

    def put_at_key(self, tenant_id: uuid.UUID, object_key: str, data: bytes) -> str:
        """Store at a key reserved in the database first; never overwrites (FileExistsError)."""
        return store_encrypted_at_key(self.root, object_key, tenant_id, data, self.secret_key)

    def get(self, tenant_id: uuid.UUID, object_key: str) -> bytes:
        """Decrypt and return an object; FileNotFoundError if missing, ValueError if the key
        is outside the tenant, cryptography's InvalidTag if the bytes were tampered with."""
        return read_encrypted(self.root, object_key, tenant_id, self.secret_key)

    def delete(self, tenant_id: uuid.UUID, object_key: str) -> None:
        """Delete an object of this tenant (idempotent)."""
        delete_object(self.root, object_key, tenant_id)


def configured_storage(settings: object) -> LocalEncryptedStorage:
    """The explicitly configured adapter (``local_storage_path`` + ``secret_key``)."""
    return LocalEncryptedStorage(
        settings.local_storage_path,  # type: ignore[attr-defined]
        settings.secret_key,  # type: ignore[attr-defined]
    )
