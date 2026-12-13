"""WhatsApp-first communication: OTP, delivery log and signed webhook.

No real provider is called. The transport is exercised in dry-run mode or with
``_post`` monkeypatched, so the tests prove the wiring and the failure paths
without a Meta account.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import timedelta

import pytest
from django.conf import settings
from django.test import Client, override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications import otp, whatsapp
from apps.notifications.models import (
    OtpChallenge,
    VerifiedPhone,
    WhatsAppConsent,
    WhatsAppMessage,
)

pytestmark = pytest.mark.django_db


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


@pytest.fixture
def customer(db):
    return User.objects.create_user(
        email="wa.customer@test.local", password="AtlasDemo!2026", first_name="Rafi",
    )


# ---------------------------------------------------------------------------
# Phone normalisation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "raw,expected",
    [
        ("01712345678", "+8801712345678"),
        ("+880 1712 345678", "+8801712345678"),
        ("008801712345678", "+8801712345678"),
        ("8801712345678", "+8801712345678"),
        ("+66 81 234 5678", "+66812345678"),
        ("", ""),
        ("12", ""),
        ("not-a-number", ""),
    ],
)
def test_normalize_phone(raw, expected):
    assert whatsapp.normalize_phone(raw) == expected


# ---------------------------------------------------------------------------
# Delivery
# ---------------------------------------------------------------------------
def test_nothing_is_sent_when_channel_is_disabled(customer):
    with wa(ENABLED=False):
        assert whatsapp.deliver(
            "booking.confirmed", user=customer, phone="+8801712345678",
        ) is None
    assert WhatsAppMessage.objects.count() == 0


def test_dry_run_records_a_skipped_message_without_variables(customer):
    WhatsAppConsent.objects.create(
        user=customer, phone="+8801712345678", consent_version="2026-12",
    )
    with wa():
        row = whatsapp.deliver(
            "payment.succeeded",
            user=customer,
            phone="01712345678",
            booking_reference="ATL-2026-000001",
            context={"customer_name": "Rafi", "reference": "ATL-2026-000001",
                     "amount": "62868.00 BDT"},
        )
    assert row is not None
    assert row.status == WhatsAppMessage.Status.SKIPPED
    assert row.template_name == "atlas_payment_received"
    assert row.phone == "+8801712345678"
    # Variable names are kept for audit; values (including the amount) are not.
    assert row.variable_names == ["customer_name", "reference", "amount"]
    assert "62868" not in json.dumps(row.variable_names)


def test_no_consent_means_no_message(customer):
    with wa():
        assert whatsapp.deliver(
            "booking.confirmed", user=customer, phone="+8801712345678",
        ) is None
    assert WhatsAppMessage.objects.count() == 0


def test_unknown_event_is_ignored(customer):
    WhatsAppConsent.objects.create(user=customer, phone="+8801712345678",
                                   consent_version="2026-12")
    with wa():
        assert whatsapp.deliver("booking.internal_note", user=customer,
                                phone="+8801712345678") is None


def test_provider_failure_is_logged_and_does_not_raise(customer, monkeypatch):
    WhatsAppConsent.objects.create(user=customer, phone="+8801712345678",
                                   consent_version="2026-12")

    def boom(_payload):
        raise whatsapp.WhatsAppError("http_400: template not approved")

    monkeypatch.setattr(whatsapp, "_post", boom)
    with wa(ACCESS_TOKEN="token"):
        row = whatsapp.deliver("booking.confirmed", user=customer,
                               phone="+8801712345678",
                               context={"customer_name": "Rafi",
                                        "reference": "ATL-1", "departure": "30 Dec 2026"})
    assert row is not None
    assert row.status == WhatsAppMessage.Status.FAILED
    assert "template not approved" in row.error_message


def test_consent_can_be_revoked(customer):
    whatsapp.record_consent(customer, "+8801712345678", version="2026-12")
    assert whatsapp.has_active_consent(customer, "+8801712345678") is True
    assert whatsapp.revoke_consent(customer, "+8801712345678") == 1
    assert whatsapp.has_active_consent(customer, "+8801712345678") is False


# ---------------------------------------------------------------------------
# OTP
# ---------------------------------------------------------------------------
def _latest_code(user_phone="+8801712345678", purpose="signup"):
    """Recover the code by brute force is not possible; re-issue with send=False."""
    row = OtpChallenge.objects.filter(phone=user_phone, purpose=purpose).latest("created_at")
    return row


def test_otp_issue_and_verify_marks_the_phone(customer):
    with wa():
        challenge = otp.issue_otp("01712345678", "phone_change", user=customer)
        assert challenge.phone == "+8801712345678"
        # Only a hash is stored, never the code itself.
        assert len(challenge.code_hash) == 64
        assert challenge.code_hash != ""

        # Drive the real verify path with a known code for this selector.
        code = "123456"
        challenge.code_hash = hashlib.sha256(
            f"{challenge.selector}:{code}".encode()
        ).hexdigest()
        challenge.save(update_fields=["code_hash"])

        otp.verify_otp("01712345678", "phone_change", code, mark_verified_for=customer)
        assert VerifiedPhone.objects.filter(phone="+8801712345678").exists()
        customer.refresh_from_db()
        assert customer.phone == "+8801712345678"


def test_wrong_code_increments_attempts_and_never_verifies():
    with wa():
        challenge = otp.issue_otp("01712345678", "login")
        selector = challenge.selector
        challenge.code_hash = hashlib.sha256(f"{selector}:654321".encode()).hexdigest()
        challenge.save(update_fields=["code_hash"])
        with pytest.raises(otp.OtpError) as err:
            otp.verify_otp("01712345678", "login", "000000")
        assert err.value.code == "invalid_code"
        challenge.refresh_from_db()
        assert challenge.attempts == 1
        assert challenge.consumed_at is None


def test_code_is_single_use():
    with wa():
        challenge = otp.issue_otp("01712345678", "reset")
        code = "123456"
        challenge.code_hash = hashlib.sha256(f"{challenge.selector}:{code}".encode()).hexdigest()
        challenge.save(update_fields=["code_hash"])
        otp.verify_otp("01712345678", "reset", code)
        with pytest.raises(otp.OtpError):
            otp.verify_otp("01712345678", "reset", code)


def test_expired_code_is_rejected():
    with wa():
        challenge = otp.issue_otp("01712345678", "login")
        code = "123456"
        challenge.code_hash = hashlib.sha256(f"{challenge.selector}:{code}".encode()).hexdigest()
        challenge.expires_at = timezone.now() - timedelta(seconds=1)
        challenge.save(update_fields=["code_hash", "expires_at"])
        with pytest.raises(otp.OtpError) as err:
            otp.verify_otp("01712345678", "login", code)
        assert err.value.code == "expired"


def test_resend_window_blocks_a_second_request():
    with wa(OTP_RESEND_SECONDS=60):
        otp.issue_otp("01712345678", "signup")
        with pytest.raises(otp.OtpError) as err:
            otp.issue_otp("01712345678", "signup")
        assert err.value.code == "resend_too_soon"


def test_otp_requires_the_channel_to_be_enabled():
    with wa(ENABLED=False):
        with pytest.raises(otp.OtpError) as err:
            otp.issue_otp("01712345678", "signup")
        assert err.value.code == "channel_disabled"


def test_daily_cap_blocks_flooding():
    with wa(OTP_MAX_PER_DAY=1):
        otp.issue_otp("01712345678", "signup")
        with pytest.raises(otp.OtpError) as err:
            otp.issue_otp("01712345678", "signup")
        assert err.value.code in {"resend_too_soon", "too_many_requests"}


# ---------------------------------------------------------------------------
# Webhook
# ---------------------------------------------------------------------------
def _signed(body: bytes, secret: str = "test-app-secret") -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_webhook_verification_handshake():
    with wa():
        client = Client()
        ok = client.get("/webhooks/whatsapp/", {
            "hub.mode": "subscribe", "hub.verify_token": "verify-me",
            "hub.challenge": "12345",
        })
        assert ok.status_code == 200
        assert ok.content == b"12345"
        bad = client.get("/webhooks/whatsapp/", {
            "hub.mode": "subscribe", "hub.verify_token": "wrong",
            "hub.challenge": "12345",
        })
        assert bad.status_code == 403


def test_webhook_rejects_a_bad_signature():
    with wa():
        response = Client().post(
            "/webhooks/whatsapp/", data=b"{}", content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256="sha256=deadbeef",
        )
        assert response.status_code == 403


def test_webhook_fails_closed_without_an_app_secret():
    with wa(APP_SECRET=""):
        body = b'{"entry": []}'
        response = Client().post(
            "/webhooks/whatsapp/", data=body, content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256=_signed(body),
        )
        assert response.status_code == 403


def test_delivery_status_updates_the_log(customer):
    row = WhatsAppMessage.objects.create(
        user=customer, event_type="booking.confirmed", template_name="atlas_booking_confirmed",
        phone="+8801712345678", provider_message_id="wamid.ABC123",
    )
    body = json.dumps({
        "entry": [{"changes": [{"value": {"statuses": [
            {"id": "wamid.ABC123", "status": "delivered", "recipient_id": "8801712345678"},
        ]}}]}],
    }).encode()
    with wa():
        response = Client().post(
            "/webhooks/whatsapp/", data=body, content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256=_signed(body),
        )
    assert response.status_code == 200
    row.refresh_from_db()
    assert row.status == WhatsAppMessage.Status.DELIVERED


def test_failed_status_keeps_the_provider_error(customer):
    row = WhatsAppMessage.objects.create(
        user=customer, event_type="payment.succeeded", template_name="atlas_payment_received",
        phone="+8801712345678", provider_message_id="wamid.FAIL1",
    )
    body = json.dumps({"entry": [{"changes": [{"value": {"statuses": [
        {"id": "wamid.FAIL1", "status": "failed",
         "errors": [{"code": 131026, "title": "Message undeliverable"}]},
    ]}}]}]}).encode()
    with wa():
        Client().post("/webhooks/whatsapp/", data=body, content_type="application/json",
                      HTTP_X_HUB_SIGNATURE_256=_signed(body))
    row.refresh_from_db()
    assert row.status == WhatsAppMessage.Status.FAILED
    assert row.error_code == "131026"


def test_inbound_stop_keyword_revokes_consent(customer):
    WhatsAppConsent.objects.create(
        user=customer, phone="+8801712345678", consent_version="2026-12",
    )
    body = json.dumps({"entry": [{"changes": [{"value": {"messages": [
        {"from": "8801712345678", "type": "text", "text": {"body": "STOP"}},
    ]}}]}]}).encode()
    with wa():
        Client().post("/webhooks/whatsapp/", data=body, content_type="application/json",
                      HTTP_X_HUB_SIGNATURE_256=_signed(body))
    consent = WhatsAppConsent.objects.get(user=customer)
    assert consent.revoked_at is not None


def test_support_link_is_built_from_config():
    with wa():
        assert whatsapp.support_link() == "https://wa.me/8801700000000"
