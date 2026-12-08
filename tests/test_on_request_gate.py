"""PRE-2A-01 — an ON_REQUEST departure is enquiry-only.

OD-01: ``ON_REQUEST`` is never instant-bookable; the rejection is one central
service guard returning ``409 DEPARTURE_ON_REQUEST`` with the enquiry URL, and
``is_bookable`` means *instantly* bookable.
OD-02: existing bookings are preserved and never mutated.
OD-06: payment cannot start on a pending ``ON_REQUEST`` booking.
"""
from __future__ import annotations

import uuid

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.agencies.models import Agency, AgencyMembership, AgencyStatus
from apps.bookings.models import Booking, BookingRoom
from apps.bookings.services import create_hotel_booking, create_package_booking
from apps.core.enums import BookingStatus, PaymentStatus
from apps.core.exceptions import DepartureOnRequest
from apps.inventory.models import HoldStatus, InventoryHold, RoomReservation
from apps.packages.api_serializers import DepartureSerializer
from apps.packages.models import DepartureStatus
from apps.packages.services import price_party
from apps.payments.models import Payment
from apps.payments.services import start_payment
from apps.pricing.api_utils import price_input_hash

pytestmark = pytest.mark.django_db

User = get_user_model()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _departure(package):
    return package.current_version.departures.first()


def _make_on_request(package):
    """The catalogue state PRE-2A-01 is about: published, seats left, on request."""
    departure = _departure(package)
    departure.status = DepartureStatus.ON_REQUEST
    departure.save(update_fields=["status", "updated_at"])
    return departure


def _book(customer, package, departure, *, agency=None, **kwargs):
    return create_package_booking(
        customer=customer, version=package.current_version, departure=departure,
        parties=1, adults=2, children=1, contact_name="Test Traveller",
        contact_email=customer.email, agency=agency, **kwargs,
    )


def _snapshot(departure):
    return {
        "bookings": Booking.objects.count(),
        "rooms": BookingRoom.objects.count(),
        "reservations": RoomReservation.objects.count(),
        "holds": InventoryHold.objects.count(),
        "held_seats": departure.held_seats,
        "payments": Payment.objects.count(),
    }


def _api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def _quote_body(package, departure):
    """A valid create-booking body, priced server-side (the price API refuses)."""
    price = price_party(package.current_version, departure=departure, parties=1,
                        adults=2, children=1)
    return {
        "package_slug": package.slug,
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
        "contact_name": "Test Traveller", "contact_email": "traveller@test.local",
        "contact_phone": "+8801700000000",
        "input_hash": price_input_hash(
            kind="package", slug=package.slug,
            departure_date=departure.departure_date.isoformat(),
            adults=2, children=1, parties=1, coupon="",
            currency=price["currency"].upper(),
        ),
    }


# ---------------------------------------------------------------------------
# A. Central booking-service guard
# ---------------------------------------------------------------------------
def test_service_refuses_on_request_before_any_side_effect(customer, package, fx_rate):
    departure = _make_on_request(package)
    before = _snapshot(departure)

    with pytest.raises(DepartureOnRequest) as error:
        _book(customer, package, departure)

    assert error.value.code == "DEPARTURE_ON_REQUEST"
    assert error.value.status_code == 409
    departure.refresh_from_db()
    assert _snapshot(departure) == before


def test_service_still_books_a_scheduled_departure(customer, package, fx_rate):
    departure = _departure(package)
    booking = _book(customer, package, departure)
    departure.refresh_from_db()
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert departure.held_seats == 3


def test_on_request_holds_no_seats_and_reserves_no_rooms(customer, package, fx_rate):
    departure = _make_on_request(package)
    with pytest.raises(DepartureOnRequest):
        _book(customer, package, departure)
    departure.refresh_from_db()
    assert departure.held_seats == 0
    assert not RoomReservation.objects.filter(status="ACTIVE").exists()
    assert not InventoryHold.objects.filter(status=HoldStatus.ACTIVE).exists()


def test_quote_conversion_is_untouched(customer, package, fx_rate):
    """`create_quote_booking` never goes through the instant guard."""
    import inspect

    from apps.bookings.services import create_quote_booking

    source = inspect.getsource(create_quote_booking)
    assert "DepartureOnRequest" not in source


# ---------------------------------------------------------------------------
# B. Bookability semantics
# ---------------------------------------------------------------------------
def test_is_bookable_means_instantly_bookable(package):
    departure = _departure(package)
    assert departure.is_bookable is True

    departure.status = DepartureStatus.ON_REQUEST
    departure.save(update_fields=["status", "updated_at"])
    assert departure.is_bookable is False


def test_sold_out_scheduled_departure_is_not_bookable(package):
    departure = _departure(package)
    departure.booked_seats = departure.seat_capacity
    departure.save(update_fields=["booked_seats", "updated_at"])
    assert departure.is_bookable is False


def test_public_departure_serializer_reports_not_bookable(package):
    departure = _make_on_request(package)
    assert DepartureSerializer(departure).data["is_bookable"] is False
    assert DepartureSerializer(departure).data["status"] == DepartureStatus.ON_REQUEST


def test_package_detail_api_reports_not_bookable(package):
    _make_on_request(package)
    response = APIClient().get(f"/api/v1/packages/{package.slug}/")
    assert response.status_code == 200, response.content
    rows = {row["status"]: row for row in response.data["data"]["upcoming_departures"]}
    assert rows[DepartureStatus.ON_REQUEST]["is_bookable"] is False


def test_availability_api_never_labels_on_request_instant_bookable(package):
    _make_on_request(package)
    response = APIClient().get(f"/api/v1/packages/{package.slug}/availability/")
    assert response.status_code == 200, response.content
    rows = response.data["data"]["departures"]
    assert len(rows) == 1
    assert rows[0]["status"] == DepartureStatus.ON_REQUEST
    assert rows[0]["seats_available"] >= 0
    # No instant-bookability claim is published for an enquiry-only departure.
    assert rows[0].get("is_bookable") is not True


# ---------------------------------------------------------------------------
# C. Customer-facing CTA and JSON-LD
# ---------------------------------------------------------------------------
def test_detail_page_shows_enquiry_cta_not_the_instant_form(client, package):
    departure = _make_on_request(package)
    response = client.get(
        reverse("packages:detail", args=[package.slug]) + f"?departure={departure.pk}"
    )
    assert response.status_code == 200
    html = response.content.decode()
    quote_url = f"{reverse('quotes:request')}?package={package.pk}"
    assert quote_url in html
    assert reverse("packages:book", args=[package.slug]) not in html
    assert "Book now" not in html
    assert "InStock" not in html


def test_detail_page_keeps_the_instant_form_for_a_scheduled_departure(client, package):
    departure = _departure(package)
    response = client.get(
        reverse("packages:detail", args=[package.slug]) + f"?departure={departure.pk}"
    )
    html = response.content.decode()
    assert reverse("packages:book", args=[package.slug]) in html
    assert "https://schema.org/InStock" in html


def test_web_booking_post_redirects_to_the_enquiry(client, customer, package, fx_rate):
    departure = _make_on_request(package)
    client.force_login(customer)
    response = client.post(reverse("packages:book", args=[package.slug]), {
        "departure": departure.pk, "parties": 1, "adults": 2, "children": 1,
        "contact_name": "Test Traveller", "contact_email": customer.email,
        "idempotency_key": uuid.uuid4().hex,
    })
    assert response.status_code == 302
    assert response["Location"] == f"{reverse('quotes:request')}?package={package.pk}"
    assert Booking.objects.count() == 0


# ---------------------------------------------------------------------------
# D. Customer and agency APIs
# ---------------------------------------------------------------------------
def test_customer_api_rejects_with_409_and_the_enquiry_url(customer, package, fx_rate):
    departure = _make_on_request(package)
    response = _api(customer).post(
        "/api/v1/bookings/", _quote_body(package, departure), format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
    )
    assert response.status_code == 409, response.content
    error = response.data["error"]
    assert error["code"] == "DEPARTURE_ON_REQUEST"
    assert error["quote_request_url"] == f"{reverse('quotes:request')}?package={package.pk}"
    assert "traceback" not in str(response.content).lower()
    assert Booking.objects.count() == 0


def test_agency_api_rejects_with_409_and_locks_no_credit(package, fx_rate, country,
                                                         b2b_price_book):
    agency = Agency.objects.create(
        name="Gate Partners", slug="gate-partners", code="GTP",
        status=AgencyStatus.ACTIVE, tier="GOLD", billing_mode="RESELLER",
        currency="BDT", contact_name="Agency", contact_email="gate@test.local",
        country=country, credit_limit=100000,
    )
    user = User.objects.create_user(
        email="gate-owner@test.local", password="TestPass!2026",
        first_name="Gate", role="AGENCY_OWNER", email_verified_at=timezone.now(),
    )
    AgencyMembership.objects.create(agency=agency, user=user,
                                    role="AGENCY_OWNER", is_active=True)
    departure = _make_on_request(package)

    response = _api(user).post(
        "/api/v1/partner/bookings/", _quote_body(package, departure), format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
    )
    assert response.status_code == 409, response.content
    assert response.data["error"]["code"] == "DEPARTURE_ON_REQUEST"
    assert response.data["error"]["quote_request_url"].endswith(f"?package={package.pk}")
    assert Booking.objects.count() == 0
    assert agency.credit_entries.count() == 0


# ---------------------------------------------------------------------------
# E. Package price API
# ---------------------------------------------------------------------------
def test_price_api_refuses_on_request(package):
    departure = _make_on_request(package)
    response = APIClient().post(f"/api/v1/packages/{package.slug}/price/", {
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
    }, format="json")
    assert response.status_code == 409, response.content
    error = response.data["error"]
    assert error["code"] == "DEPARTURE_ON_REQUEST"
    assert error["quote_request_url"] == f"{reverse('quotes:request')}?package={package.pk}"
    assert "input_hash" not in str(response.data)


def test_price_api_still_prices_a_scheduled_departure(package):
    departure = _departure(package)
    response = APIClient().post(f"/api/v1/packages/{package.slug}/price/", {
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
    }, format="json")
    assert response.status_code == 200, response.content
    assert response.data["data"]["input_hash"].startswith("sha256:")


# ---------------------------------------------------------------------------
# F. Payment guard (OD-06)
# ---------------------------------------------------------------------------
def _legacy_on_request_booking(customer, package, fx_rate):
    """A booking created legitimately, whose departure later became on-request."""
    departure = _departure(package)
    booking = _book(customer, package, departure)
    departure.status = DepartureStatus.ON_REQUEST
    departure.save(update_fields=["status", "updated_at"])
    return booking, departure


def test_pending_on_request_booking_cannot_start_payment(customer, package, fx_rate):
    booking, _ = _legacy_on_request_booking(customer, package, fx_rate)
    with pytest.raises(DepartureOnRequest) as error:
        start_payment(booking, actor=customer)
    assert error.value.code == "DEPARTURE_ON_REQUEST"
    assert not Payment.objects.filter(booking=booking).exists()


def test_web_payment_start_is_refused(client, customer, package, fx_rate):
    booking, _ = _legacy_on_request_booking(customer, package, fx_rate)
    client.force_login(customer)
    response = client.post(reverse("bookings:pay", args=[booking.reference]),
                           {"idempotency_key": uuid.uuid4().hex})
    assert response.status_code == 302
    assert response["Location"] == reverse("bookings:detail", args=[booking.reference])
    assert not Payment.objects.filter(booking=booking).exists()


def test_api_payment_start_is_refused(customer, package, fx_rate):
    booking, _ = _legacy_on_request_booking(customer, package, fx_rate)
    response = _api(customer).post(
        f"/api/v1/bookings/{booking.reference}/payments/", {}, format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
    )
    assert response.status_code == 409, response.content
    assert response.data["error"]["code"] == "DEPARTURE_ON_REQUEST"
    assert response.data["error"]["quote_request_url"].endswith(f"?package={package.pk}")
    assert not Payment.objects.filter(booking=booking).exists()


def test_scheduled_booking_remains_payable(customer, package, fx_rate):
    booking = _book(customer, package, _departure(package))
    payment = start_payment(booking, actor=customer)
    assert payment.booking_id == booking.pk


def test_standalone_hotel_booking_remains_payable(customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in,
        check_out=check_out, rooms=1, adults=2, contact_name="Test Traveller",
        contact_email=customer.email,
    )
    payment = start_payment(booking, actor=customer)
    assert payment.booking_id == booking.pk


# ---------------------------------------------------------------------------
# G. Existing data preservation (OD-02)
# ---------------------------------------------------------------------------
def test_paid_on_request_booking_is_not_modified(customer, package, fx_rate):
    booking, departure = _legacy_on_request_booking(customer, package, fx_rate)
    booking.status = BookingStatus.CONFIRMED
    booking.payment_status = PaymentStatus.SUCCEEDED
    booking.save(update_fields=["status", "payment_status", "updated_at"])
    before = Booking.objects.values().get(pk=booking.pk)
    payments_before = Payment.objects.count()

    with pytest.raises(DepartureOnRequest):
        _book(customer, package, departure)

    # Neither the instant guard nor anything else rewrites the existing row.
    assert Booking.objects.values().get(pk=booking.pk) == before
    assert Payment.objects.count() == payments_before


def test_pending_on_request_booking_survives_the_guards(customer, package, fx_rate):
    booking, _ = _legacy_on_request_booking(customer, package, fx_rate)
    before = Booking.objects.values().get(pk=booking.pk)

    with pytest.raises(DepartureOnRequest):
        start_payment(booking, actor=customer)
    with pytest.raises(DepartureOnRequest):
        _book(customer, package, booking.departure)

    booking.refresh_from_db()
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert Booking.objects.values().get(pk=booking.pk) == before
