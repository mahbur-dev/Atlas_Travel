"""Versioned, authenticated field encryption for identity documents (WP-05.1).

Passport numbers and other identity-document values are stored as
``fernet:v1:<key-id>:<token>``. Fernet is authenticated encryption
(AES-128-CBC + HMAC-SHA256) from the pinned ``cryptography`` package, and the
key identifier makes rotation possible without a second column: the active
``PII_ENCRYPTION_KEY`` is used for new values, and ``PII_ENCRYPTION_KEY_OLD`` is
accepted while old rows are re-encrypted.

Keys are never committed. Outside development/test a missing key is a hard
configuration error (``DJANGO_ENV=prod`` validation repeats this check in
``atlas/settings.py`` so the process refuses to start).

Encryption is not access control: the admin, files and API layers still apply
their own permission checks.
"""
from __future__ import annotations

import base64
import hashlib
import os
import re

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models

PREFIX = "fernet:v1:"
_KEY_ID_RE = re.compile(r"^[0-9a-f]{8}$")
_DEV_ENVIRONMENTS = {"dev", "test"}


class PIIEncryptionError(ImproperlyConfigured):
    """A stored PII value cannot be opened with the configured key(s)."""


def _dev_key() -> str:
    """Deterministic development/test key derived from ``SECRET_KEY``."""
    digest = hashlib.sha256(f"atlas-pii-dev:{settings.SECRET_KEY}".encode()).digest()
    return base64.urlsafe_b64encode(digest).decode()


def active_keys() -> list[str]:
    """Key material in priority order: the active key, then the rotation key."""
    primary = os.environ.get("PII_ENCRYPTION_KEY", "").strip()
    old = os.environ.get("PII_ENCRYPTION_KEY_OLD", "").strip()
    if primary:
        return [primary] + ([old] if old else [])
    if settings.DEBUG or os.environ.get("DJANGO_ENV", "").strip().lower() in _DEV_ENVIRONMENTS:
        return [_dev_key()]
    raise ImproperlyConfigured("PII_ENCRYPTION_KEY is required outside development/test.")


def key_id(key: str) -> str:
    """Short, one-way key identifier stored in each ciphertext."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:8]


def _fernet() -> MultiFernet:
    try:
        return MultiFernet([Fernet(key.encode()) for key in active_keys()])
    except (ValueError, TypeError) as exc:
        raise ImproperlyConfigured(
            "PII_ENCRYPTION_KEY must be a url-safe base64-encoded 32-byte Fernet key."
        ) from exc


def encrypt(value: str | None) -> str:
    """Encrypt a plaintext value; empty stays empty, ciphertext is left alone."""
    if value is None:
        return ""
    text = str(value)
    if not text:
        return ""
    if is_ciphertext(text):
        return text
    token = _fernet().encrypt(text.encode("utf-8")).decode()
    return f"{PREFIX}{key_id(active_keys()[0])}:{token}"


def decrypt(value: str | None) -> str:
    """Decrypt a stored value, failing closed on anything but ``PREFIX`` data."""
    if value is None:
        return ""
    text = str(value)
    if not text:
        return ""
    if not is_ciphertext(text):
        raise PIIEncryptionError(
            "PII value is not versioned ciphertext: run the field-encryption "
            "migration before reading it."
        )
    body = text[len(PREFIX):]
    key, _, token = body.partition(":")
    if not _KEY_ID_RE.match(key) or not token:
        raise PIIEncryptionError("PII ciphertext is malformed.")
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise PIIEncryptionError(
            "PII ciphertext could not be decrypted: check PII_ENCRYPTION_KEY "
            "(and PII_ENCRYPTION_KEY_OLD during rotation)."
        ) from exc


def is_ciphertext(value: str | None) -> bool:
    return str(value or "").startswith(PREFIX)


def key_mode() -> str:
    """``env`` when PII_ENCRYPTION_KEY is set, ``dev-derived`` otherwise."""
    return "env" if os.environ.get("PII_ENCRYPTION_KEY", "").strip() else "dev-derived"


def key_fingerprint() -> str:
    """Stable, one-way identifier for the active key (safe to log or report)."""
    return f"sha256:{key_id(active_keys()[0])}"


def previous_key_configured() -> bool:
    return bool(os.environ.get("PII_ENCRYPTION_KEY_OLD", "").strip())


class EncryptedCharField(models.CharField):
    """A ``CharField`` whose database value is always versioned ciphertext.

    The column holds the ciphertext; Python code sees plaintext. Empty strings
    stay empty so "no passport captured" is preserved.
    """

    description = "Authenticated, versioned PII ciphertext"

    def from_db_value(self, value, expression, connection):
        if value in (None, ""):
            return value
        return decrypt(value)

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value in (None, ""):
            return value
        return encrypt(value)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if path.startswith("apps.core.encrypted."):
            path = "apps.core.encrypted.EncryptedCharField"
        return name, path, args, kwargs
