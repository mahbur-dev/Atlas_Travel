"""Commerce API bookings: idempotency, ownership, credit and the state machine."""
from __future__ import annotations

import uuid

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.agencies.models import AgencyMembership
from apps.bookings.models import Booking
from apps.core.enums import BookingStatus

pytestmark = pytest.mark.django_db


def _price(client, package):
    departure = package.current_version.departures.first()
    response = client.post("/api/v1/packages/test-package/price/", {
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
    }, format="json")
    assert response.status_code == 200, response.content
    return departure, response.data["data"]


def _create(client, package, *, key=None):
    departure, quote = _price(client, package)
    body = {
        "package_slug": "test-package",
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
        "contact_name": "Test Traveller", "contact_email": "traveller@test.local",
        "contact_phone": "+8801700000000",
        "input_hash": quote["input_hash"],
        "travellers": [{"traveler_type": "ADULT", "first_name": "Test",
                        "last_name": "Traveller", "passport_number": "AB1234567"}],
    }
    key = key or str(uuid.uuid4())
    response = client.post("/api/v1/bookings/", body, format="json",
                            HTTP_IDEMPOTENCY_KEY=key)
    return body, key, response


def _client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_package_booking_is_created_once_and_passports_are_masked(db, customer,
                                                                   package, fx_rate):
    client = _client(customer)
    body, key, response = _create(client, package, key=str(uuid.uuid4()))
    assert response.status_code == 201, response.content
    reference = response.data["data"]["reference"]
    assert Booking.objects.filter(reference=reference).count() == 1
    assert response.data["data"]["total_amount"] == "156950.00"
    assert response.data["data"]["travelers"][0]["passport_number"] == "*" * 5 + "4567"
    assert "AB1234567" not in str(response.content)

    replay = client.post("/api/v1/bookings/", body, format="json",
                          HTTP_IDEMPOTENCY_KEY=key)
    assert replay.status_code == 201
    assert replay["Idempotent-Replay"] == "true"
    assert replay.data["data"]["reference"] == reference
    assert Booking.objects.filter(idempotency_key=key).count() == 1


def test_same_key_with_a_different_payload_is_refused(db, customer, package, fx_rate):
    client = _client(customer)
    body, key, response = _create(client, package)
    assert response.status_code == 201
    changed = {**body, "contact_name": "Someone Else"}
    conflict = client.post("/api/v1/bookings/", changed, format="json",
                            HTTP_IDEMPOTENCY_KEY=key)
    assert conflict.status_code == 400
    assert conflict.data["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_missing_idempotency_key_is_refused(db, customer, package, fx_rate):
    client = _client(customer)
    departure, quote = _price(client, package)
    response = client.post("/api/v1/bookings/", {
        "package_slug": "test-package",
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
        "contact_name": "Test", "contact_email": customer.email,
        "input_hash": quote["input_hash"],
    }, format="json")
    assert response.status_code == 400
    assert response.data["error"]["code"] == "VALIDATION_ERROR"
    assert "Idempotency-Key" in response.data["error"]["fields"]


def test_stale_input_hash_returns_price_changed(db, customer, package, fx_rate):
    client = _client(customer)
    body, key, response = _create(client, package)
    body["input_hash"] = "sha256:" + "0" * 64
    stale = client.post("/api/v1/bookings/", body, format="json",
                         HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert stale.status_code == 400
    assert stale.data["error"]["code"] == "PRICE_CHANGED"


def test_booking_detail_hides_another_customers_booking(db, customer, package):
    client = _client(customer)
    _, _, response = _create(client, package)
    reference = response.data["data"]["reference"]

    from django.contrib.auth import get_user_model

    other = get_user_model().objects.create_user(
        email="other@test.local", password="TestPass!2026", first_name="Other",
        email_verified_at=timezone.now())
    stranger = _client(other)
    assert stranger.get(f"/api/v1/bookings/{reference}/").status_code == 404
    assert stranger.get(f"/api/v1/bookings/{reference}/status/").status_code == 404
    assert stranger.post(f"/api/v1/bookings/{reference}/cancel/",
                          {"reason": "I want to"}, format="json").status_code == 404


def test_customer_cannot_apply_a_staff_transition(db, customer, package, fx_rate):
    client = _client(customer)
    _, _, response = _create(client, package)
    reference = response.data["data"]["reference"]
    transition = client.post(f"/api/v1/bookings/{reference}/transitions/",
                              {"to_status": "CONFIRMED"}, format="json")
    assert transition.status_code == 403
    assert transition.data["error"]["code"] == "FORBIDDEN"


def test_staff_transition_obeys_the_matrix(db, staff, customer, package, fx_rate):
    client = _client(customer)
    _, _, response = _create(client, package)
    reference = response.data["data"]["reference"]
    booking = Booking.objects.get(reference=reference)
    assert booking.status == BookingStatus.PENDING_PAYMENT

    staff_client = _client(staff)
    illegal = staff_client.post(f"/api/v1/bookings/{reference}/transitions/",
                                 {"to_status": "CHECKED_IN"}, format="json")
    assert illegal.status_code == 409
    assert illegal.data["error"]["code"] == "INVALID_TRANSITION"

    cancelled = staff_client.post(f"/api/v1/bookings/{reference}/transitions/",
                                   {"to_status": "CANCELLED",
                                    "reason": "Operator cancelled"}, format="json")
    assert cancelled.status_code == 200, cancelled.content
    assert cancelled.data["data"]["status"] == "CANCELLED"


def test_hotel_booking_creates_room_lines_and_never_a_package_version(
    db, customer, hotel, room_type, inventory, stay_dates
):
    start, end = stay_dates
    client = _client(customer)
    price = client.post("/api/v1/hotels/test-resort/price/", {
        "room_type_id": str(room_type.public_id),
        "check_in": start.isoformat(), "check_out": end.isoformat(),
        "rooms": 1, "adults": 2, "children": 1,
    }, format="json")
    assert price.status_code == 200, price.content
    body = {
        "hotel_slug": "test-resort", "room_type_id": str(room_type.public_id),
        "check_in": start.isoformat(), "check_out": end.isoformat(),
        "rooms": 1, "adults": 2, "children": 1,
        "contact_name": "Hotel Guest", "contact_email": customer.email,
        "input_hash": price.data["data"]["input_hash"],
    }
    response = client.post("/api/v1/hotel-bookings/", body, format="json",
                            HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert response.status_code == 201, response.content
    row = response.data["data"]
    assert row["product_type"] == "HOTEL"
    assert row["package"] is None
    assert row["hotel"]["slug"] == "test-resort"
    assert len(row["rooms"]) == 1
    booking = Booking.objects.get(reference=row["reference"])
    assert booking.package_version_id is None
    assert booking.rooms.count() == 1

    # The hotel-booking collection is scoped to its owner.
    listing = client.get("/api/v1/hotel-bookings/")
    assert listing.status_code == 200
    assert [item["reference"] for item in listing.data["data"]] == [row["reference"]]

    from django.contrib.auth import get_user_model

    other = get_user_model().objects.create_user(
        email="hotel-other@test.local", password="TestPass!2026", first_name="Other",
        email_verified_at=timezone.now())
    assert _client(other).get("/api/v1/hotel-bookings/").data["data"] == []


def test_agency_booking_over_the_credit_limit_is_refused(db, agency, package, fx_rate,
                                                           b2b_price_book):
    from django.contrib.auth import get_user_model

    agency.credit_limit = 1000
    agency.save(update_fields=["credit_limit"])
    member = get_user_model().objects.create_user(
        email="agency-owner@test.local", password="TestPass!2026",
        first_name="Owner", role="AGENCY_OWNER", email_verified_at=timezone.now())
    AgencyMembership.objects.create(agency=agency, user=member, role="AGENCY_OWNER")

    client = _client(member)
    departure, quote = _price(client, package)
    response = client.post("/api/v1/bookings/", {
        "package_slug": "test-package",
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
        "contact_name": "Owner", "contact_email": member.email,
        "input_hash": quote["input_hash"],
    }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert response.status_code == 409, response.content
    assert response.data["error"]["code"] == "CREDIT_LIMIT_EXCEEDED"
    assert not Booking.objects.filter(customer=member).exists()
