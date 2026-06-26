"""Two-factor authentication helpers for Phase P3.

This is a local-first TOTP scaffold based on RFC 6238. It avoids adding a new
runtime dependency while giving high-privilege admins a production-shaped flow:
setup, confirm, login challenge, disable, and audit. P10 should replace the
plain database secret with a cloud KMS/secrets-manager protected value.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

DEFAULT_INTERVAL_SECONDS = 30
DEFAULT_DIGITS = 6
DEFAULT_WINDOW = 1
ISSUER = "HEI SaaS"


def generate_totp_secret() -> str:
    """Return a user-enterable base32 TOTP secret without padding."""

    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _decode_secret(secret: str) -> bytes:
    normalized = (secret or "").strip().replace(" ", "").upper()
    padding = "=" * ((8 - len(normalized) % 8) % 8)
    return base64.b32decode(normalized + padding, casefold=True)


def totp_code(secret: str, *, at_time: int | None = None, interval: int = DEFAULT_INTERVAL_SECONDS, digits: int = DEFAULT_DIGITS) -> str:
    """Generate a TOTP code for the given secret and Unix timestamp."""

    if at_time is None:
        at_time = int(time.time())
    counter = int(at_time // interval)
    key = _decode_secret(secret)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(binary % (10**digits)).zfill(digits)


def verify_totp_code(secret: str, code: str, *, at_time: int | None = None, window: int = DEFAULT_WINDOW) -> bool:
    """Verify a user-supplied TOTP code within a small clock-skew window."""

    submitted = str(code or "").replace(" ", "").strip()
    if not submitted.isdigit() or len(submitted) != DEFAULT_DIGITS:
        return False
    if at_time is None:
        at_time = int(time.time())
    for offset in range(-window, window + 1):
        candidate_time = at_time + offset * DEFAULT_INTERVAL_SECONDS
        if hmac.compare_digest(totp_code(secret, at_time=candidate_time), submitted):
            return True
    return False


def otpauth_uri(*, secret: str, user_email: str, issuer: str = ISSUER) -> str:
    label = quote(f"{issuer}:{user_email}")
    issuer_q = quote(issuer)
    return f"otpauth://totp/{label}?secret={secret}&issuer={issuer_q}&algorithm=SHA1&digits=6&period=30"
