"""Round-3 audit: database-level immutability, proven with raw SQL.

Every test here bypasses the ORM guards with ``cursor.execute`` so the MySQL
triggers installed by ``packages.0004`` are the only thing standing between the
write and the data. These tests run against real MySQL 8.0; SQLite cannot run
them and the module skips there.
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from django.db import OperationalError, connection, transaction

from apps.bookings.models import PriceSnapshot
from apps.bookings.services import create_package_booking
from apps.destinations.models import Destination
from apps.packages.models import (
    Package,
    PackageCostComponent,
    PackageCostSheet,
    PackageDay,
    PackageDeparture,
    PackagePricing,
    PackageVersion,
    VersionStatus,
)

pytestmark = pytest.mark.django_db


def execute(sql: str, params=None) -> None:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)


def fetch(sql: str, params=None):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def assert_blocked(sql: str, params=None) -> str:
    """The statement must raise MySQL error 1644 (SIGNAL SQLSTATE '45000')."""
    with pytest.raises(OperationalError) as caught:
        with transaction.atomic():
            execute(sql, params)
    message = str(caught.value)
    assert "atlas:" in message, message
    assert "(1644" in message or "1644" in message, message
    return message


requires_mysql = pytest.mark.skipif(
    connection.vendor != "mysql", reason="MySQL triggers are the subject under test"
)


@requires_mysql
def test_all_expected_triggers_exist():
    rows = fetch(
        "SELECT TRIGGER_NAME FROM information_schema.triggers "
        "WHERE trigger_schema = DATABASE()"
    )
    names = {row[0] for row in rows}
    expected = {
        "trg_pkgversion_before_update",
        "trg_pkgversion_before_delete",
        "trg_pkgversion_before_insert",
        "trg_pkgcostsheet_before_update",
        "trg_pkgcostsheet_before_delete",
        "trg_packagecostcomponent_before_insert",
        "trg_packagecostcomponent_before_update",
        "trg_packagecostcomponent_before_delete",
        "trg_packagepricing_before_insert",
        "trg_packagepricing_before_update",
        "trg_packagepricing_before_delete",
        "trg_package_before_update",
        "trg_package_before_delete",
        "trg_packagedestinations_before_insert",
        "trg_packagedestinations_before_delete",
    }
    for table in (
        "packageday", "packagehotelcomponent", "packagetransportcomponent",
        "packageactivitycomponent", "packagemealcomponent", "packageguidecomponent",
    ):
        for timing in ("before_insert", "before_update", "before_delete"):
            expected.add(f"trg_{table}_{timing}")
    missing = expected - names
    assert not missing, f"triggers missing: {sorted(missing)}"
    assert len(names) >= len(expected)


@requires_mysql
def test_raw_update_of_published_version_is_refused(package):
    version = package.current_version
    message = assert_blocked(
        "UPDATE packages_packageversion SET duration_days = 9 WHERE id = %s",
        [version.pk],
    )
    assert "immutable" in message
    version.refresh_from_db()
    assert version.duration_days == 4


@requires_mysql
def test_raw_update_of_published_tax_and_capacity_is_refused(package):
    version = package.current_version
    assert_blocked(
        "UPDATE packages_packageversion SET seat_capacity = 999, tax_pct = 0 WHERE id = %s",
        [version.pk],
    )
    version.refresh_from_db()
    assert version.seat_capacity == 20
    assert version.tax_pct == Decimal("5.00")


@requires_mysql
def test_raw_delete_of_published_version_is_refused(package):
    version = package.current_version
    assert_blocked("DELETE FROM packages_packageversion WHERE id = %s", [version.pk])
    assert PackageVersion.objects.filter(pk=version.pk).exists()


@requires_mysql
def test_raw_sql_cannot_publish_without_the_publish_marker(draft_package):
    version = draft_package.versions.first()
    assert_blocked(
        "UPDATE packages_packageversion SET status = 'PUBLISHED' WHERE id = %s",
        [version.pk],
    )
    version.refresh_from_db()
    assert version.status == VersionStatus.DRAFT


@requires_mysql
def test_raw_sql_cannot_unpublish_a_published_version(package):
    version = package.current_version
    assert_blocked(
        "UPDATE packages_packageversion SET status = 'DRAFT' WHERE id = %s",
        [version.pk],
    )
    version.refresh_from_db()
    assert version.status == VersionStatus.PUBLISHED


@requires_mysql
def test_raw_insert_of_child_into_published_version_is_refused(package):
    version = package.current_version
    before = PackageDay.objects.filter(version=version).count()
    assert_blocked(
        "INSERT INTO packages_packageday "
        "(version_id, day_number, title, title_bn, description, description_bn, "
        " meals_included, overnight_at, notes, created_at, updated_at) "
        "VALUES (%s, 99, 'Injected', '', '', '', '[]', '', '', NOW(6), NOW(6))",
        [version.pk],
    )
    assert PackageDay.objects.filter(version=version).count() == before


@requires_mysql
def test_raw_update_of_published_child_is_refused(package):
    day = PackageDay.objects.filter(version=package.current_version).first()
    assert_blocked(
        "UPDATE packages_packageday SET title = 'Rewritten' WHERE id = %s", [day.pk]
    )
    day.refresh_from_db()
    assert day.title != "Rewritten"


@requires_mysql
def test_raw_delete_of_published_child_is_refused(package):
    day = PackageDay.objects.filter(version=package.current_version).first()
    assert_blocked("DELETE FROM packages_packageday WHERE id = %s", [day.pk])
    assert PackageDay.objects.filter(pk=day.pk).exists()


@requires_mysql
def test_raw_update_of_published_cost_sheet_is_refused(package):
    sheet = PackageCostSheet.objects.get(version=package.current_version)
    assert_blocked(
        "UPDATE packages_packagecostsheet SET markup_pct = 99 WHERE id = %s", [sheet.pk]
    )
    sheet.refresh_from_db()
    assert sheet.markup_pct == Decimal("24.00")


@requires_mysql
def test_raw_update_of_published_cost_component_is_refused(package):
    component = PackageCostComponent.objects.filter(
        cost_sheet__version=package.current_version
    ).first()
    assert_blocked(
        "UPDATE packages_packagecostcomponent SET amount = 1 WHERE id = %s",
        [component.pk],
    )
    component.refresh_from_db()
    assert component.amount != Decimal("1.00")


@requires_mysql
def test_raw_update_of_published_pricing_is_refused(package):
    pricing = PackagePricing.objects.get(cost_sheet__version=package.current_version)
    assert_blocked(
        "UPDATE packages_packagepricing SET b2c_selling_price = 1 WHERE id = %s",
        [pricing.pk],
    )
    pricing.refresh_from_db()
    assert pricing.b2c_selling_price == Decimal("149000.00")


@requires_mysql
def test_raw_update_of_published_package_content_is_refused(package):
    assert_blocked(
        "UPDATE packages_package SET summary = 'raw rewrite' WHERE id = %s", [package.pk]
    )
    package.refresh_from_db()
    assert package.summary == "A test package"


@requires_mysql
def test_raw_update_of_package_bengali_content_is_refused(package):
    assert_blocked(
        "UPDATE packages_package SET name_bn = 'পরিবর্তন' WHERE id = %s", [package.pk]
    )
    package.refresh_from_db()
    assert package.name_bn == ""


@requires_mysql
def test_merchandising_flags_stay_writable(package):
    execute("UPDATE packages_package SET is_featured = 0, sort_order = 7 WHERE id = %s",
            [package.pk])
    package.refresh_from_db()
    assert package.is_featured is False
    assert package.sort_order == 7


@requires_mysql
def test_raw_delete_of_published_package_is_refused(package):
    assert_blocked("DELETE FROM packages_package WHERE id = %s", [package.pk])
    assert Package.objects.filter(pk=package.pk).exists()


@requires_mysql
def test_raw_destination_set_change_is_refused(package, country):
    extra = Destination.objects.create(name="Sylhet", slug="sylhet-db", country=country)
    assert_blocked(
        "INSERT INTO packages_package_destinations (package_id, destination_id) "
        "VALUES (%s, %s)",
        [package.pk, extra.pk],
    )
    assert not package.destinations.filter(pk=extra.pk).exists()


@requires_mysql
def test_raw_destination_removal_is_refused(package):
    destination = package.destinations.first()
    assert_blocked(
        "DELETE FROM packages_package_destinations "
        "WHERE package_id = %s AND destination_id = %s",
        [package.pk, destination.pk],
    )
    assert package.destinations.filter(pk=destination.pk).exists()


@requires_mysql
def test_archiving_a_published_version_is_allowed(package):
    version = package.current_version
    execute("UPDATE packages_packageversion SET status = 'ARCHIVED' WHERE id = %s",
            [version.pk])
    version.refresh_from_db()
    assert version.status == VersionStatus.ARCHIVED


@requires_mysql
def test_drafts_stay_fully_editable_with_raw_sql(draft_package):
    version = draft_package.versions.first()
    day = PackageDay.objects.filter(version=version).first()
    execute("UPDATE packages_packageversion SET duration_days = 6 WHERE id = %s",
            [version.pk])
    execute("UPDATE packages_packageday SET title = 'Edited draft day' WHERE id = %s",
            [day.pk])
    execute("UPDATE packages_package SET summary = 'Draft summary' WHERE id = %s",
            [draft_package.pk])
    version.refresh_from_db()
    day.refresh_from_db()
    draft_package.refresh_from_db()
    assert version.duration_days == 6
    assert day.title == "Edited draft day"
    assert draft_package.summary == "Draft summary"


@requires_mysql
def test_a_new_version_is_writable_until_it_is_published(package):
    version = PackageVersion.objects.create(
        package=package, version_number=2, duration_days=5, seat_capacity=18,
        party_adults=2, party_children=0, party_rooms=1,
    )
    execute("UPDATE packages_packageversion SET change_summary = 'v2 draft' WHERE id = %s",
            [version.pk])
    execute(
        "INSERT INTO packages_packageday "
        "(version_id, day_number, title, title_bn, description, description_bn, "
        " meals_included, overnight_at, notes, created_at, updated_at) "
        "VALUES (%s, 1, 'Draft day one', '', '', '', '[]', '', '', NOW(6), NOW(6))",
        [version.pk],
    )
    version.refresh_from_db()
    assert version.change_summary == "v2 draft"
    assert PackageDay.objects.filter(version=version, title="Draft day one").exists()
    with pytest.raises(Exception):
        # The Python guard, not the trigger, refuses an unprepared publish.
        version.publish(None)


@requires_mysql
def test_publication_still_works_through_publish(draft_package):
    version = draft_package.versions.first()
    version.publish(None)
    version.refresh_from_db()
    assert version.status == VersionStatus.PUBLISHED
    assert version.published_at is not None
    assert fetch(
        "SELECT status FROM packages_packageversion WHERE id = %s", [version.pk]
    )[0][0] == "PUBLISHED"


@requires_mysql
def test_historical_booking_snapshot_survives_a_blocked_sql_edit(package, customer,
                                                                inventory):
    departure = package.current_version.departures.first()
    booking = create_package_booking(
        customer=customer, version=package.current_version, departure=departure,
        parties=1, adults=2, children=0, contact_name="Test",
        contact_email=customer.email,
    )
    snapshot = PriceSnapshot.objects.get(booking=booking)
    before = (booking.package_version_id, snapshot.total_amount, snapshot.currency)

    assert_blocked(
        "UPDATE packages_packageversion SET duration_days = 30 WHERE id = %s",
        [package.current_version_id],
    )
    assert_blocked(
        "UPDATE packages_packagepricing SET b2c_selling_price = 10 "
        "WHERE cost_sheet_id = %s",
        [PackageCostSheet.objects.get(version=package.current_version).pk],
    )

    booking.refresh_from_db()
    snapshot.refresh_from_db()
    assert (booking.package_version_id, snapshot.total_amount, snapshot.currency) == before


@requires_mysql
def test_departure_capacity_remains_operational(package):
    """Documented exception: seats are booked, held and released after publish."""
    departure = PackageDeparture.objects.filter(version=package.current_version).first()
    execute(
        "UPDATE packages_packagedeparture SET booked_seats = booked_seats + 1, "
        "held_seats = held_seats + 2 WHERE id = %s",
        [departure.pk],
    )
    departure.refresh_from_db()
    assert departure.booked_seats == 1
    assert departure.held_seats == 2


# ---------------------------------------------------------------------------
# Archived versions: the database enforces the same policy as for published rows
# ---------------------------------------------------------------------------

def archive_raw(version) -> None:
    """PUBLISHED → ARCHIVED is the one lifecycle move the trigger allows."""
    execute("UPDATE packages_packageversion SET status = 'ARCHIVED' WHERE id = %s",
            [version.pk])
    version.refresh_from_db()
    assert version.status == VersionStatus.ARCHIVED


@requires_mysql
def test_raw_archived_version_content_update_is_refused(package):
    version = package.current_version
    archive_raw(version)
    message = assert_blocked(
        "UPDATE packages_packageversion SET duration_days = 9 WHERE id = %s",
        [version.pk],
    )
    assert "immutable" in message
    version.refresh_from_db()
    assert version.duration_days == 4


@requires_mysql
def test_raw_archived_version_cannot_be_unarchived_or_republished(package):
    version = package.current_version
    archive_raw(version)
    assert_blocked(
        "UPDATE packages_packageversion SET status = 'DRAFT' WHERE id = %s",
        [version.pk],
    )
    assert_blocked(
        "UPDATE packages_packageversion SET status = 'PUBLISHED', "
        "published_at = NOW(6) WHERE id = %s",
        [version.pk],
    )
    version.refresh_from_db()
    assert version.status == VersionStatus.ARCHIVED


@requires_mysql
def test_raw_delete_of_archived_version_is_refused(package):
    version = package.current_version
    archive_raw(version)
    assert_blocked("DELETE FROM packages_packageversion WHERE id = %s", [version.pk])
    assert PackageVersion.objects.filter(pk=version.pk).exists()


@requires_mysql
def test_raw_child_writes_are_refused_for_an_archived_version(package):
    version = package.current_version
    archive_raw(version)
    day = PackageDay.objects.filter(version=version).first()
    before = PackageDay.objects.filter(version=version).count()
    assert_blocked(
        "INSERT INTO packages_packageday "
        "(version_id, day_number, title, title_bn, description, description_bn, "
        " meals_included, overnight_at, notes, created_at, updated_at) "
        "VALUES (%s, 99, 'Injected', '', '', '', '[]', '', '', NOW(6), NOW(6))",
        [version.pk],
    )
    assert_blocked(
        "UPDATE packages_packageday SET title = 'Rewritten' WHERE id = %s", [day.pk]
    )
    assert_blocked("DELETE FROM packages_packageday WHERE id = %s", [day.pk])
    assert PackageDay.objects.filter(version=version).count() == before
    day.refresh_from_db()
    assert day.title == "Day 1"


@requires_mysql
def test_raw_archived_cost_sheet_components_and_pricing_are_frozen(package):
    version = package.current_version
    archive_raw(version)
    sheet = PackageCostSheet.objects.get(version=version)
    component = PackageCostComponent.objects.filter(cost_sheet=sheet).first()
    pricing = PackagePricing.objects.get(cost_sheet=sheet)

    assert_blocked(
        "UPDATE packages_packagecostsheet SET markup_pct = 99 WHERE id = %s",
        [sheet.pk],
    )
    assert_blocked(
        "DELETE FROM packages_packagecostsheet WHERE id = %s", [sheet.pk]
    )
    assert_blocked(
        "UPDATE packages_packagecostcomponent SET amount = 1 WHERE id = %s",
        [component.pk],
    )
    assert_blocked(
        "UPDATE packages_packagepricing SET b2c_selling_price = 1 WHERE id = %s",
        [pricing.pk],
    )
    assert_blocked(
        "DELETE FROM packages_packagepricing WHERE id = %s", [pricing.pk]
    )

    sheet.refresh_from_db()
    component.refresh_from_db()
    pricing.refresh_from_db()
    assert sheet.markup_pct == Decimal("24.00")
    assert component.amount != Decimal("1.00")
    assert pricing.b2c_selling_price == Decimal("149000.00")


@requires_mysql
def test_raw_archived_departures_and_merchandising_stay_writable(package):
    version = package.current_version
    archive_raw(version)
    departure = PackageDeparture.objects.filter(version=version).first()
    execute(
        "UPDATE packages_packagedeparture SET booked_seats = booked_seats + 1, "
        "held_seats = held_seats + 2, notes = 'operational' WHERE id = %s",
        [departure.pk],
    )
    execute("UPDATE packages_package SET is_featured = 0, sort_order = 7 WHERE id = %s",
            [package.pk])
    departure.refresh_from_db()
    package.refresh_from_db()
    assert departure.booked_seats == 1
    assert departure.held_seats == 2
    assert departure.notes == "operational"
    assert package.is_featured is False
    assert package.sort_order == 7
