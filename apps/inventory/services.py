"""Room inventory engine: availability, holds, reservations and allotments.

Design rules implemented here (see REVISION_1.2_RESOLUTIONS.md):

* the per-night row ``RoomInventoryDay`` is the mutex; MySQL cannot express
  range-overlap constraints (ADR-041);
* one ``InventoryHold`` owns every reservation (ADR-030);
* allotment rooms are invisible to other channels (ADR-039);
* locks are taken in ascending ``(room_type_id, stay_date)`` order (ID-03/ID-04).
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.core.enums import (
    BookingStatus,
    HoldKind,
    HoldStatus,
    ReservationSource,
    ReservationStatus,
)
from apps.core.exceptions import InsufficientInventory, InventoryHoldExpired
from apps.core.models import SiteSetting
from apps.hotels.models import RoomType

from .models import (
    AllotmentNightStatus,
    AllotmentOwner,
    AllotmentSeries,
    CapacityReservation,
    InventoryHold,
    RoomAllotmentNight,
    RoomInventoryDay,
    RoomReservation,
    hold_token,
)


# ---------------------------------------------------------------------------
# Ledger rows
# ---------------------------------------------------------------------------
def get_or_create_inventory_day(room_type: RoomType, stay_date: date) -> RoomInventoryDay:
    """Create the night row if missing, tolerating a concurrent insert (M-06)."""
    try:
        return RoomInventoryDay.objects.get(room_type=room_type, stay_date=stay_date)
    except RoomInventoryDay.DoesNotExist:
        try:
            with transaction.atomic():
                return RoomInventoryDay.objects.create(
                    room_type=room_type,
                    stay_date=stay_date,
                    total_rooms=room_type.default_inventory,
                )
        except IntegrityError:
            # Another request won the insert race: re-read and continue.
            return RoomInventoryDay.objects.get(room_type=room_type, stay_date=stay_date)


def nights(check_in: date, check_out: date) -> list[date]:
    if check_out <= check_in:
        return []
    return [check_in + timedelta(days=i) for i in range((check_out - check_in).days)]


def _held_out(room_type_id: int, stay_date: date) -> int:
    rows = RoomAllotmentNight.objects.filter(
        room_type_id=room_type_id, stay_date=stay_date,
        status=AllotmentNightStatus.HELD,
    )
    return sum(max(row.rooms - row.consumed - row.released, 0) for row in rows)


def _active_reservations(room_type_id: int, stay_date: date) -> int:
    """Rooms actually committed for the night (one row may hold several rooms)."""
    total = RoomReservation.objects.filter(
        room_type_id=room_type_id, stay_date=stay_date,
        status__in=[ReservationStatus.ACTIVE, ReservationStatus.CONSUMED],
    ).aggregate(rooms=Sum("rooms"))["rooms"]
    return total or 0


def sellable_rooms(
    room_type_id: int,
    stay_date: date,
    *,
    as_of: date | None = None,
    owner_package_version=None,
    owner_agency=None,
) -> int:
    """Rooms that may still be sold for one night.

    General pool = total − blocked − active reservations − rooms held back by
    allotments. An owner additionally sees its own remaining allotment.
    """
    as_of = as_of or timezone.localdate()
    room_type = RoomType.objects.only("id", "default_inventory").get(pk=room_type_id)
    row = RoomInventoryDay.objects.filter(
        room_type_id=room_type_id, stay_date=stay_date
    ).first()

    if row and row.stop_sell:
        return 0
    total = row.total_rooms if row else room_type.default_inventory
    blocked = row.blocked_rooms if row else 0
    general = max(total - blocked - _active_reservations(room_type_id, stay_date)
                  - _held_out(room_type_id, stay_date), 0)

    owner_remaining = 0
    if owner_package_version is not None or owner_agency is not None:
        query = RoomAllotmentNight.objects.filter(
            room_type_id=room_type_id, stay_date=stay_date,
            status=AllotmentNightStatus.HELD,
        )
        if owner_package_version is not None:
            query = query.filter(owner_type=AllotmentOwner.PACKAGE,
                                 package_version=owner_package_version)
        else:
            query = query.filter(owner_type=AllotmentOwner.AGENCY, agency=owner_agency)
        owner_remaining = sum(row.remaining for row in query)

    return general + owner_remaining


def room_availability(room_type_ids: list[int], check_in: date,
                      check_out: date) -> dict[tuple[int, date], int]:
    """{(room_type_id, stay_date): sellable_rooms} for the whole stay."""
    result: dict[tuple[int, date], int] = {}
    for room_type_id in room_type_ids:
        for stay_date in nights(check_in, check_out):
            result[(room_type_id, stay_date)] = sellable_rooms(room_type_id, stay_date)
    return result


def hotel_availability(hotel_ids: list[int], check_in: date, check_out: date,
                       adults: int, children: int) -> dict[int, int]:
    """Best sellable room count per hotel for a party, across its room types."""
    result: dict[int, int] = {}
    room_types = RoomType.objects.filter(hotel_id__in=hotel_ids, is_active=True,
                                         hotel__status="ACTIVE").select_related("hotel")
    by_hotel: dict[int, list[RoomType]] = {}
    for room_type in room_types:
        by_hotel.setdefault(room_type.hotel_id, []).append(room_type)

    for hotel_id in hotel_ids:
        best = 0
        for room_type in by_hotel.get(hotel_id, []):
            needed = room_type.rooms_for(adults, children)
            per_night = [
                sellable_rooms(room_type.pk, stay_date)
                for stay_date in nights(check_in, check_out)
            ]
            if not per_night:
                continue
            rooms = min(per_night)
            best = max(best, rooms // max(needed, 1))
        result[hotel_id] = best
    return result


# ---------------------------------------------------------------------------
# Holds
# ---------------------------------------------------------------------------
def _hold_minutes() -> int:
    return SiteSetting.get_int("CHECKOUT_HOLD_MINUTES",
                               settings.ATLAS["CHECKOUT_HOLD_MINUTES"])


def _payment_window_hours() -> int:
    return SiteSetting.get_int("PAYMENT_WINDOW_HOURS",
                               settings.ATLAS["PAYMENT_WINDOW_HOURS"])


def create_checkout_hold(*, cart_token: str | None = None) -> InventoryHold:
    """Start (or return) the 20-minute checkout hold for a cart."""
    if cart_token:
        existing = InventoryHold.objects.filter(
            cart_token=cart_token, kind=HoldKind.CHECKOUT, status=HoldStatus.ACTIVE
        ).first()
        if existing and existing.expires_at > timezone.now():
            return existing

    return InventoryHold.objects.create(
        kind=HoldKind.CHECKOUT,
        status=HoldStatus.ACTIVE,
        cart_token=cart_token or hold_token(),
        expires_at=timezone.now() + timedelta(minutes=_hold_minutes()),
    )


def hold_for_booking(booking) -> InventoryHold:
    """Create the 24-hour booking hold (called inside booking creation)."""
    return InventoryHold.objects.create(
        kind=HoldKind.BOOKING,
        status=HoldStatus.ACTIVE,
        booking=booking,
        expires_at=timezone.now() + timedelta(hours=_payment_window_hours()),
        cart_token=None,
    )


def promote_checkout_hold(hold: InventoryHold, booking) -> InventoryHold:
    """Attach a live checkout hold to a new booking and give it the payment window."""
    hold.booking = booking
    hold.kind = HoldKind.BOOKING
    hold.cart_token = None
    hold.expires_at = timezone.now() + timedelta(hours=_payment_window_hours())
    hold.save(update_fields=["booking", "kind", "cart_token", "expires_at", "updated_at"])
    return hold


def extend_hold_for_payment(hold: InventoryHold) -> bool:
    """Extend once per payment attempt, bounded by count and the payment window (HL-05)."""
    minutes = SiteSetting.get_int("PAYMENT_HOLD_EXTENSION_MINUTES",
                                  settings.ATLAS["PAYMENT_HOLD_EXTENSION_MINUTES"])
    max_extensions = SiteSetting.get_int("PAYMENT_HOLD_MAX_EXTENSIONS",
                                         settings.ATLAS["PAYMENT_HOLD_MAX_EXTENSIONS"])
    cap = (hold.created_at or timezone.now()) + timedelta(hours=_payment_window_hours())
    return hold.extend(minutes, max_extensions=max_extensions, cap=cap)


@transaction.atomic
def release_hold(hold: InventoryHold, *, reason: str = "released") -> int:
    """Release every reservation the hold owns. Idempotent."""
    locked = InventoryHold.objects.select_for_update().get(pk=hold.pk)
    if locked.status != HoldStatus.ACTIVE:
        return 0

    released = 0
    for reservation in locked.reservations.filter(status=ReservationStatus.ACTIVE):
        _release_reservation(reservation)
        released += 1
    for reservation in locked.capacity_reservations.filter(status=ReservationStatus.ACTIVE):
        _release_capacity_reservation(reservation)
        released += 1
    locked.status = HoldStatus.RELEASED
    locked.released_at = timezone.now()
    locked.save(update_fields=["status", "released_at", "updated_at"])
    return released


@transaction.atomic
def consume_hold(hold: InventoryHold) -> None:
    """Turn a live hold into a confirmed sale. Refuses an expired hold (HL-07)."""
    locked = InventoryHold.objects.select_for_update().get(pk=hold.pk)
    if locked.status == HoldStatus.CONSUMED:
        return
    if locked.status != HoldStatus.ACTIVE or locked.expires_at <= timezone.now():
        raise InventoryHoldExpired()
    active = locked.reservations.filter(status=ReservationStatus.ACTIVE)
    active_capacity = locked.capacity_reservations.filter(status=ReservationStatus.ACTIVE)
    if not active.exists() and not active_capacity.exists():
        # A package with no hotel segments legitimately holds no reservations;
        # only refuse when reservations existed but were released or expired.
        if locked.reservations.exists() or locked.capacity_reservations.exists():
            raise InventoryHoldExpired("The hold no longer owns any reservation.")
    for reservation in active:
        reservation.consume()
    for reservation in active_capacity:
        _consume_capacity_reservation(reservation)
    locked.status = HoldStatus.CONSUMED
    locked.consumed_at = timezone.now()
    locked.save(update_fields=["status", "consumed_at", "updated_at"])


def _release_capacity_reservation(reservation: CapacityReservation) -> None:
    reservation.release()


def _consume_capacity_reservation(reservation: CapacityReservation) -> None:
    reservation.consume()


@transaction.atomic
def release_booking_capacity(booking, *, reason: str = "") -> int:
    """Cancel path: free every capacity row the booking still owns."""
    released = 0
    rows = CapacityReservation.objects.select_for_update().filter(
        booking=booking,
        status__in=[ReservationStatus.ACTIVE, ReservationStatus.CONSUMED],
    )
    for reservation in rows:
        _release_capacity_reservation(reservation)
        released += 1
    return released


def release_booking_rooms(booking, *, reason: str = "") -> int:
    """Cancel path: free every room the booking still owns (active or consumed)."""
    released = 0
    for reservation in RoomReservation.objects.filter(
        booking_room__booking=booking,
        status__in=[ReservationStatus.ACTIVE, ReservationStatus.CONSUMED],
    ):
        _release_reservation(reservation)
        released += 1
    return released


def _release_reservation(reservation: RoomReservation) -> None:
    if reservation.allotment_id and reservation.allotment_rooms:
        with transaction.atomic():
            allotment = RoomAllotmentNight.objects.select_for_update().get(
                pk=reservation.allotment_id
            )
            allotment.consumed = max(allotment.consumed - reservation.allotment_rooms, 0)
            allotment.save(update_fields=["consumed", "updated_at"])
    reservation.release()


@transaction.atomic
def expire_holds(now=None) -> int:
    """Expire every hold past its timestamp and release its rooms (HL-08)."""
    now = now or timezone.now()
    expired = 0
    stale = InventoryHold.objects.select_for_update(skip_locked=True).filter(
        status=HoldStatus.ACTIVE, expires_at__lte=now
    )
    for hold in stale:
        for reservation in hold.reservations.filter(status=ReservationStatus.ACTIVE):
            _release_reservation(reservation)
        for reservation in hold.capacity_reservations.filter(status=ReservationStatus.ACTIVE):
            _release_capacity_reservation(reservation)
        hold.status = HoldStatus.EXPIRED
        hold.released_at = now
        hold.save(update_fields=["status", "released_at", "updated_at"])
        expired += 1

        if hold.booking_id:
            booking = hold.booking
            if booking.status == BookingStatus.PENDING_PAYMENT:
                booking.set_status(BookingStatus.EXPIRED, reason="Inventory hold expired")
    return expired


# ---------------------------------------------------------------------------
# Reservations
# ---------------------------------------------------------------------------
@transaction.atomic
def reserve_rooms(hold: InventoryHold, booking_room, *, source: str,
                  owner_package_version=None, owner_agency=None) -> list[RoomReservation]:
    """Reserve the room line for every night, transactionally and in lock order."""
    stay_nights = nights(booking_room.check_in, booking_room.check_out)
    if not stay_nights:
        raise InsufficientInventory("A stay needs at least one night.")
    if hold.status != HoldStatus.ACTIVE or hold.expires_at <= timezone.now():
        raise InventoryHoldExpired()

    room_type = booking_room.room_type
    # Lock the parent room type first so concurrent reserve attempts for the
    # same room type serialize before any inventory-day rows are inserted.
    # This avoids a MariaDB deadlock between an insert into the unique
    # (room_type, stay_date) key and a SELECT ... FOR UPDATE on the same key.
    RoomType.objects.select_for_update().get(pk=room_type.pk)
    # 1. make sure every night row exists before locking (ID-03)
    for stay_date in stay_nights:
        get_or_create_inventory_day(room_type, stay_date)

    # 2. lock all nights for this room type in ascending date order (ID-04)
    list(RoomInventoryDay.objects.select_for_update().filter(
        room_type=room_type, stay_date__in=stay_nights
    ).order_by("stay_date"))

    # 3. validate availability under the locks
    needed = booking_room.rooms
    allotment_nights: dict[date, RoomAllotmentNight] = {}
    for stay_date in stay_nights:
        available = sellable_rooms(
            room_type.pk, stay_date,
            owner_package_version=owner_package_version, owner_agency=owner_agency,
        )
        if available < needed:
            raise InsufficientInventory(
                f"Only {available} room(s) left on {stay_date} for {room_type.name}."
            )
        allotment = _find_allotment(room_type.pk, stay_date, owner_package_version,
                                    owner_agency)
        if allotment is not None:
            allotment_nights[stay_date] = allotment

    # 4. consume allotment rooms where the owner has them, then write reservations
    reservations: list[RoomReservation] = []
    remaining_to_consume = dict.fromkeys(allotment_nights, needed)
    for stay_date in stay_nights:
        allotment = allotment_nights.get(stay_date)
        consumed_now = 0
        if allotment is not None:
            locked_allotment = RoomAllotmentNight.objects.select_for_update().get(
                pk=allotment.pk
            )
            consumable = min(remaining_to_consume[stay_date], locked_allotment.remaining)
            if consumable > 0:
                locked_allotment.consumed += consumable
                locked_allotment.save(update_fields=["consumed", "updated_at"])
                consumed_now = consumable
                allotment = locked_allotment

        reservation = RoomReservation.objects.create(
            hold=hold,
            booking_room=booking_room,
            room_type=room_type,
            stay_date=stay_date,
            rooms=needed,
            allotment_rooms=consumed_now,
            status=ReservationStatus.ACTIVE,
            source=source if source in ReservationSource.values else ReservationSource.HOTEL,
            allotment=allotment if consumed_now else None,
            is_active=True,
        )
        reservations.append(reservation)

    return reservations


def _find_allotment(room_type_id: int, stay_date: date, owner_package_version,
                    owner_agency) -> RoomAllotmentNight | None:
    if owner_package_version is None and owner_agency is None:
        return None
    query = RoomAllotmentNight.objects.filter(
        room_type_id=room_type_id, stay_date=stay_date,
        status=AllotmentNightStatus.HELD,
    )
    if owner_package_version is not None:
        query = query.filter(owner_type=AllotmentOwner.PACKAGE,
                             package_version=owner_package_version)
    else:
        query = query.filter(owner_type=AllotmentOwner.AGENCY, agency=owner_agency)
    return query.first()


# ---------------------------------------------------------------------------
# Allotments
# ---------------------------------------------------------------------------
def generate_allotment_series(series: AllotmentSeries) -> int:
    """Expand a series into nightly rows. Idempotent (SR-01…SR-04)."""
    created = 0
    current = series.starts_on
    while current <= series.ends_on:
        if series.weekday_mask & (1 << current.weekday()):
            conflict = RoomAllotmentNight.objects.filter(
                room_type=series.room_type, stay_date=current,
                status=AllotmentNightStatus.HELD,
            ).exclude(
                Q(owner_type=series.owner_type)
                & (Q(agency=series.agency) if series.agency_id else Q(
                    package_version=series.package_version))
            ).exists()
            if conflict:
                from apps.core.exceptions import AllotmentConflict

                raise AllotmentConflict(f"{current} is already allotted to another owner.")

            night, was_created = RoomAllotmentNight.objects.get_or_create(
                room_type=series.room_type,
                stay_date=current,
                owner_type=series.owner_type,
                agency=series.agency,
                package_version=series.package_version,
                defaults={
                    "rooms": series.rooms_per_night,
                    "release_days_before": SiteSetting.get_int(
                        "ALLOTMENT_RELEASE_DAYS", settings.ATLAS["ALLOTMENT_RELEASE_DAYS"]
                    ),
                    "status": AllotmentNightStatus.HELD,
                },
            )
            if was_created:
                created += 1
            elif night.remaining + night.consumed < series.rooms_per_night:
                night.rooms = max(series.rooms_per_night, night.consumed)
                night.save(update_fields=["rooms", "updated_at"])
        current += timedelta(days=1)

    series.status = AllotmentSeries.Status.GENERATED
    series.generated_at = timezone.now()
    series.save(update_fields=["status", "generated_at", "updated_at"])
    return created


@transaction.atomic
def release_allotment_rooms(night: RoomAllotmentNight, rooms: int) -> RoomAllotmentNight:
    """Return rooms to the general pool (AL-04)."""
    locked = RoomAllotmentNight.objects.select_for_update().get(pk=night.pk)
    rooms = max(min(rooms, locked.remaining), 0)
    locked.released += rooms
    if locked.remaining == 0 and locked.status == AllotmentNightStatus.HELD:
        locked.status = AllotmentNightStatus.RELEASED
    locked.save(update_fields=["released", "status", "updated_at"])
    return locked


@transaction.atomic
def expire_allotments(now=None) -> int:
    """Release unsold allotment rooms at T−N days before the stay (AL-05)."""
    now = now or timezone.localdate()
    expired = 0
    for night in RoomAllotmentNight.objects.select_for_update(skip_locked=True).filter(
        status=AllotmentNightStatus.HELD
    ):
        cutoff = night.stay_date - timedelta(days=night.release_days_before)
        if now >= cutoff:
            night.released += night.remaining
            night.status = AllotmentNightStatus.EXPIRED
            night.save(update_fields=["released", "status", "updated_at"])
            expired += 1
    return expired


# ---------------------------------------------------------------------------
# Read models for the admin calendar
# ---------------------------------------------------------------------------
def inventory_calendar(room_type: RoomType, start: date, end: date) -> list[dict]:
    rows = []
    for stay_date in nights(start, end + timedelta(days=1)):
        day = RoomInventoryDay.objects.filter(room_type=room_type, stay_date=stay_date).first()
        rows.append({
            "date": stay_date,
            "total": day.total_rooms if day else room_type.default_inventory,
            "blocked": day.blocked_rooms if day else 0,
            "active": _active_reservations(room_type.pk, stay_date),
            "held_out": _held_out(room_type.pk, stay_date),
            "sellable": sellable_rooms(room_type.pk, stay_date),
            "stop_sell": bool(day and day.stop_sell),
        })
    return rows
