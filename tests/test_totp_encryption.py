"""TOTP secrets are encrypted at rest and rotatable."""
from __future__ import annotations

import pytest
from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command

from apps.accounts.crypto import (
    PREFIX,
    SecretDecryptionError,
    decrypt_secret,
    encrypt_secret,
    is_encrypted,
)
from apps.accounts.models import TOTPDevice, User
from apps.accounts.totp import generate_secret

pytestmark = pytest.mark.django_db


def test_encrypt_decrypt_roundtrip(monkeypatch):
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", Fernet.generate_key().decode())
    secret = generate_secret()
    ciphertext = encrypt_secret(secret)
    assert ciphertext.startswith(PREFIX)
    assert secret not in ciphertext
    assert decrypt_secret(ciphertext) == secret


def test_wrong_key_cannot_decrypt(monkeypatch):
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", Fernet.generate_key().decode())
    ciphertext = encrypt_secret(generate_secret())
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", Fernet.generate_key().decode())
    with pytest.raises(SecretDecryptionError):
        decrypt_secret(ciphertext)


def test_previous_key_supports_rotation(monkeypatch):
    old = Fernet.generate_key().decode()
    new = Fernet.generate_key().decode()
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", old)
    secret = generate_secret()
    ciphertext = encrypt_secret(secret)
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", new)
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY_OLD", old)
    assert decrypt_secret(ciphertext) == secret
    rotated = encrypt_secret(secret)
    monkeypatch.delenv("TOTP_ENCRYPTION_KEY_OLD")
    assert decrypt_secret(rotated) == secret


def test_invalid_key_format_raises(monkeypatch):
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", "not-a-valid-fernet-key")
    with pytest.raises(ImproperlyConfigured, match="url-safe base64"):
        encrypt_secret("ABCDEF")


def test_device_encrypts_on_save_and_exposes_raw_secret(monkeypatch):
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", Fernet.generate_key().decode())
    user = User.objects.create_user(email="totp@test.local", password="TestPass!2026")
    plain = generate_secret()
    device = TOTPDevice.objects.create(user=user, secret=plain)
    device.refresh_from_db()
    assert is_encrypted(device.secret)
    assert plain not in device.secret
    assert device.raw_secret == plain


def test_legacy_plaintext_is_readable_and_migrated_by_command(monkeypatch):
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", Fernet.generate_key().decode())
    user = User.objects.create_user(email="legacy@test.local", password="TestPass!2026")
    plain = generate_secret()
    device = TOTPDevice.objects.create(user=user, secret=plain)
    # Simulate a pre-encryption row.
    TOTPDevice.objects.filter(pk=device.pk).update(secret=plain)
    device.refresh_from_db()
    assert not is_encrypted(device.secret)
    assert device.raw_secret == plain

    call_command("encrypt_totp_secrets", verbosity=0)
    device.refresh_from_db()
    assert is_encrypted(device.secret)
    assert device.raw_secret == plain


def test_encryption_command_dry_run_does_not_write(monkeypatch):
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", Fernet.generate_key().decode())
    user = User.objects.create_user(email="dry@test.local", password="TestPass!2026")
    device = TOTPDevice.objects.create(user=user, secret=generate_secret())
    plain = generate_secret()
    TOTPDevice.objects.filter(pk=device.pk).update(secret=plain)
    call_command("encrypt_totp_secrets", "--dry-run", verbosity=0)
    device.refresh_from_db()
    assert device.secret == plain
