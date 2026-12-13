"""Inventory engine: availability arithmetic, holds, allotments, concurrency."""
from __future__ import annotations

import threading
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import close_old_connections, connection
from django.db.models import Sum
from django.utils import timezone

from apps.bookings.models import Booking, BookingRoom
from apps.bookings.services import create_hotel_booking
from apps.core.enums import (
    BookingStatus,
    HoldKind,
    HoldStatus,
    ReservationSource,
    ReservationStatus,
)
from apps.core.exceptions import InsufficientInventory, InventoryHoldExpired
from apps.inventory.models import (
    AllotmentOwner,
    AllotmentSeries,
    InventoryHold,
    RoomAllotmentNight,
    RoomInventoryDay,
    RoomReservation,
)
from apps.inventory.services import (
    create_checkout_hold,
    expire_holds,
    generate_allotment_series,
    get_or_create_inventory_day,
    release_hold,
    reserve_rooms,
    sellable_rooms,
)

pytestmark = pytest.mark.django_db


def _room_line(room_type, check_in, check_out, rooms=1):
    hold = create_checkout_hold()
    booking = Booking.objects.create(
        product_type="HOTEL", status=BookingStatus.PENDING_PAYMENT,
        contact_name="Test", contact_email="t@example.com", hotel=room_type.hotel,
        adults=2, rooms_total=rooms, check_in=check_in, check_out=check_out,
        subtotal_amount=Decimal("1000.00"), total_amount=Decimal("1000.00"),
    )
    line = BookingRoom.objects.create(
        booking=booking, hotel=room_type.hotel, room_type=room_type, rooms=rooms,
        check_in=check_in, check_out=check_out, adults=2,
    )
    return hold, booking, line


def test_sellable_defaults_to_inventory_total(inventory, stay_dates):
    check_in, _ = stay_dates
    assert sellable_rooms(inventory.pk, check_in) == 10


def test_missing_day_row_is_created_on_demand(room_type, stay_dates):
    check_in, _ = stay_dates
    day = get_or_create_inventory_day(room_type, check_in + timedelta(days=60))
    assert day.total_rooms == room_type.default_inventory
    again = get_or_create_inventory_day(room_type, check_in + timedelta(days=60))
    assert again.pk == day.pk


def test_reserving_rooms_reduces_availability(inventory, stay_dates):
    check_in, check_out = stay_dates
    hold, _, line = _room_line(inventory, check_in, check_out, rooms=3)
    reserve_rooms(hold, line, source=ReservationSource.HOTEL)
    assert sellable_rooms(inventory.pk, check_in) == 7
    active = RoomReservation.objects.filter(hold=hold, status=ReservationStatus.ACTIVE)
    assert active.count() == 4
    assert sum(r.rooms for r in active) == 12


def test_overbooking_is_refused(inventory, stay_dates):
    check_in, check_out = stay_dates
    hold, _, line = _room_line(inventory, check_in, check_out, rooms=11)
    with pytest.raises(InsufficientInventory):
        reserve_rooms(hold, line, source=ReservationSource.HOTEL)
    assert sellable_rooms(inventory.pk, check_in) == 10


def test_release_returns_rooms(inventory, stay_dates):
    check_in, check_out = stay_dates
    hold, _, line = _room_line(inventory, check_in, check_out, rooms=4)
    reserve_rooms(hold, line, source=ReservationSource.HOTEL)
    released = release_hold(hold, reason="test")
    assert released == 4
    assert sellable_rooms(inventory.pk, check_in) == 10
    hold.refresh_from_db()
    assert hold.status == HoldStatus.RELEASED
    # idempotent
    assert release_hold(hold) == 0


def test_blocked_rooms_reduce_availability(inventory, stay_dates):
    check_in, _ = stay_dates
    day = get_or_create_inventory_day(inventory, check_in)
    day.blocked_rooms = 4
    day.save(update_fields=["blocked_rooms"])
    assert sellable_rooms(inventory.pk, check_in) == 6


def test_stop_sell_zeroes_availability(inventory, stay_dates):
    check_in, _ = stay_dates
    day = get_or_create_inventory_day(inventory, check_in)
    day.stop_sell = True
    day.save(update_fields=["stop_sell"])
    assert sellable_rooms(inventory.pk, check_in) == 0


def test_expired_hold_frees_rooms_and_expires_booking(inventory, stay_dates, customer):
    check_in, check_out = stay_dates
    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=2, adults=2, contact_name="Test", contact_email="t@example.com",
    )
    assert sellable_rooms(inventory.pk, check_in) == 8
    hold = booking.holds.first()
    hold.expires_at = timezone.now() - timedelta(minutes=1)
    hold.save(update_fields=["expires_at"])

    assert expire_holds() >= 1
    hold.refresh_from_db()
    booking.refresh_from_db()
    assert hold.status == HoldStatus.EXPIRED
    assert booking.status == BookingStatus.EXPIRED
    assert sellable_rooms(inventory.pk, check_in) == 10


def test_consuming_an_expired_hold_is_refused(inventory, stay_dates):
    from apps.inventory.services import consume_hold

    check_in, check_out = stay_dates
    hold, _, line = _room_line(inventory, check_in, check_out)
    reserve_rooms(hold, line, source=ReservationSource.HOTEL)
    hold.expires_at = timezone.now() - timedelta(seconds=1)
    hold.save(update_fields=["expires_at"])
    with pytest.raises(InventoryHoldExpired):
        consume_hold(hold)


def test_allotment_rooms_are_hidden_from_the_general_pool(inventory, stay_dates, agency):
    check_in, _ = stay_dates
    RoomAllotmentNight.objects.create(
        room_type=inventory, stay_date=check_in, rooms=3, owner_type=AllotmentOwner.AGENCY,
        agency=agency, status="HELD",
    )
    assert sellable_rooms(inventory.pk, check_in) == 7


def test_allotment_series_generates_nights_idempotently(inventory, stay_dates, agency):
    check_in, _ = stay_dates
    series = AllotmentSeries.objects.create(
        name="Autumn block", room_type=inventory, starts_on=check_in,
        ends_on=check_in + timedelta(days=6), weekday_mask=0b1111111, rooms_per_night=2,
        owner_type=AllotmentOwner.AGENCY, agency=agency,
    )
    created = generate_allotment_series(series)
    assert created == 7
    assert generate_allotment_series(series) == 0
    assert RoomAllotmentNight.objects.filter(room_type=inventory).count() == 7


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_concurrent_reservations_cannot_oversell(room_type, stay_dates):
    """Two threads competing for the last room: exactly one wins."""
    check_in, check_out = stay_dates
    day = get_or_create_inventory_day(room_type, check_in)
    day.total_rooms = 1
    day.save(update_fields=["total_rooms"])

    results = []

    def attempt():
        close_old_connections()
        try:
            hold, _, line = _room_line(room_type, check_in, check_out, rooms=1)
            reserve_rooms(hold, line, source=ReservationSource.HOTEL)
            results.append("ok")
        except InsufficientInventory:
            results.append("refused")
        except Exception as exc:  # noqa: BLE001 - reported by the assertion
            results.append(f"error:{exc}")
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(results) == ["ok", "refused"], results
    assert RoomReservation.objects.filter(
        room_type=room_type, stay_date=check_in, status=ReservationStatus.ACTIVE
    ).aggregate(total=Sum("rooms"))["total"] == 1


def test_consuming_an_empty_hold_is_allowed():
    """A package with no hotel components may hold no room nights (HL-07)."""
    from apps.inventory.services import consume_hold

    hold = create_checkout_hold()
    assert not hold.reservations.exists()
    consume_hold(hold)
    hold.refresh_from_db()
    assert hold.status == HoldStatus.CONSUMED


def test_consuming_a_released_hold_is_refused(inventory, stay_dates):
    from apps.inventory.services import consume_hold

    check_in, check_out = stay_dates
    hold, _, line = _room_line(inventory, check_in, check_out)
    reserve_rooms(hold, line, source=ReservationSource.HOTEL)
    release_hold(hold, reason="test")
    with pytest.raises(InventoryHoldExpired):
        consume_hold(hold)
    hold.refresh_from_db()
    assert hold.status == HoldStatus.RELEASED


def test_consuming_a_consumed_hold_does_not_double_consume(inventory, stay_dates):
    from apps.inventory.services import consume_hold

    check_in, check_out = stay_dates
    hold, _, line = _room_line(inventory, check_in, check_out, rooms=2)
    reserve_rooms(hold, line, source=ReservationSource.HOTEL)
    consume_hold(hold)
    consume_hold(hold)  # idempotent: reports success without consuming again
    hold.refresh_from_db()
    assert hold.status == HoldStatus.CONSUMED
    reservations = RoomReservation.objects.filter(hold=hold)
    assert reservations.count() == 4
    assert all(r.status == ReservationStatus.CONSUMED for r in reservations)
    assert sellable_rooms(inventory.pk, check_in) == 8


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_concurrent_confirmation_cannot_double_consume(customer, inventory, stay_dates):
    """Two workers confirming the same booking issue one invoice, one consumption."""
    from apps.bookings.services import confirm_booking

    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=stay_dates[0],
        check_out=stay_dates[1], rooms=2, adults=2, contact_name="Test",
        contact_email="t@example.com",
    )
    booking.amount_paid = booking.total_amount
    booking.save(update_fields=["amount_paid"])

    results = []

    def attempt():
        close_old_connections()
        try:
            confirm_booking(Booking.objects.get(pk=booking.pk))
            results.append("ok")
        except Exception as exc:  # noqa: BLE001 - reported by the assertion
            results.append(f"error:{exc}")
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results == ["ok", "ok"], results
    booking.refresh_from_db()
    assert booking.status == BookingStatus.CONFIRMED
    assert booking.documents.filter(document_type="INVOICE").count() == 1
    holds = booking.holds.all()
    assert holds.count() == 1
    assert holds.first().status == HoldStatus.CONSUMED
    assert sellable_rooms(inventory.pk, stay_dates[0]) == 8


def test_hold_extension_is_bounded(hotel, room_type, stay_dates):
    from apps.inventory.services import extend_hold_for_payment

    check_in, _ = stay_dates
    hold = InventoryHold.objects.create(
        kind=HoldKind.CHECKOUT, status=HoldStatus.ACTIVE,
        expires_at=timezone.now() + timedelta(minutes=5),
    )
    assert extend_hold_for_payment(hold) is True
    hold.refresh_from_db()
    assert hold.extended_count == 1
    assert hold.expires_at > timezone.now() + timedelta(minutes=10)
