"""WP06.1 — Unified discovery and search helpers.

These helpers compose the existing catalogue querysets (destinations, packages,
hotels) into grouped previews and autocomplete suggestions. No new models or
external search services are introduced: every result is a real published/active
catalogue row.
"""

from __future__ import annotations

from django.db.models import Q

from apps.core.i18n import localized
from apps.destinations.models import Destination
from apps.hotels.models import Hotel, HotelStatus
from apps.packages.models import Package, PackageStatus, VersionStatus
from apps.destinations.services import search_destinations as _search_destinations
from apps.destinations.services import destination_queryset as _destination_queryset
from apps.hotels.services import search_hotels as _search_hotels
from apps.hotels.services import hotel_queryset as _hotel_queryset
from apps.packages.services import package_queryset as _package_queryset
from apps.packages.services import search_packages as _search_packages

PREVIEW_LIMIT = 5
AUTOCOMPLETE_LIMIT = 8
MIN_AUTOCOMPLETE_CHARS = 2


def _name(obj) -> str:
    return localized(getattr(obj, "name", ""), getattr(obj, "name_bn", ""))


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


def autocomplete_suggestions(query: str) -> list[dict]:
    """Return up to AUTOCOMPLETE_LIMIT grouped suggestions for ``query``.

    Short inputs (< MIN_AUTOCOMPLETE_CHARS) short-circuit with no DB query.
    """
    query = (query or "").strip()
    if len(query) < MIN_AUTOCOMPLETE_CHARS:
        return []

    candidates: list[dict] = []

    # Destinations
    dqs = Destination.objects.filter(is_active=True).filter(
        Q(name__icontains=query) | Q(name_bn__icontains=query)
    )[:AUTOCOMPLETE_LIMIT]
    for obj in dqs:
        name = _name(obj)
        low = name.lower()
        q = query.lower()
        rank = 0 if low.startswith(q) else 1
        candidates.append({
            "kind": "destination",
            "name": name,
            "slug": obj.slug,
            "url": obj.get_absolute_url(),
            "_rank": rank,
            "_featured": int(getattr(obj, "is_featured", False)),
        })

    # Packages
    pqs = Package.objects.filter(
        status=PackageStatus.PUBLISHED,
        current_version__isnull=False,
        current_version__status=VersionStatus.PUBLISHED,
    ).filter(
        Q(name__icontains=query)
        | Q(name_bn__icontains=query)
    )[:AUTOCOMPLETE_LIMIT]
    for obj in pqs:
        name = _name(obj)
        low = name.lower()
        q = query.lower()
        rank = 0 if low.startswith(q) else 1
        candidates.append({
            "kind": "package",
            "name": name,
            "slug": obj.slug,
            "url": obj.get_absolute_url(),
            "_rank": rank,
            "_featured": int(getattr(obj, "is_featured", False)),
        })

    # Hotels
    hqs = Hotel.objects.filter(status=HotelStatus.ACTIVE).filter(
        Q(name__icontains=query) | Q(name_bn__icontains=query)
    )[:AUTOCOMPLETE_LIMIT]
    for obj in hqs:
        name = _name(obj)
        low = name.lower()
        q = query.lower()
        rank = 0 if low.startswith(q) else 1
        candidates.append({
            "kind": "hotel",
            "name": name,
            "slug": obj.slug,
            "url": obj.get_absolute_url(),
            "_rank": rank,
            "_featured": int(getattr(obj, "is_featured", False)),
        })

    # Relevance: exact prefix first, then contains; then featured; then name.
    candidates.sort(key=lambda c: (c["_rank"], -c["_featured"], c["name"].lower()))
    out = []
    for c in candidates[:AUTOCOMPLETE_LIMIT]:
        out.append({k: c[k] for k in ("kind", "name", "slug", "url")})
    return out
