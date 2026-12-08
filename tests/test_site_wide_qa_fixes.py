"""Site-wide browser audit — regression tests for the defects fixed in it.

Each test reproduces a defect found by driving the running application in the
internal browser:

* SQ-01 an unpriced departure must answer with a message, not a 500,
* SQ-02 a quote request cannot ask for a return before departure,
* SQ-03 the post-payment message must describe the booking's real state,
* SQ-04 the operations dashboard counts open quote *requests*.
"""
from __future__ import annotations

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Booking
from apps.bookings.services import create_hotel_booking
from apps.core.enums import BookingStatus
from apps.payments.services import start_payment
from apps.pricing.models import PriceBook, PriceSegment
from apps.quotes.models import QuoteRequest
from apps.quotes.services import create_request

pytestmark = pytest.mark.django_db


# ---------------------------------------------------------------------------
# SQ-01 — a departure outside every active price book
# ---------------------------------------------------------------------------
def test_booking_outside_the_price_book_is_a_message_not_a_server_error(
    client, customer, package
):
    """A catalogue date the season's book does not cover must not 500."""
    book = PriceBook.objects.get(segment=PriceSegment.B2C)
    book.valid_to = timezone.localdate() + timedelta(days=5)
    book.save(update_fields=["valid_to"])
    departure = package.current_version.departures.first()

    client.force_login(customer)
    response = client.post(
        reverse("packages:book", args=[package.slug]),
        {"departure": departure.pk, "parties": "1"},
        follow=True,
    )

    assert response.status_code == 200
    assert Booking.objects.count() == 0
    body = response.content.decode()
    assert "cannot be priced online" in body
    # The customer is handed to the human path, with the package preselected.
    assert f"package={package.pk}" in body or "quotes/request" in body


# ---------------------------------------------------------------------------
# SQ-02 — an impossible quote window
# ---------------------------------------------------------------------------
def test_quote_request_rejects_a_return_before_the_travel_date(client, customer):
    client.force_login(customer)
    response = client.post(
        reverse("quotes:request"),
        {
            "contact_name": "QA Traveller",
            "contact_email": "qa.traveller@example.com",
            "travel_date": "2027-03-20",
            "return_date": "2027-03-10",
            "adults": "2",
            "children": "0",
            "currency": "BDT",
            "message": "Impossible window probe.",
        },
    )

    assert response.status_code == 200
    assert QuoteRequest.objects.count() == 0
    assert "cannot be before the travel date" in response.content.decode()


def test_quote_request_rejects_an_unparseable_date(client, customer):
    client.force_login(customer)
    response = client.post(
        reverse("quotes:request"),
        {
            "contact_name": "QA Traveller",
            "contact_email": "qa.traveller@example.com",
            "travel_date": "not-a-date",
            "adults": "2",
            "currency": "BDT",
        },
    )

    assert response.status_code == 200
    assert QuoteRequest.objects.count() == 0
    assert "valid travel and return dates" in response.content.decode()


def test_a_valid_quote_request_is_still_accepted(client, customer):
    client.force_login(customer)
    response = client.post(
        reverse("quotes:request"),
        {
            "contact_name": "QA Traveller",
            "contact_email": "qa.traveller@example.com",
            "travel_date": "2027-03-10",
            "return_date": "2027-03-15",
            "adults": "2",
            "children": "0",
            "currency": "BDT",
        },
        follow=True,
    )

    assert response.status_code == 200
    assert QuoteRequest.objects.count() == 1


# ---------------------------------------------------------------------------
# SQ-03 — the flash message must match the booking's state
# ---------------------------------------------------------------------------
def test_sandbox_payment_reports_the_confirmed_state(client, customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test", contact_email="traveller@test.local",
    )
    payment = start_payment(booking, actor=None)

    client.force_login(customer)
    response = client.post(
        reverse("payments:sandbox", args=[payment.reference]),
        {"result": "success"},
        follow=True,
    )

    booking.refresh_from_db()
    messages = [str(m) for m in response.context["messages"]]
    assert booking.status == BookingStatus.CONFIRMED
    assert any("is confirmed" in m for m in messages)
    assert not any("awaiting inventory" in m for m in messages)


# ---------------------------------------------------------------------------
# SQ-04 — the dashboard KPI
# ---------------------------------------------------------------------------
def test_staff_dashboard_counts_open_quote_requests(client, staff, customer, settings):
    create_request(
        data={"contact_name": "Open Request", "contact_email": "open@example.com"},
        customer=customer,
    )
    # The MFA gate is covered by its own tests; this one is about the counter.
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}

    client.force_login(staff)
    response = client.get(reverse("core:staff_dashboard"))

    assert response.status_code == 200
    assert response.context["open_quotes"] == 1
