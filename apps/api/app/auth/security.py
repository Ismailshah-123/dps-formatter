"""Authentication primitives: Argon2id, opaque sessions, TOTP, and encrypted MFA secrets.

No password, cookie token, CSRF token, or TOTP secret is logged. Session cookies are opaque;
only SHA-256 digests are stored in PostgreSQL. MFA encryption key material is derived from the
configured application secret and must be rotated with a documented re-encryption procedure.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import struct
import time
from datetime import UTC, datetime
from urllib.parse import quote

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

_password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)


def hash_password(password: str) -> str:
    if len(password) < 12 or len(password) > 1024:
        raise ValueError("Password must be between 12 and 1024 characters")
    return _password_hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    if not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).decode("ascii").rstrip("=")


def _fernet(secret_key: str) -> Fernet:
    key = base64.urlsafe_b64encode(hashlib.sha256(b"exam-formatter-mfa-v1:" + secret_key.encode("utf-8")).digest())
    return Fernet(key)


def encrypt_totp_secret(secret: str, secret_key: str) -> str:
    return _fernet(secret_key).encrypt(secret.encode("ascii")).decode("ascii")


def decrypt_totp_secret(ciphertext: str, secret_key: str) -> str:
    try:
        return _fernet(secret_key).decrypt(ciphertext.encode("ascii")).decode("ascii")
    except (InvalidToken, UnicodeError, ValueError):
        raise ValueError("MFA secret cannot be decrypted with the configured key") from None


def generate_totp_secret() -> str:
    return base64.b32encode(os.urandom(20)).decode("ascii").rstrip("=")


def totp_code(secret: str, at_time: float | None = None, *, step: int = 30, digits: int = 6) -> str:
    padded = secret + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    counter = int((time.time() if at_time is None else at_time) // step)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % (10**digits)).zfill(digits)


def verify_totp_counter(secret: str, submitted: str, at_time: float | None = None) -> int | None:
    """The 30-second counter this code belongs to, or None if it is not a current code.

    Returning the counter is what makes single use possible (finding B3): the caller stores
    the highest counter it has accepted, so a code that has already been used -- or an older
    one that is still inside the window -- is refused instead of working again.
    """
    if len(submitted) != 6 or not submitted.isdigit():
        return None
    now = time.time() if at_time is None else at_time
    for offset in (-1, 0, 1):
        moment = now + offset * 30
        if hmac.compare_digest(totp_code(secret, moment), submitted):
            return int(moment // 30)
    return None


def verify_totp(secret: str, submitted: str, at_time: float | None = None) -> bool:
    """True if the code is current. Replay is NOT checked here: use verify_totp_counter."""
    return verify_totp_counter(secret, submitted, at_time) is not None


def provisioning_uri(secret: str, email: str, issuer: str = "Exam Centre Formatter AI") -> str:
    label = quote(f"{issuer}:{email}", safe="")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&algorithm=SHA1&digits=6&period=30"


def utcnow() -> datetime:
    return datetime.now(UTC)
