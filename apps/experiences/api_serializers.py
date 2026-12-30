from __future__ import annotations

from rest_framework import serializers

from .models import (
    Activity, ActivityAvailabilitySlot, ExperienceSession, Guide, GuideAvailability,
)


class ActivitySerializer(serializers.ModelSerializer):
    destination = serializers.CharField(source="destination.slug", read_only=True)
    category = serializers.CharField(source="category.slug", read_only=True, allow_null=True)

    class Meta:
        model = Activity
        fields = ("public_id", "name", "slug", "destination", "category",
                  "duration_hours", "price_per_person", "currency", "is_featured")


class ActivityDetailSerializer(serializers.ModelSerializer):
    destination = serializers.CharField(source="destination.slug", read_only=True)
    category = serializers.CharField(source="category.slug", read_only=True, allow_null=True)
    description = serializers.CharField(source="display_description", read_only=True)

    class Meta:
        model = Activity
        fields = ("public_id", "name", "slug", "destination", "category",
                  "description", "duration_hours", "price_per_person", "currency",
                  "min_pax", "max_pax", "includes", "excludes")


class ActivitySlotSerializer(serializers.ModelSerializer):
    remaining = serializers.SerializerMethodField()

    class Meta:
        model = ActivityAvailabilitySlot
        fields = ("public_id", "slot_date", "start_time", "end_time", "capacity", "remaining", "is_active")

    def get_remaining(self, obj):
        from apps.inventory.models import CapacityReservation, ReservationStatus
        from django.db.models import Sum
        used = CapacityReservation.objects.filter(
            activity_slot=obj,
            status__in=[ReservationStatus.ACTIVE, ReservationStatus.CONSUMED],
        ).aggregate(q=Sum("quantity"))["q"] or 0
        return max(obj.capacity - used, 0)


class ExperienceSessionSerializer(serializers.ModelSerializer):
    remaining = serializers.SerializerMethodField()

    class Meta:
        model = ExperienceSession
        fields = ("public_id", "session_date", "start_time", "end_time", "capacity", "remaining", "price_override", "is_active")

    def get_remaining(self, obj):
        from apps.inventory.models import CapacityReservation, ReservationStatus
        from django.db.models import Sum
        used = CapacityReservation.objects.filter(
            experience_session=obj,
            status__in=[ReservationStatus.ACTIVE, ReservationStatus.CONSUMED],
        ).aggregate(q=Sum("quantity"))["q"] or 0
        return max(obj.capacity - used, 0)

class GuideSerializer(serializers.ModelSerializer):
    class Meta:
        model = Guide
        fields = ("public_id", "name", "slug", "day_rate", "currency", "is_active")


class GuideAvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = GuideAvailability
        fields = ("id", "date", "is_available")
