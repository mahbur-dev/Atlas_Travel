"""Quote requests and proposals (Flow B), including custom itineraries."""
from __future__ import annotations

import secrets
from decimal import Decimal

from django.db import models
from django.utils import timezone

from apps.core.enums import QuoteStatus
from apps.core.models import TimeStampedModel, UUIDModel


def quote_reference() -> str:
    return f"QT-{timezone.localdate():%Y%m}-{secrets.token_hex(3).upper()}"


class QuoteRequest(UUIDModel, TimeStampedModel):
    reference = models.CharField(max_length=24, unique=True, default=quote_reference)
    #: Token rendered into the public request form. A double submit of the same
    #: form returns the first request instead of filing a duplicate; NULL means
    #: the row was created outside the form (admin, service, API).
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    customer = models.ForeignKey("accounts.User", null=True, blank=True,
                                 on_delete=models.SET_NULL, related_name="quote_requests")
    agency = models.ForeignKey("agencies.Agency", null=True, blank=True,
                               on_delete=models.SET_NULL, related_name="quote_requests")
    package = models.ForeignKey("packages.Package", null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="quote_requests")
    destination = models.ForeignKey("destinations.Destination", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="quote_requests")
    contact_name = models.CharField(max_length=160)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=24, blank=True)
    travel_date = models.DateField(null=True, blank=True)
    return_date = models.DateField(null=True, blank=True)
    adults = models.PositiveSmallIntegerField(default=2)
    children = models.PositiveSmallIntegerField(default=0)
    budget_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default="BDT")
    message = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=QuoteStatus.choices,
                              default=QuoteStatus.REQUESTED, db_index=True)
    assigned_to = models.ForeignKey("accounts.User", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.reference

    @property
    def latest_quote(self):
        return self.quotes.order_by("-version_number").first()


class Quote(UUIDModel, TimeStampedModel):
    """A priced proposal. Accepted quotes can be converted into a booking."""

    request = models.ForeignKey(QuoteRequest, on_delete=models.CASCADE, related_name="quotes")
    reference = models.CharField(max_length=24, unique=True, default=quote_reference)
    version_number = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=12, choices=QuoteStatus.choices,
                              default=QuoteStatus.PROPOSED, db_index=True)
    currency = models.CharField(max_length=3, default="BDT")
    subtotal_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                          default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                       default=Decimal("0.00"))
    valid_until = models.DateField()
    itinerary_snapshot = models.JSONField(default=dict, blank=True)
    component_snapshot = models.JSONField(default=dict, blank=True)
    notes = models.TextField(blank=True)
    internal_notes = models.TextField(blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")
    accepted_at = models.DateTimeField(null=True, blank=True)
    accepted_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        unique_together = [("request", "version_number")]
        # One quote can only ever produce one booking. The database enforces it
        # through Booking.quote being a OneToOneField (unique index), independent
        # of application locks.


    def __str__(self) -> str:
        return f"{self.reference} v{self.version_number}"

    @property
    def is_expired(self) -> bool:
        return self.valid_until < timezone.localdate()

    @property
    def can_convert(self) -> bool:
        return self.status == QuoteStatus.ACCEPTED and not self.is_expired


class QuoteLineItem(models.Model):
    quote = models.ForeignKey(Quote, on_delete=models.CASCADE, related_name="items")
    description = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("1.00"))
    unit_price = models.DecimalField(max_digits=12, decimal_places=2,
                                     default=Decimal("0.00"))
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "pk"]

    def __str__(self) -> str:
        return self.description

    def save(self, *args, **kwargs):
        self.amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class QuoteMessage(models.Model):
    request = models.ForeignKey(QuoteRequest, on_delete=models.CASCADE,
                                related_name="messages")
    author = models.ForeignKey("accounts.User", null=True, blank=True,
                               on_delete=models.SET_NULL, related_name="+")
    body = models.TextField()
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"Message on {self.request.reference}"
