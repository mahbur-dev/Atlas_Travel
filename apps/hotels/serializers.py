from rest_framework import serializers

from .models import Hotel, HotelFacility, MealPlan, RoomRate, RoomType


class FacilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = HotelFacility
        fields = ("name", "slug", "icon")


class MealPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = MealPlan
        fields = ("code", "name", "price_per_person_per_night", "currency")


class RoomTypeSerializer(serializers.ModelSerializer):
    amenities = serializers.StringRelatedField(many=True)
    meal_plans = MealPlanSerializer(many=True, read_only=True)

    class Meta:
        model = RoomType
        fields = ("public_id", "name", "code", "description", "max_adults", "max_children",
                  "max_occupancy", "bed_configuration", "base_price", "currency",
                  "amenities", "meal_plans", "extra_bed_price")


class HotelSerializer(serializers.ModelSerializer):
    destination = serializers.CharField(source="destination.name", read_only=True)
    country = serializers.CharField(source="destination.country.name", read_only=True)
    facilities = FacilitySerializer(many=True, read_only=True)
    from_price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True,
                                          allow_null=True)
    url = serializers.CharField(source="get_absolute_url", read_only=True)

    class Meta:
        model = Hotel
        fields = ("public_id", "name", "slug", "destination", "country", "property_type",
                  "star_rating", "short_description", "from_price", "facilities", "url")


class HotelDetailSerializer(HotelSerializer):
    room_types = RoomTypeSerializer(many=True, read_only=True)

    class Meta(HotelSerializer.Meta):
        fields = HotelSerializer.Meta.fields + (
            "description", "address", "phone", "email", "check_in_time", "check_out_time",
            "latitude", "longitude", "room_types",
        )


class RoomRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoomRate
        fields = ("name", "date_from", "date_to", "price_per_night", "currency", "min_nights")
