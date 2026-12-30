"""Pricing primitives: currencies, FX rates, price books, rules and coupons.

Booking-time price snapshots live in ``bookings`` (they belong to a booking);
this module owns the *catalogue-time* pricing configuration.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.enums import PriceSegment
from apps.core.models import TimeStampedModel, UUIDModel


class Currency(TimeStampedModel):
    code = models.CharField(max_length=3, unique=True)
    name = models.CharField(max_length=60)
    symbol = models.CharField(max_length=6, blank=True)
    decimal_places = models.PositiveSmallIntegerField(default=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        verbose_name_plural = "Currencies"

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class FxRateSource(models.TextChoices):
    CENTRAL_BANK = "CENTRAL_BANK", "Central bank"
    MANUAL = "MANUAL", "Manual entry"
    CONTRACT = "CONTRACT", "Contract rate"


class FxRate(TimeStampedModel):
    """An effective-dated exchange rate. Future rates never apply retroactively."""

    base_currency = models.CharField(max_length=3, db_index=True)
    quote_currency = models.CharField(max_length=3, db_index=True)
    rate = models.DecimalField(max_digits=20, decimal_places=8,
                               validators=[MinValueValidator(Decimal("0.00000001"))])
    effective_date = models.DateField(default=timezone.localdate, db_index=True)
    source = models.CharField(max_length=16, choices=FxRateSource.choices,
                              default=FxRateSource.MANUAL)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="fx_rates")

    class Meta:
        ordering = ["-effective_date"]
        unique_together = [("base_currency", "quote_currency", "effective_date")]
        indexes = [models.Index(fields=["base_currency", "quote_currency", "effective_date"])]
        permissions = [("manage_fxrate", "Can create manual FX rates")]

    def __str__(self) -> str:
        return f"{self.base_currency}/{self.quote_currency} {self.rate} @ {self.effective_date}"

    def clean(self):
        if self.base_currency == self.quote_currency:
            raise ValidationError(_("Base and quote currency must differ."))
        if self.effective_date > timezone.localdate() + timezone.timedelta(days=365):
            raise ValidationError(_("An FX rate may not be dated more than a year ahead."))


class DateScope(models.TextChoices):
    TRAVEL_DATE = "TRAVEL_DATE", "Applies to the travel date"
    BOOKING_DATE = "BOOKING_DATE", "Applies to the booking date"


class PriceBook(UUIDModel, TimeStampedModel):
    """A priced set of package rules for a segment, currency and validity window."""

    name = models.CharField(max_length=120)
    segment = models.CharField(max_length=3, choices=PriceSegment.choices,
                               default=PriceSegment.B2C, db_index=True)
    currency = models.CharField(max_length=3, default="BDT")
    valid_from = models.DateField()
    valid_to = models.DateField()
    date_scope = models.CharField(max_length=12, choices=DateScope.choices,
                                  default=DateScope.TRAVEL_DATE)
    priority = models.SmallIntegerField(default=100, help_text="Higher wins.")
    agency = models.ForeignKey("agencies.Agency", null=True, blank=True,
                               on_delete=models.CASCADE, related_name="price_books")
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-priority", "-valid_from"]
        constraints = [
            models.CheckConstraint(condition=Q(valid_to__gte=models.F("valid_from")),
                                   name="ck_pricebook_validity"),
            models.CheckConstraint(
                condition=Q(segment="B2B") | Q(agency__isnull=True),
                name="ck_pricebook_b2c_has_no_agency",
            ),
        ]
        indexes = [models.Index(fields=["segment", "currency", "is_active"])]

    def __str__(self) -> str:
        return f"{self.name} ({self.segment} {self.currency})"

    def is_valid_on(self, travel_date: date, booking_date: date | None = None) -> bool:
        scoped = travel_date if self.date_scope == DateScope.TRAVEL_DATE else (
            booking_date or timezone.localdate()
        )
        return self.valid_from <= scoped <= self.valid_to and self.is_active


class PriceRuleKind(models.TextChoices):
    BASE = "BASE", "Base price"
    SEASONAL = "SEASONAL", "Seasonal adjustment"
    PROMO = "PROMO", "Promotion"


class PriceBookRule(TimeStampedModel):
    """An ordered adjustment inside a price book.

    Precedence is explicit: PROMO overrides SEASONAL overrides BASE. Within a
    kind the highest ``priority`` wins; no weighted scoring is used (ADR-018).
    """

    price_book = models.ForeignKey(PriceBook, on_delete=models.CASCADE, related_name="rules")
    kind = models.CharField(max_length=10, choices=PriceRuleKind.choices)
    name = models.CharField(max_length=120, blank=True)
    package_version = models.ForeignKey("packages.PackageVersion", null=True, blank=True,
                                        on_delete=models.CASCADE, related_name="price_rules")
    activity = models.ForeignKey("experiences.Activity", null=True, blank=True,
                                 on_delete=models.CASCADE, related_name="price_rules")
    transport_service = models.ForeignKey("transport.TransportService", null=True, blank=True,
                                          on_delete=models.CASCADE, related_name="price_rules")
    guide = models.ForeignKey("experiences.Guide", null=True, blank=True,
                              on_delete=models.CASCADE, related_name="price_rules")
    departure_date_from = models.DateField(null=True, blank=True)
    departure_date_to = models.DateField(null=True, blank=True)
    adjustment_pct = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"),
                                         help_text="Positive = surcharge, negative = discount")
    fixed_amount = models.DecimalField(max_digits=12, decimal_places=2,
                                       default=Decimal("0.00"))
    priority = models.SmallIntegerField(default=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["kind", "-priority"]
        constraints = [
            models.CheckConstraint(
                condition=Q(departure_date_to__isnull=True)
                | Q(departure_date_from__isnull=True)
                | Q(departure_date_to__gte=models.F("departure_date_from")),
                name="ck_pricerule_date_order",
            ),
            models.CheckConstraint(
                condition=(
                    Q(package_version__isnull=True, activity__isnull=True,
                      transport_service__isnull=True, guide__isnull=True)
                    | Q(package_version__isnull=False, activity__isnull=True,
                        transport_service__isnull=True, guide__isnull=True)
                    | Q(package_version__isnull=True, activity__isnull=False,
                        transport_service__isnull=True, guide__isnull=True)
                    | Q(package_version__isnull=True, activity__isnull=True,
                        transport_service__isnull=False, guide__isnull=True)
                    | Q(package_version__isnull=True, activity__isnull=True,
                        transport_service__isnull=True, guide__isnull=False)
                ),
                name="ck_pricebookrule_single_product_fk",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} {self.adjustment_pct}% / {self.fixed_amount}"

    def applies_on(self, travel_date: date) -> bool:
        if not self.is_active:
            return False
        if self.departure_date_from and travel_date < self.departure_date_from:
            return False
        if self.departure_date_to and travel_date > self.departure_date_to:
            return False
        return True


class Coupon(TimeStampedModel):
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=120, blank=True)
    discount_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2,
                                          default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="BDT")
    min_spend = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    valid_from = models.DateTimeField()
    valid_to = models.DateTimeField()
    max_uses = models.PositiveIntegerField(default=0, help_text="0 = unlimited")
    used_count = models.PositiveIntegerField(default=0)
    max_uses_per_customer = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["-valid_from"]
        constraints = [
            models.CheckConstraint(condition=Q(valid_to__gte=models.F("valid_from")),
                                   name="ck_coupon_validity"),
            models.CheckConstraint(condition=Q(discount_pct__gte=0) & Q(discount_pct__lte=100),
                                   name="ck_coupon_pct_range"),
        ]

    def __str__(self) -> str:
        return self.code

    def is_redeemable(self, now=None) -> bool:
        now = now or timezone.now()
        if not self.is_active or not (self.valid_from <= now <= self.valid_to):
            return False
        return self.max_uses == 0 or self.used_count < self.max_uses

    def discount_for(self, amount: Decimal) -> Decimal:
        from apps.core.money import money

        if amount < self.min_spend:
            return Decimal("0.00")
        by_pct = money(amount * self.discount_pct / Decimal("100"))
        return min(max(by_pct, money(self.discount_amount)), money(amount))
