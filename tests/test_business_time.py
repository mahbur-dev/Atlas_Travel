"""PRE-2A-04 — Asia/Dhaka business date boundaries (OD-04 / OD-05).

Eligibility is judged on the business calendar date, while Django keeps storing
and comparing timestamps in UTC. Every test that depends on "now" injects it;
none reads the machine clock.
"""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from django.conf import settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import business_time
from apps.core.business_time import (
    BUSINESS_TIME_ZONE,
    business_now,
    business_today,
    business_timezone,
    to_business_timezone,
)
from apps.packages.models import DepartureStatus, PackageDeparture
from apps.packages.services import capacity_for_mix, departure_queryset, price_party


def utc(*args: int) -> datetime:
    """An aware UTC instant (the only form Atlas stores)."""
    return datetime(*args, tzinfo=UTC)


def make_departure(version, day: date, *, status: str = DepartureStatus.SCHEDULED):
    return PackageDeparture.objects.create(
        version=version, departure_date=day, return_date=day + timedelta(days=3),
        seat_capacity=10, status=status,
    )


@pytest.fixture
def business_clock(monkeypatch):
    """Freeze ``django.utils.timezone.now`` at an explicit instant."""

    def _freeze(moment: datetime) -> datetime:
        monkeypatch.setattr(timezone, "now", lambda: moment)
        return moment

    return _freeze


# ---------------------------------------------------------------------------
# Timezone conversion
# ---------------------------------------------------------------------------


def test_utc_aware_datetime_converts_to_the_business_zone():
    converted = to_business_timezone(utc(2026, 3, 14, 12, 0))
    assert converted.utcoffset() == timedelta(hours=6)
    assert (converted.hour, converted.day) == (18, 14)
    # Conversion is a rendering step: the instant itself is untouched.
    assert converted == utc(2026, 3, 14, 12, 0)


def test_business_timezone_is_fixed_dhaka_in_project_configuration():
    assert BUSINESS_TIME_ZONE == "Asia/Dhaka"
    assert business_timezone().key == "Asia/Dhaka"


def test_naive_datetime_is_rejected_not_guessed():
    with pytest.raises(ValueError):
        to_business_timezone(datetime(2026, 3, 14, 12, 0))


def test_business_now_reads_the_django_clock(monkeypatch):
    fixed = utc(2026, 3, 14, 18, 0)
    monkeypatch.setattr(business_time.timezone, "now", lambda: fixed)
    assert business_now() == to_business_timezone(fixed)


# ---------------------------------------------------------------------------
# Midnight boundaries
# ---------------------------------------------------------------------------


def test_late_utc_evening_is_already_the_next_business_date():
    # 23:59 UTC is 05:59 on the following calendar date in Dhaka.
    assert business_today(now=utc(2026, 3, 14, 23, 59)) == date(2026, 3, 15)


def test_business_midnight_flips_at_1800_utc():
    assert business_today(now=utc(2026, 3, 14, 17, 59)) == date(2026, 3, 14)
    assert business_today(now=utc(2026, 3, 14, 18, 0)) == date(2026, 3, 15)


def test_month_boundary_uses_the_business_calendar_month():
    assert business_today(now=utc(2026, 2, 28, 17, 59)) == date(2026, 2, 28)
    assert business_today(now=utc(2026, 2, 28, 18, 0)) == date(2026, 3, 1)


# ---------------------------------------------------------------------------
# Stale departure regression
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_yesterday_in_dhaka_is_not_eligible_while_utc_is_still_yesterday(
    package, business_clock
):
    version = package.versions.first()
    version.departures.all().delete()
    stale = make_departure(version, date(2026, 3, 14))
    current = make_departure(version, date(2026, 3, 15))

    # 00:30 on 15 March in Dhaka, while UTC is still on 14 March.
    business_clock(utc(2026, 3, 14, 18, 30))

    assert timezone.localdate() == date(2026, 3, 14)  # what the old rule used
    listed = set(departure_queryset(version).values_list("pk", flat=True))
    assert current.pk in listed
    assert stale.pk not in listed


@pytest.mark.django_db
def test_departure_starting_today_in_dhaka_is_eligible(package, business_clock):
    version = package.versions.first()
    version.departures.all().delete()
    today = make_departure(version, date(2026, 3, 15))
    tomorrow = make_departure(version, date(2026, 3, 16))

    # Business midnight exactly: 18:00 UTC on 14 March.
    business_clock(utc(2026, 3, 14, 18, 0))

    listed = list(departure_queryset(version).values_list("pk", flat=True))
    assert listed == [today.pk, tomorrow.pk]


@pytest.mark.django_db
def test_on_request_departure_stays_visible_as_an_enquiry(package, business_clock):
    """Discovery still lists ON_REQUEST departures (the booking gate is PRE-2A-01)."""
    version = package.versions.first()
    version.departures.all().delete()
    enquiry = make_departure(version, date(2026, 3, 20),
                             status=DepartureStatus.ON_REQUEST)

    business_clock(utc(2026, 3, 14, 12, 0))

    listed = list(departure_queryset(version).values_list("pk", flat=True))
    assert enquiry.pk in listed


# ---------------------------------------------------------------------------
# Exact date and month matching
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_exact_date_selects_only_the_departure_starting_that_day(
    package, business_clock
):
    version = package.versions.first()
    version.departures.all().delete()
    target = date(2026, 3, 20)
    exact = make_departure(version, target)
    make_departure(version, target + timedelta(days=1))
    make_departure(version, target + timedelta(days=5))

    business_clock(utc(2026, 3, 14, 12, 0))

    rows = list(departure_queryset(version).filter(departure_date=target))
    assert [row.pk for row in rows] == [exact.pk]
    assert [row.departure_date for row in rows] == [target]


@pytest.mark.django_db
def test_month_filter_covers_the_calendar_month_and_nothing_else(
    db, package, business_clock
):
    version = package.versions.first()
    version.departures.all().delete()
    make_departure(version, date(2026, 3, 31))
    first = make_departure(version, date(2026, 4, 1))
    last = make_departure(version, date(2026, 4, 30))
    make_departure(version, date(2026, 5, 1))

    business_clock(utc(2026, 3, 14, 12, 0))

    response = APIClient().get("/api/v1/packages/test-package/availability/?month=2026-04")
    assert response.status_code == 200, response.content
    dates = [row["departure_date"] for row in response.data["data"]["departures"]]
    assert dates == ["2026-04-01", "2026-04-30"]
    assert [row["public_id"] for row in response.data["data"]["departures"]] == [
        str(first.public_id), str(last.public_id)
    ]


# ---------------------------------------------------------------------------
# Changed fallback call sites and configuration invariants
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_capacity_and_price_fall_back_to_the_business_date(package, inventory):
    """Capacity and price with no chosen departure still resolve (sites 3 and 4)."""
    version = package.versions.first()

    capacity = capacity_for_mix(version, None, adults=2, children=1)
    assert capacity["sellable_parties"] >= 1

    price = price_party(version, parties=1, adults=2, children=1)
    assert price["total_amount"] > 0
    assert price["currency"] == "BDT"


def test_global_timezone_settings_are_unchanged():
    assert settings.TIME_ZONE == "UTC"
    assert settings.USE_TZ is True


@pytest.mark.django_db
def test_no_stored_departure_dates_were_rewritten(package, business_clock):
    """Freezing the clock changes eligibility only; stored dates stay put."""
    version = package.versions.first()
    version.departures.all().delete()
    stored = make_departure(version, date(2026, 3, 14))
    created_at = stored.created_at

    business_clock(utc(2026, 3, 14, 18, 30))
    departure_queryset(version).count()

    stored.refresh_from_db()
    assert stored.departure_date == date(2026, 3, 14)
    assert stored.created_at == created_at
