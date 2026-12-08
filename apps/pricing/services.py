"""FX resolution, price-book selection and rule precedence.

Normative behaviour is REVISION_1.2_RESOLUTIONS.md §8 (price books) and §9 (FX).
Every function is deterministic and records what it used, so a price can be
reproduced months later.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.db.models import Q
from django.utils import timezone

from apps.core.enums import PriceSegment
from apps.core.exceptions import MissingFxRate, PriceBookNotFound
from apps.core.money import money, rate as quantize_rate

from .models import DateScope, FxRate, PriceBook, PriceRuleKind


@dataclass(frozen=True)
class FxResolution:
    rate: Decimal
    fx_rate_id: int | None
    effective_date: date | None
    source: str
    derived: bool
    base: str
    quote: str

    def as_snapshot(self) -> dict:
        return {
            "base": self.base,
            "quote": self.quote,
            "rate": str(self.rate),
            "fx_rate_id": self.fx_rate_id,
            "effective_date": self.effective_date.isoformat() if self.effective_date else None,
            "source": self.source,
            "derived": self.derived,
        }


def resolve_fx(base: str, quote: str, as_of: date | None = None) -> FxResolution:
    """Latest rate effective on or before ``as_of``; inverse pair if needed.

    Raises ``MissingFxRate`` instead of guessing a rate (FX-02).
    """
    as_of = as_of or timezone.localdate()
    base, quote = base.upper(), quote.upper()
    if base == quote:
        return FxResolution(Decimal("1"), None, as_of, "IDENTITY", False, base, quote)

    direct = FxRate.objects.filter(
        base_currency=base, quote_currency=quote, effective_date__lte=as_of
    ).order_by("-effective_date").first()
    if direct:
        return FxResolution(quantize_rate(direct.rate), direct.pk, direct.effective_date,
                            direct.source, False, base, quote)

    inverse = FxRate.objects.filter(
        base_currency=quote, quote_currency=base, effective_date__lte=as_of
    ).order_by("-effective_date").first()
    if inverse and inverse.rate:
        return FxResolution(quantize_rate(Decimal("1") / inverse.rate), inverse.pk,
                            inverse.effective_date, inverse.source, True, base, quote)

    raise MissingFxRate(base, quote, as_of)


def convert(amount, base: str, quote: str, as_of: date | None = None) -> Decimal:
    """Convert and round half-up to 2 dp; identity short-circuits without a query."""
    if base.upper() == quote.upper():
        return money(amount)
    resolution = resolve_fx(base, quote, as_of)
    return money(Decimal(amount) * resolution.rate)


@dataclass
class PriceResolution:
    base_amount: Decimal
    final_amount: Decimal
    currency: str
    price_book_id: int | None
    price_book_name: str
    rule_kind: str | None = None
    rule_id: int | None = None
    adjustment_pct: Decimal = Decimal("0.00")
    fixed_amount: Decimal = Decimal("0.00")
    applied: list[dict] = field(default_factory=list)

    def as_snapshot(self) -> dict:
        return {
            "base_amount": str(self.base_amount),
            "final_amount": str(self.final_amount),
            "currency": self.currency,
            "price_book_id": self.price_book_id,
            "price_book_name": self.price_book_name,
            "rule_kind": self.rule_kind,
            "rule_id": self.rule_id,
            "adjustment_pct": str(self.adjustment_pct),
            "fixed_amount": str(self.fixed_amount),
            "applied": self.applied,
        }


PRECEDENCE = {PriceRuleKind.PROMO: 3, PriceRuleKind.SEASONAL: 2, PriceRuleKind.BASE: 1}


def select_price_book(
    *,
    segment: str,
    currency: str,
    travel_date: date,
    booking_date: date | None = None,
    agency=None,
) -> PriceBook:
    """Deterministic selection (PB-01…PB-04): filter, then order, then take first."""
    booking_date = booking_date or timezone.localdate()
    candidates = PriceBook.objects.filter(is_active=True, segment=segment,
                                          currency=currency.upper())
    if segment == PriceSegment.B2B:
        candidates = candidates.filter(Q(agency__isnull=True) | Q(agency=agency))
    else:
        candidates = candidates.filter(agency__isnull=True)

    matching = [
        book for book in candidates
        if book.is_valid_on(travel_date, booking_date)
    ]
    if not matching:
        raise PriceBookNotFound(
            f"No active {segment} price book in {currency} covers {travel_date}."
        )

    def sort_key(book: PriceBook):
        scope_match = (
            book.date_scope == DateScope.TRAVEL_DATE
            and book.valid_from <= travel_date <= book.valid_to
        )
        return (
            -book.priority,
            0 if book.agency_id else 1,          # agency-specific first
            0 if scope_match else 1,
            -book.valid_from.toordinal(),
            book.pk,
        )

    return sorted(matching, key=sort_key)[0]


def resolve_price(
    base_amount: Decimal,
    *,
    segment: str,
    currency: str,
    travel_date: date,
    booking_date: date | None = None,
    agency=None,
    package_version=None,
) -> PriceResolution:
    book = select_price_book(segment=segment, currency=currency, travel_date=travel_date,
                             booking_date=booking_date, agency=agency)

    rules = [
        rule for rule in book.rules.filter(is_active=True).select_related("package_version")
        if rule.applies_on(travel_date)
        and (rule.package_version_id is None
             or (package_version is not None and rule.package_version_id == package_version.pk))
    ]
    winner = None
    if rules:
        winner = sorted(
            rules,
            key=lambda r: (
                -PRECEDENCE.get(r.kind, 0),
                -r.priority,
                -(r.departure_date_from.toordinal() if r.departure_date_from else 0),
                r.pk,
            ),
        )[0]

    final = money(base_amount)
    applied: list[dict] = []
    if winner is not None:
        adjusted = money(final + final * winner.adjustment_pct / Decimal("100")
                         + winner.fixed_amount)
        applied.append({
            "rule_id": winner.pk,
            "kind": winner.kind,
            "name": winner.name,
            "adjustment_pct": str(winner.adjustment_pct),
            "fixed_amount": str(winner.fixed_amount),
            "before": str(final),
            "after": str(adjusted),
        })
        final = max(adjusted, Decimal("0.00"))

    return PriceResolution(
        base_amount=money(base_amount),
        final_amount=money(final),
        currency=book.currency,
        price_book_id=book.pk,
        price_book_name=book.name,
        rule_kind=winner.kind if winner else None,
        rule_id=winner.pk if winner else None,
        adjustment_pct=winner.adjustment_pct if winner else Decimal("0.00"),
        fixed_amount=winner.fixed_amount if winner else Decimal("0.00"),
        applied=applied,
    )
