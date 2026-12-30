from __future__ import annotations

from rest_framework import serializers

from .models import TransportCapacitySlot, TransportService


class TransportServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransportService
        fields = ("public_id", "name", "price_per_seat", "currency", "seats", "is_active")


class TransportSlotSerializer(serializers.ModelSerializer):
    remaining = serializers.SerializerMethodField()

    class Meta:
        model = TransportCapacitySlot
        fields = ("id", "travel_date", "departure_time", "capacity", "remaining", "is_active")

    def get_remaining(self, obj):
        from apps.inventory.models import CapacityReservation, ReservationStatus
        from django.db.models import Sum
        used = CapacityReservation.objects.filter(
            transport_slot=obj,
            status__in=[ReservationStatus.ACTIVE, ReservationStatus.CONSUMED],
        ).aggregate(q=Sum("quantity"))["q"] or 0
        return max(obj.capacity - used, 0)