"""Payment and refund API serializers."""
from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from .models import Payment, Refund


class PaymentSerializer(serializers.ModelSerializer):
    booking = serializers.CharField(source="booking.reference", read_only=True)

    class Meta:
        model = Payment
        fields = ("reference", "booking", "gateway", "amount", "currency", "status",
                  "is_sandbox", "created_at", "verified_at", "failure_reason")


class PaymentInitiateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=14, decimal_places=2,
                                       required=False, min_value=Decimal("0.01"))


class RefundSerializer(serializers.ModelSerializer):
    booking = serializers.CharField(source="booking.reference", read_only=True)

    class Meta:
        model = Refund
        fields = ("public_id", "reference", "booking", "amount", "currency", "reason",
                  "status", "note", "created_at", "approved_at", "completed_at")


class RefundRequestSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False,
                                       min_value=Decimal("0.01"))
    reason = serializers.ChoiceField(choices=("CUSTOMER_REQUEST", "DUPLICATE",
                                              "SERVICE_NOT_RENDERED"))
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)
