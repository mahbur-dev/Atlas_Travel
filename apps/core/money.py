"""Money and currency helpers — one rounding policy everywhere (Rev 1.2 §7.6)."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

TWO_PLACES = Decimal("0.01")
RATE_PLACES = Decimal("0.00000001")
PERCENT_PLACES = Decimal("0.0001")


def money(value) -> Decimal:
    """Coerce to a 2-dp Decimal using ROUND_HALF_UP."""
    if isinstance(value, Decimal):
        return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    try:
        return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0.00")


def rate(value) -> Decimal:
    return Decimal(str(value)).quantize(RATE_PLACES, rounding=ROUND_HALF_UP)


def percent(value) -> Decimal:
    return Decimal(str(value)).quantize(PERCENT_PLACES, rounding=ROUND_HALF_UP)


def pct_of(amount: Decimal, pct: Decimal) -> Decimal:
    return money(Decimal(amount) * Decimal(pct) / Decimal("100"))


def margin_pct(selling: Decimal, cost: Decimal) -> Decimal:
    """Gross margin percentage of the selling price; 0 when selling is 0."""
    selling, cost = money(selling), money(cost)
    if selling == 0:
        return Decimal("0.00")
    return percent((selling - cost) / selling * Decimal("100"))


def as_str(value: Decimal | None) -> str:
    return "" if value is None else f"{money(value):.2f}"
