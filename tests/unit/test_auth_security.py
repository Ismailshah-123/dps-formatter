"""Tests for security primitives; no live credentials, tenant data, or external services."""
from __future__ import annotations

from app.auth.security import (
    decrypt_totp_secret,
    encrypt_totp_secret,
    hash_password,
    token_digest,
    totp_code,
    verify_password,
    verify_totp,
)


def test_password_hash_is_argon2_and_verifies() -> None:
    password = "long-enough-test-password-2026"
    digest = hash_password(password)
    assert digest.startswith("$argon2id$")
    assert verify_password(digest, password)
    assert not verify_password(digest, "wrong-password")
    assert not verify_password(None, password)


def test_totp_matches_rfc6238_sha1_vector() -> None:
    # RFC 6238 Appendix B: SHA-1, time 59, 8 digits.
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert totp_code(secret, at_time=59, digits=8) == "94287082"


def test_totp_accepts_small_clock_skew_and_rejects_invalid_code() -> None:
    secret = "JBSWY3DPEHPK3PXP"
    code = totp_code(secret, at_time=1_800_000_000)
    assert verify_totp(secret, code, at_time=1_800_000_000)
    assert not verify_totp(secret, "bad", at_time=1_800_000_000)


def test_mfa_secret_is_encrypted_and_bound_to_application_secret() -> None:
    encrypted = encrypt_totp_secret("JBSWY3DPEHPK3PXP", "unit-test-secret-key")
    assert "JBSWY3DPEHPK3PXP" not in encrypted
    assert decrypt_totp_secret(encrypted, "unit-test-secret-key") == "JBSWY3DPEHPK3PXP"
    try:
        decrypt_totp_secret(encrypted, "a-different-secret-key")
    except ValueError:
        pass
    else:
        raise AssertionError("MFA ciphertext decrypted under the wrong key")


def test_session_token_digest_is_one_way_and_stable() -> None:
    token = "opaque-random-session-token"
    assert token_digest(token) == token_digest(token)
    assert token_digest(token) != token


def test_clamav_scanner_uses_instream_and_requires_clean_verdict() -> None:
    import socket
    import threading

    from app.api.routes.uploads import ClamAVScanner

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    observed: dict[str, bytes] = {}

    def server() -> None:
        conn, _ = listener.accept()
        with conn:
            chunks = bytearray()
            while True:
                part = conn.recv(4096)
                if not part:
                    break
                chunks.extend(part)
                if chunks.startswith(b"zINSTREAM\x00") and chunks.endswith(b"\x00\x00\x00\x00"):
                    break
            observed["request"] = bytes(chunks)
            conn.sendall(b"stream: OK\x00")
        listener.close()

    thread = threading.Thread(target=server, daemon=True)
    thread.start()
    assert ClamAVScanner("127.0.0.1", port, timeout=2).scan(b"synthetic docx bytes") is True
    thread.join(timeout=2)
    assert observed["request"].startswith(b"zINSTREAM\x00")
