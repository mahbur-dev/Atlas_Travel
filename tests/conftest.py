"""Shared fixtures: a small but real catalogue built through the services."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone

from apps.destinations.models import Country, Destination
from apps.hotels.models import Hotel, HotelStatus, MealPlan, PropertyType, RoomType
from apps.inventory.services import get_or_create_inventory_day
from apps.packages.models import (
    CostComponentType,
    CostSheetStatus,
    Package,
    PackageCategory,
    PackageCostComponent,
    PackageCostSheet,
    PackageDay,
    PackageDeparture,
    PackageHotelComponent,
    PackagePricing,
    PackageStatus,
    PackageType,
    PackageVersion,
    VersionStatus,
)
from apps.agencies.models import Agency, AgencyStatus
from apps.pricing.models import Coupon, FxRate, PriceBook, PriceSegment

User = get_user_model()


@pytest.fixture(autouse=True)
def isolated_cache():
    """Every test starts and ends with an empty cache.

    Rate-limit counters, login-failure counters and catalogue caches all live in
    the cache. Sharing them between tests made results depend on test order and
    on what an earlier pytest process had written. Clearing per test changes no
    production behaviour: within one test the counters still accumulate, so the
    throttle tests keep proving that the limit is enforced.
    """
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def customer(db):
    return User.objects.create_user(
        email="traveller@test.local", password="TestPass!2026",
        first_name="Test", last_name="Traveller",
        email_verified_at=timezone.now(),
    )


@pytest.fixture
def staff(db):
    return User.objects.create_user(email="staff@test.local", password="TestPass!2026",
                                    is_staff=True, role="SUPER_ADMIN")


@pytest.fixture
def country(db):
    return Country.objects.create(iso2="BD", iso3="BGD", name="Bangladesh", slug="bangladesh",
                                  currency_code="BDT")


@pytest.fixture
def destination(db, country):
    return Destination.objects.create(name="Cox's Bazar", slug="coxs-bazar", country=country,
                                      is_domestic=True, short_description="Sea beach")


@pytest.fixture
def hotel(db, destination):
    return Hotel.objects.create(name="Test Resort", slug="test-resort",
                                destination=destination, property_type=PropertyType.RESORT,
                                star_rating=4, address="Marine Drive",
                                status=HotelStatus.ACTIVE, tax_pct=Decimal("5.00"))


@pytest.fixture
def room_type(db, hotel):
    room = RoomType.objects.create(hotel=hotel, name="Deluxe", code="DLX", max_adults=2,
                                   max_children=1, max_occupancy=3,
                                   base_price=Decimal("9500.00"), currency="BDT",
                                   default_inventory=10, extra_bed_price=Decimal("1500.00"))
    return room


@pytest.fixture
def meal_plan(db):
    return MealPlan.objects.create(code="BB", name="Bed & breakfast",
                                   price_per_person_per_night=Decimal("600.00"),
                                   currency="BDT")


@pytest.fixture
def stay_dates():
    start = timezone.localdate() + timedelta(days=14)
    return start, start + timedelta(days=4)


@pytest.fixture
def inventory(db, room_type):
    today = timezone.localdate()
    for offset in range(-2, 90):
        get_or_create_inventory_day(room_type, today + timedelta(days=offset))
    return room_type


@pytest.fixture
def fx_rate(db):
    return FxRate.objects.create(base_currency="USD", quote_currency="BDT",
                                 rate=Decimal("120.00000000"),
                                 effective_date=timezone.localdate() - timedelta(days=1),
                                 source="MANUAL")


@pytest.fixture
def b2b_price_book(db):
    """Agency bookings are priced from the B2B book, mirroring ``price_book``."""
    today = timezone.localdate()
    return PriceBook.objects.create(name=f"B2B {today.year}", segment=PriceSegment.B2B,
                                    currency="BDT",
                                    valid_from=today - timedelta(days=365),
                                    valid_to=today + timedelta(days=730),
                                    priority=10)


@pytest.fixture
def coupon(db):
    return Coupon.objects.create(code="TEN", name="Ten percent",
                                 discount_pct=Decimal("10.00"),
                                 min_spend=Decimal("10000.00"),
                                 valid_from=timezone.now() - timedelta(days=1),
                                 valid_to=timezone.now() + timedelta(days=30),
                                 max_uses=100)


@pytest.fixture
def price_book(db):
    """A book that covers every travel date the suite prices.

    Departures are built as "today + N days", so a calendar-year window stops
    covering them as soon as the suite runs near the end of the year. The
    window rolls with the clock instead.
    """
    today = timezone.localdate()
    return PriceBook.objects.create(name=f"B2C {today.year}", segment=PriceSegment.B2C,
                                    currency="BDT",
                                    valid_from=today - timedelta(days=365),
                                    valid_to=today + timedelta(days=730),
                                    priority=10)


def _build_package(destination, hotel, room_type, price_book, *, slug: str, code: str,
                   published: bool):
    """Create a package with a complete itinerary, cost sheet and B2C/B2B prices."""
    category, _ = PackageCategory.objects.get_or_create(name="Beach", slug="beach")
    package = Package.objects.create(
        name=f"Test Package {code}", slug=slug, code=code, category=category,
        package_type=PackageType.DOMESTIC, summary="A test package", description="Test",
        status=PackageStatus.DRAFT,
    )
    package.destinations.add(destination)
    version = PackageVersion.objects.create(
        package=package, version_number=1, party_adults=2, party_children=1,
        party_rooms=1, duration_days=4, seat_capacity=20,
    )
    for day in range(1, 5):
        PackageDay.objects.create(version=version, day_number=day, title=f"Day {day}")
    PackageHotelComponent.objects.create(
        version=version, day_from=1, day_to=3, hotel=hotel, room_type=room_type,
        rooms=1, cost_per_night=Decimal("9500.00"), currency="BDT",
    )
    sheet = PackageCostSheet.objects.create(version=version, currency="BDT",
                                            status=CostSheetStatus.APPROVED,
                                            markup_pct=Decimal("24.00"))
    PackageCostComponent.objects.create(
        cost_sheet=sheet, component_type=CostComponentType.HOTEL,
        description="Hotel", quantity=Decimal("1"), unit_cost=Decimal("119200.00"),
        amount=Decimal("119200.00"), currency="BDT", converted_amount=Decimal("119200.00"),
        fx_rate_value=Decimal("1.0"), fx_derived=True,
    )
    from apps.packages.costing import recalculate_totals

    recalculate_totals(sheet)
    sheet.refresh_from_db()
    PackagePricing.objects.update_or_create(
        cost_sheet=sheet,
        defaults={"currency": "BDT",
                  "calculated_selling_price": sheet.final_cost,
                  "b2c_selling_price": Decimal("149000.00"),
                  "b2b_selling_price": Decimal("138000.00")},
    )
    if published:
        version.publish(None)
    departure_date = timezone.localdate() + timedelta(days=30)
    PackageDeparture.objects.create(version=version, departure_date=departure_date,
                                    return_date=departure_date + timedelta(days=3),
                                    seat_capacity=10)
    return package


@pytest.fixture
def package(destination, hotel, room_type, price_book):
    return _build_package(destination, hotel, room_type, price_book,
                          slug="test-package", code="TST-4D", published=True)


@pytest.fixture
def draft_package(destination, hotel, room_type, price_book):
    """Same composition as ``package`` but still DRAFT (mutable pricing)."""
    return _build_package(destination, hotel, room_type, price_book,
                          slug="test-package-draft", code="TST-DFT", published=False)


@pytest.fixture
def agency(db, country):
    return Agency.objects.create(name="Test Partners", slug="test-partners", code="TPT",
                                 status=AgencyStatus.ACTIVE, tier="GOLD",
                                 billing_mode="RESELLER", currency="BDT",
                                 contact_name="Agency", contact_email="agency@test.local",
                                 country=country)


# ---------------------------------------------------------------------------
# MySQL trigger interaction with TransactionTestCase teardown
# ---------------------------------------------------------------------------
# ``TransactionTestCase`` empties the database after each test with a
# DELETE-based flush. The round-3 immutability triggers refuse DELETE on
# published package rows by design, so the flush would fail. Flush is a test
# harness operation, not application traffic: the triggers are dropped around
# the teardown flush and recreated immediately afterwards. Enforcement itself is
# proven with raw SQL in tests/test_db_immutability.py.
def _trigger_statements():
    import importlib

    module = importlib.import_module(
        "apps.packages.migrations.0005_archived_version_immutability"
    )
    return module.TRIGGERS


def _replace_trigger_teardown() -> None:
    from django.db import connection
    from django.test import TransactionTestCase

    original = TransactionTestCase._fixture_teardown
    if getattr(original, "_atlas_wrapped", False):
        return

    def teardown(self, *args, **kwargs):
        if connection.vendor != "mysql":
            return original(self, *args, **kwargs)
        triggers = _trigger_statements()
        with connection.cursor() as cursor:
            for name in triggers:
                cursor.execute(f"DROP TRIGGER IF EXISTS `{name}`")
        try:
            return original(self, *args, **kwargs)
        finally:
            with connection.cursor() as cursor:
                for name, sql in triggers.items():
                    cursor.execute(f"DROP TRIGGER IF EXISTS `{name}`")
                    cursor.execute(sql)

    teardown._atlas_wrapped = True
    TransactionTestCase._fixture_teardown = teardown


_replace_trigger_teardown()


# ---------------------------------------------------------------------------
# MySQL-only concurrency tests
# ---------------------------------------------------------------------------
# The real-thread tests prove row-level locking: two writers race and one is
# refused. SQLite locks the whole database for a writer, so the second thread
# gets "database table is locked" instead of the domain refusal. That is an
# engine property, not a product defect, so those tests run on MySQL only.
def pytest_collection_modifyitems(config, items):
    from django.db import connection

    if connection.vendor == "mysql":
        return
    skip = pytest.mark.skip(
        reason="MySQL-only: SQLite locks the database, not the row"
    )
    for item in items:
        if "mysql_only" in item.keywords:
            item.add_marker(skip)
