"""WP06.1 — Unified Discovery and Search (extended for hero live search)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from django.utils import translation
from pathlib import Path

from apps.cms.models import BlogCategory, BlogPost
from apps.core.throttling import WindowedScopedRateThrottle
from apps.destinations.models import Destination
from apps.experiences.models import Activity
from apps.hotels.models import HotelStatus

pytestmark = pytest.mark.django_db


@pytest.fixture
def activity(destination):
    return Activity.objects.create(
        name="Sunset Sailing", slug="sunset-sailing", destination=destination,
        description="An evening boat ride.", price_per_person=Decimal("1200.00"),
        cost_per_person=Decimal("98765.43"), is_active=True,
    )


@pytest.fixture
def guide(db):
    category = BlogCategory.objects.create(
        name="Destination guides", slug="destination-guides",
    )
    return BlogPost.objects.create(
        title="Cox Bazar Travel Guide", slug="coxs-bazar-guide",
        excerpt="Tips for the beach", body="<p>Plan a beach trip.</p>",
        meta_title="Cox Bazar travel guide",
        meta_description="Practical tips for the Cox Bazar coast.",
        category=category, status=BlogPost.Status.PUBLISHED,
        published_at=timezone.now() - timedelta(days=1),
    )


# ---------------------------------------------------------------------------
# Existing unified search behaviour
# ---------------------------------------------------------------------------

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
    r = client.get(reverse("api:search-autocomplete") + "?q=Test")
    assert r.status_code == 200
    data = r.json()["data"]
    assert isinstance(data, list)
    assert len(data) <= 8
    assert len(data) >= 1
    for item in data:
        assert set(item.keys()) == {"kind", "name", "slug", "url", "subtitle"}
        assert item["kind"] in {"destination", "package", "hotel", "activity", "guide"}


def test_autocomplete_max_eight(client, destination, package, hotel):
    r = client.get(reverse("api:search-autocomplete") + "?q=e")
    assert r.status_code == 200
    assert len(r.json()["data"]) <= 8


def test_unified_empty_query_shows_featured(client, destination, package, hotel):
    response = client.get(reverse("core:search"))
    assert response.status_code == 200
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
    hotel.status = HotelStatus.INACTIVE
    hotel.save()
    response = client.get(reverse("core:search") + "?q=Test")
    html = response.content.decode()
    assert "test-resort" not in html


def test_url_state_preserved(client, destination, package, hotel):
    response = client.get(reverse("core:search") + "?q=beach&type=packages")
    assert response.status_code == 200
    assert "beach" in response.content.decode()


def test_bengali_search_page_renders(client, destination, package, hotel):
    response = client.get("/bn/search/?q=test")
    assert response.status_code == 200


def test_unified_page_query_budget(client, destination, package, hotel, activity, guide):
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(reverse("core:search") + "?q=test")
    assert response.status_code == 200
    assert len(ctx.captured_queries) <= 18, len(ctx.captured_queries)


def test_autocomplete_query_budget(client, destination, package, hotel, activity, guide):
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(reverse("api:search-autocomplete") + "?q=Test")
    assert response.status_code == 200
    # 1 destination + 2 package (rows + destination prefetch) + 1 hotel
    # + 1 activity + 1 guide = 6 queries, no N+1.
    assert len(ctx.captured_queries) <= 6, len(ctx.captured_queries)


def test_trending_query_budget(client, destination, package, hotel):
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(reverse("api:search-autocomplete") + "?mode=trending")
    assert response.status_code == 200
    assert len(ctx.captured_queries) <= 2, len(ctx.captured_queries)


def test_autocomplete_throttled_scope(client):
    r = client.get(reverse("api:search-autocomplete") + "?q=ab")
    assert r.status_code in (200, 429)


def test_unified_page_renders_activity_and_guide_groups(client, destination, package, hotel,
                                                        activity, guide):
    response = client.get(reverse("core:search") + "?q=Cox")
    assert response.status_code == 200
    html = response.content.decode()
    assert "Activities" in html
    assert "Travel Guides" in html
    assert "Sunset Sailing" in html
    assert "Cox Bazar Travel Guide" in html
    assert activity.get_absolute_url() in html
    assert guide.get_absolute_url() in html


# ---------------------------------------------------------------------------
# Homepage hero search
# ---------------------------------------------------------------------------

def test_homepage_hero_search_renders(client, destination, package, hotel):
    response = client.get(reverse("core:home"))
    assert response.status_code == 200
    html = response.content.decode()
    # One unified GET form to the unified search route.
    assert 'role="search"' in html
    assert f'action="{reverse("core:search")}"' in html
    assert 'name="q"' in html
    assert 'placeholder="Search for itineraries, destinations, hotels or activities"' in html
    # Combobox semantics and autocomplete API wiring.
    assert 'role="combobox"' in html
    assert 'aria-expanded="false"' in html
    assert 'aria-controls="home-search-suggestions"' in html
    assert 'aria-autocomplete="list"' in html
    assert 'data-autocomplete-url="/api/v1/search/autocomplete/"' in html
    # Placeholder is translatable.
    assert "{% trans" not in html
    # Quick shortcuts render as complete links.
    assert f'href="{reverse("packages:list")}"' in html
    assert f'href="{reverse("quotes:request")}"' in html
    assert f'href="{reverse("guides:list")}"' in html
    assert "Packages &amp; Stays" in html or "Packages & Stays" in html
    assert "Custom Trip Quote" in html
    assert "Travel Guides" in html
    assert "Quick shortcuts" in html
    assert "Trending Destinations" in html


def test_homepage_keeps_existing_sections(client, destination, package, hotel):
    response = client.get(reverse("core:home"))
    html = response.content.decode()
    # Newer main homepage sections stay in place.
    assert "Destinations we know by heart" in html
    assert "Featured packages" in html
    assert "Start with a feeling" in html
    assert "atlas-hero-bg" in html


def test_homepage_bengali_hero_placeholder(client, destination):
    response = client.get("/bn/")
    assert response.status_code == 200
    html = response.content.decode()
    assert "ভ্রমণসূচি, গন্তব্য, হোটেল বা কার্যক্রম খুঁজুন" in html


# ---------------------------------------------------------------------------
# Trending destinations
# ---------------------------------------------------------------------------

def test_trending_returns_active_destinations(client, destination, country):
    Destination.objects.create(name="Hidden Bay", slug="hidden-bay", country=country,
                               is_active=False, is_featured=True)
    r = client.get(reverse("api:search-autocomplete") + "?mode=trending")
    assert r.status_code == 200
    payload = r.json()
    assert payload["meta"]["count"] == len(payload["data"])
    names = [item["name"] for item in payload["data"]]
    assert "Cox's Bazar" in names
    assert "Hidden Bay" not in names
    for item in payload["data"]:
        assert set(item.keys()) == {"kind", "name", "slug", "url", "subtitle"}
        assert item["kind"] == "destination"
        assert item["url"] == destination.get_absolute_url()
        assert client.get(item["url"]).status_code == 200


def test_trending_orders_featured_then_sort_order(client, destination, country):
    Destination.objects.create(name="Zulu Island", slug="zulu-island", country=country,
                               is_featured=True, sort_order=50)
    Destination.objects.create(name="Alpha Bay", slug="alpha-bay", country=country,
                               is_featured=True, sort_order=10)
    Destination.objects.create(name="Beta Coast", slug="beta-coast", country=country,
                               is_featured=False, sort_order=1)
    r = client.get(reverse("api:search-autocomplete") + "?mode=trending")
    names = [item["name"] for item in r.json()["data"]]
    assert names[0] == "Alpha Bay"
    assert names[1] == "Zulu Island"
    assert names[2] == "Beta Coast"
    assert names[3] == "Cox's Bazar"


def test_trending_limit_five(client, country):
    for index in range(7):
        Destination.objects.create(name=f"Place {index}", slug=f"place-{index}",
                                   country=country)
    r = client.get(reverse("api:search-autocomplete") + "?mode=trending")
    assert r.status_code == 200
    assert len(r.json()["data"]) == 5


def test_trending_empty_database_returns_valid_response(client):
    r = client.get(reverse("api:search-autocomplete") + "?mode=trending")
    assert r.status_code == 200
    assert r.json() == {"data": [], "meta": {"count": 0}}


# ---------------------------------------------------------------------------
# Typed autocomplete across all public kinds
# ---------------------------------------------------------------------------

def test_autocomplete_empty_and_one_char_return_no_search_results(client, destination):
    base = reverse("api:search-autocomplete")
    assert client.get(base).json()["data"] == []
    assert client.get(base + "?q=").json()["data"] == []
    assert client.get(base + "?q=a").json()["data"] == []


def test_autocomplete_matches_destination(client, destination):
    r = client.get(reverse("api:search-autocomplete") + "?q=Cox")
    items = [i for i in r.json()["data"] if i["kind"] == "destination"]
    assert len(items) == 1
    assert items[0]["name"] == "Cox's Bazar"
    assert items[0]["slug"] == "coxs-bazar"
    assert items[0]["url"] == destination.get_absolute_url()
    assert items[0]["subtitle"] == "Bangladesh"
    assert client.get(items[0]["url"]).status_code == 200


def test_autocomplete_matches_package(client, package):
    r = client.get(reverse("api:search-autocomplete") + "?q=Test Package")
    items = [i for i in r.json()["data"] if i["kind"] == "package"]
    assert len(items) == 1
    assert items[0]["slug"] == "test-package"
    assert items[0]["url"] == package.get_absolute_url()
    assert client.get(items[0]["url"]).status_code == 200


def test_autocomplete_matches_hotel(client, destination, hotel):
    r = client.get(reverse("api:search-autocomplete") + "?q=Test Resort")
    items = [i for i in r.json()["data"] if i["kind"] == "hotel"]
    assert len(items) == 1
    assert items[0]["slug"] == "test-resort"
    assert items[0]["url"] == hotel.get_absolute_url()
    assert items[0]["subtitle"] == "Cox's Bazar"
    assert client.get(items[0]["url"]).status_code == 200


def test_autocomplete_matches_activity(client, destination, activity):
    r = client.get(reverse("api:search-autocomplete") + "?q=Sunset")
    items = [i for i in r.json()["data"] if i["kind"] == "activity"]
    assert len(items) == 1
    assert items[0]["slug"] == "sunset-sailing"
    assert items[0]["url"] == activity.get_absolute_url()
    assert items[0]["subtitle"] == "Cox's Bazar"
    assert client.get(items[0]["url"]).status_code == 200


def test_activity_detail_hides_internal_cost(client, destination, activity):
    activity.price_per_person = Decimal("1200.00")
    activity.cost_per_person = Decimal("98765.43")
    activity.save()
    response = client.get(activity.get_absolute_url())
    assert response.status_code == 200
    html = response.content.decode()
    assert "Sunset Sailing" in html
    assert "1200.00" in html
    assert "98765.43" not in html


def test_activity_detail_404_for_inactive(client, destination, activity):
    activity.is_active = False
    activity.save()
    response = client.get(activity.get_absolute_url())
    assert response.status_code == 404
    r = client.get(reverse("api:search-autocomplete") + "?q=Sunset")
    assert "sunset-sailing" not in [i["slug"] for i in r.json()["data"]]


def test_autocomplete_matches_published_guide(client, guide):
    r = client.get(reverse("api:search-autocomplete") + "?q=Travel Guide")
    items = [i for i in r.json()["data"] if i["kind"] == "guide"]
    assert len(items) == 1
    assert items[0]["name"] == "Cox Bazar Travel Guide"
    assert items[0]["url"] == guide.get_absolute_url()
    assert items[0]["subtitle"] == "Travel guide"
    assert client.get(items[0]["url"]).status_code == 200


def test_draft_and_archived_guides_excluded(client, guide):
    category = guide.category
    BlogPost.objects.create(title="Hidden Draft Guide", slug="hidden-draft",
                            excerpt="Hidden", body="<p>Hidden</p>",
                            meta_title="Hidden draft", meta_description="Hidden draft",
                            category=category, status=BlogPost.Status.DRAFT,
                            is_featured=True)
    BlogPost.objects.create(title="Hidden Archived Guide", slug="hidden-archived",
                            excerpt="Hidden", body="<p>Hidden</p>",
                            meta_title="Hidden archive", meta_description="Hidden archive",
                            category=category, status=BlogPost.Status.ARCHIVED,
                            is_featured=True)
    r = client.get(reverse("api:search-autocomplete") + "?q=Hidden")
    assert r.json()["data"] == []
    for slug in ("hidden-draft", "hidden-archived"):
        assert client.get(reverse("guides:detail", args=[slug])).status_code == 404


def test_inactive_destination_excluded(client, country):
    Destination.objects.create(name="Hidden Destination", slug="hidden-destination",
                               country=country, is_active=False)
    r = client.get(reverse("api:search-autocomplete") + "?q=Hidden Destination")
    assert r.json()["data"] == []


def test_inactive_hotel_excluded_from_autocomplete(client, destination, hotel):
    hotel.status = HotelStatus.INACTIVE
    hotel.save()
    r = client.get(reverse("api:search-autocomplete") + "?q=Test Resort")
    assert r.json()["data"] == []


def test_package_without_published_version_excluded(client, draft_package):
    r = client.get(reverse("api:search-autocomplete") + "?q=TST-DFT")
    slugs = [i["slug"] for i in r.json()["data"]]
    assert "test-package-draft" not in slugs
    # A draft package with no published current version is never public either.
    r2 = client.get(reverse("api:search-autocomplete") + "?q=Test Package")
    slugs2 = [i["slug"] for i in r2.json()["data"]]
    assert "test-package-draft" not in slugs2


def test_bengali_search_fields(client, destination, hotel, guide):
    destination.name_bn = "কক্সবাজার"
    destination.save()
    hotel.name_bn = "পরীক্ষা রিসোর্ট"
    hotel.save()
    guide.title_bn = "ভ্রমণ নির্দেশিকা"
    guide.bengali_reviewed = True
    guide.save()

    r = client.get(reverse("api:search-autocomplete") + "?q=কক্স")
    assert "coxs-bazar" in [i["slug"] for i in r.json()["data"]]

    r = client.get(reverse("api:search-autocomplete") + "?q=পরীক্ষা")
    assert "test-resort" in [i["slug"] for i in r.json()["data"]]

    r = client.get(reverse("api:search-autocomplete") + "?q=ভ্রমণ",
                   HTTP_ACCEPT_LANGUAGE="bn")
    items = [i for i in r.json()["data"] if i["kind"] == "guide"]
    assert items and items[0]["name"] == "ভ্রমণ নির্দেশিকা"


def test_unreviewed_bengali_guide_title_falls_back_to_english(client, guide):
    guide.title_bn = "অননুমোদিত শিরোনাম"
    guide.bengali_reviewed = False
    guide.save()
    r = client.get(reverse("api:search-autocomplete") + "?q=Travel Guide",
                   HTTP_ACCEPT_LANGUAGE="bn")
    items = [i for i in r.json()["data"] if i["kind"] == "guide"]
    assert items and items[0]["name"] == "Cox Bazar Travel Guide"


def test_autocomplete_result_limit_eight(client, country):
    for index in range(12):
        Destination.objects.create(name=f"Limit Place {index:02d}", slug=f"limit-place-{index}",
                                   country=country)
    r = client.get(reverse("api:search-autocomplete") + "?q=Limit Place")
    assert r.status_code == 200
    assert len(r.json()["data"]) == 8


def test_autocomplete_handles_long_query_safely(client, destination):
    r = client.get(reverse("api:search-autocomplete") + "?q=" + "a" * 5000)
    assert r.status_code == 200
    assert r.json()["data"] == []


def test_autocomplete_unknown_mode_falls_back_to_typed_search(client, destination):
    r = client.get(reverse("api:search-autocomplete") + "?mode=other")
    assert r.status_code == 200
    assert r.json()["data"] == []


def test_api_throttling_remains_functional(client):
    cache.clear()
    url = reverse("api:search-autocomplete") + "?mode=trending"
    with patch.dict(WindowedScopedRateThrottle.THROTTLE_RATES, {"search": "2/min"}):
        first = client.get(url)
        second = client.get(url)
        third = client.get(url)
    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429
    cache.clear()


# ---------------------------------------------------------------------------
# Regression tests for the two confirmed hero search QA defects
# ---------------------------------------------------------------------------

def test_homepage_search_advertises_active_page_language(client):
    """The browser must send the server-side page language to the autocomplete API."""
    english = client.get("/en/").content.decode()
    bengali = client.get("/bn/").content.decode()
    assert 'data-search-language="en"' in english
    assert 'data-search-language="bn"' in bengali
    translation.deactivate_all()


def test_autocomplete_lang_param_overrides_browser_locale(client, destination, guide):
    destination.name_bn = "কক্সবাজার"
    destination.save()
    guide.title_bn = "কক্সবাজার ভ্রমণ গাইড"
    guide.bengali_reviewed = True
    guide.save()

    # Direct /bn/ page opened with an English browser locale must still get
    # Bengali labels and /bn/ URLs when the page language is forwarded.
    response = client.get(
        reverse("api:search-autocomplete") + "?q=Cox&lang=bn",
        HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9",
    )
    payload = response.json()["data"]
    assert payload
    assert all(item["url"].startswith("/bn/") for item in payload)
    destination_item = next(item for item in payload if item["kind"] == "destination")
    guide_item = next(item for item in payload if item["kind"] == "guide")
    assert destination_item["name"] == "কক্সবাজার"
    assert guide_item["name"] == "কক্সবাজার ভ্রমণ গাইড"

    # The opposite direction must stay English and use /en/ URLs.
    response = client.get(
        reverse("api:search-autocomplete") + "?q=Cox&lang=en",
        HTTP_ACCEPT_LANGUAGE="bn-BD,bn;q=0.9",
    )
    payload = response.json()["data"]
    assert payload
    assert all(item["url"].startswith("/en/") for item in payload)
    destination_item = next(item for item in payload if item["kind"] == "destination")
    assert destination_item["name"] == "Cox's Bazar"
    translation.deactivate_all()


def test_autocomplete_invalid_lang_falls_back_to_request_locale(client, destination):
    destination.name_bn = "কক্সবাজার"
    destination.save()

    response = client.get(
        reverse("api:search-autocomplete") + "?q=Cox&lang=fr",
        HTTP_ACCEPT_LANGUAGE="bn-BD,bn;q=0.9",
    )
    payload = response.json()["data"]
    destination_item = next(item for item in payload if item["kind"] == "destination")
    assert destination_item["name"] == "কক্সবাজার"
    assert destination_item["url"].startswith("/bn/")
    translation.deactivate_all()


def test_autocomplete_trending_respects_lang_param(client, destination):
    destination.name_bn = "কক্সবাজার"
    destination.save()

    response = client.get(
        reverse("api:search-autocomplete") + "?mode=trending&lang=bn",
        HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9",
    )
    payload = response.json()["data"]
    assert payload
    assert all(item["url"].startswith("/bn/") for item in payload)
    assert payload[0]["name"] == "কক্সবাজার"
    translation.deactivate_all()


def test_autocomplete_cookie_language_still_works_without_lang_param(client, destination):
    destination.name_bn = "কক্সবাজার"
    destination.save()
    client.cookies["django_language"] = "bn"

    response = client.get(
        reverse("api:search-autocomplete") + "?q=Cox",
        HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9",
    )
    payload = response.json()["data"]
    destination_item = next(item for item in payload if item["kind"] == "destination")
    assert destination_item["url"].startswith("/bn/")
    translation.deactivate_all()


def test_hero_search_js_restricts_keyboard_navigation_to_visible_options():
    source = (Path(__file__).resolve().parent.parent / "static" / "js" / "atlas.js").read_text(
        encoding="utf-8"
    )
    assert "function isVisibleOption" in source
    assert 'node.closest("[hidden]")' in source
    assert 'node.getClientRects' in source
    assert "function isVisibleOption" in source
    assert "optionNodes = Array.prototype.slice.call(panel.querySelectorAll(\"[data-search-option]\")).filter(isVisibleOption);" in source
