"""WP-05.1 — identity-document encryption, migration, admin masking and logs."""
from __future__ import annotations

import importlib
import logging

import pytest
from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import connection
from django.urls import reverse

from apps.accounts.models import CustomerProfile
from apps.bookings.models import BookingTraveler
from apps.bookings.services import create_hotel_booking
from apps.core import encrypted
from apps.core.logging import PIIFilter, scrub
from apps.accounts.services import MFA_SESSION_KEY
from apps.core.models import AuditEvent

pytestmark = pytest.mark.django_db

User = get_user_model()
PASSPORT = "AB1234567"
MASKED = "*****4567"


class _SchemaEditor:
    """Minimal stand-in for ``schema_editor`` in the data migration."""

    connection = connection


def _raw_passport(profile) -> str:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT passport_number FROM accounts_customerprofile WHERE id = %s", [profile.pk]
        )
        return cursor.fetchone()[0]


# ---------------------------------------------------------------------------
# AC-05.1-01 — the database stores versioned ciphertext only
# ---------------------------------------------------------------------------
def test_passport_is_ciphertext_at_rest_and_decrypts_in_python(customer):
    profile = CustomerProfile.objects.create(user=customer, passport_number=PASSPORT)

    stored = _raw_passport(profile)
    assert stored.startswith("fernet:v1:")
    assert PASSPORT not in stored
    assert profile.passport_number == PASSPORT
    assert profile.masked_passport == MASKED


def test_empty_passport_stays_empty(customer):
    profile = CustomerProfile.objects.create(user=customer, passport_number="")
    assert _raw_passport(profile) == ""
    assert profile.passport_number == ""


def test_booking_traveler_passport_is_ciphertext_at_rest(customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test Traveller",
        contact_email="traveller@test.local",
    )
    traveler = BookingTraveler.objects.create(
        booking=booking, first_name="Test", passport_number=PASSPORT, is_lead=True
    )
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT passport_number FROM bookings_bookingtraveler WHERE id = %s",
            [traveler.pk],
        )
        stored = cursor.fetchone()[0]
    assert stored.startswith("fernet:v1:") and PASSPORT not in stored
    assert traveler.passport_number == PASSPORT
    assert traveler.masked_passport == MASKED


# ---------------------------------------------------------------------------
# AC-05.1-02 — the migration encrypts seeded plaintext rows and verifies them
# ---------------------------------------------------------------------------
@pytest.mark.django_db(transaction=True)
def test_migration_encrypts_seeded_plaintext_rows(customer):
    profile = CustomerProfile.objects.create(user=customer, passport_number="")
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE accounts_customerprofile SET passport_number = %s WHERE id = %s",
            [PASSPORT, profile.pk],
        )
        cursor.execute(
            "ALTER TABLE accounts_customerprofile ADD COLUMN passport_number_cipher text NULL"
        )
    migration = importlib.import_module(
        "apps.accounts.migrations.0005_encrypt_identity_fields"
    )
    try:
        migration.encrypt_identity_rows(None, _SchemaEditor())
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT passport_number, passport_number_cipher "
                "FROM accounts_customerprofile WHERE id = %s",
                [profile.pk],
            )
            legacy, ciphertext = cursor.fetchone()
            cursor.execute(
                "SELECT COUNT(*) FROM accounts_customerprofile "
                "WHERE passport_number IS NOT NULL AND passport_number <> ''"
            )
            remaining = cursor.fetchone()[0]
    finally:
        with connection.cursor() as cursor:
            cursor.execute(
                "ALTER TABLE accounts_customerprofile DROP COLUMN passport_number_cipher"
            )

    assert legacy == ""
    assert remaining == 0
    assert encrypted.is_ciphertext(ciphertext)
    assert PASSPORT not in ciphertext
    assert encrypted.decrypt(ciphertext) == PASSPORT


# ---------------------------------------------------------------------------
# AC-05.1-03 — decryption with the current and the previous key
# ---------------------------------------------------------------------------
def test_rotation_reads_old_ciphertext_and_writes_with_the_new_key(
    customer, monkeypatch
):
    first = Fernet.generate_key().decode()
    second = Fernet.generate_key().decode()
    monkeypatch.setenv("PII_ENCRYPTION_KEY", first)

    profile = CustomerProfile.objects.create(user=customer, passport_number=PASSPORT)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT passport_number FROM accounts_customerprofile WHERE id = %s",
            [profile.pk],
        )
        old_ciphertext = cursor.fetchone()[0]

    monkeypatch.setenv("PII_ENCRYPTION_KEY", second)
    monkeypatch.setenv("PII_ENCRYPTION_KEY_OLD", first)
    profile.refresh_from_db()
    assert profile.passport_number == PASSPORT
    assert encrypted.decrypt(old_ciphertext) == PASSPORT

    # Without the rotation key the old ciphertext must fail closed.
    monkeypatch.delenv("PII_ENCRYPTION_KEY_OLD")
    with pytest.raises(encrypted.PIIEncryptionError):
        encrypted.decrypt(old_ciphertext)

    profile.passport_number = PASSPORT
    profile.save(update_fields=["passport_number"])
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT passport_number FROM accounts_customerprofile WHERE id = %s",
            [profile.pk],
        )
        new_ciphertext = cursor.fetchone()[0]
    assert new_ciphertext != old_ciphertext
    assert encrypted.decrypt(new_ciphertext) == PASSPORT


def test_plaintext_and_malformed_values_fail_closed(customer):
    with pytest.raises(encrypted.PIIEncryptionError):
        encrypted.decrypt(PASSPORT)
    with pytest.raises(encrypted.PIIEncryptionError):
        encrypted.decrypt("fernet:v1:nothex:token")


# ---------------------------------------------------------------------------
# AC-05.1-04 — admin shows a masked passport; a permitted reveal is audited
# ---------------------------------------------------------------------------
def _admin_user(**extra):
    values = dict(email="admin@test.local", password="AdminPass!2026", is_staff=True,
                  role="SUPER_ADMIN")
    values.update(extra)
    return User.objects.create_user(**values)


def _traveler(customer, inventory, stay_dates, passport=PASSPORT):
    check_in, check_out = stay_dates
    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test Traveller",
        contact_email="traveller@test.local",
    )
    return BookingTraveler.objects.create(
        booking=booking, first_name="Test", passport_number=passport, is_lead=True,
    )


def _login_admin(client, user):
    """Sign in and mark the session MFA-verified, as a real staff login does."""
    client.force_login(user)
    session = client.session
    session[MFA_SESSION_KEY] = user.pk
    session.save()


def test_booking_admin_lists_a_masked_passport(client, customer, inventory, stay_dates):
    traveler = _traveler(customer, inventory, stay_dates)
    _login_admin(client, _admin_user(is_superuser=True))
    response = client.get("/admin/bookings/bookingtraveler/")
    assert response.status_code == 200, response.status_code
    html = response.content.decode()
    assert PASSPORT not in html
    assert MASKED in html
    assert "fernet:v1:" not in html
    assert traveler.passport_number == PASSPORT


def test_reveal_requires_the_explicit_permission(client, customer, inventory, stay_dates):
    traveler = _traveler(customer, inventory, stay_dates)
    user = _admin_user()
    user.user_permissions.add(
        Permission.objects.filter(
            content_type__app_label="bookings", codename="view_bookingtraveler"
        ).first()
    )
    _login_admin(client, user)
    url = reverse("admin:bookings_bookingtraveler_change", args=[traveler.pk])
    html = client.get(url).content.decode()
    assert PASSPORT not in html
    assert MASKED in html


def test_permitted_reveal_is_audited(client, customer, inventory, stay_dates):
    traveler = _traveler(customer, inventory, stay_dates)
    user = _admin_user()
    user.user_permissions.add(
        *Permission.objects.filter(
            content_type__app_label__in=("bookings",), codename__in=("view_bookingtraveler", "view_pii")
        )
    )
    _login_admin(client, user)
    url = reverse("admin:bookings_bookingtraveler_change", args=[traveler.pk])
    html = client.get(url).content.decode()
    assert PASSPORT in html
    event = AuditEvent.objects.get(action="pii.reveal_passport")
    assert event.entity_id == str(traveler.pk)
    assert PASSPORT not in event.summary


def test_customer_profile_admin_lists_a_masked_passport(client, customer):
    CustomerProfile.objects.create(user=customer, passport_number=PASSPORT)
    _login_admin(client, _admin_user(is_superuser=True))
    response = client.get("/admin/accounts/customerprofile/")
    assert response.status_code == 200, response.status_code
    html = response.content.decode()
    assert PASSPORT not in html
    assert MASKED in html


# ---------------------------------------------------------------------------
# AC-05.1-05 — logs never carry a passport, card, bank detail or document path
# ---------------------------------------------------------------------------
def test_scrub_removes_identity_values():
    line = (
        "passport AB1234567 card 4111 1111 1111 1111 stored at "
        "/media/kyc/passport.pdf ciphertext fernet:v1:deadbeef:abcDEF123=="
    )
    cleaned = scrub(line)
    assert "AB1234567" not in cleaned
    assert "4111 1111 1111 1111" not in cleaned
    assert "/media/kyc/passport.pdf" not in cleaned
    assert "fernet:v1:deadbeef" not in cleaned


def test_pii_filter_scrubs_message_and_arguments():
    record = logging.LogRecord(
        name="atlas.test", level=logging.INFO, pathname=__file__, lineno=1,
        msg="traveller passport %s saved at %s", args=(PASSPORT, "/private_media/kyc/x.pdf"),
        exc_info=None,
    )
    assert PIIFilter().filter(record) is True
    rendered = record.getMessage()
    assert PASSPORT not in rendered
    assert "/private_media/kyc/x.pdf" not in rendered
    assert "[redacted]" in rendered


def test_regular_log_lines_still_pass_through_unchanged():
    record = logging.LogRecord(
        name="atlas.test", level=logging.INFO, pathname=__file__, lineno=1,
        msg="booking %s confirmed for %s", args=("ATL-2026-000123", "Dhaka"),
        exc_info=None,
    )
    assert PIIFilter().filter(record) is True
    assert record.getMessage() == "booking ATL-2026-000123 confirmed for Dhaka"
