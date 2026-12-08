"""RFC 6238 TOTP implementation used for staff and agency MFA.

Kept in-project (stdlib only) so the second factor is fully auditable and has no
undocumented dependency. Secrets are base32 (RFC 4648) and codes are 6 digits
over a 30-second step, which every authenticator app understands.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime
from urllib.parse import quote, urlencode

DIGITS = 6
STEP_SECONDS = 30
SECRET_BYTES = 20


def generate_secret(nbytes: int = SECRET_BYTES) -> str:
    """A fresh base32 secret without padding (authenticator-app friendly)."""
    return base64.b32encode(secrets.token_bytes(nbytes)).decode("ascii").rstrip("=")


def _normalise(secret: str) -> bytes:
    padding = "=" * (-len(secret) % 8)
    return base64.b32decode(secret.upper() + padding)


def hotp(secret: str, counter: int, digits: int = DIGITS) -> str:
    digest = hmac.new(_normalise(secret), counter.to_bytes(8, "big"), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = int.from_bytes(digest[offset:offset + 4], "big") & 0x7FFFFFFF
    return str(binary % (10 ** digits)).zfill(digits)


def time_counter(at: datetime | None = None) -> int:
    import time

    moment = at.timestamp() if at is not None else time.time()
    return int(moment // STEP_SECONDS)


def totp(secret: str, at: datetime | None = None, step: int = STEP_SECONDS) -> str:
    import time

    moment = at.timestamp() if at is not None else time.time()
    return hotp(secret, int(moment // step))


def verify(
    secret: str,
    code: str,
    *,
    at: datetime | None = None,
    window: int = 1,
    last_counter: int | None = None,
) -> int | None:
    """Return the matching counter, or ``None``.

    ``last_counter`` rejects replay: a code from the same (or an earlier) step
    cannot be used twice even inside the accepted clock-skew window.
    """
    code = (code or "").strip().replace(" ", "")
    if len(code) != DIGITS or not code.isdigit():
        return None
    import time

    moment = at.timestamp() if at is not None else time.time()
    current = int(moment // STEP_SECONDS)
    for offset in range(-window, window + 1):
        counter = current + offset
        if last_counter is not None and counter <= last_counter:
            continue
        if hmac.compare_digest(hotp(secret, counter), code):
            return counter
    return None


def provisioning_uri(secret: str, account: str, issuer: str) -> str:
    label = quote(f"{issuer}:{account}")
    query = urlencode({
        "secret": secret,
        "issuer": issuer,
        "algorithm": "SHA1",
        "digits": DIGITS,
        "period": STEP_SECONDS,
    })
    return f"otpauth://totp/{label}?{query}"


def generate_recovery_code() -> str:
    """Human-readable single-use recovery code, e.g. ``A1B2-C3D4-E5F6``."""
    raw = secrets.token_hex(6).upper()
    return "-".join(raw[i:i + 4] for i in range(0, 12, 4))


def hash_recovery_code(code: str) -> str:
    normalised = code.strip().upper().replace(" ", "").replace("-", "")
    return hashlib.sha256(normalised.encode("utf-8")).hexdigest()
