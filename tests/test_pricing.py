"""Pricing: FX resolution, price-book precedence, coupons, margins, capacity."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.core.exceptions import MissingFxRate
from apps.core.money import margin_pct
from apps.packages.costing import margin_status, override_component, recalculate_totals
from apps.packages.models import PackagePricing
from apps.packages.services import capacity_for_mix, price_party
from apps.pricing.models import PriceBookRule, PriceRuleKind as RuleKind
from apps.pricing.services import convert, resolve_fx, resolve_price

pytestmark = pytest.mark.django_db


# ---------------------------------------------------------------------------
# FX
# ---------------------------------------------------------------------------
def test_fx_conversion_uses_the_latest_effective_rate(fx_rate):
    assert convert(Decimal("100.00"), "USD", "BDT") == Decimal("12000.00")


def test_same_currency_conversion_is_identity(db):
    assert convert(Decimal("500.00"), "BDT", "BDT") == Decimal("500.00")


def test_future_rates_are_never_used(db):
    from apps.pricing.models import FxRate

    FxRate.objects.create(base_currency="USD", quote_currency="BDT",
                          rate=Decimal("999.00000000"), source="MANUAL",
                          effective_date=timezone.localdate() + timedelta(days=5))
    with pytest.raises(MissingFxRate):
        resolve_fx("USD", "BDT")


def test_fx_snapshot_records_its_source(fx_rate):
    resolution = resolve_fx("USD", "BDT")
    snapshot = resolution.as_snapshot()
    assert snapshot["rate"] == "120.00000000"
    assert snapshot["source"] == "MANUAL"
    assert snapshot["effective_date"] == fx_rate.effective_date.isoformat()


# ---------------------------------------------------------------------------
# Price books
# ---------------------------------------------------------------------------
def test_base_price_is_returned_without_rules(price_book):
    resolution = resolve_price(Decimal("1000.00"), segment="B2C", currency="BDT",
                               travel_date=timezone.localdate())
    assert resolution.final_amount == Decimal("1000.00")
    assert resolution.price_book_id == price_book.pk
    assert resolution.rule_kind is None


def test_promo_beats_seasonal(price_book):
    today = timezone.localdate()
    PriceBookRule.objects.create(price_book=price_book, kind=RuleKind.SEASONAL,
                                 name="Peak season", adjustment_pct=Decimal("10.00"),
                                 priority=1,
                                 departure_date_from=today - timedelta(days=30),
                                 departure_date_to=today + timedelta(days=30))
    PriceBookRule.objects.create(price_book=price_book, kind=RuleKind.PROMO,
                                 name="Flash sale", adjustment_pct=Decimal("-5.00"),
                                 priority=5,
                                 departure_date_from=today - timedelta(days=1),
                                 departure_date_to=today + timedelta(days=10))
    resolution = resolve_price(Decimal("1000.00"), segment="B2C", currency="BDT",
                               travel_date=today)
    assert resolution.rule_kind == RuleKind.PROMO
    assert resolution.final_amount == Decimal("950.00")


def test_rules_outside_their_window_are_ignored(price_book):
    today = timezone.localdate()
    PriceBookRule.objects.create(price_book=price_book, kind=RuleKind.PROMO,
                                 name="Expired promo", adjustment_pct=Decimal("-50.00"),
                                 departure_date_from=today - timedelta(days=60),
                                 departure_date_to=today - timedelta(days=30))
    resolution = resolve_price(Decimal("1000.00"), segment="B2C", currency="BDT",
                               travel_date=today)
    assert resolution.final_amount == Decimal("1000.00")


def test_agency_specific_price_book_wins(price_book, agency):
    from apps.pricing.models import PriceBook

    PriceBook.objects.create(name="Agency B2B", segment="B2B", currency="BDT",
                             valid_from=timezone.localdate() - timedelta(days=365),
                             valid_to=timezone.localdate() + timedelta(days=730),
                             priority=50, agency=agency)
    resolution = resolve_price(Decimal("1000.00"), segment="B2B", currency="BDT",
                               travel_date=timezone.localdate(), agency=agency)
    assert resolution.price_book_name == "Agency B2B"


# ---------------------------------------------------------------------------
# Coupons and margins
# ---------------------------------------------------------------------------
def test_coupon_percentage_and_minimum_spend(coupon):
    assert coupon.discount_for(Decimal("20000.00")) == Decimal("2000.00")
    assert coupon.discount_for(Decimal("500.00")) == Decimal("0.00")
    assert coupon.is_redeemable() is True


def test_coupon_respects_max_uses(coupon):
    coupon.max_uses = 1
    coupon.used_count = 1
    coupon.save()
    assert coupon.is_redeemable() is False


def test_margin_maths():
    assert margin_pct(Decimal("118.99"), Decimal("100.00")) == Decimal("15.9593")


def test_cost_sheet_rolls_up_components(draft_package):
    sheet = draft_package.versions.first().cost_sheet
    recalculate_totals(sheet)
    sheet.refresh_from_db()
    assert sheet.calculated_cost == Decimal("119200.00")
    assert sheet.final_cost == Decimal("119200.00")
    # the 24% markup shows up on the selling side, not the cost side
    assert sheet.pricing.calculated_selling_price == Decimal("147808.00")


def test_manual_component_override_is_audited(draft_package, staff):
    sheet = draft_package.versions.first().cost_sheet
    component = sheet.components.first()
    override_component(component, Decimal("110000.00"), actor=staff,
                       reason="Negotiated with supplier")
    component.refresh_from_db()
    assert component.is_manual_override is True
    assert component.override_reason == "Negotiated with supplier"
    assert component.override_by_id == staff.pk
    assert sheet.override_logs.count() == 1


def test_margin_band_reflects_thresholds(package):
    sheet = package.current_version.cost_sheet
    status = margin_status(sheet)
    assert status["band"] in {"healthy", "warning", "blocked"}


# ---------------------------------------------------------------------------
# Package pricing and capacity
# ---------------------------------------------------------------------------
def test_package_price_uses_the_stored_selling_price(package):
    version = package.current_version
    departure = version.departures.first()
    price = price_party(version, departure=departure, parties=2, adults=4, children=2)
    assert price["unit_price"] == Decimal("149000.00")
    assert price["subtotal"] == Decimal("298000.00")
    assert price["tax_amount"] == Decimal("14900.00")
    assert price["total_amount"] == Decimal("313400.00")


def test_b2b_segment_uses_the_b2b_price(package, agency):
    from apps.pricing.models import PriceBook

    PriceBook.objects.create(name="B2B 2026", segment="B2B", currency="BDT",
                             valid_from=timezone.localdate() - timedelta(days=365),
                             valid_to=timezone.localdate() + timedelta(days=730),
                             priority=20)
    version = package.current_version
    price = price_party(version, departure=version.departures.first(), parties=1,
                        adults=2, children=0, segment="B2B", agency=agency)
    assert price["unit_price"] == Decimal("138000.00")


def test_capacity_in_party_units(package, inventory):
    """20 seats / 3 pax = 6 parties; 10 rooms / 1 room per party = 10 parties."""
    version = package.current_version
    departure = version.departures.first()
    departure.seat_capacity = 20
    departure.save(update_fields=["seat_capacity"])
    capacity = capacity_for_mix(version, departure, adults=2, children=1)
    assert capacity["rooms_per_party"] == 1
    assert capacity["pax_per_party"] == 3
    assert capacity["sellable_parties"] == 6
    assert capacity["sellable_passengers"] == 18


def test_capacity_is_limited_by_the_scarcest_hotel_night(package, inventory):
    from apps.inventory.services import get_or_create_inventory_day

    version = package.current_version
    departure = version.departures.first()
    departure.seat_capacity = 100
    departure.save(update_fields=["seat_capacity"])
    second_night = departure.departure_date + timedelta(days=1)
    day = get_or_create_inventory_day(inventory, second_night)
    day.total_rooms = 4
    day.save(update_fields=["total_rooms"])

    capacity = capacity_for_mix(version, departure, adults=2, children=1)
    assert capacity["sellable_parties"] == 4
    assert capacity["sellable_passengers"] == 12


def test_capacity_for_a_bigger_party_uses_more_rooms(package, inventory):
    version = package.current_version
    departure = version.departures.first()
    departure.seat_capacity = 100
    departure.save(update_fields=["seat_capacity"])
    capacity = capacity_for_mix(version, departure, adults=4, children=2)
    assert capacity["rooms_per_party"] == 2
    assert capacity["sellable_parties"] == 5
    assert capacity["sellable_passengers"] == 30
