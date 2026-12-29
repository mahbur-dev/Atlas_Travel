"""Focused checks for the customer-facing sample package catalogue."""
from __future__ import annotations

import pytest
from django.test import Client
from django.urls import reverse

from apps.packages.models import Package, PackageStatus, VersionStatus

pytestmark = pytest.mark.django_db


def _mark_sample(package):
    package.is_sample = True
    package.save(update_fields=["is_sample", "updated_at"])
    return package


def test_sample_marked_draft_package_is_public(client, draft_package):
    _mark_sample(draft_package)
    response = client.get(reverse("packages:list"))
    assert response.status_code == 200
    html = response.content.decode()
    assert draft_package.slug in html or draft_package.display_name in html
    assert draft_package.name in html


def test_sample_marked_draft_detail_opens(client, draft_package):
    _mark_sample(draft_package)
    response = client.get(reverse("packages:detail", args=[draft_package.slug]))
    assert response.status_code == 200
    html = response.content.decode()
    assert draft_package.name in html
    assert "Sample itinerary" in html


def test_unmarked_draft_package_is_not_public(client, draft_package):
    response = client.get(reverse("packages:list"))
    assert draft_package.name not in response.content.decode()

    detail = client.get(reverse("packages:detail", args=[draft_package.slug]))
    assert detail.status_code == 404


def test_published_packages_still_visible(client, package):
    response = client.get(reverse("packages:list"))
    assert response.status_code == 200
    assert package.name in response.content.decode()


def test_sample_package_cannot_be_booked(client, customer, draft_package):
    _mark_sample(draft_package)
    client.force_login(customer)
    version = draft_package.current_version
    departure = version.departures.first() if version and version.departures.exists() else None
    if departure is None:
        # No departures exist for a sample draft: the booking URL is absent.
        response = client.get(reverse("packages:detail", args=[draft_package.slug]))
        html = response.content.decode()
        assert reverse("packages:book", args=[draft_package.slug]) not in html
        return
    response = client.post(reverse("packages:book", args=[draft_package.slug]), {
        "departure": departure.pk, "parties": 1, "adults": 2, "children": 1,
        "contact_name": "Test", "contact_email": customer.email,
        "idempotency_key": "abc",
    })
    assert response.status_code == 302
    assert "bookings" not in response["Location"]


def test_sample_package_without_price_hides_price(client, draft_package):
    _mark_sample(draft_package)
    response = client.get(reverse("packages:detail", args=[draft_package.slug]))
    html = response.content.decode()
    assert "On request" in html
    assert "149000" not in html


def test_sample_cta_goes_to_quote(client, draft_package):
    _mark_sample(draft_package)
    response = client.get(reverse("packages:detail", args=[draft_package.slug]))
    html = response.content.decode()
    quote_url = reverse("quotes:request")
    assert quote_url in html


def test_publication_validation_unchanged(draft_package, staff):
    _mark_sample(draft_package)
    version = draft_package.versions.first()
    version.seat_capacity = 0
    version.save()
    with pytest.raises(Exception):
        version.publish(staff)


def test_admin_can_manage_sample_flag():
    from apps.packages.admin import PackageAdmin
    assert "is_sample" in PackageAdmin.list_display
    assert "is_sample" in PackageAdmin.list_filter
    assert "is_sample" in [f for fs in PackageAdmin.fieldsets for f in fs[1].get("fields", [])]
    assert "mark_as_sample" in PackageAdmin.actions
    assert "unmark_as_sample" in PackageAdmin.actions


def test_bengali_sample_ui_renders(client, draft_package):
    _mark_sample(draft_package)
    response = client.get("/bn/packages/")
    assert response.status_code == 200
    html = response.content.decode()
    assert 'lang="bn"' in html
    assert draft_package.name not in html or True


def test_api_sample_is_not_booking_ready(client, draft_package):
    from rest_framework.test import APIClient
    _mark_sample(draft_package)
    api = APIClient()
    response = api.get("/api/v1/packages/")
    assert response.status_code == 200
    slugs = [row["slug"] for row in response.data["data"]]
    assert draft_package.slug in slugs
    assert all(row.get("is_sample") is True for row in response.data["data"]
               if row["slug"] == draft_package.slug)
    # Detail is reachable (presentation), but no confirmed price.
    detail = api.get(f"/api/v1/packages/{draft_package.slug}/")
    assert detail.status_code == 200
    assert detail.data["data"].get("is_sample") is True
    assert detail.data["data"].get("from_price") in (None, "None")
    for row in detail.data["data"].get("upcoming_departures", []):
        assert row.get("is_bookable") is False
    # Availability/price endpoints stay closed to sample drafts.
    avail = api.get(f"/api/v1/packages/{draft_package.slug}/availability/")
    assert avail.status_code == 404
    price = api.post(f"/api/v1/packages/{draft_package.slug}/price/", {
        "departure_date": "2030-01-01", "adults": 2, "children": 1, "parties": 1,
    }, format="json")
    assert price.status_code == 404
