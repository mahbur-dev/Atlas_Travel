"""Customer WhatsApp experience: phone verification, opt-in and recovery.

The provider is never called. ``deliver_authentication`` is replaced with a
recorder so the test can read the code that a real customer would receive.
"""

from __future__ import annotations

import pytest
from django.conf import settings
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications import otp
from apps.notifications.models import (
    OtpChallenge,
    VerifiedPhone,
    WhatsAppConsent,
    WhatsAppMessage,
)

pytestmark = pytest.mark.django_db

PHONE = "+8801712345678"


def wa(**overrides):
    cfg = {
        "ENABLED": True,
        "API_VERSION": "v23.0",
        "PHONE_NUMBER_ID": "1234567890",
        "BUSINESS_ACCOUNT_ID": "998877",
        "ACCESS_TOKEN": "",
        "APP_SECRET": "test-app-secret",
        "WEBHOOK_VERIFY_TOKEN": "verify-me",
        "SUPPORT_NUMBER": "+8801700000000",
        "DEFAULT_COUNTRY_CODE": "880",
        "AUTH_TEMPLATE": "atlas_verification_code",
        "CONSENT_VERSION": "2026-12",
        "OTP_TTL_SECONDS": 300,
        "OTP_MAX_ATTEMPTS": 3,
        "OTP_RESEND_SECONDS": 0,
        "OTP_MAX_PER_DAY": 10,
    }
    cfg.update(overrides)
    return override_settings(ATLAS={**settings.ATLAS, "WHATSAPP": cfg})


@pytest.fixture(autouse=True)
def clear_cache():
    """The OTP rate limits use the cache; each test starts with a clean one."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def sent(monkeypatch):
    """Record the codes that would be sent, in order."""
    codes: list[tuple[str, str, str]] = []

    def fake(phone, code, *, purpose, locale="en"):
        codes.append((phone, code, purpose))
        return None

    monkeypatch.setattr(otp, "deliver_authentication", fake)
    return codes


@pytest.fixture
def client_for(client, customer):
    client.force_login(customer)
    return client


def _request_code(client, phone=PHONE, consent="on"):
    return client.post(
        reverse("accounts:whatsapp_phone"),
        {"phone": phone, "consent": consent},
    )


# ---------------------------------------------------------------------------
# Access and the disabled state
# ---------------------------------------------------------------------------
def test_number_page_requires_sign_in(client):
    response = client.get(reverse("accounts:whatsapp_phone"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response["Location"]


def test_disabled_channel_explains_and_sends_nothing(client_for, sent):
    with wa(ENABLED=False):
        page = client_for.get(reverse("accounts:whatsapp_phone"))
        assert page.status_code == 200
        assert "WhatsApp is not open yet" in page.content.decode()
        response = _request_code(client_for)
    assert response.status_code == 302
    assert OtpChallenge.objects.count() == 0
    assert sent == []


# ---------------------------------------------------------------------------
# Request, verify, consent
# ---------------------------------------------------------------------------
def test_valid_number_starts_a_challenge_without_saving_it(client_for, sent, customer):
    with wa():
        response = _request_code(client_for)
    assert response.status_code == 302
    assert response["Location"] == reverse("accounts:whatsapp_verify")
    challenge = OtpChallenge.objects.get()
    assert challenge.phone == PHONE
    assert challenge.purpose == OtpChallenge.Purpose.PHONE_CHANGE
    assert challenge.user_id == customer.pk
    assert len(sent) == 1 and sent[0][0] == PHONE
    # Only a hashed code is stored.
    assert sent[0][1] not in challenge.code_hash
    # The number is not on the account until the code is verified.
    customer.refresh_from_db()
    assert not VerifiedPhone.objects.exists()
    assert customer.phone in {"", None}


def test_short_number_is_rejected_without_a_message(client_for, sent):
    with wa():
        response = _request_code(client_for, phone="0123")
    assert response.status_code == 200
    assert "Enter a valid phone number" in response.content.decode()
    assert OtpChallenge.objects.count() == 0


def test_correct_code_verifies_the_number_and_records_consent(client_for, sent, customer):
    with wa():
        _request_code(client_for)
        phone, code, _purpose = sent[0]
        response = client_for.post(reverse("accounts:whatsapp_verify"), {"code": code})
    assert response.status_code == 302
    assert response["Location"] == reverse("accounts:settings")
    assert VerifiedPhone.objects.filter(user=customer, phone=PHONE).exists()
    consent = WhatsAppConsent.objects.get(user=customer, phone=PHONE)
    assert consent.consent_version == "2026-12"
    assert consent.revoked_at is None
    customer.refresh_from_db()
    assert customer.phone == PHONE
    assert OtpChallenge.objects.get().consumed_at is not None


def test_verification_without_opt_in_records_no_consent(client_for, sent, customer):
    with wa():
        _request_code(client_for, consent="")
        code = sent[0][1]
        client_for.post(reverse("accounts:whatsapp_verify"), {"code": code})
    assert VerifiedPhone.objects.filter(user=customer).exists()
    assert not WhatsAppConsent.objects.exists()


def test_wrong_code_counts_an_attempt_and_stays_on_the_page(client_for, sent):
    with wa():
        _request_code(client_for)
        response = client_for.post(reverse("accounts:whatsapp_verify"), {"code": "000000"})
    assert response.status_code == 200
    assert OtpChallenge.objects.get().attempts == 1
    assert not VerifiedPhone.objects.exists()


def test_attempt_limit_burns_the_code(client_for, sent):
    with wa(OTP_MAX_ATTEMPTS=2):
        _request_code(client_for)
        for _ in range(2):
            client_for.post(reverse("accounts:whatsapp_verify"), {"code": "000000"})
        code = sent[0][1]
        response = client_for.post(reverse("accounts:whatsapp_verify"), {"code": code})
    assert response.status_code == 302
    assert response["Location"] == reverse("accounts:whatsapp_phone")
    assert not VerifiedPhone.objects.exists()


def test_expired_code_is_rejected(client_for, sent):
    with wa(OTP_TTL_SECONDS=-1):
        _request_code(client_for)
        code = sent[0][1]
        response = client_for.post(reverse("accounts:whatsapp_verify"), {"code": code})
    assert response.status_code == 302
    assert response["Location"] == reverse("accounts:whatsapp_phone")
    assert not VerifiedPhone.objects.exists()


def test_resend_cooldown_blocks_a_second_message(client_for, sent):
    with wa(OTP_RESEND_SECONDS=60):
        _request_code(client_for)
        response = client_for.post(reverse("accounts:whatsapp_resend"), follow=True)
    assert len(sent) == 1
    body = response.content.decode()
    assert "wait a moment" in body.lower() or "wait" in body.lower()


def test_resend_sends_a_new_code(client_for, sent):
    with wa(OTP_RESEND_SECONDS=0):
        _request_code(client_for)
        client_for.post(reverse("accounts:whatsapp_resend"))
    assert len(sent) == 2
    assert OtpChallenge.objects.count() == 2
    # Only the newest code is still usable.
    assert OtpChallenge.objects.filter(consumed_at__isnull=False).count() == 1


def test_verify_page_without_a_pending_number_returns_to_the_form(client_for):
    response = client_for.get(reverse("accounts:whatsapp_verify"))
    assert response.status_code == 302
    assert response["Location"] == reverse("accounts:whatsapp_phone")


# ---------------------------------------------------------------------------
# Consent management
# ---------------------------------------------------------------------------
def test_opt_out_revokes_consent_and_keeps_the_number(client_for, customer):
    VerifiedPhone.objects.create(
        user=customer, phone=PHONE, verified_at=timezone.now(),
    )
    WhatsAppConsent.objects.create(user=customer, phone=PHONE, consent_version="2026-12")
    response = client_for.post(reverse("accounts:whatsapp_opt_out"))
    assert response.status_code == 302
    assert WhatsAppConsent.objects.get(user=customer).revoked_at is not None
    assert VerifiedPhone.objects.filter(user=customer).exists()


def test_opt_in_requires_a_verified_number(client_for):
    response = client_for.post(reverse("accounts:whatsapp_opt_in"), follow=True)
    assert not WhatsAppConsent.objects.exists()
    assert "Verify your WhatsApp number" in response.content.decode()


def test_opt_in_after_verification_records_consent(client_for, customer):
    VerifiedPhone.objects.create(
        user=customer, phone=PHONE, verified_at=timezone.now(),
    )
    with wa():
        client_for.post(reverse("accounts:whatsapp_opt_in"))
    consent = WhatsAppConsent.objects.get(user=customer, phone=PHONE)
    assert consent.revoked_at is None
    assert consent.consent_version == "2026-12"


def test_settings_page_shows_the_status(client_for, customer):
    VerifiedPhone.objects.create(
        user=customer, phone=PHONE, verified_at=timezone.now(),
    )
    WhatsAppConsent.objects.create(user=customer, phone=PHONE, consent_version="2026-12")
    with wa():
        page = client_for.get(reverse("accounts:settings"))
    body = page.content.decode()
    assert PHONE in body
    assert "Opted in" in body


# ---------------------------------------------------------------------------
# Password recovery
# ---------------------------------------------------------------------------
def test_recovery_is_closed_when_whatsapp_is_disabled(client, customer):
    response = client.get(reverse("accounts:password_reset_whatsapp"))
    assert response.status_code == 302
    assert response["Location"] == reverse("accounts:password_reset")


def test_recovery_page_hides_whether_a_number_exists(client, customer, sent):
    VerifiedPhone.objects.create(
        user=customer, phone=PHONE, verified_at=timezone.now(),
    )
    with wa():
        known = client.post(reverse("accounts:password_reset_whatsapp"), {"phone": PHONE})
        unknown = client.post(
            reverse("accounts:password_reset_whatsapp"), {"phone": "+8801999999999"},
        )
    assert known.status_code == unknown.status_code == 302
    assert known["Location"] == unknown["Location"]
    assert len(sent) == 1  # only the known number is messaged


def test_recovery_unknown_number_sends_nothing(client, sent):
    with wa():
        client.post(reverse("accounts:password_reset_whatsapp"), {"phone": "+8801999999999"})
    assert sent == []
    assert OtpChallenge.objects.count() == 0


def test_full_recovery_changes_the_password(client, customer, sent):
    VerifiedPhone.objects.create(
        user=customer, phone=PHONE, verified_at=timezone.now(),
    )
    with wa():
        client.post(reverse("accounts:password_reset_whatsapp"), {"phone": PHONE})
        code = sent[0][1]
        response = client.post(
            reverse("accounts:password_reset_whatsapp_verify"), {"code": code},
        )
        assert response.status_code == 302
        assert response["Location"] == reverse("accounts:password_reset_whatsapp_set")
        page = client.get(reverse("accounts:password_reset_whatsapp_set"))
        assert page.status_code == 200
        response = client.post(reverse("accounts:password_reset_whatsapp_set"), {
            "new_password1": "FreshPass!2026", "new_password2": "FreshPass!2026",
        })
    assert response.status_code == 302
    assert response["Location"] == reverse("accounts:password_reset_complete")
    customer.refresh_from_db()
    assert customer.check_password("FreshPass!2026")


def test_recovery_set_page_needs_a_verified_code(client):
    response = client.get(reverse("accounts:password_reset_whatsapp_set"))
    assert response.status_code == 302
    assert response["Location"] == reverse("accounts:password_reset_whatsapp")


def test_recovery_verification_without_a_pending_number_restarts(client):
    response = client.post(reverse("accounts:password_reset_whatsapp_verify"), {"code": "123456"})
    assert response.status_code == 302
    assert response["Location"] == reverse("accounts:password_reset_whatsapp")


def test_recovery_cancel_clears_the_attempt(client, customer, sent):
    VerifiedPhone.objects.create(
        user=customer, phone=PHONE, verified_at=timezone.now(),
    )
    with wa():
        client.post(reverse("accounts:password_reset_whatsapp"), {"phone": PHONE})
    client.get(reverse("accounts:password_reset_whatsapp_cancel"))
    response = client.get(reverse("accounts:password_reset_whatsapp_verify"))
    assert response["Location"] == reverse("accounts:password_reset_whatsapp")


# ---------------------------------------------------------------------------
# Limits, privacy and language
# ---------------------------------------------------------------------------
def test_five_codes_an_hour_per_account(client_for, sent):
    with wa(OTP_RESEND_SECONDS=0, OTP_MAX_PER_DAY=50):
        for index in range(5):
            _request_code(client_for, phone=f"+88017123456{index}0")
        response = client_for.post(
            reverse("accounts:whatsapp_phone"),
            {"phone": "+8801712345699", "consent": "on"}, follow=True,
        )
    assert len(sent) == 5
    assert "several codes in the last hour" in response.content.decode()


def test_worker_does_not_store_the_code_in_the_log(client_for, sent):
    with wa():
        _request_code(client_for)
    code = sent[0][1]
    for row in WhatsAppMessage.objects.all():
        assert code not in row.error_message
        assert code not in row.template_name
        assert row.variable_names == ["code"]


def test_bengali_pages_render(client_for, customer):
    VerifiedPhone.objects.create(
        user=customer, phone=PHONE, verified_at=timezone.now(),
    )
    with wa():
        url = reverse("accounts:whatsapp_phone").replace("/en/", "/bn/", 1)
        page = client_for.get(url)
    assert page.status_code == 200
    assert "হোয়াটসঅ্যাপ" in page.content.decode() or "WhatsApp" in page.content.decode()
