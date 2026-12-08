"""Session lifetime policy and the disabled guest-checkout setting."""
from __future__ import annotations

from datetime import timedelta

import pytest
from django.conf import settings
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from apps.accounts.services import MFA_SESSION_KEY, assert_email_verified

pytestmark = pytest.mark.django_db


def _login(client, email, password="TestPass!2026"):
    return client.post(reverse("accounts:login"),
                       {"username": email, "password": password})


def test_staff_session_uses_the_documented_idle_expiry(client, staff):
    response = _login(client, staff.email)
    assert response.status_code == 302
    assert 8 * 3600 - 10 <= client.session.get_expiry_age() <= 8 * 3600 + 10


def test_customer_session_uses_the_documented_idle_expiry(client, customer):
    response = _login(client, customer.email)
    assert response.status_code == 302
    assert 30 * 86400 - 10 <= client.session.get_expiry_age() <= 30 * 86400 + 10


def test_staff_session_absolute_limit_logs_out(client, staff):
    client.force_login(staff)
    session = client.session
    session[MFA_SESSION_KEY] = staff.pk
    session["atlas_session_started"] = (
        timezone.now() - timedelta(seconds=settings.ATLAS["STAFF_SESSION_ABSOLUTE_SECONDS"] + 60)
    ).timestamp()
    session.save()
    response = client.get(reverse("core:dashboard"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response["Location"]
    assert "_auth_user_id" not in client.session


def test_guest_checkout_setting_is_disabled():
    assert settings.ATLAS["ALLOW_GUEST_CHECKOUT"] is False


def test_anonymous_user_cannot_pass_the_verification_gate():
    with pytest.raises(ValidationError, match="Sign in"):
        assert_email_verified(None)


def test_hotel_checkout_requires_login(client):
    response = client.post(reverse("bookings:create_hotel"), {"room_type": "1"})
    assert response.status_code == 302
    assert reverse("accounts:login") in response["Location"]
