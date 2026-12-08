"""C1 — a dated departure without published price coverage is enquiry-only.

A-06-16 / BR-PRC-36, BR-PRC-37, BR-PRC-39. Price coverage, instant-booking
eligibility and Request-a-Quote eligibility are independent: a departure with no
active book covering its travel date must not borrow the catalogue list price,
offer a Book CTA or claim an Offer in structured data.
"""
from __future__ import annotations

import json
import re
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Booking, PriceSnapshot
from apps.bookings.services import create_package_booking
from apps.packages.models import DepartureStatus, PackageDeparture

pytestmark = pytest.mark.django_db

User = get_user_model()

JSONLD_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)

UNPRICED_COPY = "This departure cannot be priced online yet."
ON_REQUEST_COPY = "This departure is available on request."
SOLD_OUT_COPY = "This departure is sold out."
UNPRICED_COPY_BN = "মূল্য এখনো অনলাইনে নির্ধারণ"


def _departure(package):
    return package.current_version.departures.first()


def _uncovered_departure(package):
    """A future departure outside every active price book (window ends +730d)."""
    travel_date = timezone.localdate() + timedelta(days=800)
    return PackageDeparture.objects.create(
        version=package.current_version,
        departure_date=travel_date,
        return_date=travel_date + timedelta(days=3),
        seat_capacity=10,
    )


def _detail_url(package, departure, *, lang=None):
    path = reverse("packages:detail", args=[package.slug])
    if lang:
        # reverse() returns the default-language prefix (/en/...).
        path = path.replace("/en/", f"/{lang}/", 1)
    return f"{path}?departure={departure.pk}"


def _jsonld(html):
    """Every JSON-LD payload on the page, parsed."""
    return [json.loads(match) for match in JSONLD_RE.findall(html)]


def _product_offers(html):
    offers = []
    for payload in _jsonld(html):
        items = payload if isinstance(payload, list) else [payload]
        for item in items:
            if isinstance(item, dict) and "offers" in item:
                offers.append(item["offers"])
    return offers


# ---------------------------------------------------------------------------
# Unpriced dated departure
# ---------------------------------------------------------------------------
def test_unpriced_departure_shows_no_price_and_no_book_cta(client, package, customer):
    uncovered = _uncovered_departure(package)
    response = client.get(_detail_url(package, uncovered))

    assert response.status_code == 200
    html = response.content.decode()
    assert response.context["priced"] is False
    assert response.context["coverage_missing"] is True
    assert response.context["price"] is None
    assert UNPRICED_COPY in html
    assert "Book now" not in html
    assert "Sign in to book" not in html
    assert 'name="parties"' not in html
    # The catalogue list price must not appear as a dated offer.
    assert "149000" not in html
    assert "Request this departure" in html


def test_unpriced_departure_emits_no_jsonld_offer(client, package):
    uncovered = _uncovered_departure(package)
    response = client.get(_detail_url(package, uncovered))

    assert response.status_code == 200
    assert _product_offers(response.content.decode()) == []


def test_unpriced_departure_keeps_the_departure_selector(client, package):
    uncovered = _uncovered_departure(package)
    response = client.get(_detail_url(package, uncovered))

    html = response.content.decode()
    assert 'id="departure"' in html
    assert str(_departure(package).pk) in html


def test_unpriced_page_does_not_touch_an_existing_booking(client, package, customer):
    priced = _departure(package)
    booking = create_package_booking(
        customer=customer, version=package.current_version, departure=priced,
        parties=1, adults=2, children=1, contact_name="Test Traveller",
        contact_email=customer.email,
    )
    total_before = booking.total_amount
    snapshot_total_before = booking.price_snapshot.total_amount
    snapshot_pk_before = booking.price_snapshot.pk
    bookings_before = Booking.objects.count()
    snapshots_before = PriceSnapshot.objects.count()

    uncovered = _uncovered_departure(package)
    response = client.get(_detail_url(package, uncovered))

    assert response.status_code == 200
    booking.refresh_from_db()
    assert booking.total_amount == total_before
    assert booking.price_snapshot.pk == snapshot_pk_before
    assert booking.price_snapshot.total_amount == snapshot_total_before
    assert Booking.objects.count() == bookings_before
    assert PriceSnapshot.objects.count() == snapshots_before


# ---------------------------------------------------------------------------
# Valid published coverage
# ---------------------------------------------------------------------------
def test_priced_departure_keeps_the_instant_booking_journey(client, package, customer):
    client.force_login(customer)
    response = client.get(_detail_url(package, _departure(package)))

    assert response.status_code == 200
    html = response.content.decode()
    assert response.context["priced"] is True
    assert response.context["coverage_missing"] is False
    assert response.context["price"]["unit_price"] == Decimal("149000.00")
    assert "Book now" in html
    assert 'name="parties"' in html
    assert UNPRICED_COPY not in html
    offers = _product_offers(html)
    assert len(offers) == 1
    assert offers[0]["price"] == "149000.00"
    assert offers[0]["availability"].endswith("InStock")


# ---------------------------------------------------------------------------
# ON_REQUEST stays enquiry-only
# ---------------------------------------------------------------------------
def test_on_request_departure_is_enquiry_only_even_when_priced(client, package, customer):
    departure = _departure(package)
    departure.status = DepartureStatus.ON_REQUEST
    departure.save(update_fields=["status", "updated_at"])
    client.force_login(customer)

    response = client.get(_detail_url(package, departure))

    html = response.content.decode()
    assert response.status_code == 200
    assert ON_REQUEST_COPY in html
    assert "Request this departure" in html
    assert "Book now" not in html
    assert 'name="parties"' not in html
    assert _product_offers(html) == []


# ---------------------------------------------------------------------------
# Sold out
# ---------------------------------------------------------------------------
def test_sold_out_departure_offers_no_booking_form(client, package, customer):
    departure = _departure(package)
    departure.seat_capacity = 2
    departure.booked_seats = 2
    departure.save(update_fields=["seat_capacity", "booked_seats", "updated_at"])
    client.force_login(customer)

    response = client.get(_detail_url(package, departure))

    html = response.content.decode()
    assert response.status_code == 200
    assert response.context["sold_out"] is True
    assert SOLD_OUT_COPY in html
    assert "Book now" not in html
    assert 'name="parties"' not in html
    assert _product_offers(html) == []


# ---------------------------------------------------------------------------
# Catalogue starting price is not a dated offer
# ---------------------------------------------------------------------------
def test_catalogue_list_keeps_the_starting_price(client, package):
    response = client.get(reverse("packages:list"))

    assert response.status_code == 200
    html = response.content.decode()
    assert "149000.00" in html
    assert "Price on request" not in html


# ---------------------------------------------------------------------------
# Bengali
# ---------------------------------------------------------------------------
def test_unpriced_message_is_translated_in_bengali(client, package):
    uncovered = _uncovered_departure(package)
    response = client.get(_detail_url(package, uncovered, lang="bn"))

    assert response.status_code == 200
    html = response.content.decode()
    assert UNPRICED_COPY_BN in html
    assert UNPRICED_COPY not in html
