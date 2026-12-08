"""Shared Commerce API pricing helpers: hashes, coupons and FX conversion."""
from __future__ import annotations

import hashlib
import json
from decimal import Decimal

from apps.core.exceptions import AtlasError, MissingFxRate

from .models import Coupon


def price_input_hash(**parts) -> str:
    """Stable hash of the inputs a price was calculated from.

    Returned by the price endpoints and required again on booking creation, so a
    client cannot confirm a total that the server has since re-priced.
    """
    canonical = json.dumps(parts, sort_keys=True, separators=(",", ":"), default=str)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def coupon_preview(code: str, subtotal: Decimal) -> tuple[Coupon | None, Decimal]:
    """Validate a coupon for a preview without consuming it."""
    code = (code or "").strip()
    if not code:
        return None, Decimal("0.00")
    coupon = Coupon.objects.filter(code__iexact=code, is_active=True).first()
    if coupon is None:
        raise AtlasError("COUPON_INVALID", "This coupon is not valid.", status_code=409)
    if not coupon.is_redeemable():
        raise AtlasError("COUPON_EXPIRED", "This coupon is no longer redeemable.",
                         status_code=409)
    discount = coupon.discount_for(subtotal)
    if discount <= 0:
        raise AtlasError("COUPON_INVALID", "This coupon does not apply to this booking.",
                         status_code=409)
    return coupon, discount


def convert_amount(value, base: str, quote: str) -> Decimal:
    from apps.core.money import money

    amount = money(value)
    if not quote or quote.upper() == base.upper():
        return amount
    from .services import convert

    try:
        return money(convert(amount, base, quote.upper()))
    except Exception as exc:  # noqa: BLE001 - normalise to the API error contract
        raise MissingFxRate(base, quote.upper(), "today") from exc
