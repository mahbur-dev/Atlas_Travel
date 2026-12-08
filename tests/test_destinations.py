"""Phase 03A: destination discovery, related packages and SEO."""
from __future__ import annotations

import json
import re

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.destinations.admin import DestinationAdmin
from apps.destinations.models import Destination
from apps.destinations.services import popular_destinations

pytestmark = pytest.mark.django_db


def _jsonld_blocks(html: str) -> list[dict]:
    matches = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S
    )
    blocks: list[dict] = []
    for block in matches:
        parsed = json.loads(block)
        blocks.extend(parsed if isinstance(parsed, list) else [parsed])
    return blocks


def test_destination_list_shows_featured_popular_and_real_package_counts(
    client, destination, package, draft_package
):
    destination.is_featured = True
    destination.save(update_fields=["is_featured"])

    response = client.get("/en/destinations/")
    html = response.content.decode()

    assert response.status_code == 200
    assert "Featured destinations" in html
    assert "Popular destinations" in html
    assert "Packages: 1" in html
    # The draft package must not be counted or exposed.
    assert "Packages: 2" not in html
    assert draft_package.name not in html


def test_destination_detail_shows_published_packages_not_drafts(
    client, destination, package, draft_package, country
):
    sibling = Destination.objects.create(
        name="Sibling Beach",
        slug="sibling-beach",
        country=country,
        is_domestic=True,
        short_description="A nearby coast",
    )

    response = client.get(f"/en/destinations/{destination.slug}/")
    html = response.content.decode()

    assert response.status_code == 200
    assert package.name in html
    assert draft_package.name not in html
    assert sibling.name in html
    assert "Nearby destinations" in html
    assert "Travel packages for" in html
    assert "Accommodation is included inside these packages" in html
    # Hotel-first presentation is removed from the destination page.
    assert "Hotels here" not in html
    assert "Browse hotels" not in html
    assert [p.pk for p in response.context["related_packages"]] == [package.pk]
    assert sibling in response.context["sibling_destinations"]


def test_destination_detail_respects_meta_title_and_description(client, destination):
    destination.meta_title = "Cox Bazar packages, seasons and travel guide"
    destination.meta_description = "Plan Cox Bazar with curated Atlas packages and local tips."
    destination.save(update_fields=["meta_title", "meta_description"])

    response = client.get(f"/en/destinations/{destination.slug}/")
    html = response.content.decode()

    assert f"<title>{destination.meta_title} · " in html
    assert (
        f'<meta name="description" content="{destination.meta_description}">' in html
    )
    blocks = _jsonld_blocks(html)
    types = {block.get("@type") for block in blocks}
    assert {"BreadcrumbList", "TouristDestination"} <= types
    destination_block = next(
        block for block in blocks if block["@type"] == "TouristDestination"
    )
    assert destination_block["name"] == destination.name
    assert destination_block["description"] == destination.meta_description
    assert "aggregateRating" not in json.dumps(blocks)


def test_destination_detail_uses_designed_image_fallback(client, destination):
    response = client.get(f"/en/destinations/{destination.slug}/")
    html = response.content.decode()

    assert "atlas-destination-hero-fallback" in html


def test_popular_destinations_rank_by_published_package_count(
    destination, package, country
):
    quiet = Destination.objects.create(
        name="Quiet Coast",
        slug="quiet-coast",
        country=country,
        is_domestic=True,
        short_description="No packages yet",
    )

    ranked = list(popular_destinations(limit=2))
    assert ranked[0].pk == destination.pk
    assert ranked[1].pk == quiet.pk


def test_bengali_destination_detail_renders_bengali_content(client, destination):
    destination.name_bn = "কক্সবাজার"
    destination.short_description_bn = "সমুদ্র সৈকত ও পাহাড়ের গল্প।"
    destination.save(update_fields=["name_bn", "short_description_bn"])

    response = client.get(f"/bn/destinations/{destination.slug}/")
    html = response.content.decode()

    assert response.status_code == 200
    assert "কক্সবাজার" in html
    assert "সমুদ্র সৈকত ও পাহাড়ের গল্প।" in html


def test_destination_admin_exposes_bengali_copy_images_and_package_links():
    fields = DestinationAdmin.fieldsets[1][1]["fields"]
    assert "short_description_bn" in fields
    assert "hero_image_preview" in fields
    assert "published_packages" in DestinationAdmin.readonly_fields

    model_admin = admin.site._registry[Destination]
    assert isinstance(model_admin, DestinationAdmin)
    assert "package_count_display" in model_admin.list_display


def test_destination_admin_change_page_renders_for_superuser(
    client, destination, package, settings
):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    admin_user = get_user_model().objects.create_superuser(
        email="admin@test.local", password="TestPass!2026"
    )
    client.force_login(admin_user)

    response = client.get(
        reverse("admin:destinations_destination_change", args=[destination.pk])
    )
    html = response.content.decode()

    assert response.status_code == 200
    assert "Published packages" in html
    assert package.name in html


def test_destination_admin_requires_staff(client, destination):
    response = client.get(
        reverse("admin:destinations_destination_change", args=[destination.pk])
    )

    assert response.status_code == 302
    assert "/admin/login/" in response.url
