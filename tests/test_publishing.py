"""Audit finding E — publishing readiness and public visibility."""
from __future__ import annotations

import pytest
from django.core.exceptions import ValidationError

from apps.bookings.services import create_package_booking
from apps.packages.models import Package, PackageStatus, VersionStatus
from apps.packages.readiness import version_readiness
from apps.packages.services import package_queryset

pytestmark = pytest.mark.django_db


def _draft_version(package):
    return package.versions.first()


def test_package_without_days_cannot_be_published(draft_package, staff):
    version = _draft_version(draft_package)
    version.days.all().delete()
    with pytest.raises(ValidationError) as exc:
        version.publish(staff)
    assert any("itinerary" in problem.lower() for problem in exc.value.messages)
    version.refresh_from_db()
    assert version.status == VersionStatus.DRAFT


def test_missing_itinerary_day_is_detected(draft_package):
    version = _draft_version(draft_package)
    version.days.filter(day_number=4).delete()
    result = version_readiness(version)
    assert not result["ready"]
    assert any("missing" in problem.lower() for problem in result["problems"])


def test_unapproved_cost_sheet_blocks_publication(draft_package, staff):
    version = _draft_version(draft_package)
    sheet = version.cost_sheet
    sheet.status = "DRAFT"
    sheet.save(update_fields=["status"])
    version.refresh_from_db()
    with pytest.raises(ValidationError) as exc:
        version.publish(staff)
    assert any("approved" in problem.lower() for problem in exc.value.messages)


def test_zero_seat_capacity_blocks_publication(draft_package, staff):
    version = _draft_version(draft_package)
    version.seat_capacity = 0
    version.save()
    with pytest.raises(ValidationError):
        version.publish(staff)


def test_valid_draft_can_be_published_and_becomes_public(draft_package, staff):
    version = _draft_version(draft_package)
    assert not package_queryset().filter(pk=draft_package.pk).exists()

    version.publish(staff)
    draft_package.refresh_from_db()
    version.refresh_from_db()

    assert version.status == VersionStatus.PUBLISHED
    assert draft_package.status == PackageStatus.PUBLISHED
    assert draft_package.current_version_id == version.pk
    assert package_queryset().filter(pk=draft_package.pk).exists()


def test_package_flagged_published_with_a_draft_version_is_hidden(draft_package):
    """Simulate legacy inconsistent data with raw SQL; normal paths now refuse it."""
    from django.db import connection

    version = draft_package.versions.first()
    with pytest.raises(ValidationError):
        draft_package.status = PackageStatus.PUBLISHED
        draft_package.current_version = version
        draft_package.save(update_fields=["status", "current_version", "updated_at"])
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE packages_package SET status=%s, current_version_id=%s WHERE id=%s",
            ["PUBLISHED", version.pk, draft_package.pk],
        )
    assert not package_queryset().filter(pk=draft_package.pk).exists()


def test_unpublished_version_cannot_be_booked(draft_package, customer):
    version = draft_package.versions.first()
    departure = version.departures.first()
    with pytest.raises(ValidationError, match="not published"):
        create_package_booking(
            customer=customer, version=version, departure=departure, parties=1,
            adults=2, children=0, contact_name="Test",
            contact_email="traveller@test.local",
        )


def test_archiving_a_published_version_removes_it_from_the_catalogue(package):
    version = package.current_version
    version.status = VersionStatus.ARCHIVED
    version.save()
    package.refresh_from_db()
    assert not package_queryset().filter(pk=package.pk).exists()


def test_publish_records_the_actor_and_timestamp(draft_package, staff):
    version = _draft_version(draft_package)
    version.publish(staff)
    version.refresh_from_db()
    assert version.published_by_id == staff.pk
    assert version.published_at is not None
