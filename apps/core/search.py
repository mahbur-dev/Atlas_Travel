"""WP06.1 — Unified discovery and search helpers.

These helpers compose the existing catalogue querysets (destinations, packages,
hotels, activities and travel guides) into grouped previews and autocomplete
suggestions. No new search models or external search services are introduced:
every result is a real published/active catalogue row.
"""

from __future__ import annotations

from django.db.models import Q
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.cms.models import BlogPost
from apps.cms.services import published_guides as _published_guides
from apps.cms.services import search_guides as _search_guides
from apps.core.i18n import localized
from apps.destinations.models import Destination
from apps.destinations.services import destination_queryset as _destination_queryset
from apps.destinations.services import search_destinations as _search_destinations
from apps.experiences.models import Activity, Guide
from apps.transport.models import TransportService
from apps.hotels.models import Hotel
from apps.hotels.services import hotel_queryset as _hotel_queryset
from apps.hotels.services import search_hotels as _search_hotels
from apps.packages.models import Package
from apps.packages.services import package_queryset as _package_queryset
from apps.packages.services import search_packages as _search_packages
from apps.experiences.readiness import guide_readiness as _guide_readiness
from apps.experiences.readiness import activity_readiness as _activity_readiness
from apps.transport.readiness import transport_service_readiness as _transport_readiness

PREVIEW_LIMIT = 5
AUTOCOMPLETE_LIMIT = 8
MIN_AUTOCOMPLETE_CHARS = 2
MAX_QUERY_LENGTH = 80
TRENDING_LIMIT = 5


def _name(obj) -> str:
    if isinstance(obj, BlogPost):
        return obj.display_title
    return localized(getattr(obj, "name", ""), getattr(obj, "name_bn", ""))


# -- subtitles ---------------------------------------------------------------

def _destination_subtitle(obj: Destination) -> str:
    city_name = obj.city.display_name if obj.city_id and obj.city else ""
    # A city with the same name as the destination adds nothing; show the country.
    if city_name and city_name.lower() != _name(obj).lower():
        return city_name
    if obj.country_id and obj.country:
        return obj.country.display_name
    return str(_("Trending now"))


def _package_subtitle(obj: Package) -> str:
    names = [destination.display_name for destination in obj.destinations.all()]
    if names:
        return ", ".join(names)
    return str(_("Travel package"))


def _hotel_subtitle(obj: Hotel) -> str:
    if obj.city_id and obj.city:
        return obj.city.display_name
    if obj.destination_id and obj.destination:
        return obj.destination.display_name
    return str(_("Hotel"))


def _activity_subtitle(obj: Activity) -> str:
    if obj.destination_id and obj.destination:
        return obj.destination.display_name
    return str(_("Activity"))


def _guide_subtitle(obj: BlogPost) -> str:
    return str(_("Travel guide"))


# -- catalogue groups --------------------------------------------------------

def unified_destinations(query: str = "", *, limit: int = PREVIEW_LIMIT):
    if query:
        qs = _search_destinations(query)
    else:
        qs = _destination_queryset().order_by("-is_featured", "sort_order", "name")
    return list(qs[:limit])


def unified_packages(query: str = "", *, limit: int = PREVIEW_LIMIT):
    if query:
        qs = _search_packages(query)
    else:
        qs = _package_queryset().order_by("-is_featured", "sort_order", "name")
    return list(qs[:limit])


def unified_hotels(query: str = "", *, limit: int = PREVIEW_LIMIT):
    if query:
        qs = _search_hotels(query)
    else:
        qs = _hotel_queryset().order_by("-is_featured", "sort_order", "name")
    return list(qs[:limit])


def _active_activities():
    return (
        Activity.objects.filter(is_active=True)
        .select_related("destination", "destination__country", "category")
    )


def _search_activities(query: str):
    return _active_activities().filter(
        Q(name__icontains=query)
        | Q(destination__name__icontains=query)
        | Q(destination__name_bn__icontains=query)
        | Q(category__name__icontains=query)
    )


def unified_activities(query: str = "", *, limit: int = PREVIEW_LIMIT):
    if query:
        qs = _search_activities(query)
    else:
        qs = _active_activities()
    return list(qs.order_by("-is_featured", "name")[:limit])


def _plain_published_guides():
    """Published guides without list-page relations; safe for small previews."""
    return _published_guides().prefetch_related(None).select_related(None)


def unified_guides(query: str = "", *, limit: int = PREVIEW_LIMIT):
    if query:
        qs = _search_guides(query)
    else:
        qs = _plain_published_guides().order_by("-is_featured", "-published_at", "title")
    return list(qs[:limit])


# -- structured suggestion rows ---------------------------------------------

def _suggestion(kind: str, obj, *, subtitle: str, name: str | None = None) -> dict:
    return {
        "kind": kind,
        "name": name if name is not None else _name(obj),
        "slug": obj.slug,
        "url": obj.get_absolute_url(),
        "subtitle": subtitle,
    }


def trending_destinations(*, limit: int = TRENDING_LIMIT) -> list[dict]:
    """Up to ``limit`` active destinations: featured first, then sort order, then name."""
    qs = (
        Destination.objects.filter(is_active=True)
        .select_related("country", "city")
        .order_by("-is_featured", "sort_order", "name")[:limit]
    )
    return [
        _suggestion("destination", obj, subtitle=_destination_subtitle(obj))
        for obj in qs
    ]


def autocomplete_suggestions(query: str) -> list[dict]:
    """Return up to AUTOCOMPLETE_LIMIT grouped suggestions for ``query``.

    Short inputs (< MIN_AUTOCOMPLETE_CHARS) short-circuit with no DB query.
    """
    query = (query or "").strip()[:MAX_QUERY_LENGTH]
    if len(query) < MIN_AUTOCOMPLETE_CHARS:
        return []

    q_lower = query.lower()
    candidates: list[tuple[tuple, dict]] = []

    def add(kind: str, obj, name: str, subtitle: str) -> None:
        low = name.lower()
        rank = 0 if low.startswith(q_lower) else 1
        featured = int(getattr(obj, "is_featured", False))
        candidates.append(
            ((rank, -featured, low), _suggestion(kind, obj, subtitle=subtitle, name=name))
        )

    # Destinations (active only; existing destination search service).
    dqs = (
        _search_destinations(query)
        .prefetch_related(None)
        .select_related("country", "city")[:AUTOCOMPLETE_LIMIT]
    )
    for obj in dqs:
        add("destination", obj, _name(obj), _destination_subtitle(obj))

    # Packages (package + current version both PUBLISHED; existing service).
    pqs = (
        _search_packages(query)
        .prefetch_related("destinations")
        .select_related("category", "current_version")[:AUTOCOMPLETE_LIMIT]
    )
    for obj in pqs:
        add("package", obj, _name(obj), _package_subtitle(obj))

    # Hotels (ACTIVE only; existing hotel search service).
    hqs = (
        _search_hotels(query)
        .prefetch_related(None)
        .select_related("destination", "city")[:AUTOCOMPLETE_LIMIT]
    )
    for obj in hqs:
        add("hotel", obj, _name(obj), _hotel_subtitle(obj))

    # Activities (active only; never exposes supplier cost or contact data).
    aqs = _search_activities(query).order_by("-is_featured", "name")[:AUTOCOMPLETE_LIMIT]
    for obj in aqs:
        add("activity", obj, _name(obj), _activity_subtitle(obj))

    # Travel guides (published only, no drafts or archived items).
    gqs = _search_guides(query)[:AUTOCOMPLETE_LIMIT]
    for obj in gqs:
        add("guide", obj, obj.display_title, _guide_subtitle(obj))

    # Relevance: exact prefix first, then contains; then featured; then name.
    candidates.sort(key=lambda item: item[0])
    return [row for _, row in candidates[:AUTOCOMPLETE_LIMIT]]


# -- Phase 4: unified discovery across all customer product types -----------

def _public_packages():
    return _package_queryset()


def _public_activities():
    return Activity.objects.filter(is_active=True).select_related(
        "destination", "destination__country", "category"
    )


def _public_guides():
    qs = Guide.objects.filter(is_active=True)
    return [g for g in qs if _guide_readiness(g)["ready"]]


def _public_transports():
    qs = TransportService.objects.filter(is_active=True).select_related("route", "vehicle")
    return [s for s in qs if _transport_readiness(s)["ready"]]


def unified_discovery(
    *,
    query: str = "",
    destination: str = "",
    product_type: str = "",
    max_price: str = "",
    duration: str = "",
    ordering: str = "featured",
):
    """Return a flat list of discovery result dicts across all product types.

    Only public, active and (for packages) published products are included.
    Prices are never invented: products without a verified price are omitted
    from price filtering and show ``None``.
    """
    results: list[dict] = []
    query = (query or "").strip()
    destination = (destination or "").strip()
    product_type = (product_type or "").strip().lower()

    def _price_ok(price):
        if not max_price:
            return True
        try:
            return price is not None and price <= float(max_price)
        except ValueError:
            return True

    # Packages (tour + holiday packages)
    if product_type in ("", "all", "package", "packages", "tour", "tour_package", "holiday", "holiday_package"):
        pqs = _public_packages()
        if query:
            pqs = _search_packages(query)
        if destination:
            pqs = pqs.filter(destinations__slug=destination).distinct()
        for p in pqs.prefetch_related("destinations").select_related("category", "current_version")[:100]:
            price = p.from_price
            if not _price_ok(price):
                continue
            version = p.published_version
            days = version.duration_days if version else None
            if duration:
                if duration == "short" and (days is None or days > 4):
                    continue
                if duration == "medium" and (days is None or not (5 <= days <= 8)):
                    continue
                if duration == "long" and (days is None or days < 9):
                    continue
            is_holiday = p.package_type in ("DOMESTIC", "INTERNATIONAL", "COMBO")
            results.append({
                "kind": "package",
                "type_label": "Holiday package" if is_holiday else "Tour package",
                "name": p.display_name,
                "slug": p.slug,
                "url": p.get_absolute_url(),
                "destination": ", ".join(d.display_name for d in p.destinations.all()),
                "price": price,
                "currency": "BDT",
                "duration_days": days,
                "status": "bookable" if (version and version.status == "PUBLISHED") else "unavailable",
                "image": p.hero_image.url if p.hero_image else "",
            })

    # Activities and excursions
    if product_type in ("", "all", "activity", "activities", "excursion", "excursions"):
        aqs = _public_activities().filter(selling_mode="DIRECT")
        if query:
            aqs = aqs.filter(
                Q(name__icontains=query) | Q(destination__name__icontains=query) | Q(category__name__icontains=query)
            )
        if destination:
            aqs = aqs.filter(destination__slug=destination)
        for a in aqs[:100]:
            if a.product_kind == "EXCURSION" and product_type in ("activity", "activities"):
                continue
            if a.product_kind != "EXCURSION" and product_type in ("excursion", "excursions"):
                continue
            price = a.price_per_person
            if not _price_ok(price):
                continue
            ready = _activity_readiness(a)["ready"]
            label = "Excursion" if a.product_kind == "EXCURSION" else "Activity"
            url = reverse("experiences:activity_detail", args=[a.slug]) if a.selling_mode == "DIRECT" else reverse("experiences:experience_detail", args=[a.slug])
            results.append({
                "kind": "activity",
                "type_label": label,
                "name": a.name,
                "slug": a.slug,
                "url": url,
                "destination": a.destination.display_name if a.destination else "",
                "price": price,
                "currency": a.currency,
                "duration_days": None,
                "status": "bookable" if ready else "unavailable",
                "image": a.image.url if a.image else "",
            })

    # Experiences (session-based activities)
    if product_type in ("", "all", "experience", "experiences", "excursion", "excursions"):
        eqs = _public_activities().filter(selling_mode="SESSION")
        if query:
            eqs = eqs.filter(Q(name__icontains=query) | Q(destination__name__icontains=query))
        if destination:
            eqs = eqs.filter(destination__slug=destination)
        for a in eqs[:100]:
            if product_type in ("excursion", "excursions") and a.product_kind != "EXCURSION":
                continue
            if product_type in ("experience", "experiences") and a.product_kind == "EXCURSION":
                continue
            if not _price_ok(a.price_per_person):
                continue
            ready = _activity_readiness(a)["ready"]
            label = "Excursion" if a.product_kind == "EXCURSION" else "Experience"
            results.append({
                "kind": "experience",
                "type_label": label,
                "name": a.name,
                "slug": a.slug,
                "url": reverse("experiences:experience_detail", args=[a.slug]),
                "destination": a.destination.display_name if a.destination else "",
                "price": a.price_per_person,
                "currency": a.currency,
                "duration_days": None,
                "status": "bookable" if ready else "unavailable",
                "image": a.image.url if a.image else "",
            })

    # Transfers
    if product_type in ("", "all", "transfer", "transfers", "transport"):
        for s in _public_transports():
            if query and query.lower() not in s.name.lower() and query.lower() not in (s.route.name or "").lower():
                continue
            if destination and (s.route.destination is None or s.route.destination.slug != destination):
                continue
            if not _price_ok(float(s.price_per_seat)):
                continue
            results.append({
                "kind": "transfer",
                "type_label": "Airport transfer" if "airport" in s.name.lower() else "Private transport",
                "name": s.name,
                "slug": str(s.public_id),
                "url": reverse("transport:transfer_detail", args=[s.public_id]),
                "destination": s.route.destination.display_name if s.route.destination else "",
                "price": s.price_per_seat,
                "currency": s.currency,
                "duration_days": None,
                "status": "bookable",
                "image": "",
            })

    # Guides (Guide has no authoritative destination field, so when a
    # destination filter is supplied we exclude guides rather than guess)
    if product_type in ("", "all", "guide", "guides") and not destination:
        for g in _public_guides():
            if query and query.lower() not in g.name.lower():
                continue
            if not _price_ok(float(g.day_rate)):
                continue
            results.append({
                "kind": "guide",
                "type_label": "Local guide",
                "name": g.name,
                "slug": g.slug,
                "url": reverse("experiences:guide_detail", args=[g.slug]),
                "destination": "",
                "price": g.day_rate,
                "currency": g.currency,
                "duration_days": None,
                "status": "bookable",
                "image": "",
            })

    if ordering == "price_low":
        results.sort(key=lambda r: (r["price"] is None, r["price"] or 0))
    elif ordering == "price_high":
        results.sort(key=lambda r: (r["price"] is None, -(r["price"] or 0)))
    return results
