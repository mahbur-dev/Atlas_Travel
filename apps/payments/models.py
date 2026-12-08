"""Payments, callbacks, allocations and refunds.

Money received is a `Payment`; money applied to a booking is a
`PaymentAllocation`. Overpayment is an unapplied remainder (Rev 1.2 §5).
"""
from __future__ import annotations

import hashlib
import json
import secrets
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.enums import (
    PaymentEventOutcome,
    PaymentStatus,
    RefundReason,
    RefundStatus,
)
from apps.core.models import TimeStampedModel, UUIDModel


def generate_payment_reference() -> str:
    return f"PAY-{timezone.localdate():%Y%m}-{secrets.token_hex(4).upper()}"


class Payment(UUIDModel, TimeStampedModel):
    booking = models.ForeignKey("bookings.Booking", null=True, blank=True,
                                on_delete=models.PROTECT, related_name="payments")
    reference = models.CharField(max_length=32, unique=True, default=generate_payment_reference)
    gateway = models.CharField(max_length=20, default="sandbox")
    gateway_payment_id = models.CharField(max_length=80, blank=True, db_index=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2,
                                 validators=[MinValueValidator(Decimal("0.01"))])
    currency = models.CharField(max_length=3)
    amount_in_base = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    base_currency = models.CharField(max_length=3, blank=True)
    fx_rate = models.ForeignKey("pricing.FxRate", null=True, blank=True,
                                on_delete=models.PROTECT, related_name="+")
    fx_rate_value = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    status = models.CharField(max_length=20, choices=PaymentStatus.choices,
                              default=PaymentStatus.PENDING, db_index=True)
    is_sandbox = models.BooleanField(default=True)
    failure_reason = models.CharField(max_length=255, blank=True)
    raw_response = models.JSONField(default=dict, blank=True)
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["booking", "status"]),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="ck_payment_amount_positive"),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.amount} {self.currency} [{self.status}]"

    @property
    def applied_amount(self) -> Decimal:
        return sum((a.amount for a in self.allocations.all()), Decimal("0.00"))

    @property
    def unapplied_amount(self) -> Decimal:
        return self.amount - self.applied_amount

    @property
    def is_overpayment(self) -> bool:
        return self.unapplied_amount > Decimal("0.00")


class PaymentEvent(models.Model):
    """Every gateway callback, stored before it is interpreted (ADR-042)."""

    gateway = models.CharField(max_length=20)
    event_id = models.CharField(max_length=120)
    event_type = models.CharField(max_length=40)
    payload = models.JSONField(default=dict)
    payload_hash = models.CharField(max_length=64, blank=True)
    outcome = models.CharField(max_length=32, choices=PaymentEventOutcome.choices,
                               blank=True)
    payment = models.ForeignKey(Payment, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="events")
    received_at = models.DateTimeField(auto_now_add=True, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at"]
        unique_together = [("gateway", "event_id")]
        indexes = [models.Index(fields=["outcome", "received_at"])]

    def __str__(self) -> str:
        return f"{self.gateway}:{self.event_id} ({self.outcome or 'pending'})"

    def save(self, *args, **kwargs):
        if not self.payload_hash:
            self.payload_hash = hashlib.sha256(
                json.dumps(self.payload, sort_keys=True, default=str).encode()
            ).hexdigest()
        super().save(*args, **kwargs)


class AllocationKind(models.TextChoices):
    BOOKING = "BOOKING", "Applied to booking"
    REFUND_DEALLOCATION = "REFUND_DEALLOCATION", "Released by refund"
    TRANSFER = "TRANSFER", "Transferred"


class PaymentAllocation(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="allocations")
    booking = models.ForeignKey("bookings.Booking", on_delete=models.PROTECT,
                                related_name="allocations")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    kind = models.CharField(max_length=24, choices=AllocationKind.choices,
                            default=AllocationKind.BOOKING)
    note = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = [("payment", "booking", "kind")]
        constraints = [
            models.CheckConstraint(condition=~Q(amount=0), name="ck_allocation_nonzero"),
        ]

    def __str__(self) -> str:
        return f"{self.payment.reference} → {self.booking.reference}: {self.amount}"


class Refund(UUIDModel, TimeStampedModel):
    booking = models.ForeignKey("bookings.Booking", on_delete=models.PROTECT,
                                related_name="refunds")
    payment = models.ForeignKey(Payment, null=True, blank=True, on_delete=models.PROTECT,
                                related_name="refunds")
    reference = models.CharField(max_length=32, unique=True, blank=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2,
                                 validators=[MinValueValidator(Decimal("0.01"))])
    currency = models.CharField(max_length=3, default="BDT")
    reason = models.CharField(max_length=24, choices=RefundReason.choices)
    status = models.CharField(max_length=12, choices=RefundStatus.choices,
                              default=RefundStatus.PENDING, db_index=True)
    gateway_refund_id = models.CharField(max_length=80, blank=True)
    note = models.TextField(blank=True)
    requested_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                     on_delete=models.SET_NULL, related_name="+")
    approved_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="ck_refund_amount_positive"),
        ]

    def __str__(self) -> str:
        return f"Refund {self.amount} {self.currency} [{self.status}]"

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = f"REF-{timezone.localdate():%Y%m}-{secrets.token_hex(3).upper()}"
        super().save(*args, **kwargs)
