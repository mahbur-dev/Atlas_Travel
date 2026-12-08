"""Booking API serializers. Cost and margin fields are never included."""
from __future__ import annotations

from rest_framework import serializers

from .models import Booking, BookingRoom, BookingTraveler


class TravellerInputSerializer(serializers.Serializer):
    traveler_type = serializers.ChoiceField(choices=("ADULT", "CHILD", "INFANT"),
                                             default="ADULT")
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80, required=False, allow_blank=True)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    nationality = serializers.CharField(max_length=2, required=False, allow_blank=True)
    passport_number = serializers.CharField(max_length=64, required=False,
                                            allow_blank=True, write_only=True)


class BookingTravelerSerializer(serializers.ModelSerializer):
    passport_number = serializers.CharField(source="masked_passport", read_only=True)

    class Meta:
        model = BookingTraveler
        fields = ("traveler_type", "first_name", "last_name", "nationality",
                  "passport_number", "is_lead")


class BookingRoomSerializer(serializers.ModelSerializer):
    room_type = serializers.CharField(source="room_type.name", read_only=True)
    room_type_public_id = serializers.CharField(source="room_type.public_id",
                                                 read_only=True)
    hotel = serializers.CharField(source="hotel.name", read_only=True)

    class Meta:
        model = BookingRoom
        fields = ("hotel", "room_type", "room_type_public_id", "rooms", "check_in",
                  "check_out", "adults", "children", "line_total", "nightly_rate",
                  "meal_plan")


class BookingSerializer(serializers.ModelSerializer):
    package = serializers.SerializerMethodField()
    hotel = serializers.SerializerMethodField()
    quote = serializers.SerializerMethodField()
    outstanding_amount = serializers.DecimalField(max_digits=14, decimal_places=2,
                                                  read_only=True)
    rooms = BookingRoomSerializer(many=True, read_only=True)
    travelers = BookingTravelerSerializer(many=True, read_only=True)

    class Meta:
        model = Booking
        fields = ("reference", "product_type", "booking_type", "status",
                  "payment_status", "currency", "subtotal_amount", "discount_amount",
                  "tax_amount", "service_fee_amount", "total_amount", "amount_paid",
                  "outstanding_amount", "coupon_code", "contact_name",
                  "contact_email", "contact_phone", "adults", "children", "infants",
                  "rooms_total", "check_in", "check_out", "departure_date",
                  "return_date", "special_requests", "expires_at", "confirmed_at",
                  "cancelled_at", "cancellation_reason", "created_at",
                  "package", "hotel", "quote", "rooms", "travelers")

    def get_package(self, obj):
        if obj.package_version_id is None:
            return None
        return {"slug": obj.package_version.package.slug,
                "name": obj.package_version.package.name}

    def get_hotel(self, obj):
        if obj.hotel_id is None:
            return None
        return {"slug": obj.hotel.slug, "name": obj.hotel.name}

    def get_quote(self, obj):
        return {"reference": obj.quote.reference} if obj.quote_id else None


class PackageBookingCreateSerializer(serializers.Serializer):
    package_slug = serializers.SlugField()
    departure_date = serializers.DateField()
    adults = serializers.IntegerField(min_value=1, max_value=50)
    children = serializers.IntegerField(min_value=0, max_value=50, default=0)
    parties = serializers.IntegerField(min_value=1, max_value=50, default=1)
    coupon_code = serializers.CharField(max_length=32, required=False, allow_blank=True)
    contact_name = serializers.CharField(max_length=160)
    contact_email = serializers.EmailField()
    contact_phone = serializers.CharField(max_length=24, required=False, allow_blank=True)
    special_requests = serializers.CharField(required=False, allow_blank=True,
                                             max_length=2000)
    travellers = TravellerInputSerializer(many=True, required=False)
    input_hash = serializers.CharField(max_length=80)


class HotelBookingCreateSerializer(serializers.Serializer):
    hotel_slug = serializers.SlugField()
    room_type_id = serializers.CharField(max_length=64)
    meal_plan_id = serializers.CharField(max_length=32, required=False, allow_blank=True)
    check_in = serializers.DateField()
    check_out = serializers.DateField()
    rooms = serializers.IntegerField(min_value=1, max_value=20, default=1)
    adults = serializers.IntegerField(min_value=1, max_value=50, default=2)
    children = serializers.IntegerField(min_value=0, max_value=50, default=0)
    coupon_code = serializers.CharField(max_length=32, required=False, allow_blank=True)
    contact_name = serializers.CharField(max_length=160)
    contact_email = serializers.EmailField()
    contact_phone = serializers.CharField(max_length=24, required=False, allow_blank=True)
    special_requests = serializers.CharField(required=False, allow_blank=True,
                                             max_length=2000)
    travellers = TravellerInputSerializer(many=True, required=False)
    input_hash = serializers.CharField(max_length=80)


class CancellationRequestSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, min_length=3)


class CancellationResultSerializer(serializers.Serializer):
    status = serializers.CharField()
    days_before_departure = serializers.IntegerField()
    penalty_pct = serializers.DecimalField(max_digits=6, decimal_places=2)
    penalty_amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    refund_amount = serializers.DecimalField(max_digits=14, decimal_places=2)


class TransitionSerializer(serializers.Serializer):
    to_status = serializers.CharField(max_length=32)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True,
                                    default="")
