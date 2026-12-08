"""Shared room inventory: per-night ledger, holds, reservations and allotments.

A room-night is the unit of truth. Package bookings and standalone hotel
bookings both reserve through this ledger (ADR-023), and an `InventoryHold` is
the only authority that keeps a reservation alive (ADR-030).
"""
from __future__ import annotations

import secrets
from decimal import Decimal

from django.db import models
from django.db.models import Q
from datetime import timedelta

from django.utils import timezone

from apps.core.enums import (
    HoldKind,
    HoldStatus,
    ReservationSource,
    ReservationStatus,
)
from apps.core.models import TimeStampedModel, UUIDModel


class RoomInventoryDay(TimeStampedModel):
    """Physical rooms available for one room type on one night."""

    room_type = models.ForeignKey("hotels.RoomType", on_delete=models.CASCADE,
                                  related_name="inventory_days")
    stay_date = models.DateField(db_index=True)
    total_rooms = models.PositiveSmallIntegerField(default=0)
    blocked_rooms = models.PositiveSmallIntegerField(default=0)
    sold_rooms = models.PositiveSmallIntegerField(
        default=0, help_text="Cached sold count; reconciled from reservations"
    )
    stop_sell = models.BooleanField(default=False)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["room_type", "stay_date"]
        unique_together = [("room_type", "stay_date")]
        indexes = [models.Index(fields=["room_type", "stay_date"])]
        permissions = [
            ("manage_room_inventory", "Can manage the per-night room inventory ledger"),
            ("override_stop_sell", "Can override stop-sell on a room night"),
        ]

    def __str__(self) -> str:
        return f"{self.room_type} {self.stay_date}: {self.total_rooms}"


class RoomInventoryBlock(TimeStampedModel):
    """Rooms taken out of sale for maintenance or an event."""

    room_type = models.ForeignKey("hotels.RoomType", on_delete=models.CASCADE,
                                  related_name="inventory_blocks")
    date_from = models.DateField()
    date_to = models.DateField()
    rooms = models.PositiveSmallIntegerField(default=1)
    reason = models.CharField(max_length=200)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-date_from"]
        constraints = [
            models.CheckConstraint(condition=Q(date_to__gte=models.F("date_from")),
                                   name="ck_block_date_order"),
            models.CheckConstraint(condition=Q(rooms__gt=0), name="ck_block_rooms"),
        ]

    def __str__(self) -> str:
        return f"Block {self.rooms} × {self.room_type} {self.date_from}→{self.date_to}"


def hold_token() -> str:
    return secrets.token_hex(32)


class InventoryHold(UUIDModel, TimeStampedModel):
    """The single authority on whether inventory is reserved (Rev 1.2 §2)."""

    kind = models.CharField(max_length=10, choices=HoldKind.choices,
                            default=HoldKind.CHECKOUT, db_index=True)
    status = models.CharField(max_length=10, choices=HoldStatus.choices,
                              default=HoldStatus.ACTIVE, db_index=True)
    booking = models.ForeignKey("bookings.Booking", null=True, blank=True,
                                on_delete=models.CASCADE, related_name="holds")
    cart_token = models.CharField(max_length=64, unique=True, null=True, blank=True,
                                  default=None)
    expires_at = models.DateTimeField(db_index=True)
    extended_count = models.PositiveSmallIntegerField(default=0)
    released_at = models.DateTimeField(null=True, blank=True)
    consumed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "expires_at"])]

    def __str__(self) -> str:
        return f"Hold {self.public_id} [{self.kind}/{self.status}]"

    @property
    def is_live(self) -> bool:
        return self.status == HoldStatus.ACTIVE and self.expires_at > timezone.now()

    def extend(self, minutes: int, *, max_extensions: int, cap: "timezone.datetime") -> bool:
        """Extend once per call, bounded by count and an absolute cap (HL-05)."""
        if self.status != HoldStatus.ACTIVE or self.extended_count >= max_extensions:
            return False
        candidate = min(timezone.now() + timedelta(minutes=minutes), cap)
        if candidate <= self.expires_at:
            return False
        self.expires_at = candidate
        self.extended_count += 1
        self.save(update_fields=["expires_at", "extended_count", "updated_at"])
        return True


class RoomReservation(TimeStampedModel):
    """One room held/sold for one night, tied to a booking room and a hold."""

    hold = models.ForeignKey(InventoryHold, null=True, blank=True,
                             on_delete=models.SET_NULL, related_name="reservations")
    booking_room = models.ForeignKey("bookings.BookingRoom", on_delete=models.CASCADE,
                                     related_name="reservations")
    room_type = models.ForeignKey("hotels.RoomType", on_delete=models.PROTECT,
                                  related_name="reservations")
    stay_date = models.DateField(db_index=True)
    status = models.CharField(max_length=10, choices=ReservationStatus.choices,
                              default=ReservationStatus.ACTIVE, db_index=True)
    source = models.CharField(max_length=10, choices=ReservationSource.choices,
                              default=ReservationSource.HOTEL)
    allotment = models.ForeignKey("inventory.RoomAllotmentNight", null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="reservations")
    #: How many rooms this line holds for this night, and how many of them came
    #: from the owner's allotment rather than the general pool.
    rooms = models.PositiveSmallIntegerField(default=1)
    allotment_rooms = models.PositiveSmallIntegerField(default=0)
    #: NULL when released. MySQL permits repeated NULLs in a unique index, so this
    #: enforces "at most one ACTIVE reservation per room line per night".
    is_active = models.BooleanField(null=True, default=True)

    class Meta:
        ordering = ["stay_date"]
        unique_together = [("booking_room", "stay_date", "is_active")]
        indexes = [
            models.Index(fields=["room_type", "stay_date", "status"]),
            models.Index(fields=["hold", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.room_type} {self.stay_date} [{self.status}]"

    def release(self) -> None:
        self.status = ReservationStatus.RELEASED
        self.is_active = None
        self.save(update_fields=["status", "is_active", "updated_at"])

    def consume(self) -> None:
        self.status = ReservationStatus.CONSUMED
        self.save(update_fields=["status", "updated_at"])


class AllotmentOwner(models.TextChoices):
    AGENCY = "AGENCY", "Agency"
    PACKAGE = "PACKAGE", "Package"


class AllotmentNightStatus(models.TextChoices):
    HELD = "HELD", "Held"
    RELEASED = "RELEASED", "Released"
    EXPIRED = "EXPIRED", "Expired"


class RoomAllotmentNight(TimeStampedModel):
    """Rooms held back from the general pool for one owner on one night."""

    room_type = models.ForeignKey("hotels.RoomType", on_delete=models.CASCADE,
                                  related_name="allotment_nights")
    stay_date = models.DateField(db_index=True)
    rooms = models.PositiveSmallIntegerField(default=0)
    owner_type = models.CharField(max_length=10, choices=AllotmentOwner.choices)
    agency = models.ForeignKey("agencies.Agency", null=True, blank=True,
                               on_delete=models.CASCADE, related_name="allotment_nights")
    package_version = models.ForeignKey("packages.PackageVersion", null=True, blank=True,
                                        on_delete=models.CASCADE,
                                        related_name="allotment_nights")
    consumed = models.PositiveSmallIntegerField(default=0)
    released = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=10, choices=AllotmentNightStatus.choices,
                              default=AllotmentNightStatus.HELD, db_index=True)
    release_days_before = models.PositiveSmallIntegerField(default=21)
    contract_reference = models.CharField(max_length=80, blank=True)

    class Meta:
        ordering = ["stay_date"]
        unique_together = [("room_type", "stay_date", "owner_type", "agency",
                            "package_version")]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(owner_type="AGENCY", agency__isnull=False, package_version__isnull=True)
                    | Q(owner_type="PACKAGE", agency__isnull=True,
                        package_version__isnull=False)
                ),
                name="ck_allotment_owner_exclusive",
            ),
            models.CheckConstraint(condition=Q(rooms__gte=0), name="ck_allotment_rooms_nonneg"),
        ]
        indexes = [models.Index(fields=["room_type", "stay_date", "status"])]
        permissions = [
            ("manage_room_allotment", "Can create and edit room allotments"),
            ("release_allotment", "Can release allotment rooms back to the pool"),
        ]

    def __str__(self) -> str:
        owner = self.agency.code if self.agency_id else f"pkg {self.package_version_id}"
        return f"{self.rooms} × {self.room_type} {self.stay_date} for {owner}"

    @property
    def remaining(self) -> int:
        return max(self.rooms - self.consumed - self.released, 0)


class AllotmentSeries(TimeStampedModel):
    """Generator for nightly allotments (ADR-040). Holds no runtime authority."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        GENERATED = "GENERATED", "Generated"
        EXPIRED = "EXPIRED", "Expired"

    name = models.CharField(max_length=120)
    room_type = models.ForeignKey("hotels.RoomType", on_delete=models.CASCADE,
                                  related_name="allotment_series")
    starts_on = models.DateField()
    ends_on = models.DateField()
    weekday_mask = models.PositiveSmallIntegerField(
        default=127, help_text="Bit 0 = Monday … bit 6 = Sunday"
    )
    rooms_per_night = models.PositiveSmallIntegerField()
    owner_type = models.CharField(max_length=10, choices=AllotmentOwner.choices)
    agency = models.ForeignKey("agencies.Agency", null=True, blank=True,
                               on_delete=models.CASCADE, related_name="allotment_series")
    package_version = models.ForeignKey("packages.PackageVersion", null=True, blank=True,
                                        on_delete=models.CASCADE,
                                        related_name="allotment_series")
    status = models.CharField(max_length=10, choices=Status.choices,
                              default=Status.DRAFT, db_index=True)
    generated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-starts_on"]
        constraints = [
            models.CheckConstraint(condition=Q(ends_on__gte=models.F("starts_on")),
                                   name="ck_series_date_order"),
            models.CheckConstraint(condition=Q(rooms_per_night__gt=0),
                                   name="ck_series_rooms_positive"),
            models.CheckConstraint(
                condition=(
                    Q(owner_type="AGENCY", agency__isnull=False, package_version__isnull=True)
                    | Q(owner_type="PACKAGE", agency__isnull=True,
                        package_version__isnull=False)
                ),
                name="ck_series_owner_exclusive",
            ),
        ]

    def __str__(self) -> str:
        return f"Series {self.name}"
