"""Storage contract tests use synthetic bytes only."""
import uuid
from types import SimpleNamespace

import pytest

from apps.api.app.storage.backend import LocalEncryptedStorage, configured_storage

SECRET = "synthetic-test-secret-at-least-thirty-two-characters"


def test_backend_round_trip_and_tenant_isolation(tmp_path):
    storage = LocalEncryptedStorage(tmp_path, SECRET)
    tenant = uuid.uuid4()
    key = storage.put(tenant, b"SYNTHETIC EXAM PAPER")
    assert storage.get(tenant, key) == b"SYNTHETIC EXAM PAPER"
    with pytest.raises(Exception):
        storage.get(uuid.uuid4(), key)


def test_backend_delete_is_idempotent(tmp_path):
    storage = LocalEncryptedStorage(tmp_path, SECRET)
    tenant = uuid.uuid4()
    key = storage.put(tenant, b"synthetic")
    storage.delete(tenant, key)
    storage.delete(tenant, key)
    with pytest.raises(FileNotFoundError):
        storage.get(tenant, key)


def test_configured_storage_uses_same_explicit_root_and_secret(tmp_path):
    settings = SimpleNamespace(local_storage_path=str(tmp_path), secret_key=SECRET)
    storage = configured_storage(settings)
    tenant = uuid.uuid4()
    key = storage.put(tenant, b"synthetic")
    assert (tmp_path / key).is_file()
    assert storage.get(tenant, key) == b"synthetic"
