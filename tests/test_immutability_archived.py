"""Audit finding 1 — ARCHIVED versions are immutable exactly like PUBLISHED.

Every mutation path for a version-owned record is exercised against an archived
version: model ``save()``/``delete()``, queryset ``update()``/``delete()`` and
the ``bulk_create()``/``bulk_update()`` shortcuts. The same policy must hold
for the cost sheet, its cost components and the pricing row.
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.admin.sites import AdminSite
from django.core.exceptions import ValidationError
from django.test import RequestFactory
from django.utils import timezone

from apps.accounts.models import User
from apps.agencies.models import Supplier
from apps.experiences.models import Activity, Guide, Restaurant
from apps.packages.admin import PackageDayInline, PackageVersionAdmin
from apps.packages.costing import override_component, recalculate_totals
from apps.packages.immutability import PublishedVersionImmutable
from apps.packages.models import (
    Package,
    PackageActivityComponent,
    PackageCostComponent,
    PackageCostSheet,
    PackageDay,
    PackageDeparture,
    PackageGuideComponent,
    PackageHotelComponent,
    PackageMealComponent,
    PackagePricing,
    PackageStatus,
    PackageTransportComponent,
    PackageVersion,
    VersionStatus,
)
from apps.transport.models import Route, TransportService

pytestmark = pytest.mark.django_db


@pytest.fixture
def archived(package):
    """The package fixture is published; archive it through the domain method."""
    version = package.current_version
    version.archive()
    version.refresh_from_db()
    assert version.status == VersionStatus.ARCHIVED
    return version


CHILD_MODELS = [
    PackageDay,
    PackageHotelComponent,
    PackageTransportComponent,
    PackageActivityComponent,
    PackageMealComponent,
    PackageGuideComponent,
]


def test_archiving_a_published_version_is_allowed(package, archived):
    assert archived.status == VersionStatus.ARCHIVED
    assert archived.published_at is not None
    package.refresh_from_db()
    # Archiving a version is not unpublishing the package identity.
    assert package.status == PackageStatus.PUBLISHED
    assert PackageDeparture.objects.filter(version=archived).exists()


def test_a_draft_version_cannot_be_archived(draft_package):
    version = draft_package.versions.first()
    with pytest.raises(ValidationError, match="published"):
        version.archive()
    version.refresh_from_db()
    assert version.status == VersionStatus.DRAFT


@pytest.mark.parametrize("target", [VersionStatus.DRAFT, VersionStatus.PUBLISHED])
def test_archived_version_cannot_leave_the_archived_state(archived, target):
    archived.status = target
    with pytest.raises(PublishedVersionImmutable):
        archived.save()
    archived.refresh_from_db()
    assert archived.status == VersionStatus.ARCHIVED
    assert archived.published_at is not None


def test_archived_version_cannot_be_republished(archived):
    with pytest.raises(PublishedVersionImmutable, match="archived"):
        archived.publish(None)


@pytest.mark.parametrize("field,value", [
    ("party_children", 5),
    ("party_rooms", 3),
    ("tax_pct", Decimal("12.00")),
    ("seat_capacity", 99),
    ("change_summary", "silent edit"),
    ("duration_days", 9),
])
def test_every_archived_business_field_is_frozen(archived, field, value):
    setattr(archived, field, value)
    with pytest.raises(PublishedVersionImmutable):
        archived.save()


def test_archived_queryset_update_and_delete_are_refused(archived):
    with pytest.raises(PublishedVersionImmutable):
        PackageVersion.objects.filter(pk=archived.pk).update(duration_days=7)
    with pytest.raises(PublishedVersionImmutable):
        PackageVersion.objects.filter(pk=archived.pk).update(status="DRAFT")
    with pytest.raises(PublishedVersionImmutable):
        PackageVersion.objects.filter(pk=archived.pk).delete()
    archived.refresh_from_db()
    assert archived.duration_days == 4
    assert archived.status == VersionStatus.ARCHIVED


def test_archived_bulk_paths_are_refused(archived):
    archived.duration_days = 8
    with pytest.raises(PublishedVersionImmutable):
        PackageVersion.objects.bulk_update([archived], ["duration_days"])
    with pytest.raises(PublishedVersionImmutable):
        PackageVersion.objects.bulk_update([archived], ["status"])
    with pytest.raises(PublishedVersionImmutable):
        PackageVersion.objects.bulk_create([
            PackageVersion(package=archived.package, version_number=9,
                           status=VersionStatus.ARCHIVED, duration_days=2),
        ])
    archived.refresh_from_db()
    assert archived.duration_days == 4


def test_new_version_can_still_be_created_as_a_draft(archived):
    draft = PackageVersion.objects.create(
        package=archived.package, version_number=2, duration_days=4,
        seat_capacity=20,
    )
    PackageDay.objects.create(version=draft, day_number=1, title="Draft day")
    draft.change_summary = "still editable"
    draft.save()
    assert draft.days.filter(day_number=1).exists()


@pytest.mark.parametrize("model", CHILD_MODELS)
def test_archived_child_save_and_delete_are_refused(archived, model):
    # No row has to exist: the guard reads the parent state before any write.
    child = model(version=archived)
    with pytest.raises(PublishedVersionImmutable):
        child.save()
    with pytest.raises(PublishedVersionImmutable):
        child.delete()


CHILD_UPDATE_FIELDS = {
    PackageDay: {"title": "Bulk rewrite"},
    PackageHotelComponent: {"rooms": 2},
    PackageTransportComponent: {"seats": 2},
    PackageActivityComponent: {"pax": 2},
    PackageMealComponent: {"pax": 2},
    PackageGuideComponent: {"days": 2},
}


@pytest.fixture
def archived_with_children(destination, hotel, room_type):
    """An archived version that owns one row of every child type.

    The rows are created while the version is still DRAFT (the guard allows it),
    then the version is marked published with raw SQL and archived through the
    domain method. The costs are not part of the publish-readiness question here;
    the DB trigger only requires ``published_at`` for the DRAFT → PUBLISHED move.
    """
    from django.db import connection

    stamp = f"probe-{id(object())}"
    supplier = Supplier.objects.create(
        name=f"Probe supplier {stamp}", code=f"PRB{abs(hash(stamp)) % 10**8}",
        supplier_type="OTHER",
    )
    route = Route.objects.create(name=f"Probe route {stamp}")
    service = TransportService.objects.create(
        supplier=supplier, route=route, name=f"Probe transfer {stamp}",
        price_per_seat=Decimal("100.00"), seat_capacity=10,
    )
    activity = Activity.objects.create(
        name=f"Probe activity {stamp}", destination=destination,
    )
    restaurant = Restaurant.objects.create(
        name=f"Probe restaurant {stamp}", destination=destination,
    )
    guide = Guide.objects.create(name=f"Probe guide {stamp}")

    package = Package.objects.create(
        name=f"Probe package {stamp}", slug=stamp, code=f"PR{abs(hash(stamp)) % 10**8}",
        package_type="DOMESTIC", summary="Probe", description="Probe",
        status=PackageStatus.DRAFT,
    )
    version = PackageVersion.objects.create(
        package=package, version_number=1, duration_days=2, seat_capacity=10,
    )
    PackageDay.objects.create(version=version, day_number=1, title="Probe day")
    PackageHotelComponent.objects.create(
        version=version, day_from=1, day_to=2, hotel=hotel, room_type=room_type,
        rooms=1, cost_per_night=Decimal("100.00"),
    )
    PackageTransportComponent.objects.create(
        version=version, service=service, seats=1, cost_per_seat=Decimal("100.00"),
    )
    PackageActivityComponent.objects.create(
        version=version, activity=activity, pax=1, cost_per_person=Decimal("100.00"),
    )
    PackageMealComponent.objects.create(
        version=version, restaurant=restaurant, pax=1, cost_per_person=Decimal("100.00"),
    )
    PackageGuideComponent.objects.create(
        version=version, guide=guide, days=1, cost_per_day=Decimal("100.00"),
    )
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE packages_packageversion SET status = 'PUBLISHED', "
            "published_at = %s WHERE id = %s",
            [timezone.now(), version.pk],
        )
    version.refresh_from_db()
    assert version.status == VersionStatus.PUBLISHED
    version.archive()
    version.refresh_from_db()
    assert version.status == VersionStatus.ARCHIVED
    return version


@pytest.mark.parametrize("model", CHILD_MODELS)
def test_archived_child_queryset_paths_are_refused(archived_with_children, model):
    with pytest.raises(PublishedVersionImmutable):
        model.objects.filter(version=archived_with_children).update(
            **CHILD_UPDATE_FIELDS[model]
        )
    with pytest.raises(PublishedVersionImmutable):
        model.objects.filter(version=archived_with_children).delete()
    with pytest.raises(PublishedVersionImmutable):
        model.objects.bulk_create([model(version=archived_with_children)])
    with pytest.raises(PublishedVersionImmutable):
        model.objects.bulk_update([model(version=archived_with_children)],
                                  ["version_id"])


def test_archived_cost_sheet_component_and_pricing_are_frozen(archived):
    sheet = PackageCostSheet.objects.get(version=archived)
    with pytest.raises(PublishedVersionImmutable):
        recalculate_totals(sheet)
    component = PackageCostComponent.objects.get(cost_sheet=sheet)
    with pytest.raises(PublishedVersionImmutable):
        override_component(component, Decimal("1.00"), actor=None, reason="try")
    pricing = PackagePricing.objects.get(cost_sheet=sheet)

    for obj in (sheet, component, pricing):
        with pytest.raises(PublishedVersionImmutable):
            obj.save()
        with pytest.raises(PublishedVersionImmutable):
            obj.delete()

    with pytest.raises(PublishedVersionImmutable):
        PackageCostSheet.objects.filter(pk=sheet.pk).update(markup_pct=Decimal("99.00"))
    with pytest.raises(PublishedVersionImmutable):
        PackageCostSheet.objects.filter(pk=sheet.pk).delete()
    with pytest.raises(PublishedVersionImmutable):
        PackageCostSheet.objects.bulk_create([PackageCostSheet(version=archived)])
    existing_sheet = PackageCostSheet.objects.get(pk=sheet.pk)
    with pytest.raises(PublishedVersionImmutable):
        PackageCostSheet.objects.bulk_update([existing_sheet], ["markup_pct"])

    with pytest.raises(PublishedVersionImmutable):
        PackageCostComponent.objects.filter(cost_sheet=sheet).update(amount=Decimal("1"))
    with pytest.raises(PublishedVersionImmutable):
        PackageCostComponent.objects.filter(cost_sheet=sheet).delete()
    with pytest.raises(PublishedVersionImmutable):
        PackageCostComponent.objects.bulk_create([
            PackageCostComponent(cost_sheet=sheet, component_type="OTHER",
                                 description="sneaky"),
        ])
    with pytest.raises(PublishedVersionImmutable):
        PackageCostComponent.objects.bulk_update([component], ["description"])

    with pytest.raises(PublishedVersionImmutable):
        PackagePricing.objects.filter(pk=pricing.pk).update(
            b2c_selling_price=Decimal("1.00")
        )
    with pytest.raises(PublishedVersionImmutable):
        PackagePricing.objects.filter(pk=pricing.pk).delete()
    with pytest.raises(PublishedVersionImmutable):
        PackagePricing.objects.bulk_create([PackagePricing(cost_sheet=sheet)])
    with pytest.raises(PublishedVersionImmutable):
        PackagePricing.objects.bulk_update([pricing], ["b2c_selling_price"])


def test_archived_package_content_is_frozen_but_merchandising_moves(archived):
    package = archived.package
    assert package.pk
    package.name = "Silently renamed"
    with pytest.raises(ValidationError):
        package.save()
    with pytest.raises(PublishedVersionImmutable):
        Package.objects.filter(pk=package.pk).update(summary="bulk rewrite")

    # Merchandising flags were never part of what the customer bought.
    Package.objects.filter(pk=package.pk).update(is_featured=False, sort_order=7)
    package.refresh_from_db()
    assert package.is_featured is False
    assert package.sort_order == 7
    assert package.name.startswith("Test Package")


def test_archived_departures_stay_operational(archived):
    departure = PackageDeparture.objects.filter(version=archived).first()
    departure.booked_seats += 1
    departure.held_seats += 2
    departure.save()
    PackageDeparture.objects.filter(pk=departure.pk).update(notes="operational")
    departure.refresh_from_db()
    assert departure.booked_seats == 1
    assert departure.held_seats == 2
    assert departure.notes == "operational"


def test_archived_version_and_children_are_read_only_in_the_admin(archived):
    request = RequestFactory().get("/admin/")
    request.user = User(email="admin@example.com", is_staff=True, is_superuser=True)
    model_admin = PackageVersionAdmin(PackageVersion, AdminSite())
    assert model_admin.has_delete_permission(request, archived) is False
    readonly = model_admin.get_readonly_fields(request, archived)
    for field in ("duration_days", "tax_pct", "status", "party_children"):
        assert field in readonly, field

    inline = PackageDayInline(PackageVersion, AdminSite())
    assert inline.has_add_permission(request, archived) is False
    assert inline.has_change_permission(request, archived) is False
    assert inline.has_delete_permission(request, archived) is False
