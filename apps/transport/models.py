"""Transport master data used by package components and transfers."""
from __future__ import annotations

from datetime import time
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from apps.agencies.models import Supplier
from apps.core.models import TimeStampedModel, UUIDModel
from apps.destinations.models import City, Destination


class TransportMode(models.TextChoices):
    COACH = "COACH", "Coach / bus"
    MICROBUS = "MICROBUS", "Microbus"
    CAR = "CAR", "Private car"
    TRAIN = "TRAIN", "Train"
    FLIGHT = "FLIGHT", "Flight"
    FERRY = "FERRY", "Ferry / boat"
    OTHER = "OTHER", "Other"


class TransportType(TimeStampedModel):
    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True, blank=True)
    mode = models.CharField(max_length=10, choices=TransportMode.choices)
    description = models.CharField(max_length=200, blank=True)
    icon = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:70]
        super().save(*args, **kwargs)


class Vehicle(UUIDModel, TimeStampedModel):
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="vehicles")
    transport_type = models.ForeignKey(TransportType, on_delete=models.PROTECT,
                                       related_name="vehicles")
    name = models.CharField(max_length=120)
    registration = models.CharField(max_length=32, blank=True)
    seat_capacity = models.PositiveSmallIntegerField()
    luggage_capacity = models.PositiveSmallIntegerField(default=0)
    has_ac = models.BooleanField(default=True)
    amenities = models.JSONField(default=list, blank=True, help_text="List of short labels")
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(condition=Q(seat_capacity__gt=0), name="ck_vehicle_seats"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.seat_capacity} seats)"


class Route(TimeStampedModel):
    name = models.CharField(max_length=140, blank=True)
    origin_destination = models.ForeignKey(Destination, null=True, blank=True,
                                           on_delete=models.SET_NULL,
                                           related_name="routes_from")
    origin_city = models.ForeignKey(City, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="routes_from")
    destination = models.ForeignKey(Destination, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="routes_to")
    destination_city = models.ForeignKey(City, null=True, blank=True,
                                         on_delete=models.SET_NULL, related_name="routes_to")
    distance_km = models.PositiveIntegerField(null=True, blank=True)
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Routes"

    def __str__(self) -> str:
        return self.name or f"Route #{self.pk}"

    def clean(self):
        from django.core.exceptions import ValidationError

        if not (self.origin_destination or self.origin_city):
            raise ValidationError(_("A route needs an origin."))
        if not (self.destination or self.destination_city):
            raise ValidationError(_("A route needs a destination."))


class TransportService(UUIDModel, TimeStampedModel):
    """A scheduled, bookable transport departure used inside packages."""

    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT,
                                 related_name="transport_services")
    vehicle = models.ForeignKey(Vehicle, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="services")
    route = models.ForeignKey(Route, on_delete=models.PROTECT, related_name="services")
    name = models.CharField(max_length=140)
    departure_time = models.TimeField(null=True, blank=True)
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    weekday_mask = models.PositiveSmallIntegerField(
        default=127, help_text="Bit 0 = Monday … bit 6 = Sunday; 127 = daily"
    )
    price_per_seat = models.DecimalField(max_digits=12, decimal_places=2,
                                         validators=[MinValueValidator(Decimal("0"))])
    tax_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="BDT")
    cost_per_seat = models.DecimalField(max_digits=12, decimal_places=2,
                                        default=Decimal("0.00"),
                                        help_text="Internal supplier cost")
    seat_capacity = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["is_active", "route"])]

    def __str__(self) -> str:
        return self.name

    @property
    def seats(self) -> int:
        return self.seat_capacity or (self.vehicle.seat_capacity if self.vehicle else 0)


class TransportCapacitySlot(TimeStampedModel):
    transport_service = models.ForeignKey(TransportService, on_delete=models.PROTECT,
                                          related_name="capacity_slots")
    travel_date = models.DateField(db_index=True)
    departure_time = models.TimeField(default=time(0, 0))
    capacity = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        unique_together = [("transport_service", "travel_date", "departure_time")]
        ordering = ["travel_date", "departure_time"]

    def __str__(self) -> str:
        return f"{self.transport_service} {self.travel_date} {self.departure_time}"
