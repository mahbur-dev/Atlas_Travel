from __future__ import annotations

import pytest
from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_discovery_page_loads(client):
    response = client.get(reverse("core:discovery"))
    assert response.status_code == 200


def test_discovery_api_returns_meta(client):
    response = client.get(reverse("api:search-discover"))
    assert response.status_code == 200
    data = response.json()
    assert "data" in data
    assert "meta" in data
    assert "count" in data["meta"]


def test_discovery_filter_type_package(client, package):
    response = client.get(reverse("core:discovery"), {"type": "package"})
    assert response.status_code == 200
    assert package.name in response.content.decode()


def test_discovery_api_type_filter(client, package):
    response = client.get(reverse("api:search-discover"), {"type": "package"})
    assert response.status_code == 200
    names = [r["name"] for r in response.json()["data"]]
    assert package.display_name in names or package.name in names


def test_discovery_pagination_param(client):
    response = client.get(reverse("core:discovery"), {"page": "1"})
    assert response.status_code == 200


def test_no_duplicate_activity_experience_results(client, destination):
    from apps.experiences.models import Activity, ActivityAvailabilitySlot, ExperienceSession
    from apps.core.enums import ProductType
    act = Activity.objects.create(
        name="Session Act", slug="session-act", destination=destination,
        price_per_person=100, currency="BDT", selling_mode="SESSION",
        is_active=True,
    )
    from datetime import date, time
    ExperienceSession.objects.create(activity=act, session_date=date.today(), start_time=time(9,0), end_time=time(11,0), capacity=5, is_active=True)
    direct = Activity.objects.create(
        name="Direct Act", slug="direct-act", destination=destination,
        price_per_person=100, currency="BDT", selling_mode="DIRECT",
        is_active=True,
    )
    from datetime import date, time
    ActivityAvailabilitySlot.objects.create(activity=direct, slot_date=date.today(), start_time=time(9,0), end_time=time(11,0), capacity=5, is_active=True)
    response = client.get(reverse("api:search-discover"))
    slugs = [r["slug"] for r in response.json()["data"]]
    assert slugs.count("session-act") <= 1
    assert slugs.count("direct-act") <= 1


def test_unready_activity_not_bookable(client, destination):
    from apps.experiences.models import Activity
    unready = Activity.objects.create(
        name="Unready", slug="unready-act", destination=destination,
        price_per_person=0, currency="BDT", selling_mode="DIRECT",
        is_active=True,
    )
    response = client.get(reverse("api:search-discover"), {"type": "activity"})
    for r in response.json()["data"]:
        if r["slug"] == "unready-act":
            assert r["status"] != "bookable"


def test_guide_destination_filter_excludes_guides(client, destination):
    from apps.experiences.models import Guide, GuideAvailability
    from django.utils import timezone
    g = Guide.objects.create(name="GuideX", slug="guidex", day_rate=100, currency="BDT", is_active=True)
    GuideAvailability.objects.create(guide=g, date=timezone.localdate(), is_available=True)
    response = client.get(reverse("api:search-discover"), {"destination": destination.slug, "type": "guide"})
    slugs = [r["slug"] for r in response.json()["data"]]
    assert "guidex" not in slugs
