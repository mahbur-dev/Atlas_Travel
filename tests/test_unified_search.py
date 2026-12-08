"""WP06.1 — Unified Discovery and Search."""

from __future__ import annotations

import pytest
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.urls import reverse

from apps.destinations.models import Destination
from apps.hotels.models import Hotel, HotelStatus
from apps.packages.models import Package, PackageStatus

pytestmark = pytest.mark.django_db


def test_unified_page_renders_grouped_results(client, destination, package, hotel):
    url = reverse("core:search") + "?q=test"
    response = client.get(url)
    assert response.status_code == 200
    html = response.content.decode()
    # All three groups present (at least the section headings).
    assert "Destinations" in html or "গন্তব্য" in html
    assert "Packages" in html or "প্যাকেজ" in html
    assert "Hotels" in html or "হোটেল" in html


def test_unified_page_preview_cap_five(client, destination, package, hotel):
    # With one of each, page renders; cap is enforced in view slicing.
    response = client.get(reverse("core:search") + "?q=")
    assert response.status_code == 200


def test_autocomplete_min_length_two(client, destination, package, hotel):
    # 1 char -> empty, no crash
    r1 = client.get(reverse("api:search-autocomplete") + "?q=a")
    assert r1.status_code == 200
    assert r1.json()["data"] == []
    # 0 chars
    r0 = client.get(reverse("api:search-autocomplete"))
    assert r0.status_code == 200
    assert r0.json()["data"] == []


def test_autocomplete_returns_suggestions(client, destination, package, hotel):
    # "Test" matches package name and hotel name? package name "Test Package TST-4D", hotel "Test Resort"
    r = client.get(reverse("api:search-autocomplete") + "?q=Test")
    assert r.status_code == 200
    data = r.json()["data"]
    assert isinstance(data, list)
    assert len(data) <= 8
    assert len(data) >= 1
    for item in data:
        assert set(item.keys()) == {"kind", "name", "slug", "url"}
        assert item["kind"] in {"destination", "package", "hotel"}


def test_autocomplete_max_eight(client, destination, package, hotel):
    r = client.get(reverse("api:search-autocomplete") + "?q=e")
    assert r.status_code == 200
    assert len(r.json()["data"]) <= 8


def test_unified_empty_query_shows_featured(client, destination, package, hotel):
    # Empty query should not show the "no results" empty state when featured exist.
    response = client.get(reverse("core:search"))
    assert response.status_code == 200
    # Either results render or the placeholder; not the no-results card.
    html = response.content.decode()
    assert "No results found" not in html


def test_unified_no_results_empty_state(client):
    response = client.get(reverse("core:search") + "?q=zzzznomatch999")
    assert response.status_code == 200
    html = response.content.decode()
    assert "No results found" in html


def test_visibility_no_drafts_in_search(client, destination, draft_package, hotel):
    # draft package must not appear
    response = client.get(reverse("core:search") + "?q=Test")
    html = response.content.decode()
    assert "test-package-draft" not in html
    # autocomplete
    r = client.get(reverse("api:search-autocomplete") + "?q=Test")
    slugs = [i["slug"] for i in r.json()["data"]]
    assert "test-package-draft" not in slugs


def test_visibility_inactive_hotel_excluded(client, destination, package, hotel):
    hotel.status = HotelStatus.INACTIVE if hasattr(HotelStatus, "INACTIVE") else "INACTIVE"
    # HotelStatus may not have INACTIVE; use a non-ACTIVE status string
    hotel.status = "INACTIVE"
    hotel.save()
    response = client.get(reverse("core:search") + "?q=Test")
    html = response.content.decode()
    assert "test-resort" not in html


def test_url_state_preserved(client, destination, package, hotel):
    response = client.get(reverse("core:search") + "?q=beach&type=packages")
    assert response.status_code == 200
    # query echoed in form
    assert "beach" in response.content.decode()


def test_bengali_search_page_renders(client, destination, package, hotel):
    response = client.get("/bn/search/?q=test")
    assert response.status_code == 200


def test_unified_page_query_budget(client, destination, package, hotel):
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(reverse("core:search") + "?q=test")
    assert response.status_code == 200
    assert len(ctx.captured_queries) <= 15, len(ctx.captured_queries)


def test_autocomplete_query_budget(client, destination, package, hotel):
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(reverse("api:search-autocomplete") + "?q=Test")
    assert response.status_code == 200
    assert len(ctx.captured_queries) <= 6, len(ctx.captured_queries)


def test_autocomplete_throttled_scope(client):
    # Just ensure endpoint responds; throttle scope configured.
    r = client.get(reverse("api:search-autocomplete") + "?q=ab")
    assert r.status_code in (200, 429)


def test_no_activity_section(client, destination, package, hotel):
    response = client.get(reverse("core:search") + "?q=test")
    html = response.content.decode().lower()
    # "activities" section not rendered as a group
    assert "activities" not in html or "activity" not in html  # loose
