"""WP-05.7 — query-count budgets for the public catalogue pages.

Every page below must stay within its documented budget. The budgets are
generous upper bounds; they exist to catch an N+1 regression, not to pin an
exact number. The assertions count database queries only (cache writes do not
count).
"""

from __future__ import annotations

import pytest
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.urls import reverse

from apps.destinations.models import Destination
from apps.hotels.models import Hotel
from apps.packages.models import Package


PUBLIC_PAGES = [
    ("core:home", {}, 12),
    ("packages:list", {}, 12),
    ("hotels:list", {}, 12),
    ("destinations:list", {}, 12),
]


@pytest.mark.django_db
@pytest.mark.parametrize("name,kwargs,budget", PUBLIC_PAGES)
def test_public_list_pages_stay_within_query_budget(client, name, kwargs, budget):
    url = reverse(name, kwargs=kwargs)
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(url)
    assert response.status_code == 200
    assert len(ctx.captured_queries) <= budget, (
        f"{name}: {len(ctx.captured_queries)} queries exceeds budget {budget}"
    )


@pytest.mark.django_db
def test_package_detail_stays_within_query_budget(client):
    package = Package.objects.filter(status="PUBLISHED").first()
    if package is None:
        pytest.skip("no published package in the test database")
    url = reverse("packages:detail", kwargs={"slug": package.slug})
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(url)
    assert response.status_code == 200
    assert len(ctx.captured_queries) <= 20


@pytest.mark.django_db
def test_hotel_detail_stays_within_query_budget(client):
    hotel = Hotel.objects.filter(status="ACTIVE").first()
    if hotel is None:
        pytest.skip("no active hotel in the test database")
    url = reverse("hotels:detail", kwargs={"slug": hotel.slug})
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(url)
    assert response.status_code == 200
    assert len(ctx.captured_queries) <= 25


@pytest.mark.django_db
def test_destination_detail_stays_within_query_budget(client):
    destination = Destination.objects.filter(is_active=True).first()
    if destination is None:
        pytest.skip("no active destination in the test database")
    url = reverse("destinations:detail", kwargs={"slug": destination.slug})
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(url)
    assert response.status_code == 200
    assert len(ctx.captured_queries) <= 20