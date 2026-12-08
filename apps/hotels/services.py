"""Hotel search, pricing and availability helpers."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Min, Prefetch, Q, QuerySet

from apps.core.money import money

from .models import Hotel, HotelStatus, RoomRate, RoomType


def hotel_queryset() -> QuerySet[Hotel]:
    return (
        Hotel.objects.filter(status=HotelStatus.ACTIVE)
        .select_related("destination", "destination__country", "city")
        .prefetch_related(
            Prefetch("room_types", queryset=RoomType.objects.filter(is_active=True)),
            "images",
            "facilities",
        )
    )


def search_hotels(
    query: str = "",
    *,
    destination_slug: str = "",
    min_star: int | None = None,
    facility_slugs: list[str] | None = None,
    property_type: str = "",
    ordering: str = "recommended",
) -> QuerySet[Hotel]:
    """Filter published hotels. Availability filtering happens in the view via
    the inventory ledger, because that requires per-night rows."""
    qs = hotel_queryset()

    if query:
        qs = qs.filter(
            Q(name__icontains=query)
            | Q(name_bn__icontains=query)
            | Q(destination__name__icontains=query)
            | Q(destination__name_bn__icontains=query)
            | Q(city__name__icontains=query)
            | Q(city__name_bn__icontains=query)
            | Q(address__icontains=query)
        )
    if destination_slug:
        qs = qs.filter(destination__slug=destination_slug)
    if min_star:
        qs = qs.filter(star_rating__gte=min_star)
    if property_type:
        qs = qs.filter(property_type=property_type)
    if facility_slugs:
        for slug in facility_slugs:
            qs = qs.filter(facilities__slug=slug)
        qs = qs.distinct()

    orderings = {
        "recommended": ("sort_order", "-star_rating", "name"),
        "price_asc": ("from_price", "name"),
        "price_desc": ("-from_price", "name"),
        "rating": ("-star_rating", "name"),
        "name": ("name",),
    }
    qs = qs.annotate(from_price=Min("room_types__base_price", filter=Q(room_types__is_active=True)))
    if ordering == "price_desc":
        return qs.order_by("-from_price", "name")
    return qs.order_by(*orderings.get(ordering, orderings["recommended"]))


def nights_between(check_in: date, check_out: date) -> list[date]:
    """Occupied nights: check-out day is not a night."""
    if not check_in or not check_out or check_out <= check_in:
        return []
    return [check_in + timedelta(days=offset) for offset in range((check_out - check_in).days)]


def nightly_rate(room_type: RoomType, stay_date: date, meal_plan=None) -> Decimal:
    """Most specific active seasonal rate for the night, else the base price.

    Resolution order (PACKAGE_ENGINE §6.10, RR-01…RR-06):
    active rate covering the date, matching meal plan (or any), highest priority,
    then narrowest date window; finally the room type base price.
    """
    rates = room_type.rates.filter(
        is_active=True, date_from__lte=stay_date, date_to__gte=stay_date
    )
    if meal_plan is not None:
        rates = rates.filter(Q(meal_plan=meal_plan) | Q(meal_plan__isnull=True))
    rate = rates.order_by("-priority", "-date_from").first()
    if rate is None:
        return money(room_type.base_price)
    return money(rate.price_per_night)


def stay_price_breakdown(
    room_type: RoomType,
    check_in: date,
    check_out: date,
    *,
    rooms: int = 1,
    adults: int = 2,
    children: int = 0,
    meal_plan=None,
    include_fee: bool = True,
) -> dict:
    """Price a stay from stored rates. Tax is applied on the stay subtotal."""
    from django.conf import settings

    nights = nights_between(check_in, check_out)
    if not nights:
        raise ValueError("A stay needs at least one night.")

    nightly = []
    subtotal = Decimal("0.00")
    for stay_date in nights:
        rate = nightly_rate(room_type, stay_date, meal_plan)
        line = money(rate * rooms)
        nightly.append({"date": stay_date, "rate": rate, "rooms": rooms, "amount": line})
        subtotal += line

    meal_amount = Decimal("0.00")
    if meal_plan is not None and meal_plan.price_per_person_per_night:
        pax = adults + children
        meal_amount = money(meal_plan.price_per_person_per_night * pax * len(nights))

    extra_beds = max(0, adults + children - room_type.max_adults * rooms)
    extra_bed_amount = money(room_type.extra_bed_price * extra_beds * len(nights))

    taxable = money(subtotal + meal_amount + extra_bed_amount)
    tax_pct = room_type.hotel.tax_pct
    tax = money(taxable * tax_pct / Decimal("100"))
    fee = money(settings.ATLAS["SERVICE_FEE"]) if include_fee else Decimal("0.00")
    total = money(taxable + tax + fee)

    return {
        "currency": room_type.currency,
        "nights": len(nights),
        "rooms": rooms,
        "nightly": nightly,
        "room_subtotal": money(subtotal),
        "meal_amount": meal_amount,
        "extra_bed_amount": extra_bed_amount,
        "subtotal": taxable,
        "tax_pct": tax_pct,
        "tax_amount": tax,
        "service_fee": fee,
        "total_amount": total,
        "meal_plan": meal_plan,
    }


def rooms_required(room_type: RoomType, adults: int, children: int) -> int:
    return room_type.rooms_for(adults, children)
