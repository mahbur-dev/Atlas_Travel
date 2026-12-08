"""Quote request, offer and message serializers."""
from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from .models import Quote, QuoteLineItem, QuoteMessage, QuoteRequest


class QuoteRequestCreateSerializer(serializers.Serializer):
    package_slug = serializers.SlugField(required=False, allow_blank=True)
    destination_slug = serializers.SlugField(required=False, allow_blank=True)
    contact_name = serializers.CharField(max_length=160)
    contact_email = serializers.EmailField()
    contact_phone = serializers.CharField(max_length=24, required=False, allow_blank=True)
    travel_date = serializers.DateField(required=False, allow_null=True)
    return_date = serializers.DateField(required=False, allow_null=True)
    adults = serializers.IntegerField(min_value=1, max_value=50, default=2)
    children = serializers.IntegerField(min_value=0, max_value=50, default=0)
    budget_amount = serializers.DecimalField(max_digits=12, decimal_places=2,
                                             required=False, allow_null=True,
                                             min_value=Decimal("0.01"))
    currency = serializers.CharField(max_length=3, default="BDT")
    message = serializers.CharField(required=False, allow_blank=True)


class QuoteLineItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuoteLineItem
        fields = ("description", "quantity", "unit_price", "amount")


class QuoteMessageSerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField()

    class Meta:
        model = QuoteMessage
        fields = ("body", "is_internal", "author", "created_at")

    def get_author(self, obj):
        return obj.author.get_short_name() if obj.author_id else "Atlas"


class QuoteMessageCreateSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=4000)
    internal = serializers.BooleanField(default=False)


class QuoteSerializer(serializers.ModelSerializer):
    items = QuoteLineItemSerializer(many=True, read_only=True)
    is_expired = serializers.BooleanField(read_only=True)

    class Meta:
        model = Quote
        # Internal notes and cost data are deliberately absent.
        fields = ("public_id", "reference", "version_number", "status", "currency",
                  "subtotal_amount", "tax_amount", "total_amount", "valid_until",
                  "itinerary_snapshot", "notes", "is_expired", "items",
                  "created_at")


class QuoteRequestSerializer(serializers.ModelSerializer):
    latest_quote = QuoteSerializer(read_only=True)
    quotes = QuoteSerializer(many=True, read_only=True)

    class Meta:
        model = QuoteRequest
        fields = ("public_id", "reference", "status", "contact_name", "contact_email",
                  "contact_phone", "travel_date", "return_date", "adults", "children",
                  "budget_amount", "currency", "message", "latest_quote", "quotes",
                  "created_at")


class QuoteAcceptSerializer(serializers.Serializer):
    contact_name = serializers.CharField(max_length=160, required=False, allow_blank=True)
    contact_email = serializers.EmailField(required=False, allow_blank=True)
    contact_phone = serializers.CharField(max_length=24, required=False, allow_blank=True)


class QuoteDeclineSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)
