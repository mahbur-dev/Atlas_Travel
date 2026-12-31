"""Hotels, facilities, room types, meal plans and seasonal rates.

The hotel domain owns *what a property is*. Availability lives in `inventory`
as a per-night ledger shared by package and standalone hotel bookings.
"""
from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from apps.core.i18n import localized
from apps.core.models import TimeStampedModel, UUIDModel
from apps.destinations.models import City, Destination


class HotelStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"
    ARCHIVED = "ARCHIVED", "Archived"


class PropertyType(models.TextChoices):
    HOTEL = "HOTEL", "Hotel"
    RESORT = "RESORT", "Resort"
    GUESTHOUSE = "GUESTHOUSE", "Guest house"
    APARTMENT = "APARTMENT", "Serviced apartment"
    HOMESTAY = "HOMESTAY", "Homestay"
    VILLA = "VILLA", "Villa"


class HotelFacility(TimeStampedModel):
    """Property-level facility (pool, spa, airport shuttle) — see ADR-029."""

    name = models.CharField(max_length=80, unique=True)
    name_bn = models.CharField(max_length=80, blank=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    icon = models.CharField(max_length=40, blank=True)
    is_filterable = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "Hotel facilities"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:90]
        super().save(*args, **kwargs)


class Amenity(TimeStampedModel):
    """Room-level amenity (minibar, kettle, private bathroom)."""

    name = models.CharField(max_length=80, unique=True)
    name_bn = models.CharField(max_length=80, blank=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    category = models.CharField(max_length=40, blank=True)
    icon = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["category", "name"]
        verbose_name_plural = "Room amenities"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:90]
        super().save(*args, **kwargs)


class Hotel(UUIDModel, TimeStampedModel):
    name = models.CharField(max_length=160)
    name_bn = models.CharField(max_length=160, blank=True)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    destination = models.ForeignKey(Destination, on_delete=models.PROTECT,
                                    related_name="hotels")
    city = models.ForeignKey(City, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="hotels")
    property_type = models.CharField(max_length=16, choices=PropertyType.choices,
                                     default=PropertyType.HOTEL)
    star_rating = models.PositiveSmallIntegerField(
        default=3, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    address = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    phone = models.CharField(max_length=24, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)

    short_description = models.CharField(max_length=220, blank=True)
    short_description_bn = models.CharField(max_length=220, blank=True)
    description = models.TextField(blank=True)
    description_bn = models.TextField(blank=True)

    check_in_time = models.TimeField(default="14:00")
    check_out_time = models.TimeField(default="12:00")
    child_age_max = models.PositiveSmallIntegerField(
        default=11, help_text="Property override for the child age band."
    )
    infant_age_max = models.PositiveSmallIntegerField(default=1)
    tax_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("5.00"))

    #: List of {days_before, penalty_pct}; empty means "use the platform default".
    cancellation_policy = models.JSONField(default=list, blank=True)

    facilities = models.ManyToManyField(HotelFacility, through="HotelFacilityLink",
                                        related_name="hotels", blank=True)
    hero_image = models.ImageField(upload_to="hotels/", blank=True, null=True)

    status = models.CharField(max_length=10, choices=HotelStatus.choices,
                              default=HotelStatus.DRAFT, db_index=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="+")
    is_featured = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=100)

    meta_title = models.CharField(max_length=160, blank=True)
    meta_description = models.CharField(max_length=320, blank=True)
    meta_title_bn = models.CharField(max_length=160, blank=True)
    meta_description_bn = models.CharField(max_length=320, blank=True)

    class Meta:
        ordering = ["sort_order", "name"]
        indexes = [
            models.Index(fields=["status", "destination"]),
            models.Index(fields=["status", "star_rating"]),
        ]
        permissions = [("verify_hotel", "Can verify and publish a hotel")]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:180]
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("hotels:detail", kwargs={"slug": self.slug})

    @property
    def display_name(self) -> str:
        return localized(self.name, self.name_bn)

    @property
    def display_short_description(self) -> str:
        return localized(self.short_description, self.short_description_bn)

    @property
    def display_description(self) -> str:
        return localized(self.description, self.description_bn)

    @property
    def display_meta_title(self) -> str:
        return localized(self.meta_title, self.meta_title_bn).strip() or self.display_name

    @property
    def display_meta_description(self) -> str:
        return (
            localized(self.meta_description, self.meta_description_bn).strip()
            or self.display_short_description
            or self.display_description[:160]
        )

    @property
    def is_bookable(self) -> bool:
        return self.status == HotelStatus.ACTIVE and self.room_types.filter(is_active=True).exists()

    def verify(self, user) -> None:
        self.status = HotelStatus.ACTIVE
        self.verified_at = timezone.now()
        self.verified_by = user
        self.save(update_fields=["status", "verified_at", "verified_by", "updated_at"])

    @property
    def effective_cancellation_policy(self) -> list[dict]:
        if self.cancellation_policy:
            return self.cancellation_policy
        from django.conf import settings

        return settings.ATLAS["HOTEL_CANCEL_POLICY_DEFAULT"]


class HotelFacilityLink(models.Model):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE)
    facility = models.ForeignKey(HotelFacility, on_delete=models.CASCADE)
    note = models.CharField(max_length=120, blank=True)
    is_free = models.BooleanField(default=True)

    class Meta:
        unique_together = [("hotel", "facility")]

    def __str__(self) -> str:
        return f"{self.hotel.name} — {self.facility.name}"


class HotelImage(TimeStampedModel):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="hotels/gallery/")
    caption = models.CharField(max_length=160, blank=True)
    alt_text = models.CharField(max_length=255, blank=True)
    alt_text_bn = models.CharField(max_length=255, blank=True)
    is_cover = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self) -> str:
        return self.caption or f"Image for {self.hotel.name}"

    @property
    def display_alt(self) -> str:
        return localized(self.alt_text, self.alt_text_bn).strip() or self.caption.strip() or self.hotel.display_name


class MealPlan(TimeStampedModel):
    code = models.CharField(max_length=20, unique=True, help_text="EP, CP, MAP, AP")
    name = models.CharField(max_length=60)
    description = models.CharField(max_length=200, blank=True)
    price_per_person_per_night = models.DecimalField(max_digits=10, decimal_places=2,
                                                     default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="BDT")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class RoomType(UUIDModel, TimeStampedModel):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name="room_types")
    name = models.CharField(max_length=80)
    name_bn = models.CharField(max_length=80, blank=True)
    code = models.CharField(max_length=20, help_text="Unique within the hotel, e.g. DLX")
    description = models.TextField(blank=True)
    description_bn = models.TextField(blank=True)

    max_adults = models.PositiveSmallIntegerField(default=2,
                                                  validators=[MinValueValidator(1)])
    max_children = models.PositiveSmallIntegerField(default=1)
    max_occupancy = models.PositiveSmallIntegerField(default=3,
                                                     validators=[MinValueValidator(1)])
    bed_configuration = models.CharField(max_length=80, blank=True,
                                         help_text="e.g. 1 king or 2 twin")
    size_sqm = models.PositiveSmallIntegerField(null=True, blank=True)

    base_price = models.DecimalField(max_digits=12, decimal_places=2,
                                     validators=[MinValueValidator(Decimal("0.00"))])
    currency = models.CharField(max_length=3, default="BDT")
    default_inventory = models.PositiveSmallIntegerField(
        default=0, help_text="Rooms created per night when no explicit ledger row exists."
    )
    extra_bed_price = models.DecimalField(max_digits=10, decimal_places=2,
                                          default=Decimal("0.00"))
    max_extra_beds = models.PositiveSmallIntegerField(default=1)
    meal_plans = models.ManyToManyField(MealPlan, blank=True, related_name="room_types")
    amenities = models.ManyToManyField(Amenity, blank=True, related_name="room_types")
    #: List of {days_before, penalty_pct}; empty means "use the hotel policy".
    cancellation_policy = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "name"]
        unique_together = [("hotel", "code")]
        constraints = [
            models.CheckConstraint(condition=Q(max_adults__gte=1), name="ck_roomtype_adults"),
            models.CheckConstraint(
                condition=Q(max_occupancy__gte=1) & Q(max_occupancy__lte=12),
                name="ck_roomtype_occupancy_range",
            ),
            models.CheckConstraint(condition=Q(base_price__gte=0), name="ck_roomtype_price_nonneg"),
        ]

    def __str__(self) -> str:
        return f"{self.hotel.name} — {self.name}"

    @property
    def display_name(self) -> str:
        return localized(self.name, self.name_bn)

    @property
    def display_description(self) -> str:
        return localized(self.description, self.description_bn)

    def clean(self):
        if self.max_occupancy < self.max_adults:
            raise ValidationError({"max_occupancy": _("Occupancy cannot be below adult capacity.")})
        if self.max_occupancy > self.max_adults + self.max_children:
            raise ValidationError(
                {"max_occupancy": _("Occupancy cannot exceed adults + children.")}
            )

    @property
    def effective_cancellation_policy(self) -> list[dict]:
        return self.cancellation_policy or self.hotel.effective_cancellation_policy

    def rooms_for(self, adults: int, children: int) -> int:
        """Rooms needed for a party, honouring adult and child capacity separately."""
        adults = max(adults, 1)
        per_adult = max(self.max_adults, 1)
        per_child = max(self.max_children, 1)
        by_adults = -(-adults // per_adult)  # ceil division
        if children <= 0:
            return by_adults
        by_children = -(-children // per_child)
        return max(by_adults, by_children)


class RoomRate(TimeStampedModel):
    """Date-ranged nightly rate; the most specific active row wins."""

    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE, related_name="rates")
    meal_plan = models.ForeignKey(MealPlan, null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="rates")
    name = models.CharField(max_length=80, blank=True, help_text="e.g. Eid peak 2027")
    date_from = models.DateField()
    date_to = models.DateField()
    price_per_night = models.DecimalField(max_digits=12, decimal_places=2,
                                          validators=[MinValueValidator(Decimal("0.00"))])
    currency = models.CharField(max_length=3, default="BDT")
    min_nights = models.PositiveSmallIntegerField(default=1)
    priority = models.SmallIntegerField(default=0, help_text="Higher wins on overlap.")
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["-priority", "date_from"]
        constraints = [
            models.CheckConstraint(condition=Q(date_to__gte=models.F("date_from")),
                                   name="ck_roomrate_date_order"),
            models.CheckConstraint(condition=Q(price_per_night__gte=0),
                                   name="ck_roomrate_price_nonneg"),
        ]
        indexes = [models.Index(fields=["room_type", "date_from", "date_to"])]

    def __str__(self) -> str:
        return f"{self.room_type} {self.date_from}→{self.date_to} @ {self.price_per_night}"

    def covers(self, stay_date) -> bool:
        return self.date_from <= stay_date <= self.date_to
