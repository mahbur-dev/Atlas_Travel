"""Focused checks for the Packages page pre-publication copy correction."""
from __future__ import annotations

import pytest

from django.test import Client
from django.urls import reverse
from django.utils import translation

pytestmark = pytest.mark.django_db


def test_zero_published_packages_shows_prepublication_empty_state(client):
    response = client.get(reverse("packages:list"))

    assert response.status_code == 200
    html = response.content.decode()
    assert "No published packages are available yet." in html
    assert "Our travel designers can build a custom itinerary for your dates." in html
    assert "Request a quote" in html
    # Pre-publication hero copy.
    assert "Curated travel packages are being prepared" in html
    assert "Itineraries, departure dates, and prices are confirmed before publication." in html
    assert "Request a custom itinerary in the meantime." in html
    # Misleading pricing disclaimer is hidden while nothing is published.
    assert "Prices are per party unless stated on the itinerary." not in html
    # SEO no longer promises real prices/departures.
    assert "curated itineraries being prepared" in html.lower()
    assert "transparent per-party pricing" not in html.lower()
    assert "real prices" not in html.lower()


def test_published_packages_filter_no_match_keeps_filter_empty_state(client, package):
    response = client.get(reverse("packages:list") + "?destination=does-not-exist")

    assert response.status_code == 200
    html = response.content.decode()
    assert "No packages match those filters yet." in html
    assert "No published packages are available yet." not in html


def test_bengali_packages_page_renders(client):
    response = client.get("/bn/packages/")

    assert response.status_code == 200
    html = response.content.decode()
    assert 'lang="bn"' in html
    assert "বাছাই করা ভ্রমণ প্যাকেজ প্রস্তুত করা হচ্ছে" in html
    translation.activate("en")
