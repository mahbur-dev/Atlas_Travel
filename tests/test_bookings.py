"""Booking lifecycle: pricing, holds, confirmation, cancellation, quotes."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.bookings.models import Booking
from apps.bookings.services import (
    cancel_booking,
    confirm_booking,
    create_hotel_booking,
    create_package_booking,
    create_quote_booking,
)
from apps.core.enums import BookingStatus, HoldStatus, PaymentStatus, RefundStatus
from apps.core.exceptions import InsufficientInventory
from apps.inventory.models import RoomReservation
from apps.inventory.services import sellable_rooms
from apps.packages.models import PackageVersion
from apps.payments.services import create_refund
from apps.quotes.models import QuoteRequest
from apps.quotes.services import accept_quote, create_quote

pytestmark = pytest.mark.django_db


def _hotel_booking(customer, room_type, stay_dates, **kwargs):
    check_in, check_out = stay_dates
    defaults = dict(
        customer=customer, room_type=room_type, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test Traveller",
        contact_email="traveller@test.local",
    )
    defaults.update(kwargs)
    return create_hotel_booking(**defaults)


# ---------------------------------------------------------------------------
# Standalone hotel bookings
# ---------------------------------------------------------------------------
def test_hotel_booking_prices_from_stored_rates(customer, inventory, stay_dates):
    booking = _hotel_booking(customer, inventory, stay_dates)
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert booking.subtotal_amount == Decimal("38000.00")   # 9,500 × 4 nights
    assert booking.tax_amount == Decimal("1900.00")         # 5%
    assert booking.service_fee_amount == Decimal("500.00")
    assert booking.total_amount == Decimal("40400.00")
    assert booking.currency == "BDT"
    assert booking.expires_at is not None


def test_hotel_booking_reserves_every_night(customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    booking = _hotel_booking(customer, inventory, stay_dates)
    reservations = RoomReservation.objects.filter(
        booking_room__booking=booking, status="ACTIVE"
    )
    assert reservations.count() == 4
    assert {r.stay_date for r in reservations} == {
        check_in + timedelta(days=i) for i in range(4)
    }
    assert sellable_rooms(inventory.pk, check_in) == 9
    assert booking.holds.filter(status=HoldStatus.ACTIVE).exists()


def test_hotel_booking_records_an_immutable_price_snapshot(customer, inventory, stay_dates):
    booking = _hotel_booking(customer, inventory, stay_dates)
    snapshot = booking.price_snapshot
    assert snapshot.total_amount == booking.total_amount
    assert snapshot.product_type == "HOTEL"
    assert snapshot.inputs_hash
    with pytest.raises(ValueError):
        snapshot.base_amount = Decimal("1.00")
        snapshot.save()


def test_hotel_booking_rejects_invalid_dates(customer, inventory):
    today = timezone.localdate()
    with pytest.raises(ValidationError):
        _hotel_booking(customer, inventory, (today, today))


def test_hotel_booking_refuses_more_rooms_than_stock(customer, inventory, stay_dates):
    with pytest.raises(InsufficientInventory):
        _hotel_booking(customer, inventory, stay_dates, rooms=99)


def test_coupon_reduces_the_total(customer, inventory, stay_dates, coupon):
    booking = _hotel_booking(customer, inventory, stay_dates, coupon_code="TEN")
    assert booking.discount_amount == Decimal("3800.00")
    assert booking.total_amount == Decimal("36600.00")
    assert booking.coupon_code == "TEN"


def test_unknown_coupon_is_rejected(customer, inventory, stay_dates):
    with pytest.raises(ValidationError):
        _hotel_booking(customer, inventory, stay_dates, coupon_code="NOPE")


def test_idempotency_key_returns_the_same_booking(customer, inventory, stay_dates):
    first = _hotel_booking(customer, inventory, stay_dates, idempotency_key="abc123")
    second = _hotel_booking(customer, inventory, stay_dates, idempotency_key="abc123")
    assert first.pk == second.pk
    assert Booking.objects.count() == 1


def test_confirming_consumes_the_hold_and_issues_an_invoice(customer, inventory, stay_dates):
    booking = _hotel_booking(customer, inventory, stay_dates)
    booking.amount_paid = booking.total_amount
    booking.save(update_fields=["amount_paid"])

    confirmed = confirm_booking(booking)
    confirmed.refresh_from_db()
    hold = confirmed.holds.first()

    assert confirmed.status == BookingStatus.CONFIRMED
    assert confirmed.payment_status == PaymentStatus.SUCCEEDED
    assert hold.status == HoldStatus.CONSUMED
    assert confirmed.documents.filter(document_type="INVOICE").count() == 1
    assert confirmed.amount_paid == confirmed.total_amount


def test_confirming_twice_is_idempotent(customer, inventory, stay_dates):
    booking = _hotel_booking(customer, inventory, stay_dates)
    booking.amount_paid = booking.total_amount
    booking.save(update_fields=["amount_paid"])
    confirm_booking(booking)
    confirm_booking(booking)
    assert booking.documents.filter(document_type="INVOICE").count() == 1


# ---------------------------------------------------------------------------
# Package bookings
# ---------------------------------------------------------------------------
def test_package_booking_prices_the_party(customer, package):
    version = package.current_version
    departure = version.departures.first()
    booking = create_package_booking(
        customer=customer, version=version, departure=departure, parties=1,
        adults=2, children=1, contact_name="Test", contact_email="traveller@test.local",
    )
    # 149,000 + 5% tax + 500 fee
    assert booking.subtotal_amount == Decimal("149000.00")
    assert booking.tax_amount == Decimal("7450.00")
    assert booking.total_amount == Decimal("156950.00")
    assert booking.is_package and not booking.is_custom


def test_package_booking_reserves_the_hotel_component(customer, package, inventory):
    version = package.current_version
    departure = version.departures.first()
    departure.seat_capacity = 40
    departure.save(update_fields=["seat_capacity"])
    start = departure.departure_date
    create_package_booking(
        customer=customer, version=version, departure=departure, parties=2,
        adults=4, children=2, contact_name="Test", contact_email="traveller@test.local",
    )
    # component covers days 1–3 → nights of day 1 and 2, two rooms (2 parties × 1)
    reservations = RoomReservation.objects.filter(booking_room__booking__isnull=False)
    assert reservations.count() == 2
    assert all(r.rooms == 2 for r in reservations)
    assert {r.stay_date for r in reservations} == {start, start + timedelta(days=1)}


def test_package_booking_holds_departure_seats(customer, package):
    version = package.current_version
    departure = version.departures.first()
    create_package_booking(
        customer=customer, version=version, departure=departure, parties=1,
        adults=2, children=1, contact_name="Test", contact_email="traveller@test.local",
    )
    departure.refresh_from_db()
    assert departure.held_seats == 3


def test_package_booking_refuses_when_seats_are_gone(customer, package):
    version = package.current_version
    departure = version.departures.first()
    departure.seat_capacity = departure.held_seats = departure.booked_seats + 2
    departure.save(update_fields=["seat_capacity", "held_seats", "booked_seats"])
    with pytest.raises(InsufficientInventory):
        create_package_booking(
            customer=customer, version=version, departure=departure, parties=1,
            adults=2, children=1, contact_name="Test",
            contact_email="traveller@test.local",
        )


def test_package_booking_uses_the_published_version_only(customer, package):
    draft = PackageVersion.objects.create(package=package, version_number=2, status="DRAFT",
                                          party_adults=2, duration_days=4)
    departure = draft.departures.first()
    assert departure is None
    assert package.published_version.version_number == 1


# ---------------------------------------------------------------------------
# Cancellation
# ---------------------------------------------------------------------------
def test_cancellation_releases_inventory_and_documents_the_refund(customer, inventory,
                                                                  stay_dates):
    from apps.payments.gateways import get_gateway
    from apps.payments.services import handle_webhook, sandbox_payload, start_payment

    booking = _hotel_booking(customer, inventory, stay_dates)
    payment = start_payment(booking, actor=customer)
    payload = sandbox_payload(payment, success=True)
    handle_webhook(payload=payload, signature=get_gateway().sign(payload))
    booking.refresh_from_db()
    assert booking.status == BookingStatus.CONFIRMED
    check_in, _ = stay_dates
    assert sellable_rooms(inventory.pk, check_in) == 9

    request = cancel_booking(booking, actor=customer, reason="Plans changed")
    booking.refresh_from_db()

    assert request.status == "APPROVED"
    assert booking.status == BookingStatus.CANCELLED
    assert sellable_rooms(inventory.pk, check_in) == 10
    assert booking.refunds.exists()
    refund = booking.refunds.first()
    assert refund.amount == request.refund_amount
    assert refund.status == RefundStatus.PENDING
    assert booking.documents.filter(document_type="CREDIT_NOTE").exists()
    assert booking.status_history.filter(to_status=BookingStatus.CANCELLED).exists()


def test_cancelling_twice_is_refused(customer, inventory, stay_dates):
    booking = _hotel_booking(customer, inventory, stay_dates)
    cancel_booking(booking, actor=customer, reason="First")
    booking.refresh_from_db()
    with pytest.raises(ValidationError):
        cancel_booking(booking, actor=customer, reason="Second")


# ---------------------------------------------------------------------------
# Custom quotes
# ---------------------------------------------------------------------------
def test_quote_becomes_a_custom_booking(customer, destination):
    request = QuoteRequest.objects.create(
        customer=customer, contact_name="Test", contact_email="traveller@test.local",
        destination=destination, adults=2, children=1, currency="BDT",
        travel_date=timezone.localdate() + timedelta(days=45),
    )
    quote = create_quote(
        request=request, actor=customer, tax_pct=Decimal("5.00"),
        items=[{"description": "Beach house, 4 nights", "quantity": 1,
                "unit_price": Decimal("64000.00")}],
        itinerary={"days": [{"day": 1, "title": "Arrival"}]},
    )
    accept_quote(quote, actor=customer)

    booking = create_quote_booking(quote=quote, customer=customer,
                                   contact_name="Test",
                                   contact_email="traveller@test.local")
    assert booking.is_custom is True
    assert booking.package_version_id is None
    assert booking.quote_id == quote.pk
    assert booking.total_amount == quote.total_amount
    snapshot = booking.custom_snapshot
    assert snapshot.pricing_snapshot["total"] == str(quote.total_amount)
    assert snapshot.itinerary_snapshot["days"][0]["title"] == "Arrival"
    quote.refresh_from_db()
    assert quote.status == "CONVERTED"


def test_custom_booking_constraint_rejects_a_version(customer, destination, package):
    request = QuoteRequest.objects.create(
        customer=customer, contact_name="Test", contact_email="traveller@test.local",
        adults=1, currency="BDT",
    )
    quote = create_quote(request=request, items=[{"description": "Line", "unit_price": 100}])
    booking = Booking(quote=quote, is_custom=True, contact_name="X",
                      contact_email="x@example.com", adults=1,
                      package_version=package.current_version, product_type="PACKAGE")
    with pytest.raises(Exception):
        booking.save()


def test_refund_cannot_exceed_the_applied_amount(customer, inventory, stay_dates):
    booking = _hotel_booking(customer, inventory, stay_dates)
    assert create_refund(booking, Decimal("100.00"), reason="GOODWILL") is None
