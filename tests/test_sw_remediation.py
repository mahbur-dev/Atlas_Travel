"""Regression tests for the site-wide remediations delivered in this pass.

Each test reproduces the defect recorded in
``docs/ATLAS_SITE_WIDE_REMAINING_DEFECT_REGISTER.md`` before the fix:

* SW-04 an outbound e-mail link must use the configured canonical site URL,
* SW-05 saving notification preferences must confirm the save,
* SW-07 the payment heading must not leave a dangling separator when a booking
  has no package title (a quote-converted custom itinerary),
* SW-09 a session that already passed MFA must not be shown the verify form
  again on refresh/back,
* SW-11 the ``INTERNATIONAL`` package-type label must translate in Bengali,
* SW-14 the search page must expose the existing autocomplete endpoint.
"""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.urls import reverse
from django.utils import translation
from django.utils import timezone

from apps.accounts.services import MFA_SESSION_KEY, issue_email_verification
from apps.bookings.models import Booking
from apps.core.enums import BookingStatus
from apps.packages.models import PackageType
from apps.quotes.models import Quote, QuoteRequest

pytestmark = pytest.mark.django_db

User = get_user_model()


# ---------------------------------------------------------------------------
# SW-04 — canonical links in outbound e-mail
# ---------------------------------------------------------------------------
def test_verification_email_uses_the_configured_site_url(settings, customer):
    settings.ATLAS_SITE_URL = "https://atlas.example.com"
    request = RequestFactory().get("/en/accounts/signup/", HTTP_HOST="10.90.0.49:3000")

    issue_email_verification(customer, request=request)

    from django.core import mail

    body = mail.outbox[-1].body
    assert "https://atlas.example.com/en/accounts/verify-email/" in body
    assert "10.90.0.49" not in body


def test_verification_email_without_a_request_is_still_absolute(settings, customer):
    settings.ATLAS_SITE_URL = "https://atlas.example.com"

    issue_email_verification(customer)

    from django.core import mail

    assert "http" in mail.outbox[-1].body


# ---------------------------------------------------------------------------
# SW-05 — preference save feedback
# ---------------------------------------------------------------------------
def test_saving_notification_preferences_confirms_the_save(client, customer):
    client.force_login(customer)
    response = client.post(
        reverse("notifications:preferences"),
        {"email__booking.created": "on"},
        follow=True,
    )
    assert response.status_code == 200
    assert "notification preferences have been saved" in response.content.decode().lower()


# ---------------------------------------------------------------------------
# SW-07 — quote-converted booking has no package title
# ---------------------------------------------------------------------------
def _custom_booking(customer):
    request = QuoteRequest.objects.create(
        customer=customer, contact_name="Test Traveller",
        contact_email=customer.email, adults=2,
    )
    quote = Quote.objects.create(
        request=request, total_amount=Decimal("150000.00"),
        subtotal_amount=Decimal("150000.00"),
        valid_until=timezone.localdate() + timedelta(days=7),
    )
    return Booking.objects.create(
        customer=customer, product_type="PACKAGE", is_custom=True, quote=quote,
        status=BookingStatus.PENDING_PAYMENT,
        contact_name="Test Traveller", contact_email=customer.email,
        subtotal_amount=Decimal("150000.00"), total_amount=Decimal("150000.00"),
    )


def test_payment_heading_has_no_dangling_separator_for_a_custom_booking(client, customer):
    booking = _custom_booking(customer)
    client.force_login(customer)

    response = client.get(reverse("bookings:pay", args=[booking.reference]))
    assert response.status_code == 200
    body = response.content.decode()
    # The heading line is "reference" then the description; with no package and
    # no departure it must not render a trailing "·".
    assert "Custom itinerary" in body
    assert "·</p>" not in body.replace("\n", "")
    assert "· </p>" not in body


# ---------------------------------------------------------------------------
# SW-09 — an already-verified MFA session is not asked again
# ---------------------------------------------------------------------------
def test_verified_mfa_session_is_redirected_away_from_the_verify_page(client):
    from apps.accounts.services import confirm_mfa_enrollment, enrollment_payload
    from apps.accounts.totp import totp

    user = User.objects.create_user(
        email="verified-mfa@test.local", password="TestPass!2026",
        is_staff=True, role="ADMIN", email_verified_at=timezone.now(),
    )
    payload = enrollment_payload(user)
    confirm_mfa_enrollment(user, totp(payload["secret"]))

    client.force_login(user)
    session = client.session
    session[MFA_SESSION_KEY] = user.pk
    session.save()

    response = client.get(reverse("accounts:mfa_verify"))
    assert response.status_code == 302
    assert response["Location"] == reverse("core:dashboard")

    # The page is still reachable while the factor is unsatisfied.
    session = client.session
    session.pop(MFA_SESSION_KEY, None)
    session.save()
    assert client.get(reverse("accounts:mfa_verify")).status_code == 200


# ---------------------------------------------------------------------------
# SW-11 — package-type labels translate
# ---------------------------------------------------------------------------
def test_international_label_translates_to_bengali():
    with translation.override("bn"):
        assert str(PackageType.INTERNATIONAL.label) == "আন্তর্জাতিক"
        assert str(PackageType.DOMESTIC.label) == "দেশীয় (বাংলাদেশ)"
    with translation.override("en"):
        assert str(PackageType.INTERNATIONAL.label) == "International"


def test_bengali_package_detail_renders_the_translated_type(client, package):
    # The fixture package is DOMESTIC; the point is that the label now comes
    # from the active catalogue rather than the hard-coded English choice.
    with translation.override("bn"):
        response = client.get(f"/bn/packages/{package.slug}/")
    assert response.status_code == 200
    assert "দেশীয় (বাংলাদেশ)" in response.content.decode()


# ---------------------------------------------------------------------------
# SW-14 — the search page is wired to the existing autocomplete endpoint
# ---------------------------------------------------------------------------
def test_search_form_is_wired_to_the_autocomplete_endpoint(client):
    response = client.get(reverse("core:search"))
    assert response.status_code == 200
    body = response.content.decode()

    assert 'data-autocomplete' in body
    assert reverse("api:search-autocomplete") in body
    assert 'role="combobox"' in body
    assert 'aria-controls="site-search-suggestions"' in body
    assert 'role="listbox"' in body
    # The plain GET form still works if JavaScript is unavailable.
    assert 'name="q"' in body
    assert f'action="{reverse("core:search")}"' in body


def test_search_autocomplete_labels_are_translated(client):
    response = client.get("/bn/search/")
    body = response.content.decode()
    assert 'aria-label="সার্চ সাজেশন"' in body
    assert "সাজেশন এখন পাওয়া যাচ্ছে না" in body
