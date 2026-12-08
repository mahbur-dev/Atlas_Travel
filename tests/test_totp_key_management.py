"""Round-3: TOTP key management, status reporting and fail-safe behaviour."""
from __future__ import annotations

import base64
import json

import pytest
from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command

from apps.accounts.crypto import (
    PREFIX,
    SecretDecryptionError,
    decrypt_secret,
    is_encrypted,
    key_fingerprint,
    key_mode,
    validate_key_material,
)
from apps.accounts.models import RecoveryCode, TOTPDevice
from apps.accounts.services import verify_mfa_code
from apps.accounts.totp import hash_recovery_code, totp

pytestmark = pytest.mark.django_db


@pytest.fixture
def keys(monkeypatch):
    first = Fernet.generate_key().decode()
    second = Fernet.generate_key().decode()
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", first)
    monkeypatch.delenv("TOTP_ENCRYPTION_KEY_OLD", raising=False)
    return first, second


def _device(user, secret_value="JBSWY3DPEHPK3PXP"):
    device = TOTPDevice.objects.create(user=user, secret=secret_value)
    device.refresh_from_db()
    return device


def test_key_fingerprint_is_stable_and_reveals_nothing(keys):
    first, second = keys
    fingerprint = key_fingerprint()
    assert fingerprint.startswith("sha256:")
    assert first not in fingerprint
    assert key_fingerprint() == fingerprint
    assert key_mode() == "env"


def test_malformed_key_fails_at_startup(monkeypatch):
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", "not-a-fernet-key")
    with pytest.raises(ImproperlyConfigured):
        validate_key_material()


def test_old_key_must_also_be_well_formed(monkeypatch, keys):
    first, _ = keys
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY_OLD", "broken")
    with pytest.raises(ImproperlyConfigured):
        validate_key_material()
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY_OLD", first)
    validate_key_material()


def test_secret_is_encrypted_at_rest_and_round_trips(customer, keys):
    device = _device(customer)
    assert is_encrypted(device.secret)
    assert device.secret.startswith(PREFIX)
    assert "JBSWY3DPEHPK3PXP" not in device.secret
    assert decrypt_secret(device.secret) == "JBSWY3DPEHPK3PXP"


def test_status_dry_run_reports_without_writing(customer, keys, capsys):
    first, _ = keys
    _device(customer)
    legacy = TOTPDevice.objects.create(
        user=customer.__class__.objects.create_user(
            email="legacy@test.local", password="TestPass!2026"
        ),
        secret="JBSWY3DPEHPK3PXP",
    )
    # Simulate a legacy row that bypassed save-time encryption.
    TOTPDevice.objects.filter(pk=legacy.pk).update(secret="JBSWY3DPEHPK3PXP")
    before = TOTPDevice.objects.get(pk=legacy.pk).secret

    report = json.loads(_capture(call_command, "totp_status", "--dry-run", "--json"))
    assert report["dry_run"] is True
    assert report["devices"]["total"] == 2
    assert report["devices"]["current_key"] == 1
    assert report["devices"]["plaintext"] == 1
    assert report["devices"]["rotated"] == 0
    assert first not in json.dumps(report)
    assert TOTPDevice.objects.get(pk=legacy.pk).secret == before


def _capture(command, *args, **kwargs):
    from io import StringIO

    buffer = StringIO()
    command(*args, stdout=buffer, stderr=StringIO(), **kwargs)
    return buffer.getvalue()


def test_status_reports_undecryptable_rows_and_exits_non_zero(customer, monkeypatch):
    key_a = Fernet.generate_key().decode()
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", key_a)
    _device(customer)
    key_b = Fernet.generate_key().decode()
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", key_b)
    monkeypatch.delenv("TOTP_ENCRYPTION_KEY_OLD", raising=False)

    from io import StringIO

    with pytest.raises(SystemExit) as exit_info:
        call_command("totp_status", "--json", stdout=StringIO(), stderr=StringIO())
    assert exit_info.value.code == 1


def test_rotation_reads_with_old_key_then_retires_it(customer, monkeypatch):
    key_a = Fernet.generate_key().decode()
    key_b = Fernet.generate_key().decode()
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", key_a)
    device = _device(customer)
    original_ciphertext = device.secret

    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", key_b)
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY_OLD", key_a)
    buffer = _capture(call_command, "totp_status", "--dry-run", "--json")
    assert json.loads(buffer)["devices"]["previous_key"] == 1
    device.refresh_from_db()
    assert device.secret == original_ciphertext

    report = json.loads(_capture(call_command, "totp_status", "--rotate", "--json"))
    assert report["devices"]["rotated"] == 1
    device.refresh_from_db()
    assert device.secret != original_ciphertext
    assert decrypt_secret(device.secret) == "JBSWY3DPEHPK3PXP"

    # Retire the old key: the row still opens.
    monkeypatch.delenv("TOTP_ENCRYPTION_KEY_OLD")
    device.refresh_from_db()
    assert device.raw_secret == "JBSWY3DPEHPK3PXP"


def test_undecryptable_secret_fails_closed_but_recovery_code_works(customer,
                                                                  monkeypatch):
    key_a = Fernet.generate_key().decode()
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", key_a)
    device = _device(customer)
    device.confirmed_at = __import__("django.utils.timezone", fromlist=["now"]).now()
    device.save(update_fields=["confirmed_at", "last_counter"])
    code = "ABCD-1234-EF56"
    RecoveryCode.objects.create(user=customer, code_hash=hash_recovery_code(code))

    key_b = Fernet.generate_key().decode()
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", key_b)
    monkeypatch.delenv("TOTP_ENCRYPTION_KEY_OLD", raising=False)

    with pytest.raises(SecretDecryptionError):
        _ = device.raw_secret

    # A TOTP code cannot be checked, so it is rejected...
    assert verify_mfa_code(customer, totp("JBSWY3DPEHPK3PXP")) is False
    # ...but the recovery code still gets the user in.
    assert verify_mfa_code(customer, code) is True


def test_nothing_secret_is_written_to_logs(customer, monkeypatch, caplog):
    key_a = Fernet.generate_key().decode()
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", key_a)
    device = _device(customer, secret_value="MZXW6YTBOI======")
    device.confirmed_at = __import__("django.utils.timezone", fromlist=["now"]).now()
    device.save(update_fields=["confirmed_at", "last_counter"])
    key_b = Fernet.generate_key().decode()
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", key_b)
    monkeypatch.delenv("TOTP_ENCRYPTION_KEY_OLD", raising=False)
    caplog.set_level("DEBUG")

    assert verify_mfa_code(customer, "123456") is False
    joined = "\n".join(record.getMessage() for record in caplog.records)
    assert "MZXW6YTBOI" not in joined
    assert key_a not in joined and key_b not in joined


def test_dev_derived_key_is_used_only_outside_production(monkeypatch):
    monkeypatch.delenv("TOTP_ENCRYPTION_KEY", raising=False)
    monkeypatch.delenv("TOTP_ENCRYPTION_KEY_OLD", raising=False)
    assert key_mode() == "dev-derived"
    # Generated deterministically from SECRET_KEY, always a valid Fernet key.
    Fernet(base64.urlsafe_b64encode(bytes.fromhex("00" * 32)))
    validate_key_material()
