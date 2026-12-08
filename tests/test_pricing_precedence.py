"""Audit finding D — documented price precedence, no B2B bypass on overrides."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.core.exceptions import PriceBookNotFound
from apps.packages.services import price_party
from apps.pricing.models import PriceBook, PriceBookRule, PriceRuleKind

pytestmark = pytest.mark.django_db


def _b2b_book(agency=None, *, priority: int = 20, name: str = "B2B standard") -> PriceBook:
    today = timezone.localdate()
    return PriceBook.objects.create(
        name=name, segment="B2B", currency="BDT",
        valid_from=today - timedelta(days=365), valid_to=today + timedelta(days=730),
        priority=priority, agency=agency,
    )


def test_b2c_without_override_uses_the_catalogue_price(package):
    version = package.current_version
    price = price_party(version, departure=version.departures.first(), parties=1,
                        adults=2, children=0, segment="B2C")
    assert price["unit_price"] == Decimal("149000.00")
    assert price["override_applied"] is False


def test_b2c_with_override_replaces_the_base_but_still_resolves_the_book(package):
    version = package.current_version
    departure = version.departures.first()
    departure.price_override = Decimal("120000.00")
    departure.save(update_fields=["price_override", "updated_at"])
    price = price_party(version, departure=departure, parties=1, adults=2, children=0)
    assert price["unit_price"] == Decimal("120000.00")
    assert price["override_applied"] is True
    assert price["price_book_id"] is not None
    assert price["price_resolution"]["base_source"] == "DEPARTURE_OVERRIDE"


def test_b2b_without_override_uses_the_b2b_price(package, agency):
    _b2b_book()
    version = package.current_version
    price = price_party(version, departure=version.departures.first(), parties=1,
                        adults=2, children=0, segment="B2B", agency=agency)
    assert price["unit_price"] == Decimal("138000.00")
    assert price["override_applied"] is False


def test_b2b_with_override_does_not_bypass_the_agency_price_book(package, agency):
    book = _b2b_book(agency=agency, priority=50, name="Agency B2B")
    PriceBookRule.objects.create(
        price_book=book, kind=PriceRuleKind.SEASONAL, name="Agency winter rate",
        adjustment_pct=Decimal("-10.00"), priority=1,
        departure_date_from=timezone.localdate() - timedelta(days=1),
        departure_date_to=timezone.localdate() + timedelta(days=365),
    )
    version = package.current_version
    departure = version.departures.first()
    departure.price_override = Decimal("120000.00")
    departure.save(update_fields=["price_override", "updated_at"])

    price = price_party(version, departure=departure, parties=1, adults=2,
                        children=0, segment="B2B", agency=agency)
    # The override is the base, then the agency book's rule still applies.
    assert price["unit_price"] == Decimal("108000.00")
    assert price["price_book_name"] == "Agency B2B"
    assert price["rule_kind"] == PriceRuleKind.SEASONAL


def test_b2b_without_any_price_book_fails_loudly(package, agency):
    version = package.current_version
    departure = version.departures.first()
    departure.price_override = Decimal("100000.00")
    departure.save(update_fields=["price_override", "updated_at"])
    with pytest.raises(PriceBookNotFound):
        price_party(version, departure=departure, parties=1, adults=2, children=0,
                    segment="B2B", agency=agency)


def test_promo_beats_seasonal_on_a_override(package, price_book):
    today = timezone.localdate()
    PriceBookRule.objects.create(
        price_book=price_book, kind=PriceRuleKind.SEASONAL,
        adjustment_pct=Decimal("10.00"), priority=1,
        departure_date_from=today - timedelta(days=1),
        departure_date_to=today + timedelta(days=365),
    )
    PriceBookRule.objects.create(
        price_book=price_book, kind=PriceRuleKind.PROMO,
        adjustment_pct=Decimal("-5.00"), priority=5,
        departure_date_from=today - timedelta(days=1),
        departure_date_to=today + timedelta(days=365),
    )
    version = package.current_version
    departure = version.departures.first()
    departure.price_override = Decimal("100000.00")
    departure.save(update_fields=["price_override", "updated_at"])
    price = price_party(version, departure=departure, parties=1, adults=2, children=0)
    assert price["unit_price"] == Decimal("95000.00")
    assert price["rule_kind"] == PriceRuleKind.PROMO


def test_tax_and_fee_come_on_top_of_the_resolved_price(package):
    version = package.current_version
    departure = version.departures.first()
    departure.price_override = Decimal("100000.00")
    departure.save(update_fields=["price_override", "updated_at"])
    price = price_party(version, departure=departure, parties=2, adults=4, children=2)
    assert price["subtotal"] == Decimal("200000.00")
    assert price["tax_amount"] == Decimal("10000.00")
    assert price["service_fee"] == Decimal("500.00")
    assert price["total_amount"] == Decimal("210500.00")


def test_b2c_and_b2b_use_the_same_breakdown_shape(package, agency):
    _b2b_book()
    version = package.current_version
    departure = version.departures.first()
    for segment, expected in (("B2C", Decimal("149000.00")), ("B2B", Decimal("138000.00"))):
        price = price_party(version, departure=departure, parties=1, adults=2,
                            children=0, segment=segment,
                            agency=agency if segment == "B2B" else None)
        assert price["unit_price"] == expected
        assert {"subtotal", "tax_amount", "service_fee", "total_amount"} <= set(price)
