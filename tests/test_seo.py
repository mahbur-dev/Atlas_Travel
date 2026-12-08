"""Phase 04: canonical URLs, hreflang, sitemap, robots and structured data."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

import pytest
from django.test import override_settings

from apps.packages.models import PackageStatus

pytestmark = pytest.mark.django_db

SITE = "https://atlas.example"
XHTML = "{http://www.w3.org/1999/xhtml}link"
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def _jsonld_blocks(html: str) -> list[dict]:
    matches = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S
    )
    blocks: list[dict] = []
    for block in matches:
        parsed = json.loads(block)
        blocks.extend(parsed if isinstance(parsed, list) else [parsed])
    return blocks


@override_settings(ATLAS_SITE_URL=SITE)
def test_canonical_and_reciprocal_hreflang(client):
    response = client.get("/en/packages/?sort=price_low")
    html = response.content.decode()
    assert f'<link rel="canonical" href="{SITE}/en/packages/">' in html
    assert f'hreflang="en" href="{SITE}/en/packages/"' in html
    assert f'hreflang="bn" href="{SITE}/bn/packages/"' in html
    assert f'hreflang="x-default" href="{SITE}/en/packages/"' in html
    # The canonical never carries a query string.
    assert "price_low" not in re.search(r'rel="canonical" href="([^"]+)"', html).group(1)


@override_settings(ATLAS_SITE_URL=SITE)
def test_bengali_page_is_self_canonical(client):
    response = client.get("/bn/packages/")
    html = response.content.decode()
    assert f'<link rel="canonical" href="{SITE}/bn/packages/">' in html
    assert '<html lang="bn"' in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_metadata_and_open_graph_on_detail(client, destination):
    response = client.get(f"/en/destinations/{destination.slug}/")
    html = response.content.decode()
    assert '<meta name="description" content="' in html
    assert f'<meta property="og:url" content="{SITE}/en/destinations/{destination.slug}/">' in html
    assert '<meta property="og:image" content="' in html
    assert '<meta name="twitter:card" content="summary_large_image">' in html
    assert '<link rel="icon"' in html and "favicon.svg" in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_package_structured_data_is_real_and_supported(client, package):
    html = client.get(f"/en/packages/{package.slug}/").content.decode()
    blocks = _jsonld_blocks(html)
    types = {block.get("@type") for block in blocks}
    assert {"BreadcrumbList", "Product"} <= types
    product = next(block for block in blocks if block["@type"] == "Product")
    assert product["name"]
    assert product["offers"]["priceCurrency"] == "BDT"
    assert product["offers"]["price"]
    # Never invent ratings.
    assert "aggregateRating" not in json.dumps(blocks)
    assert "review" not in json.dumps(blocks).lower()


@override_settings(ATLAS_SITE_URL=SITE)
def test_home_has_organisation_structured_data(client):
    html = client.get("/en/").content.decode()
    blocks = _jsonld_blocks(html)
    organisation = next(block for block in blocks if block["@type"] == "TravelAgency")
    assert organisation["url"] == f"{SITE}/"


@override_settings(ATLAS_SITE_URL=SITE)
def test_sitemap_is_valid_and_uses_the_canonical_domain(client, package, draft_package):
    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    assert response["Content-Type"] == "application/xml"
    xml = response.content.decode()
    root = ET.fromstring(xml)  # valid XML or this raises

    locations = [node.text for node in root.iter(f"{SITEMAP_NS}loc")]
    assert f"{SITE}/en/packages/{package.slug}/" in locations
    assert f"{SITE}/bn/packages/{package.slug}/" in locations
    assert not any("localhost" in location for location in locations)
    assert not any("/admin/" in location for location in locations)
    assert not any("/booking/" in location for location in locations)
    assert not any("/accounts/" in location for location in locations)
    assert not any(draft_package.slug in location for location in locations)

    # Every URL advertises reciprocal en/bn alternates plus x-default.
    for url in root.iter(f"{SITEMAP_NS}url"):
        alternates = {link.get("hreflang") for link in url.findall(XHTML)}
        assert {"en", "bn", "x-default"} <= alternates


@override_settings(ATLAS_SITE_URL=SITE)
def test_unpublished_and_archived_packages_are_excluded(client, package):
    package.status = PackageStatus.ARCHIVED
    package.save(update_fields=["status", "updated_at"])
    xml = client.get("/sitemap.xml").content.decode()
    assert package.slug not in xml


def test_robots_txt_disallows_private_paths(client):
    response = client.get("/robots.txt")
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/plain")
    body = response.content.decode()
    assert "Allow: /quotes/request/" in body
    for private in ("/admin/", "/accounts/", "/dashboard/", "/portal/",
                    "/booking/", "/payments/", "/agency/", "/quotes/", "/api/"):
        assert f"Disallow: {private}" in body
    assert "Sitemap: " in body and body.rstrip().endswith("/sitemap.xml")


def test_private_pages_are_noindex(client, customer):
    # The login page redirects an authenticated user, so check it signed out.
    html = client.get("/en/accounts/login/").content.decode()
    assert '<meta name="robots" content="noindex,nofollow">' in html
    client.force_login(customer)
    html = client.get("/en/portal/bookings/").content.decode()
    assert '<meta name="robots" content="noindex,nofollow">' in html
