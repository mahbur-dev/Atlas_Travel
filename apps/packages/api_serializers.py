"""Package catalogue, pricing and availability serializers."""
from __future__ import annotations

from rest_framework import serializers

from .models import Package, PackageDay, PackageDeparture


class PackageCategorySerializer(serializers.Serializer):
    name = serializers.CharField()
    slug = serializers.CharField()


class PackageDestinationSerializer(serializers.Serializer):
    name = serializers.CharField()
    slug = serializers.CharField()


class PackageSerializer(serializers.ModelSerializer):
    category = PackageCategorySerializer(read_only=True)
    destinations = PackageDestinationSerializer(many=True, read_only=True)
    duration_days = serializers.IntegerField(read_only=True)
    duration_nights = serializers.IntegerField(read_only=True)
    from_price = serializers.SerializerMethodField()
    currency = serializers.SerializerMethodField()
    is_sample = serializers.BooleanField(read_only=True)
    url = serializers.CharField(source="get_absolute_url", read_only=True)

    class Meta:
        model = Package
        fields = ("public_id", "name", "slug", "code", "summary", "package_type",
                  "category", "destinations", "duration_days", "duration_nights",
                  "from_price", "currency", "is_featured", "is_sample", "url")

    def get_from_price(self, obj):
        value = obj.from_price
        return str(value) if value is not None else None

    def get_currency(self, obj):
        version = obj.published_version
        sheet = getattr(version, "cost_sheet", None) if version else None
        pricing = getattr(sheet, "pricing", None) if sheet else None
        return pricing.currency if pricing else "BDT"


class ItineraryDaySerializer(serializers.ModelSerializer):
    class Meta:
        model = PackageDay
        fields = ("day_number", "title", "title_bn", "description", "meals_included",
                  "overnight_at")


class PackageHotelSerializer(serializers.Serializer):
    """A hotel stay segment — supplier cost is deliberately never serialized."""

    hotel = serializers.CharField()
    slug = serializers.CharField()
    star_rating = serializers.IntegerField()
    room_type = serializers.CharField()
    day_from = serializers.IntegerField()
    day_to = serializers.IntegerField()
    nights = serializers.IntegerField()
    rooms = serializers.IntegerField()
    meal_plan = serializers.CharField(allow_null=True)


class PackageActivitySerializer(serializers.Serializer):
    name = serializers.CharField()
    day_number = serializers.IntegerField()
    category = serializers.CharField()


class DepartureSerializer(serializers.ModelSerializer):
    seats_available = serializers.IntegerField(read_only=True)
    is_bookable = serializers.BooleanField(read_only=True)

    class Meta:
        model = PackageDeparture
        fields = ("public_id", "departure_date", "return_date", "status",
                  "seats_available", "is_bookable")


class PackageDetailSerializer(PackageSerializer):
    highlights = serializers.JSONField(read_only=True)
    inclusions = serializers.JSONField(read_only=True)
    exclusions = serializers.JSONField(read_only=True)
    terms = serializers.CharField(read_only=True)
    cancellation_policy = serializers.JSONField(read_only=True)
    itinerary = ItineraryDaySerializer(source="published_version.days", many=True,
                                       read_only=True)
    hotels = serializers.SerializerMethodField()
    activities = serializers.SerializerMethodField()
    traveller_profile = serializers.SerializerMethodField()
    best_time = serializers.SerializerMethodField()
    reviews = serializers.SerializerMethodField()
    faqs = serializers.SerializerMethodField()
    related_destinations = serializers.SerializerMethodField()
    upcoming_departures = serializers.SerializerMethodField()
    quote_request_url = serializers.SerializerMethodField()

    class Meta(PackageSerializer.Meta):
        fields = PackageSerializer.Meta.fields + (
            "description", "description_bn", "highlights", "inclusions", "exclusions",
            "terms", "cancellation_policy", "itinerary", "hotels", "activities",
            "traveller_profile", "best_time", "reviews", "faqs",
            "related_destinations", "upcoming_departures", "quote_request_url",
        )

    def get_hotels(self, obj):
        version = obj.published_version
        if version is None:
            return []
        rows = []
        for component in version.hotel_components.select_related("hotel", "room_type",
                                                                 "meal_plan"):
            rows.append({
                "hotel": component.hotel.name,
                "slug": component.hotel.slug,
                "star_rating": component.hotel.star_rating,
                "room_type": component.room_type.name,
                "day_from": component.day_from,
                "day_to": component.day_to,
                "nights": component.nights,
                "rooms": component.rooms,
                "meal_plan": component.meal_plan.code if component.meal_plan else None,
            })
        return rows

    def get_activities(self, obj):
        version = obj.published_version
        if version is None:
            return []
        return [
            {"name": component.activity.name, "day_number": component.day_number,
             "category": component.activity.category.name}
            for component in version.activity_components.select_related(
                "activity", "activity__category")
        ]

    def get_traveller_profile(self, obj):
        version = obj.published_version
        if version is None:
            return {}
        return {
            "adults": version.party_adults,
            "children": version.party_children,
            "rooms": version.party_rooms,
            "max_children_age": 11,
        }

    def get_best_time(self, obj):
        destination = obj.destinations.first()
        return destination.best_season if destination else ""

    def get_reviews(self, obj):
        # The reviews app has no model yet; return a valid empty collection
        # rather than inventing reviews.
        return []

    def get_faqs(self, obj):
        return []

    def get_related_destinations(self, obj):
        from apps.destinations.serializers import DestinationSerializer

        return DestinationSerializer(obj.destinations.all()[:6], many=True).data

    def get_upcoming_departures(self, obj):
        version = obj.published_version
        if version is None:
            return []
        from .services import departure_queryset

        rows = DepartureSerializer(departure_queryset(version)[:12], many=True).data
        # Sample catalogue packages are never bookable, even though their draft
        # departures may be SCHEDULED. Keep the existing eligibility rules for
        # every other package.
        if getattr(obj, "is_sample", False):
            for row in rows:
                row["is_bookable"] = False
        return rows

    def get_quote_request_url(self, obj):
        return "/api/v1/quote-requests/"


class PackagePriceRequestSerializer(serializers.Serializer):
    departure_date = serializers.DateField()
    adults = serializers.IntegerField(min_value=1, max_value=50, default=2)
    children = serializers.IntegerField(min_value=0, max_value=50, default=0)
    parties = serializers.IntegerField(min_value=1, max_value=50, default=1)
    coupon_code = serializers.CharField(max_length=32, required=False, allow_blank=True)
    currency = serializers.CharField(max_length=3, required=False, allow_blank=True)
