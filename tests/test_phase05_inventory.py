"""Phase 0.5 capacity lifecycle in the shared inventory services."""
from __future__ import annotations

from datetime import time, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.bookings.models import Booking
from apps.bookings.services import cancel_booking
from apps.core.enums import BookingStatus, HoldStatus, ProductType, ReservationStatus
from apps.core.exceptions import InventoryHoldExpired
from apps.experiences.models import (
    Activity,
    ActivityAvailabilitySlot,
    ActivityProductKind,
    ActivitySellingMode,
)
from apps.inventory.models import CapacityReservation
from apps.inventory.services import (
    consume_hold,
    create_checkout_hold,
    expire_holds,
    promote_checkout_hold,
    release_booking_capacity,
    release_hold,
)

pytestmark = pytest.mark.django_db


def _activity(destination, name="Snorkeling"):
    return Activity.objects.create(
        name=name, destination=destination, product_kind=ActivityProductKind.ACTIVITY,
        selling_mode=ActivitySellingMode.DIRECT, price_per_person=Decimal("1000.00"),
    )


def _slot(activity, offset=0):
    return ActivityAvailabilitySlot.objects.create(
        activity=activity,
        slot_date=timezone.localdate() + timedelta(days=3 + offset),
        start_time=time(8, 0), end_time=time(10, 0), capacity=5,
    )


def _booking(customer, activity, *, status=BookingStatus.PENDING_PAYMENT):
    today = timezone.localdate() + timedelta(days=3)
    return Booking.objects.create(
        product_type=ProductType.ACTIVITY, status=status, customer=customer,
        contact_name="Test Traveller", contact_email="traveller@test.local",
        adults=2, departure_date=today, return_date=today, activity=activity,
        subtotal_amount=Decimal("1000.00"), total_amount=Decimal("1000.00"),
    )


def _reservation(customer, destination, *, status=ReservationStatus.ACTIVE, offset=0):
    activity = _activity(destination, name=f"Activity {offset}")
    slot = _slot(activity, offset)
    booking = _booking(customer, activity)
    hold = create_checkout_hold()
    promote_checkout_hold(hold, booking)
    reservation = CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.ACTIVITY,
        quantity=2, activity_slot=slot,
    )
    if status == ReservationStatus.CONSUMED:
        reservation.consume()
    return hold, booking, reservation


def test_release_hold_releases_capacity_rows(customer, destination):
    hold, _, reservation = _reservation(customer, destination)
    released = release_hold(hold, reason="test")
    reservation.refresh_from_db()
    hold.refresh_from_db()
    assert released == 1
    assert reservation.status == ReservationStatus.RELEASED
    assert reservation.active_marker is None
    assert hold.status == HoldStatus.RELEASED
    assert release_hold(hold) == 0


def test_consume_hold_consumes_capacity_rows(customer, destination):
    hold, _, reservation = _reservation(customer, destination)
    consume_hold(hold)
    reservation.refresh_from_db()
    hold.refresh_from_db()
    assert reservation.status == ReservationStatus.CONSUMED
    assert reservation.active_marker == 1
    assert hold.status == HoldStatus.CONSUMED
    # Idempotent second call.
    consume_hold(hold)
    reservation.refresh_from_db()
    assert reservation.status == ReservationStatus.CONSUMED


def test_consume_hold_refuses_capacity_only_hold_with_released_rows(customer, destination):
    hold, _, _ = _reservation(customer, destination)
    release_hold(hold, reason="test")
    with pytest.raises(InventoryHoldExpired):
        consume_hold(hold)


def test_consume_hold_still_allows_empty_hold():
    hold = create_checkout_hold()
    consume_hold(hold)
    hold.refresh_from_db()
    assert hold.status == HoldStatus.CONSUMED


def test_expire_holds_releases_capacity_rows(customer, destination):
    hold, booking, reservation = _reservation(customer, destination)
    hold.expires_at = timezone.now() - timedelta(minutes=1)
    hold.save(update_fields=["expires_at"])
    assert expire_holds() >= 1
    reservation.refresh_from_db()
    hold.refresh_from_db()
    booking.refresh_from_db()
    assert reservation.status == ReservationStatus.RELEASED
    assert reservation.active_marker is None
    assert hold.status == HoldStatus.EXPIRED
    assert booking.status == BookingStatus.EXPIRED


def test_release_booking_capacity_releases_all_committed_rows(customer, destination):
    activity = _activity(destination)
    slot_one = _slot(activity)
    slot_two = _slot(activity, offset=1)
    booking = _booking(customer, activity)
    hold = create_checkout_hold()
    promote_checkout_hold(hold, booking)
    active = CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.ACTIVITY,
        activity_slot=slot_one,
    )
    consumed = CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.ACTIVITY,
        activity_slot=slot_two,
    )
    consumed.consume()
    released = release_booking_capacity(booking, reason="test")
    active.refresh_from_db()
    consumed.refresh_from_db()
    assert released == 2
    assert active.status == ReservationStatus.RELEASED and active.active_marker is None
    assert consumed.status == ReservationStatus.RELEASED and consumed.active_marker is None
    assert release_booking_capacity(booking) == 0


def test_cancel_booking_releases_capacity(customer, destination):
    hold, booking, reservation = _reservation(customer, destination)
    cancel_booking(booking, actor=customer, reason="Customer request")
    reservation.refresh_from_db()
    hold.refresh_from_db()
    booking.refresh_from_db()
    assert reservation.status == ReservationStatus.RELEASED
    assert reservation.active_marker is None
    assert hold.status == HoldStatus.RELEASED
    assert booking.status == BookingStatus.CANCELLED
