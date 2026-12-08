"""Audit finding B — published PackageVersion and child records are immutable."""
from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.admin.sites import AdminSite
from django.core.exceptions import ValidationError
from django.test import RequestFactory

from apps.accounts.models import User
from apps.packages.admin import PackageDayInline, PackageVersionAdmin
from apps.packages.costing import override_component, recalculate_totals
from apps.packages.immutability import PublishedVersionImmutable
from apps.packages.models import (
    Package,
    PackageDay,
    PackageHotelComponent,
    PackageVersion,
    VersionStatus,
)

pytestmark = pytest.mark.django_db


def test_published_version_rejects_a_direct_field_change(package):
    version = package.current_version
    version.duration_days = 9
    with pytest.raises(PublishedVersionImmutable):
        version.save()
    version.refresh_from_db()
    assert version.duration_days == 4


@pytest.mark.parametrize("field,value", [
    ("party_children", 5),
    ("party_rooms", 3),
    ("tax_pct", Decimal("12.00")),
    ("seat_capacity", 99),
    ("change_summary", "silent edit"),
])
def test_every_business_field_is_frozen(package, field, value):
    version = package.current_version
    setattr(version, field, value)
    with pytest.raises(PublishedVersionImmutable):
        version.save()


def test_queryset_update_cannot_bypass_the_guard(package):
    version = package.current_version
    with pytest.raises(PublishedVersionImmutable):
        PackageVersion.objects.filter(pk=version.pk).update(duration_days=7)
    version.refresh_from_db()
    assert version.duration_days == 4


def test_queryset_cannot_publish_directly(draft_package):
    version = draft_package.versions.first()
    with pytest.raises(PublishedVersionImmutable):
        PackageVersion.objects.filter(pk=version.pk).update(status="PUBLISHED")


def test_draft_version_cannot_be_saved_as_published(package):
    package2 = Package.objects.create(name="Draft two", code="DRF-2", slug="draft-two")
    version = PackageVersion.objects.create(package=package2, duration_days=1,
                                            seat_capacity=1)
    version.status = VersionStatus.PUBLISHED
    with pytest.raises(ValidationError, match="publish"):
        version.save()


def test_child_records_cannot_be_edited_or_deleted(package):
    day = package.current_version.days.first()
    day.title = "Rewritten history"
    with pytest.raises(PublishedVersionImmutable):
        day.save()
    with pytest.raises(PublishedVersionImmutable):
        day.delete()
    with pytest.raises(PublishedVersionImmutable):
        PackageDay.objects.filter(pk=day.pk).update(title="Bulk rewrite")
    with pytest.raises(PublishedVersionImmutable):
        PackageDay.objects.filter(version=package.current_version).delete()
    day.refresh_from_db()
    assert day.title == "Day 1"
    assert package.current_version.days.count() == 4


def test_new_child_cannot_be_added_to_a_published_version(package):
    with pytest.raises(PublishedVersionImmutable):
        PackageDay.objects.create(version=package.current_version, day_number=9,
                                  title="Extra day")
    with pytest.raises(PublishedVersionImmutable):
        PackageHotelComponent.objects.create(
            version=package.current_version, day_from=3, day_to=4,
            hotel=package.current_version.hotel_components.first().hotel,
            room_type=package.current_version.hotel_components.first().room_type,
            rooms=1,
        )


def test_cost_sheet_and_pricing_are_frozen(package):
    sheet = package.current_version.cost_sheet
    with pytest.raises(PublishedVersionImmutable):
        recalculate_totals(sheet)
    component = sheet.components.first()
    with pytest.raises(PublishedVersionImmutable):
        override_component(component, Decimal("1.00"), actor=None, reason="try")
    pricing = sheet.pricing
    pricing.b2c_selling_price = Decimal("1.00")
    with pytest.raises(PublishedVersionImmutable):
        pricing.save()


def test_published_version_cannot_be_deleted(package):
    version = package.current_version
    with pytest.raises(PublishedVersionImmutable):
        version.delete()
    with pytest.raises(PublishedVersionImmutable):
        PackageVersion.objects.filter(pk=version.pk).delete()


def test_a_new_version_can_be_created_and_published(package, staff):
    old = package.current_version
    new = PackageVersion.objects.create(
        package=package, version_number=2, duration_days=4, seat_capacity=20,
        party_adults=2, party_children=1, party_rooms=1,
    )
    for number in range(1, 5):
        PackageDay.objects.create(version=new, day_number=number, title=f"Day {number}")
    sheet = old.cost_sheet
    from apps.packages.models import (
        CostSheetStatus,
        PackageCostComponent,
        PackageCostSheet,
        PackagePricing,
    )

    new_sheet = PackageCostSheet.objects.create(
        version=new, currency="BDT", status=CostSheetStatus.APPROVED,
        markup_pct=Decimal("24.00"),
    )
    PackageCostComponent.objects.create(
        cost_sheet=new_sheet, component_type="HOTEL", description="Hotel",
        quantity=Decimal("1"), unit_cost=Decimal("119200.00"), amount=Decimal("119200.00"),
        currency="BDT", converted_amount=Decimal("119200.00"), fx_rate_value=Decimal("1.0"),
        fx_derived=True,
    )
    recalculate_totals(new_sheet)
    PackagePricing.objects.update_or_create(
        cost_sheet=new_sheet,
        defaults={"currency": "BDT", "b2c_selling_price": Decimal("149000.00"),
                  "b2b_selling_price": Decimal("138000.00")},
    )
    new.publish(staff)

    package.refresh_from_db()
    old.refresh_from_db()
    assert old.status == VersionStatus.PUBLISHED
    assert old.duration_days == 4
    assert package.current_version_id == new.pk
    assert new.status == VersionStatus.PUBLISHED


def test_admin_blocks_editing_published_inlines(package):
    request = RequestFactory().get("/admin/")
    request.user = User(email="admin@example.com", is_staff=True, is_superuser=True)
    inline = PackageDayInline(PackageVersion, AdminSite())
    assert inline.has_change_permission(request, package.current_version) is False
    assert inline.has_add_permission(request, package.current_version) is False
    assert inline.has_delete_permission(request, package.current_version) is False

    model_admin = PackageVersionAdmin(PackageVersion, AdminSite())
    readonly = model_admin.get_readonly_fields(request, package.current_version)
    assert "duration_days" in readonly
    assert "tax_pct" in readonly
    assert model_admin.has_delete_permission(request, package.current_version) is False
