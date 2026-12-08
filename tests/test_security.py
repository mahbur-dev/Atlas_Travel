"""Audit finding F — Argon2, TOTP MFA, email verification and login throttling."""
from __future__ import annotations

from datetime import timedelta

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import identify_hasher, make_password
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import EmailVerificationToken, TOTPDevice
from apps.accounts.services import (
    MFA_SESSION_KEY,
    assert_email_verified,
    confirm_mfa_enrollment,
    enrollment_payload,
    issue_email_verification,
    verify_email_token,
    verify_mfa_code,
)
from apps.accounts.throttle import client_ip
from apps.accounts.totp import provisioning_uri, totp
from apps.bookings.services import create_hotel_booking

User = get_user_model()
pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_throttle_cache():
    cache.clear()
    yield
    cache.clear()


def _user(**kwargs):
    defaults = {"email": "person@test.local", "password": "TestPass!2026",
                "first_name": "Test", "email_verified_at": timezone.now()}
    defaults.update(kwargs)
    if defaults.get("role") in {"SUPER_ADMIN", "ADMIN", "CONTENT_MANAGER",
                                "INVENTORY_MANAGER", "PACKAGE_MANAGER", "PRICING_MANAGER",
                                "BOOKING_MANAGER", "FINANCE_MANAGER"}:
        defaults.setdefault("is_staff", True)
    return User.objects.create_user(**defaults)


# ---------------------------------------------------------------------------
# A. Password hashing
# ---------------------------------------------------------------------------
def test_new_passwords_are_argon2id():
    user = _user()
    assert user.password.startswith("argon2$")
    assert identify_hasher(user.password).algorithm == "argon2"
    assert user.check_password("TestPass!2026") is True


def test_legacy_pbkdf2_hash_is_upgraded_on_login():
    user = _user()
    user.password = make_password("TestPass!2026", hasher="pbkdf2_sha256")
    user.save(update_fields=["password"])
    assert identify_hasher(user.password).algorithm == "pbkdf2_sha256"

    assert user.check_password("TestPass!2026") is True
    user.refresh_from_db()
    assert identify_hasher(user.password).algorithm == "argon2"


# ---------------------------------------------------------------------------
# B. MFA / TOTP
# ---------------------------------------------------------------------------
def test_mfa_required_for_staff_and_finance_roles_only():
    assert _user(email="staff-role@test.local", role="BOOKING_MANAGER").requires_mfa
    assert _user(email="fin@test.local", role="FINANCE_MANAGER").requires_mfa
    assert _user(email="owner@test.local", role="AGENCY_OWNER").requires_mfa
    assert _user(email="afin@test.local", role="AGENCY_FINANCE").requires_mfa
    assert not _user(email="cust@test.local", role="CUSTOMER").requires_mfa
    assert not _user(email="agent@test.local", role="AGENCY_AGENT").requires_mfa


def test_enrollment_then_totp_and_recovery_codes():
    user = _user(role="SUPER_ADMIN", is_staff=True)
    payload = enrollment_payload(user)
    assert payload["uri"].startswith("otpauth://totp/")
    assert provisioning_uri(payload["secret"], user.email, "Atlas").startswith("otpauth://")

    codes = confirm_mfa_enrollment(user, totp(payload["secret"]))
    assert len(codes) == settings.ATLAS["MFA_RECOVERY_CODE_COUNT"]
    user.refresh_from_db()
    assert user.mfa_enabled is True

    # The counter used at enrolment cannot be replayed.
    assert verify_mfa_code(user, totp(payload["secret"])) is False

    future = timezone.now() + timedelta(seconds=30)
    assert verify_mfa_code(user, totp(payload["secret"], at=future)) is True

    assert verify_mfa_code(user, codes[0]) is True
    assert verify_mfa_code(user, codes[0]) is False  # recovery codes are single-use


def test_invalid_totp_is_rejected():
    user = _user(role="SUPER_ADMIN", is_staff=True)
    payload = enrollment_payload(user)
    with pytest.raises(ValidationError):
        confirm_mfa_enrollment(user, "000000")
    device = TOTPDevice.objects.get(user=user)
    assert device.confirmed_at is None


def test_middleware_forces_enrollment_for_staff():
    user = _user(email="forcer@test.local", role="ADMIN", is_staff=True)
    client = Client()
    client.force_login(user)
    response = client.get(reverse("core:dashboard"))
    assert response.status_code == 302
    assert reverse("accounts:mfa_setup") in response["Location"]


def test_enrollment_page_completes_and_unlocks_the_app():
    user = _user(email="enrol@test.local", role="ADMIN", is_staff=True)
    client = Client()
    client.force_login(user)

    page = client.get(reverse("accounts:mfa_setup"))
    assert page.status_code == 200
    secret = TOTPDevice.objects.get(user=user).raw_secret

    done = client.post(reverse("accounts:mfa_setup"), {"code": totp(secret)})
    assert done.status_code == 200
    assert b"recovery" in done.content.lower()
    assert client.session[MFA_SESSION_KEY] == user.pk
    assert client.get(reverse("core:dashboard")).status_code in {200, 302}


def test_verified_session_is_required_for_agency_owner():
    user = _user(email="agency-owner@test.local", role="AGENCY_OWNER")
    client = Client()
    client.force_login(user)
    response = client.get("/en/")
    assert response.status_code == 302
    assert reverse("accounts:mfa_setup") in response["Location"]


def test_customer_without_mfa_is_not_redirected():
    user = _user(email="plain@test.local", role="CUSTOMER")
    client = Client()
    client.force_login(user)
    assert client.get("/en/").status_code == 200


def test_mfa_verify_page_accepts_a_fresh_code():
    user = _user(email="verify@test.local", role="ADMIN", is_staff=True)
    payload = enrollment_payload(user)
    confirm_mfa_enrollment(user, totp(payload["secret"]))

    client = Client()
    client.force_login(user)
    assert reverse("accounts:mfa_verify") in client.get(reverse("core:dashboard"))["Location"]

    secret = TOTPDevice.objects.get(user=user).raw_secret
    future = timezone.now() + timedelta(seconds=30)
    response = client.post(reverse("accounts:mfa_verify"),
                           {"code": totp(secret, at=future),
                            "next": reverse("core:dashboard")})
    assert response.status_code == 302
    assert client.session[MFA_SESSION_KEY] == user.pk


# ---------------------------------------------------------------------------
# C. Email verification
# ---------------------------------------------------------------------------
def test_verification_token_is_single_use_and_marks_the_user():
    user = _user(email="unverified@test.local", email_verified_at=None)
    token = issue_email_verification(user)
    assert len(mail.outbox) == 1
    assert token.split(".")[0] in mail.outbox[0].body

    verified = verify_email_token(token)
    verified.refresh_from_db()
    assert verified.pk == user.pk
    assert verified.email_verified_at is not None

    with pytest.raises(ValidationError, match="already been used"):
        verify_email_token(token)


def test_expired_verification_token_is_refused():
    user = _user(email="expired@test.local", email_verified_at=None)
    token = issue_email_verification(user)
    selector = token.split(".")[0]
    EmailVerificationToken.objects.filter(selector=selector).update(
        expires_at=timezone.now() - timedelta(minutes=1)
    )
    with pytest.raises(ValidationError, match="expired"):
        verify_email_token(token)


def test_unverified_user_cannot_book(hotel, room_type, stay_dates):
    user = _user(email="nobook@test.local", email_verified_at=None)
    with pytest.raises(ValidationError, match="verify your email"):
        create_hotel_booking(
            customer=user, room_type=room_type, check_in=stay_dates[0],
            check_out=stay_dates[1], rooms=1, adults=2, contact_name="Test",
            contact_email=user.email,
        )


def test_verification_can_be_waived_by_configuration(hotel, room_type, stay_dates,
                                                    monkeypatch):
    user = _user(email="waived@test.local", email_verified_at=None)
    monkeypatch.setitem(settings.ATLAS, "EMAIL_VERIFICATION_ENFORCED", False)
    assert_email_verified(user)  # no exception
    booking = create_hotel_booking(
        customer=user, room_type=room_type, check_in=stay_dates[0],
        check_out=stay_dates[1], rooms=1, adults=2, contact_name="Test",
        contact_email=user.email,
    )
    assert booking.pk


def test_signup_sends_a_verification_email():
    client = Client()
    response = client.post(reverse("accounts:signup"), {
        "first_name": "New", "last_name": "Traveller", "email": "new@test.local",
        "phone": "", "locale": "en", "password1": "StrongPass!2026",
        "password2": "StrongPass!2026", "agree_terms": "on",
    })
    assert response.status_code == 302
    user = User.objects.get(email="new@test.local")
    assert user.email_verified_at is None
    assert len(mail.outbox) == 1


# ---------------------------------------------------------------------------
# D. Login throttling and proxy trust
# ---------------------------------------------------------------------------
def _login(client, email, password):
    return client.post(reverse("accounts:login"), {"username": email, "password": password})


def test_repeated_failures_lock_the_account_even_for_the_right_password():
    user = _user(email="lockme@test.local")
    client = Client()
    for _ in range(settings.ATLAS["LOGIN_MAX_FAILURES"]):
        _login(client, user.email, "wrong-password")
    response = _login(client, user.email, "TestPass!2026")
    assert response.status_code == 200  # form redisplayed, not a redirect
    assert not client.session.get("_auth_user_id")


def test_ip_throttle_blocks_after_many_failures(monkeypatch):
    monkeypatch.setitem(settings.ATLAS, "LOGIN_IP_MAX_FAILURES", 3)
    client = Client()
    for index in range(3):
        _login(client, f"nobody{index}@test.local", "wrong-password")
    user = _user(email="victim@test.local")
    response = _login(client, user.email, "TestPass!2026")
    assert response.status_code == 200
    assert not client.session.get("_auth_user_id")


def test_forwarded_for_is_ignored_from_an_untrusted_peer(monkeypatch):
    monkeypatch.setitem(settings.ATLAS, "TRUSTED_PROXIES", ["10.0.0.1"])
    request = RequestFactory().get("/", REMOTE_ADDR="203.0.113.9",
                                   HTTP_X_FORWARDED_FOR="198.51.100.7")
    assert client_ip(request) == "203.0.113.9"


def test_forwarded_for_is_honoured_from_trusted_proxies(monkeypatch):
    monkeypatch.setitem(settings.ATLAS, "TRUSTED_PROXIES", ["10.0.0.1", "10.0.0.2"])
    request = RequestFactory().get("/", REMOTE_ADDR="10.0.0.1",
                                   HTTP_X_FORWARDED_FOR="198.51.100.7, 10.0.0.2")
    assert client_ip(request) == "198.51.100.7"


def test_successful_login_clears_the_failure_counter():
    user = _user(email="clears@test.local")
    client = Client()
    _login(client, user.email, "wrong-password")
    _login(client, user.email, "TestPass!2026")
    assert client.session.get("_auth_user_id") == str(user.pk)
