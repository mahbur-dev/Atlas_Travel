"""Destination catalogue serializers for ``/api/v1/destinations/``."""
from __future__ import annotations

from rest_framework import serializers

from .models import Attraction, Destination, DestinationCategory


class DestinationCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = DestinationCategory
        fields = ("name", "slug", "icon")


class AttractionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attraction
        fields = ("name", "slug", "description", "entry_fee", "currency",
                  "opening_hours")


class DestinationSerializer(serializers.ModelSerializer):
    country = serializers.CharField(source="country.name", read_only=True)
    country_code = serializers.CharField(source="country.iso2", read_only=True)
    city = serializers.CharField(source="city.name", read_only=True, default=None)
    categories = DestinationCategorySerializer(many=True, read_only=True)
    hotel_count = serializers.IntegerField(read_only=True)
    package_count = serializers.IntegerField(read_only=True)
    url = serializers.CharField(source="get_absolute_url", read_only=True)

    class Meta:
        model = Destination
        fields = ("public_id", "name", "name_bn", "slug", "country", "country_code",
                  "city", "short_description", "categories", "hotel_count",
                  "package_count", "is_domestic", "is_featured", "url")


class DestinationDetailSerializer(DestinationSerializer):
    attractions = AttractionSerializer(many=True, read_only=True)
    related_destinations = serializers.SerializerMethodField()
    related_packages = serializers.SerializerMethodField()

    class Meta(DestinationSerializer.Meta):
        fields = DestinationSerializer.Meta.fields + (
            "description", "description_bn", "best_season", "average_temp_c",
            "latitude", "longitude", "attractions", "related_destinations",
            "related_packages", "meta_title", "meta_description",
        )

    def get_related_destinations(self, obj):
        siblings = (
            Destination.objects.filter(is_active=True, country=obj.country)
            .exclude(pk=obj.pk)
            .order_by("sort_order", "name")[:6]
        )
        return DestinationSerializer(siblings, many=True).data

    def get_related_packages(self, obj):
        from apps.packages.models import Package
        from apps.packages.services import package_queryset

        packages = package_queryset().filter(destinations=obj).order_by(
            "sort_order", "-published_at", "name")[:6]
        return [
            {
                "slug": package.slug,
                "name": package.name,
                "summary": package.summary,
                "duration_days": package.duration_days,
                "duration_nights": package.duration_nights,
                "from_price": str(package.from_price) if package.from_price else None,
            }
            for package in packages
        ]
