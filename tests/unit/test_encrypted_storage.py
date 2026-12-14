"""Local encrypted storage boundary tests; all payloads are synthetic."""
import uuid

import pytest
from app.storage.local_encrypted import read_encrypted, store_encrypted

SECRET = "test-secret-key-with-at-least-thirty-two-characters"


def test_round_trip_is_encrypted_and_tenant_bound(tmp_path):
    tenant = uuid.uuid4()
    payload = b"SYNTHETIC TEST DOCUMENT CONTENT"
    key = store_encrypted(tmp_path, tenant, payload, SECRET)
    ciphertext = (tmp_path / key).read_bytes()
    assert payload not in ciphertext
    assert read_encrypted(tmp_path, key, tenant, SECRET) == payload
    with pytest.raises(Exception):
        read_encrypted(tmp_path, key, uuid.uuid4(), SECRET)


def test_rejects_path_traversal_and_cross_tenant_key(tmp_path):
    tenant = uuid.uuid4()
    with pytest.raises(ValueError):
        read_encrypted(tmp_path, "../secret.enc", tenant, SECRET)
    with pytest.raises(ValueError):
        read_encrypted(tmp_path, f"{uuid.uuid4()}/object.enc", tenant, SECRET)


def test_rejects_tampered_ciphertext(tmp_path):
    tenant = uuid.uuid4()
    key = store_encrypted(tmp_path, tenant, b"synthetic", SECRET)
    path = tmp_path / key
    data = bytearray(path.read_bytes())
    data[-1] ^= 1
    path.write_bytes(data)
    with pytest.raises(Exception):
        read_encrypted(tmp_path, key, tenant, SECRET)


def test_requires_strong_storage_secret(tmp_path):
    with pytest.raises(ValueError):
        store_encrypted(tmp_path, uuid.uuid4(), b"synthetic", "short")


def test_reserved_output_key_is_exclusive_and_tenant_scoped(tmp_path):
    from app.storage.local_encrypted import store_encrypted_at_key

    tenant = uuid.uuid4()
    key = f"{tenant}/job-attempts/{uuid.uuid4()}/attempt-1.enc"
    payload = b"synthetic reserved output"
    assert store_encrypted_at_key(tmp_path, key, tenant, payload, SECRET) == key
    assert read_encrypted(tmp_path, key, tenant, SECRET) == payload
    with pytest.raises(FileExistsError):
        store_encrypted_at_key(tmp_path, key, tenant, b"must not overwrite", SECRET)
    with pytest.raises(ValueError, match="Invalid object key"):
        store_encrypted_at_key(tmp_path, f"{uuid.uuid4()}/x.enc", tenant, payload, SECRET)


@pytest.mark.skipif(__import__("os").name != "posix", reason="POSIX file modes (run in the Linux containers/CI)")
def test_objects_and_tenant_dirs_are_shared_with_the_worker_group(tmp_path):
    """QA-023: the worker (same group, different uid) must read originals and write outputs."""
    import os
    import stat
    import uuid as _uuid

    from app.storage.local_encrypted import store_encrypted, store_encrypted_at_key

    old = os.umask(0o077)  # hostile umask must not strip the group bits
    try:
        tenant = _uuid.uuid4()
        key = store_encrypted(tmp_path, tenant, b"SYNTHETIC", "k" * 40)
        out = store_encrypted_at_key(tmp_path, f"{tenant}/job-attempts/j/attempt-1.enc", tenant, b"X", "k" * 40)
    finally:
        os.umask(old)
    for rel in (key, out):
        mode = stat.S_IMODE((tmp_path / rel).stat().st_mode)
        assert mode == 0o640, oct(mode)
    assert stat.S_IMODE((tmp_path / str(tenant)).stat().st_mode) & 0o070 == 0o070
    assert stat.S_IMODE((tmp_path / str(tenant)).stat().st_mode) & 0o007 == 0
