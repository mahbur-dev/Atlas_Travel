"""Field-level encryption for TOTP secrets.

Secrets are encrypted with Fernet (AES-128-CBC + HMAC-SHA256, from the maintained
``cryptography`` package). The key comes from ``TOTP_ENCRYPTION_KEY``; the previous
key may be supplied as ``TOTP_ENCRYPTION_KEY_OLD`` so rotation does not lock users
out. Existing plaintext base32 rows are still readable and are re-encrypted by
``manage.py encrypt_totp_secrets`` (or on their next save).

Never log decrypted values: callers should use ``TOTPDevice.raw_secret`` only in
memory for provisioning/verification.
"""
from __future__ import annotations

import base64
import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

PREFIX = "fernet:v1:"


class SecretDecryptionError(ImproperlyConfigured):
    """The stored ciphertext cannot be opened with the configured key(s)."""


def _dev_key() -> str:
    """Deterministic development/test key derived from SECRET_KEY.

    Production never reaches this branch: settings validation requires an
    explicit ``TOTP_ENCRYPTION_KEY`` when ``DJANGO_ENV=prod``.
    """
    digest = hashlib.sha256(f"atlas-totp-dev:{settings.SECRET_KEY}".encode()).digest()
    return base64.urlsafe_b64encode(digest).decode()


def _keys() -> list[str]:
    primary = os.environ.get("TOTP_ENCRYPTION_KEY", "").strip()
    old = os.environ.get("TOTP_ENCRYPTION_KEY_OLD", "").strip()
    if primary:
        return [primary] + ([old] if old else [])
    if settings.DEBUG or os.environ.get("DJANGO_ENV", "").strip().lower() == "test":
        return [_dev_key()]
    raise ImproperlyConfigured(
        "TOTP_ENCRYPTION_KEY is required outside development/test."
    )


def _multi() -> MultiFernet:
    try:
        return MultiFernet([Fernet(key.encode()) for key in _keys()])
    except (ValueError, TypeError) as exc:
        raise ImproperlyConfigured(
            "TOTP_ENCRYPTION_KEY must be a url-safe base64-encoded 32-byte Fernet key."
        ) from exc


def key_mode() -> str:
    """``env`` when TOTP_ENCRYPTION_KEY is set, ``dev-derived`` otherwise."""
    return "env" if os.environ.get("TOTP_ENCRYPTION_KEY", "").strip() else "dev-derived"


def key_fingerprint() -> str:
    """Stable, one-way identifier for the active key (safe to log or report).

    Only a truncated SHA-256 digest is exposed: it lets an operator confirm that
    two processes share a key without revealing key material.
    """
    keys = _keys()
    digest = hashlib.sha256(keys[0].encode("utf-8")).hexdigest()
    return f"sha256:{digest[:16]}"


def previous_key_configured() -> bool:
    return bool(os.environ.get("TOTP_ENCRYPTION_KEY_OLD", "").strip())


def validate_key_material() -> None:
    """Fail fast on a malformed key rather than at the first MFA login.

    Called from ``AccountsConfig.ready()``. It performs no database or network
    access, so it is safe during ``migrate`` on an empty database.
    """
    for name in ("TOTP_ENCRYPTION_KEY", "TOTP_ENCRYPTION_KEY_OLD"):
        value = os.environ.get(name, "").strip()
        if not value:
            continue
        try:
            Fernet(value.encode())
        except (ValueError, TypeError) as exc:
            raise ImproperlyConfigured(
                f"{name} must be a url-safe base64-encoded 32-byte Fernet key."
            ) from exc
    # A production deployment must not silently fall back to the derived key.
    if os.environ.get("DJANGO_ENV", "").strip().lower() == "prod" \
            and not os.environ.get("TOTP_ENCRYPTION_KEY", "").strip():
        raise ImproperlyConfigured("TOTP_ENCRYPTION_KEY is required when DJANGO_ENV=prod.")


def decrypt_with_primary(stored: str) -> str:
    """Decrypt using only the current key.

    Used by the health report to distinguish rows that still need re-encryption
    (readable only through ``TOTP_ENCRYPTION_KEY_OLD``) from current rows.
    """
    if not is_encrypted(stored):
        raise InvalidToken("legacy plaintext row")
    token = stored[len(PREFIX):].encode("ascii")
    return Fernet(_keys()[0].encode()).decrypt(token).decode("utf-8")


def is_encrypted(value: str) -> bool:
    return bool(value) and value.startswith(PREFIX)


def encrypt_secret(plaintext: str) -> str:
    token = _multi().encrypt(plaintext.encode("utf-8")).decode("ascii")
    return PREFIX + token


def decrypt_secret(stored: str) -> str:
    if not stored:
        return ""
    if not is_encrypted(stored):
        return stored  # legacy plaintext row; migrated on save/command
    token = stored[len(PREFIX):]
    try:
        return _multi().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise SecretDecryptionError(
            "TOTP secret could not be decrypted: check TOTP_ENCRYPTION_KEY "
            "(and TOTP_ENCRYPTION_KEY_OLD during rotation)."
        ) from exc


def rotate_secret(stored: str) -> str:
    """Re-encrypt with the current primary key (idempotent)."""
    plaintext = decrypt_secret(stored)
    return encrypt_secret(plaintext)
