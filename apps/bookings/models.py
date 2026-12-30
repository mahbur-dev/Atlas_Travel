"""The booking aggregate: one table for packages and hotel stays (ADR-025)."""
from __future__ import annotations

import hashlib
import json
import secrets
from datetime import timezone as dt_timezone
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.enums import (
    BookingStatus,
    BookingType,
    Locale,
    PaymentStatus,
    ProductType,
)
from apps.core.encrypted import EncryptedCharField
from apps.core.models import TimeStampedModel, UUIDModel


def generate_reference() -> str:
    year = timezone.localdate().year
    return f"ATL-{year}-{secrets.randbelow(900000) + 100000}"


class Booking(UUIDModel, TimeStampedModel):
    reference = models.CharField(max_length=24, unique=True, default=generate_reference,
                                 db_index=True)
    product_type = models.CharField(max_length=10, choices=ProductType.choices,
                                    default=ProductType.PACKAGE, db_index=True)
    booking_type = models.CharField(max_length=10, choices=BookingType.choices,
                                    default=BookingType.INSTANT)
    status = models.CharField(max_length=32, choices=BookingStatus.choices,
                              default=BookingStatus.DRAFT, db_index=True)
    payment_status = models.CharField(max_length=20, choices=PaymentStatus.choices,
                                      default=PaymentStatus.PENDING, db_index=True)

    customer = models.ForeignKey("accounts.User", null=True, blank=True,
                                 on_delete=models.SET_NULL, related_name="bookings")
    agency = models.ForeignKey("agencies.Agency", null=True, blank=True,
                               on_delete=models.SET_NULL, related_name="bookings")
    created_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")

    # What was sold
    package_version = models.ForeignKey("packages.PackageVersion", null=True, blank=True,
                                        on_delete=models.PROTECT,
                                        related_name="bookings")
    departure = models.ForeignKey("packages.PackageDeparture", null=True, blank=True,
                                  on_delete=models.PROTECT, related_name="bookings")
    # OneToOne, not ForeignKey: MySQL enforces a unique index so a quote can never
    # produce two bookings even if two workers race (audit finding C).
    quote = models.OneToOneField("quotes.Quote", null=True, blank=True,
                                 on_delete=models.PROTECT, related_name="booking")
    is_custom = models.BooleanField(default=False)
    hotel = models.ForeignKey("hotels.Hotel", null=True, blank=True,
                              on_delete=models.PROTECT, related_name="bookings")
    activity = models.ForeignKey("experiences.Activity", null=True, blank=True,
                                 on_delete=models.PROTECT, related_name="bookings")
    experience_session = models.ForeignKey("experiences.ExperienceSession", null=True,
                                           blank=True, on_delete=models.PROTECT,
                                           related_name="bookings")
    transport_service = models.ForeignKey("transport.TransportService", null=True, blank=True,
                                          on_delete=models.PROTECT, related_name="bookings")
    guide = models.ForeignKey("experiences.Guide", null=True, blank=True,
                              on_delete=models.PROTECT, related_name="bookings")
    quantity = models.PositiveSmallIntegerField(default=1)

    # Who is travelling
    contact_name = models.CharField(max_length=160)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=24, blank=True)
    adults = models.PositiveSmallIntegerField(default=1, validators=[])
    children = models.PositiveSmallIntegerField(default=0)
    infants = models.PositiveSmallIntegerField(default=0)
    rooms_total = models.PositiveSmallIntegerField(default=0)
    check_in = models.DateField(null=True, blank=True)
    check_out = models.DateField(null=True, blank=True)
    departure_date = models.DateField(null=True, blank=True)
    return_date = models.DateField(null=True, blank=True)

    # Money (selling side only; cost lives in PriceSnapshot and is internal)
    currency = models.CharField(max_length=3, default="BDT")
    fx_rate = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    base_currency = models.CharField(max_length=3, blank=True)
    subtotal_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                          default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                          default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    service_fee_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                             default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                       default=Decimal("0.00"))
    amount_paid = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"),
                                      help_text="Cached sum of applied allocations (Rev 1.2 §5)")
    coupon = models.ForeignKey("pricing.Coupon", null=True, blank=True,
                               on_delete=models.SET_NULL, related_name="bookings")
    coupon_code = models.CharField(max_length=32, blank=True)

    special_requests = models.TextField(blank=True)
    locale = models.CharField(max_length=5, choices=Locale.choices, default=Locale.EN)
    source = models.CharField(max_length=20, default="WEB")
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)

    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=255, blank=True)
    rescheduled_from = models.ForeignKey("self", null=True, blank=True,
                                        on_delete=models.SET_NULL, related_name="rescheduled_to")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["agency", "status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(total_amount__gte=0) & Q(amount_paid__gte=0),
                name="ck_booking_amounts_nonneg",
            ),
            models.CheckConstraint(condition=Q(adults__gte=1), name="ck_booking_adults"),
            models.CheckConstraint(
                condition=(
                    Q(product_type="PACKAGE", is_custom=False,
                      package_version__isnull=False, quote__isnull=True,
                      activity__isnull=True, experience_session__isnull=True,
                      transport_service__isnull=True, guide__isnull=True)
                    | Q(product_type="PACKAGE", is_custom=True,
                        package_version__isnull=True, quote__isnull=False,
                        activity__isnull=True, experience_session__isnull=True,
                        transport_service__isnull=True, guide__isnull=True)
                    | Q(product_type="HOTEL", package_version__isnull=True,
                        activity__isnull=True, experience_session__isnull=True,
                        transport_service__isnull=True, guide__isnull=True)
                    | Q(product_type__in=["ACTIVITY", "EXCURSION"],
                        activity__isnull=False, package_version__isnull=True,
                        quote__isnull=True, experience_session__isnull=True,
                        transport_service__isnull=True, guide__isnull=True)
                    | Q(product_type="EXPERIENCE", experience_session__isnull=False,
                        package_version__isnull=True, quote__isnull=True,
                        activity__isnull=True, transport_service__isnull=True,
                        guide__isnull=True)
                    | Q(product_type="TRANSFER", transport_service__isnull=False,
                        package_version__isnull=True, quote__isnull=True,
                        activity__isnull=True, experience_session__isnull=True,
                        guide__isnull=True)
                    | Q(product_type="GUIDE", guide__isnull=False,
                        package_version__isnull=True, quote__isnull=True,
                        activity__isnull=True, experience_session__isnull=True,
                        transport_service__isnull=True)
                ),
                name="ck_booking_product_reference",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="ck_booking_quantity_positive",
            ),
            models.CheckConstraint(
                condition=(~Q(product_type__in=["PACKAGE", "HOTEL"]) | Q(quantity=1)),
                name="ck_booking_quantity_one_for_legacy",
            ),
            models.CheckConstraint(
                condition=Q(check_out__isnull=True, check_in__isnull=True)
                | Q(check_out__isnull=True)
                | Q(check_in__isnull=True)
                | Q(check_out__gt=models.F("check_in")),
                name="ck_booking_stay_dates",
            ),
            # WP-05.2 — hotel-only and package-only states cannot cross over.
            models.CheckConstraint(
                condition=(
                    ~Q(status__in=["CHECKED_IN", "CHECKED_OUT", "NO_SHOW"])
                    | Q(product_type="HOTEL")
                ),
                name="ck_booking_hotel_states",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status__in=["IN_PROGRESS"])
                    | Q(product_type="PACKAGE")
                ),
                name="ck_booking_package_states",
            ),
        ]
        permissions = [
            ("operate_stay", "Can check in, check out or mark a booking no-show"),
        ]

    def __str__(self) -> str:
        return self.reference

    def get_absolute_url(self) -> str:
        return reverse("bookings:detail", kwargs={"reference": self.reference})

    @property
    def is_package(self) -> bool:
        return self.product_type == ProductType.PACKAGE

    @property
    def is_hotel(self) -> bool:
        return self.product_type == ProductType.HOTEL

    @property
    def is_activity(self) -> bool:
        return self.product_type == ProductType.ACTIVITY

    @property
    def is_experience(self) -> bool:
        return self.product_type == ProductType.EXPERIENCE

    @property
    def is_transfer(self) -> bool:
        return self.product_type == ProductType.TRANSFER

    @property
    def is_guide(self) -> bool:
        return self.product_type == ProductType.GUIDE

    @property
    def is_excursion(self) -> bool:
        return self.product_type == ProductType.EXCURSION

    @property
    def outstanding_amount(self) -> Decimal:
        return max(self.total_amount - self.amount_paid, Decimal("0.00"))

    @property
    def is_paid(self) -> bool:
        return self.amount_paid >= self.total_amount and self.total_amount > 0

    @property
    def can_be_cancelled(self) -> bool:
        return self.status in {
            BookingStatus.PENDING_PAYMENT,
            BookingStatus.CONFIRMED,
            BookingStatus.PAYMENT_RECEIVED_UNFULFILLED,
        }

    @property
    def nights(self) -> int:
        if self.check_in and self.check_out:
            return max((self.check_out - self.check_in).days, 0)
        return 0

    def clean(self):
        if self.product_type == ProductType.PACKAGE and not self.is_custom:
            if self.package_version_id is None:
                raise ValidationError(_("A package booking needs a package version."))
        if self.is_custom and self.quote_id is None:
            raise ValidationError(_("A custom booking needs its accepted quote."))
        if self.product_type == ProductType.HOTEL:
            if not (self.check_in and self.check_out):
                raise ValidationError(_("A hotel booking needs check-in and check-out dates."))
            if self.package_version_id:
                raise ValidationError(_("A hotel booking cannot reference a package version."))
        new_product_fields = (
            self.activity_id, self.experience_session_id,
            self.transport_service_id, self.guide_id,
        )
        if self.product_type in (ProductType.PACKAGE, ProductType.HOTEL):
            if any(value is not None for value in new_product_fields):
                raise ValidationError(
                    _("A package or hotel booking cannot reference a capacity product.")
                )
            if self.quantity != 1:
                raise ValidationError(
                    _("A package or hotel booking quantity is fixed at one.")
                )
        if self.product_type in (ProductType.ACTIVITY, ProductType.EXCURSION):
            if self.activity_id is None:
                raise ValidationError(_("An activity booking needs its activity."))
            if any(value is not None for value in
                   (self.experience_session_id, self.transport_service_id, self.guide_id)):
                raise ValidationError(_("Only one product reference may be set."))
            if self.package_version_id or self.quote_id:
                raise ValidationError(_("An activity booking cannot reference a package or quote."))
            if not (self.departure_date and self.return_date):
                raise ValidationError(_("An activity booking needs its service date."))
            if self.activity.product_kind != self.product_type:
                raise ValidationError(_("The activity kind does not match the product type."))
            if self.quantity != 1:
                raise ValidationError(_("Activity quantity is fixed at one."))
        if self.product_type == ProductType.EXPERIENCE:
            if self.experience_session_id is None:
                raise ValidationError(_("An experience booking needs its session."))
            if any(value is not None for value in
                   (self.activity_id, self.transport_service_id, self.guide_id)):
                raise ValidationError(_("Only one product reference may be set."))
            if self.package_version_id or self.quote_id:
                raise ValidationError(_("An experience booking cannot reference a package or quote."))
            if not (self.departure_date and self.return_date):
                raise ValidationError(_("An experience booking needs its service date."))
            if self.quantity != 1:
                raise ValidationError(_("Experience quantity is fixed at one."))
        if self.product_type == ProductType.TRANSFER:
            if self.transport_service_id is None:
                raise ValidationError(_("A transfer booking needs its transport service."))
            if any(value is not None for value in
                   (self.activity_id, self.experience_session_id, self.guide_id)):
                raise ValidationError(_("Only one product reference may be set."))
            if self.package_version_id or self.quote_id:
                raise ValidationError(_("A transfer booking cannot reference a package or quote."))
            if not (self.departure_date and self.return_date):
                raise ValidationError(_("A transfer booking needs its travel date."))
            if self.quantity is None or self.quantity < max(self.adults + self.children, 1):
                raise ValidationError(_("Transfer quantity must cover all travelers."))
        if self.product_type == ProductType.GUIDE:
            if self.guide_id is None:
                raise ValidationError(_("A guide booking needs its guide."))
            if any(value is not None for value in
                   (self.activity_id, self.experience_session_id,
                    self.transport_service_id)):
                raise ValidationError(_("Only one product reference may be set."))
            if self.package_version_id or self.quote_id:
                raise ValidationError(_("A guide booking cannot reference a package or quote."))
            if not (self.departure_date and self.return_date):
                raise ValidationError(_("A guide booking needs its date range."))
            if self.quantity is None or self.quantity < 1:
                raise ValidationError(_("Guide quantity must be at least one day."))
        # WP-05.2 — product-specific states cannot be applied to the wrong product.
        from .transitions import product_allows

        if self.status and not product_allows(self, str(self.status)):
            raise ValidationError(
                _("This status cannot be applied to this product type.")
            )

    # -- state transitions (all write history) -----------------------------
    def set_status(self, new_status: str, *, actor=None, reason: str = "") -> None:
        """Move the booking through the explicit matrix; history is the audit trail."""
        new_status = str(new_status)
        if new_status == self.status:
            return
        from .transitions import validate_transition

        validate_transition(self, new_status)
        previous = self.status
        self.status = new_status
        self.save(update_fields=["status", "updated_at"])
        BookingStatusHistory.objects.create(
            booking=self, from_status=previous, to_status=new_status,
            actor=actor, reason=reason[:255],
        )


class BookingRoom(TimeStampedModel):
    """One room line. Ties a reservation to its hotel component (ADR-038)."""

    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="rooms")
    hotel_component = models.ForeignKey("packages.PackageHotelComponent", null=True, blank=True,
                                        on_delete=models.PROTECT, related_name="booking_rooms")
    hotel = models.ForeignKey("hotels.Hotel", on_delete=models.PROTECT, related_name="booking_rooms")
    room_type = models.ForeignKey("hotels.RoomType", on_delete=models.PROTECT,
                                  related_name="booking_rooms")
    rooms = models.PositiveSmallIntegerField(default=1)
    check_in = models.DateField()
    check_out = models.DateField()
    adults = models.PositiveSmallIntegerField(default=2)
    children = models.PositiveSmallIntegerField(default=0)
    meal_plan = models.ForeignKey("hotels.MealPlan", null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="+")
    nightly_rate = models.DecimalField(max_digits=12, decimal_places=2,
                                       default=Decimal("0.00"))
    line_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    rate_snapshot = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["booking", "check_in"]
        constraints = [
            models.CheckConstraint(condition=Q(check_out__gt=models.F("check_in")),
                                   name="ck_bookingroom_dates"),
            models.CheckConstraint(condition=Q(rooms__gte=1), name="ck_bookingroom_rooms"),
        ]

    def __str__(self) -> str:
        return f"{self.booking.reference} — {self.room_type.name}"

    @property
    def nights(self) -> int:
        return max((self.check_out - self.check_in).days, 0)

    def clean(self):
        if self.hotel_component_id and self.booking.product_type != ProductType.PACKAGE:
            raise ValidationError(_("Only package bookings carry hotel components."))


class TravelerType(models.TextChoices):
    ADULT = "ADULT", "Adult"
    CHILD = "CHILD", "Child"
    INFANT = "INFANT", "Infant"


class BookingTraveler(TimeStampedModel):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="travelers")
    traveler_type = models.CharField(max_length=8, choices=TravelerType.choices,
                                     default=TravelerType.ADULT)
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    nationality = models.CharField(max_length=2, blank=True)
    passport_number = EncryptedCharField(max_length=512, blank=True)
    passport_expiry = models.DateField(null=True, blank=True)
    is_lead = models.BooleanField(default=False)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["booking", "-is_lead", "pk"]
        permissions = [
            ("view_pii", "Can reveal full identity-document numbers"),
        ]

    def __str__(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def masked_passport(self) -> str:
        if not self.passport_number:
            return ""
        return f"{'*' * max(len(self.passport_number) - 4, 0)}{self.passport_number[-4:]}"


class BookingStatusHistory(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="status_history")
    from_status = models.CharField(max_length=32, blank=True)
    to_status = models.CharField(max_length=32)
    actor = models.ForeignKey("accounts.User", null=True, blank=True,
                              on_delete=models.SET_NULL, related_name="+")
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Booking status history"

    def __str__(self) -> str:
        return f"{self.booking.reference}: {self.from_status} → {self.to_status}"


class PriceSnapshot(models.Model):
    """Immutable record of exactly how a booking was priced (PACKAGE_ENGINE §8).

    The ``cost_*`` and ``margin_*`` columns are internal and are never serialized
    (ADR-028); contract tests assert their absence from API payloads.
    """

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="price_snapshot")
    product_type = models.CharField(max_length=10, choices=ProductType.choices)
    package_version = models.ForeignKey("packages.PackageVersion", null=True, blank=True,
                                        on_delete=models.SET_NULL, related_name="+")
    hotel = models.ForeignKey("hotels.Hotel", null=True, blank=True,
                              on_delete=models.SET_NULL, related_name="+")
    activity = models.ForeignKey("experiences.Activity", null=True, blank=True,
                                 on_delete=models.PROTECT, related_name="+")
    experience_session = models.ForeignKey("experiences.ExperienceSession", null=True,
                                           blank=True, on_delete=models.PROTECT,
                                           related_name="+")
    transport_service = models.ForeignKey("transport.TransportService", null=True, blank=True,
                                          on_delete=models.PROTECT, related_name="+")
    guide = models.ForeignKey("experiences.Guide", null=True, blank=True,
                              on_delete=models.PROTECT, related_name="+")
    currency = models.CharField(max_length=3)
    fx_rate = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    base_currency = models.CharField(max_length=3, blank=True)

    base_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                          default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    service_fee_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                             default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))

    # internal — never serialized
    cost_total_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                            default=Decimal("0.00"))
    cost_breakdown = models.JSONField(default=dict, blank=True)
    margin_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                        default=Decimal("0.00"))
    margin_pct = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal("0.00"))

    price_book_id = models.IntegerField(null=True, blank=True)
    price_book_name = models.CharField(max_length=120, blank=True)
    rule_kind = models.CharField(max_length=10, blank=True)
    price_components = models.JSONField(default=list, blank=True)
    inputs_hash = models.CharField(max_length=64, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Snapshot {self.booking.reference}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError("PriceSnapshot is immutable.")
        if not self.inputs_hash:
            self.inputs_hash = self.compute_hash()
        super().save(*args, **kwargs)

    def compute_hash(self) -> str:
        payload = {
            "booking": self.booking.reference,
            "currency": self.currency,
            "base": str(self.base_amount),
            "discount": str(self.discount_amount),
            "tax": str(self.tax_amount),
            "fee": str(self.service_fee_amount),
            "total": str(self.total_amount),
            "components": self.price_components,
            "price_book": self.price_book_id,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True,
                                         default=str).encode()).hexdigest()


class CustomPackageSnapshot(models.Model):
    """Immutable snapshot of a custom quote converted into a booking (Rev 1.2 §4)."""

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE,
                                   related_name="custom_snapshot")
    quote = models.ForeignKey("quotes.Quote", on_delete=models.PROTECT, related_name="snapshots")
    itinerary_snapshot = models.JSONField(default=dict)
    component_snapshot = models.JSONField(default=dict)
    pricing_snapshot = models.JSONField(default=dict)
    content_hash = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Custom snapshot {self.booking.reference}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError("CustomPackageSnapshot is immutable.")
        if not self.content_hash:
            payload = {
                "itinerary": self.itinerary_snapshot,
                "components": self.component_snapshot,
                "pricing": self.pricing_snapshot,
            }
            self.content_hash = hashlib.sha256(
                json.dumps(payload, sort_keys=True, default=str).encode()
            ).hexdigest()
        super().save(*args, **kwargs)


class CancellationStatus(models.TextChoices):
    REQUESTED = "REQUESTED", "Requested"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    COMPLETED = "COMPLETED", "Completed"


class CancellationRequest(UUIDModel, TimeStampedModel):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE,
                                related_name="cancellation_requests")
    requested_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                     on_delete=models.SET_NULL, related_name="+")
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=CancellationStatus.choices,
                              default=CancellationStatus.REQUESTED, db_index=True)
    days_before_departure = models.IntegerField(default=0)
    penalty_pct = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    penalty_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                         default=Decimal("0.00"))
    refund_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                        default=Decimal("0.00"))
    reviewed_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Cancellation {self.booking.reference} [{self.status}]"
