"""Round-2 audit: no published-content bypass and atomic publishing."""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from django.contrib.admin.sites import AdminSite
from django.core.exceptions import ValidationError
from django.db import close_old_connections, transaction
from django.test import RequestFactory

from apps.accounts.models import User
from apps.bookings.models import PriceSnapshot
from apps.bookings.services import create_package_booking
from apps.destinations.models import Destination
from apps.packages.admin import PackageAdmin
from apps.packages.immutability import PublishedVersionImmutable
from apps.packages.models import (
    Package,
    PackageActivityComponent,
    PackageCostComponent,
    PackageCostSheet,
    PackageDay,
    PackageGuideComponent,
    PackageHotelComponent,
    PackageMealComponent,
    PackagePricing,
    PackageStatus,
    PackageTransportComponent,
    PackageVersion,
    VersionStatus,
)

pytestmark = pytest.mark.django_db


def test_allow_published_edit_keyword_no_longer_exists(package):
    version = package.current_version
    version.duration_days = 9
    # The removed escape hatch cannot save a change; a no-op save would now fail
    # with TypeError because Model.save() no longer accepts the keyword.
    with pytest.raises(PublishedVersionImmutable):
        version.save(allow_published_edit=True)
    version.refresh_from_db()
    assert version.duration_days == 4


def test_bulk_create_cannot_insert_a_published_version(draft_package):
    published = PackageVersion(
        package=draft_package, version_number=2, status=VersionStatus.PUBLISHED,
        duration_days=2, seat_capacity=10,
    )
    with pytest.raises(PublishedVersionImmutable):
        PackageVersion.objects.bulk_create([published])
    assert not PackageVersion.objects.filter(
        package=draft_package, version_number=2
    ).exists()


def test_bulk_update_cannot_rewrite_a_published_version(package):
    version = package.current_version
    version.duration_days = 8
    with pytest.raises(PublishedVersionImmutable):
        PackageVersion.objects.bulk_update([version], ["duration_days"])
    version.refresh_from_db()
    assert version.duration_days == 4


CHILD_MODELS = [
    PackageDay,
    PackageHotelComponent,
    PackageTransportComponent,
    PackageActivityComponent,
    PackageMealComponent,
    PackageGuideComponent,
]


@pytest.mark.parametrize("model", CHILD_MODELS)
def test_child_bulk_create_cannot_touch_a_published_version(package, model):
    child = model(version=package.current_version)
    with pytest.raises(PublishedVersionImmutable):
        model.objects.bulk_create([child])


def test_cost_sheet_bulk_paths_are_frozen(package):
    version = package.current_version
    with pytest.raises(PublishedVersionImmutable):
        PackageCostSheet.objects.bulk_create([PackageCostSheet(version=version)])
    sheet = PackageCostSheet.objects.get(version=version)
    with pytest.raises(PublishedVersionImmutable):
        PackageCostSheet.objects.filter(pk=sheet.pk).update(markup_pct=Decimal("99.00"))
    with pytest.raises(PublishedVersionImmutable):
        PackageCostSheet.objects.filter(pk=sheet.pk).delete()


def test_cost_component_bulk_paths_are_frozen(package):
    sheet = package.current_version.cost_sheet
    component = PackageCostComponent(cost_sheet=sheet, component_type="OTHER",
                                     description="sneaky")
    with pytest.raises(PublishedVersionImmutable):
        PackageCostComponent.objects.bulk_create([component])
    existing = sheet.components.first()
    existing.description = "rewritten"
    with pytest.raises(PublishedVersionImmutable):
        PackageCostComponent.objects.bulk_update([existing], ["description"])


def test_pricing_bulk_paths_are_frozen(package):
    sheet = package.current_version.cost_sheet
    pricing = sheet.pricing
    with pytest.raises(PublishedVersionImmutable):
        PackagePricing.objects.bulk_create([PackagePricing(cost_sheet=sheet)])
    pricing.b2c_selling_price = Decimal("1.00")
    with pytest.raises(PublishedVersionImmutable):
        PackagePricing.objects.bulk_update([pricing], ["b2c_selling_price"])
    with pytest.raises(PublishedVersionImmutable):
        PackagePricing.objects.filter(pk=pricing.pk).update(b2b_selling_price=Decimal("2.00"))


def test_package_content_is_frozen_after_publication(package):
    package.name = "Silently renamed"
    with pytest.raises(ValidationError):
        package.save()
    package.refresh_from_db()
    assert package.name.startswith("Test Package")

    with pytest.raises(PublishedVersionImmutable):
        Package.objects.filter(pk=package.pk).update(summary="bulk rewrite")
    package.refresh_from_db()
    assert package.summary == "A test package"


def test_package_destinations_cannot_change_after_publication(package, country):
    extra = Destination.objects.create(name="Sylhet", slug="sylhet", country=country)
    with pytest.raises(ValidationError):
        # ``add()`` joins the surrounding transaction without a savepoint; wrap
        # it so this deliberate failure does not poison the test transaction.
        with transaction.atomic():
            package.destinations.add(extra)
    assert not package.destinations.filter(pk=extra.pk).exists()


def test_package_admin_renders_content_read_only(package):
    request = RequestFactory().get("/admin/")
    request.user = User(email="admin@example.com", is_staff=True, is_superuser=True)
    model_admin = PackageAdmin(Package, AdminSite())
    readonly = model_admin.get_readonly_fields(request, package)
    for field in ("name", "name_bn", "summary", "description", "highlights",
                  "inclusions", "exclusions", "terms", "cancellation_policy",
                  "destinations", "meta_title"):
        assert field in readonly, field


def test_draft_package_and_children_remain_editable(draft_package):
    draft_package.name = "Draft renamed"
    draft_package.save()
    version = draft_package.versions.first()
    version.change_summary = "still editable"
    version.save()
    PackageDay.objects.bulk_create([
        PackageDay(version=version, day_number=99, title="Bulk draft day"),
    ])
    assert version.days.filter(day_number=99).exists()


def test_historical_booking_snapshot_survives_a_content_change(package, customer, inventory):
    departure = package.current_version.departures.first()
    booking = create_package_booking(
        customer=customer, version=package.current_version, departure=departure,
        parties=1, adults=2, children=0, contact_name="Test",
        contact_email=customer.email,
    )
    snapshot = PriceSnapshot.objects.get(booking=booking)
    before = (booking.package_version_id, snapshot.total_amount, snapshot.currency)
    with pytest.raises(ValidationError):
        package.description = "changed after sale"
        package.save()
    booking.refresh_from_db()
    snapshot.refresh_from_db()
    assert (booking.package_version_id, snapshot.total_amount, snapshot.currency) == before


def test_publish_rolls_back_when_package_update_fails(monkeypatch, draft_package):
    version = draft_package.versions.first()

    def explode(self, *args, **kwargs):
        raise RuntimeError("package write failed")

    monkeypatch.setattr(Package, "save", explode)
    with pytest.raises(RuntimeError):
        version.publish(None)
    version.refresh_from_db()
    draft_package.refresh_from_db()
    assert version.status == VersionStatus.DRAFT
    assert version.published_at is None
    assert draft_package.current_version_id is None
    assert draft_package.status == PackageStatus.DRAFT


@pytest.mark.django_db(transaction=True)
def test_concurrent_publication_publishes_exactly_once(draft_package):
    version = draft_package.versions.first()
    barrier = threading.Barrier(2)

    def attempt():
        close_old_connections()
        try:
            fresh = PackageVersion.objects.get(pk=version.pk)
            barrier.wait(timeout=10)
            fresh.publish(None)
            return "published"
        except Exception as exc:  # noqa: BLE001 - the assertion is the outcome
            return type(exc).__name__
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))

    assert PackageVersion.objects.filter(pk=version.pk,
                                         status=VersionStatus.PUBLISHED).count() == 1
    assert draft_package.versions.filter(status=VersionStatus.PUBLISHED).count() == 1
    assert "published" in results
