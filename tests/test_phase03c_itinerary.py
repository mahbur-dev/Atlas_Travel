"""Phase 03C — Advanced Package Itinerary Experience focused tests."""
from __future__ import annotations

import pytest
from django.test import Client
from django.urls import reverse

from django.utils import translation
from apps.experiences.models import Activity, ActivityCategory, Guide
from apps.hotels.models import Hotel, RoomType
from apps.packages.models import (
    PackageActivityComponent,
    PackageDay,
    PackageGuideComponent,
    PackageMealComponent,
    PackageTransportComponent,
    TransportService,
)
from apps.packages.services import itinerary_days
from apps.transport.models import Route, Supplier, Vehicle


pytestmark = pytest.mark.django_db


def _add_day_components(package):
    from apps.packages.models import PackageVersion
    version = package.current_version or PackageVersion.objects.get(package=package)
    day = version.days.get(day_number=2)
    day.title = "Coastal drive"
    day.title_bn = "উপকূলীয় ভ্রমণ"
    day.description = "Drive along the coast."
    day.description_bn = "উপকূল ধরে গাড়ি চালান।"
    day.meals_included = ["breakfast", "dinner"]
    day.overnight_at = "Cox's Bazar"
    day.notes = "Early start"
    day.save()

    supplier = Supplier.objects.create(name="Atlas Transport", is_active=True)
    destination = package.destinations.first()
    route = Route.objects.create(name="Dhaka - Cox's Bazar",
                                origin_destination=destination,
                                destination=destination)
    service = TransportService.objects.create(
        supplier=supplier, route=route, name="AC Coach", duration_minutes=480,
        price_per_seat=0,
    )
    PackageTransportComponent.objects.create(
        version=version, day_number=2, service=service, note="Morning departure",
    )

    category = ActivityCategory.objects.create(name="Sightseeing", slug="sightseeing")
    activity = Activity.objects.create(
        name="Beach walk", slug="beach-walk", destination=package.destinations.first(),
        category=category, description="Walk on the beach.", duration_hours=2,
    )
    PackageActivityComponent.objects.create(
        version=version, day_number=2, activity=activity,
    )

    hotel = Hotel.objects.filter(pk__in=version.hotel_components.values_list("hotel_id", flat=True)).first()
    restaurant = None
    from apps.experiences.models import Restaurant
    destination = package.destinations.first()
    restaurant = Restaurant.objects.create(name="Sea View Restaurant", destination=destination)
    PackageMealComponent.objects.create(
        version=version, day_number=2, meal_type="lunch", restaurant=restaurant, pax=4,
    )

    guide = Guide.objects.create(name="Rahim", languages=["en", "bn"], experience_years=5)
    PackageGuideComponent.objects.create(
        version=version, day_from=2, day_to=3, guide=guide,
    )
    return version


def test_itinerary_days_view_model_groups_components(draft_package):
    package = draft_package
    from apps.packages.models import PackageVersion
    version = PackageVersion.objects.get(package=package)
    _add_day_components(package)
    days = itinerary_days(version)
    assert len(days) == 4
    day2 = next(d for d in days if d["number"] == 2)
    assert day2["title"] == "Coastal drive"
    assert "breakfast" in day2["meals_included"]
    assert day2["overnight"] == "Cox's Bazar"
    assert len(day2["transport"]) == 1
    assert day2["transport"][0].service.name == "AC Coach"
    assert len(day2["activities"]) == 1
    assert day2["activities"][0].activity.name == "Beach walk"
    assert len(day2["meals"]) == 1
    assert len(day2["guides"]) == 1
    assert day2["guides"][0].guide.name == "Rahim"


def test_detail_page_renders_itinerary_components(client, draft_package):
    package = draft_package
    _add_day_components(package)
    from apps.packages.models import PackageVersion
    version = PackageVersion.objects.get(package=package)
    version.publish(None)
    package.refresh_from_db()
    response = client.get(reverse("packages:detail", args=[package.slug]))
    assert response.status_code == 200
    html = response.content.decode()
    assert "Coastal drive" in html
    assert "AC Coach" in html
    assert "Beach walk" in html
    assert "Sea View Restaurant" in html
    assert "Rahim" in html
    assert "Cox" in html
    assert "breakfast" in html


def test_detail_page_bengali_fallback(client, draft_package):
    package = draft_package
    _add_day_components(package)
    from apps.packages.models import PackageVersion
    version = PackageVersion.objects.get(package=package)
    version.publish(None)
    package.refresh_from_db()
    translation.activate("bn")
    response = client.get(reverse("packages:detail", args=[package.slug]))
    assert response.status_code == 200
    html = response.content.decode()
    assert "উপকূলীয় ভ্রমণ" in html
    translation.activate("en")


def test_empty_itinerary_state_view_model(draft_package):
    from apps.packages.models import PackageVersion
    package = draft_package
    version = PackageVersion.objects.get(package=package)
    version.days.all().delete()
    assert itinerary_days(version) == []


def test_partial_itinerary_renders_without_fake_content(client, package):
    response = client.get(reverse("packages:detail", args=[package.slug]))
    assert response.status_code == 200
    html = response.content.decode()
    # Default package has days but no transport/activity/meal/guide components.
    assert "Day by day" in html
    assert "AC Coach" not in html
    assert "Beach walk" not in html
