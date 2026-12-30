"""Phase 1 — Package booking system completion readiness tests.

Covers the Phase 1 readiness gate change: a package version cannot be published
without at least one departure, while the sample catalogue and published
packages keep their existing customer-facing behaviour.
"""
from __future__ import annotations

import pytest
from django.core.exceptions import ValidationError

from apps.packages.models import (
    Package,
    PackageDeparture,
    PackageStatus,
    VersionStatus,
)
from apps.packages.readiness import version_readiness
from apps.packages.services import package_queryset

pytestmark = pytest.mark.django_db


def test_version_without_departure_is_not_ready(draft_package):
    version = draft_package.versions.first()
    version.departures.all().delete()
    result = version_readiness(version)
    assert not result["ready"]
    assert any("no departures" in problem.lower() for problem in result["problems"])


def test_version_without_departure_cannot_be_published(draft_package, staff):
    version = draft_package.versions.first()
    version.departures.all().delete()
    with pytest.raises(ValidationError) as exc:
        version.publish(staff)
    assert any("no departures" in problem.lower() for problem in exc.value.messages)
    version.refresh_from_db()
    assert version.status == VersionStatus.DRAFT


def test_version_with_departure_is_ready(draft_package):
    version = draft_package.versions.first()
    result = version_readiness(version)
    assert result["ready"]


def test_published_package_still_visible_and_bookable(package):
    assert package.status == PackageStatus.PUBLISHED
    assert package_queryset().filter(pk=package.pk).exists()
    departure = package.current_version.departures.first()
    assert departure is not None
    assert departure.is_bookable


def test_sample_draft_package_remains_visible_without_publish(draft_package, client):
    from django.urls import reverse

    draft_package.is_sample = True
    draft_package.save(update_fields=["is_sample", "updated_at"])
    response = client.get(reverse("packages:detail", args=[draft_package.slug]))
    assert response.status_code == 200
    assert draft_package.name in response.content.decode()
    assert draft_package.from_price is None


def test_sample_draft_without_departure_still_renders(draft_package, client):
    from django.urls import reverse

    draft_package.is_sample = True
    draft_package.save(update_fields=["is_sample", "updated_at"])
    draft_package.versions.first().departures.all().delete()
    response = client.get(reverse("packages:detail", args=[draft_package.slug]))
    assert response.status_code == 200


def test_published_package_can_be_booked_end_to_end(package, customer, client):
    from django.urls import reverse

    client.force_login(customer)
    version = package.current_version
    departure = version.departures.first()
    assert departure is not None
    response = client.post(reverse("packages:book", args=[package.slug]), {
        "departure": departure.pk,
        "parties": 1,
        "adults": 2,
        "children": 1,
        "contact_name": "Test Traveller",
        "contact_email": customer.email,
        "idempotency_key": "phase1-e2e",
    })
    assert response.status_code == 302
    assert "bookings" in response["Location"] or "pay" in response["Location"]


def test_admin_readiness_filter_separates_ready_and_incomplete(draft_package, package):
    from apps.packages.admin import PackageReadinessFilter
    from django.test import RequestFactory

    draft_package.versions.first().departures.all().delete()
    request = RequestFactory().get("/")
    qs = type(package).objects.all()
    filt = PackageReadinessFilter(request, {"readiness": ["ready"]}, type(package), None)
    ready_qs = filt.queryset(request, qs)
    assert package.pk in list(ready_qs.values_list("pk", flat=True))
    assert draft_package.pk not in list(ready_qs.values_list("pk", flat=True))