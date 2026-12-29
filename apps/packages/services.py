"""Package search, capacity and pricing.

Capacity follows REVISION_1.2_RESOLUTIONS.md §3: seats and rooms are normalised
to *parties* before any comparison, and the worst hotel night binds.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Min, Prefetch, Q, QuerySet

from apps.core.business_time import business_today
from apps.core.i18n import localized
from apps.core.enums import PriceSegment
from apps.hotels.models import RoomType

from .models import (
    DepartureStatus,
    Package,
    PackageDeparture,
    PackageStatus,
    PackageVersion,
    VersionStatus,
)


def package_queryset() -> QuerySet[Package]:
    """Public catalogue: the package *and* its current version must be published.

    A package row flipped to PUBLISHED without a published current version is not
    publicly visible (audit finding E).
    """
    # Public catalogue: published packages plus sample-marked DRAFT packages.
    # A sample DRAFT is visible for presentation only; it is never bookable and
    # carries no confirmed price. Actual publication still requires
    # PackageVersion.publish().
    return (
        Package.objects.filter(
            Q(
                status=PackageStatus.PUBLISHED,
                current_version__isnull=False,
                current_version__status=VersionStatus.PUBLISHED,
            )
            | Q(
                is_sample=True,
                status=PackageStatus.DRAFT,
                versions__status=VersionStatus.DRAFT,
            )
        )
        .distinct()
        .select_related("category", "current_version")
        .prefetch_related("destinations")
    )


def search_packages(
    query: str = "",
    *,
    destination_slug: str = "",
    package_type: str = "",
    min_days: int | None = None,
    max_days: int | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    ordering: str = "recommended",
) -> QuerySet[Package]:
    qs = package_queryset()
    if query:
        qs = qs.filter(
            Q(name__icontains=query)
            | Q(name_bn__icontains=query)
            | Q(summary__icontains=query)
            | Q(summary_bn__icontains=query)
            | Q(destinations__name__icontains=query)
            | Q(destinations__name_bn__icontains=query)
            | Q(code__icontains=query)
        ).distinct()
    if destination_slug:
        qs = qs.filter(destinations__slug=destination_slug)
    if package_type:
        qs = qs.filter(package_type=package_type)
    if min_days:
        qs = qs.filter(current_version__duration_days__gte=min_days)
    if max_days:
        qs = qs.filter(current_version__duration_days__lte=max_days)

    orderings = {
        "recommended": ("sort_order", "-published_at", "name"),
        "price_asc": ("sort_order", "name"),
        "newest": ("-published_at", "name"),
        "duration": ("current_version__duration_days", "name"),
    }
    return qs.order_by(*orderings.get(ordering, orderings["recommended"]))


def departure_queryset(version: PackageVersion) -> QuerySet[PackageDeparture]:
    return version.departures.filter(
        departure_date__gte=business_today(),
        status__in=[DepartureStatus.SCHEDULED, DepartureStatus.ON_REQUEST],
    ).order_by("departure_date")


def hotel_stay_nights(version: PackageVersion, departure_date: date) -> list[tuple[int, date]]:
    """(room_type_id, stay_date) for every occupied night of every hotel segment."""
    nights: list[tuple[int, date]] = []
    for component in version.hotel_components.all():
        for offset in range(component.nights):
            nights.append(
                (component.room_type_id, departure_date + timedelta(days=component.day_from - 1
                                                                    + offset))
            )
    return nights


def validate_itinerary(version: PackageVersion) -> list[str]:
    """Structural checks surfaced in the admin before publication."""
    problems: list[str] = []
    components = list(version.hotel_components.all())

    seen: dict[date, int] = {}
    for index, component in enumerate(components):
        if component.nights <= 0:
            problems.append(
                f"Hotel segment {component.hotel.name} occupies no night (SEG_ZERO_NIGHTS)."
            )
        for offset in range(component.nights):
            day = component.day_from + offset
            if day in seen and seen[day] != index:
                problems.append(
                    f"Two hotel segments claim day {day} (PKG_OVERLAP_NIGHTS)."
                )
            seen[day] = index

    max_day = max((c.day_to for c in components), default=0)
    if max_day > version.duration_days:
        problems.append("A hotel segment ends after the last itinerary day.")
    return problems


def package_capacity(version: PackageVersion, departure: PackageDeparture | None = None,
                     *, as_of: date | None = None) -> dict:
    """Sellable parties and passengers for a version/departure (Rev 1.2 §3.3)."""
    from apps.inventory.services import sellable_rooms

    party_pax = max(version.party_pax, 1)
    seats = departure.sellable_seats if departure else version.seat_capacity
    seat_parties = seats // party_pax

    departure_date = departure.departure_date if departure else business_today()
    room_parties = None
    binding_night = None
    room_detail: list[dict] = []

    for component in version.hotel_components.all():
        for offset in range(max(component.nights, 0)):
            stay_date = departure_date + timedelta(days=component.day_from - 1 + offset)
            available = sellable_rooms(component.room_type_id, stay_date, as_of=as_of)
            parties = available // max(version.party_rooms, 1)
            room_detail.append({
                "hotel": component.hotel.name,
                "room_type": component.room_type.name,
                "date": stay_date,
                "sellable_rooms": available,
                "parties": parties,
            })
            if room_parties is None or parties < room_parties:
                room_parties = parties
                binding_night = {"hotel": component.hotel.name, "date": stay_date,
                                 "sellable_rooms": available}

    if room_parties is None:
        room_parties = seat_parties  # seat-only package: rooms never bind

    parties = max(min(seat_parties, room_parties), 0)
    return {
        "party_pax": party_pax,
        "party_rooms": version.party_rooms,
        "seat_capacity": seats,
        "seat_parties": seat_parties,
        "room_parties": room_parties,
        "binding_night": binding_night,
        "sellable_parties": parties,
        "sellable_passengers": parties * party_pax,
        "rooms_detail": room_detail,
    }


def capacity_for_mix(version: PackageVersion, departure: PackageDeparture | None, *,
                     adults: int, children: int, rooms: int | None = None,
                     as_of: date | None = None) -> dict:
    """Capacity for a specific party mix, not the default profile (Rev 1.2 §3.5)."""
    from apps.inventory.services import sellable_rooms

    if adults < 1:
        raise ValidationError("At least one adult is required.")
    if rooms is None:
        first_component = version.hotel_components.select_related("room_type").first()
        if first_component:
            rooms = first_component.room_type.rooms_for(adults, children)
        else:
            rooms = version.party_rooms

    pax = adults + children
    seats = departure.sellable_seats if departure else version.seat_capacity
    seat_parties = seats // pax if pax else 0

    departure_date = departure.departure_date if departure else business_today()
    room_parties = None
    for component in version.hotel_components.all():
        for offset in range(max(component.nights, 0)):
            stay_date = departure_date + timedelta(days=component.day_from - 1 + offset)
            available = sellable_rooms(component.room_type_id, stay_date, as_of=as_of)
            parties = available // max(rooms, 1)
            room_parties = parties if room_parties is None else min(room_parties, parties)

    if room_parties is None:
        room_parties = seat_parties

    parties = max(min(seat_parties, room_parties), 0)
    return {
        "adults": adults,
        "children": children,
        "rooms_per_party": rooms,
        "pax_per_party": pax,
        "sellable_parties": parties,
        "sellable_passengers": parties * pax,
    }


def price_party(
    version: PackageVersion,
    *,
    departure: PackageDeparture | None = None,
    parties: int = 1,
    adults: int | None = None,
    children: int | None = None,
    segment: str = PriceSegment.B2C,
    agency=None,
    travel_date: date | None = None,
) -> dict:
    """Price `parties` of a version: segment base → price book rules → tax → fee.

    Documented precedence (PACKAGE_ENGINE §6, BUSINESS_RULES §Price books):

    1. the segment base price — B2B uses ``b2b_selling_price`` and a B2C booking
       uses ``b2c_selling_price`` from the version's approved cost sheet;
    2. a departure ``price_override``, when present, **replaces the segment base**
       for that departure only. It never replaces the price-book resolution: the
       active book for the segment/currency/agency still applies its
       SEASONAL/PROMO rule and supplies the currency, so an agency-specific B2B
       book cannot be silently bypassed;
    3. exactly one price-book rule wins (PROMO > SEASONAL > BASE);
    4. tax (``version.tax_pct``) and the service fee are added on top.

    Because the override is resolved through the same path, B2C and B2B produce
    the same authoritative breakdown that is stored in ``PriceSnapshot`` and
    reused by invoices and agency statements.
    """
    from apps.pricing.services import resolve_price

    pricing = getattr(version.cost_sheet, "pricing", None) if hasattr(
        version, "cost_sheet"
    ) else None
    if pricing is None:
        raise ValidationError("This package has no approved selling price yet.")

    segment_base = (
        pricing.b2b_selling_price if segment == PriceSegment.B2B
        else pricing.b2c_selling_price
    )
    override_applied = bool(departure is not None and departure.price_override is not None)
    base_unit = Decimal(departure.price_override) if override_applied else Decimal(segment_base)

    travel_date = travel_date or (departure.departure_date if departure
                                  else business_today())
    resolution = resolve_price(
        base_unit, segment=segment, currency=pricing.currency,
        travel_date=travel_date, agency=agency, package_version=version,
    )
    base_unit = resolution.final_amount

    adults = adults if adults is not None else version.party_adults * parties
    children = children if children is not None else version.party_children * parties
    subtotal = base_unit * parties
    tax = (subtotal * version.tax_pct / Decimal("100")).quantize(Decimal("0.01"))
    from django.conf import settings

    fee = Decimal(str(settings.ATLAS["SERVICE_FEE"]))
    total = subtotal + tax + fee

    snapshot = resolution.as_snapshot()
    snapshot["base_source"] = "DEPARTURE_OVERRIDE" if override_applied else "COST_SHEET"
    snapshot["override_applied"] = override_applied
    snapshot["segment"] = segment

    return {
        "currency": resolution.currency,
        "parties": parties,
        "adults": adults,
        "children": children,
        "unit_price": base_unit,
        "subtotal": subtotal,
        "tax_pct": version.tax_pct,
        "tax_amount": tax,
        "service_fee": fee,
        "total_amount": total,
        "price_book_id": resolution.price_book_id,
        "price_book_name": resolution.price_book_name,
        "rule_kind": resolution.rule_kind,
        "override_applied": override_applied,
        "price_resolution": snapshot,
    }


def itinerary_days(version: PackageVersion) -> list[dict]:
    """Build a per-day view model for the public package itinerary.

    Reuses the existing ``PackageDay`` rows and the component tables. No schema
    change is involved: hotel/guide segments span ``day_from..day_to`` and the
    other components are keyed by ``day_number``. Components are fetched once
    and grouped in memory so the template never issues per-day queries.
    """
    from .models import (
        PackageActivityComponent,
        PackageDay,
        PackageGuideComponent,
        PackageHotelComponent,
        PackageMealComponent,
        PackageTransportComponent,
    )

    days = list(version.days.all().order_by("day_number"))
    hotels = list(
        version.hotel_components.select_related("hotel", "room_type", "meal_plan").all()
    )
    transports = list(
        version.transport_components.select_related("service__route", "service__vehicle").all()
    )
    activities = list(
        version.activity_components.select_related("activity__category").all()
    )
    meals = list(version.meal_components.select_related("restaurant").all())
    guides = list(version.guide_components.select_related("guide").all())

    result: list[dict] = []
    for day in days:
        number = day.day_number
        result.append({
            "day": day,
            "number": number,
            "title": localized(day.title, day.title_bn),
            "description": localized(day.description, day.description_bn),
            "meals_included": list(day.meals_included or []),
            "overnight": day.overnight_at,
            "notes": day.notes,
            "hotels": [c for c in hotels if c.day_from <= number <= c.day_to],
            "transport": [c for c in transports if c.day_number == number],
            "activities": [c for c in activities if c.day_number == number],
            "meals": [c for c in meals if c.day_number == number],
            "guides": [c for c in guides if c.day_from <= number <= c.day_to],
        })
    return result
