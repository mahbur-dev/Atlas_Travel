"""Destination queries shared by the storefront and the API."""
from __future__ import annotations

from django.db.models import Count, Q, QuerySet

from .models import Destination


#: A package only counts toward destination discovery when both the package and
#: its current version are published. This mirrors ``package_queryset()`` in
#: ``apps.packages.services`` without importing package models at module load.
PUBLISHED_PACKAGE = Q(
    packages__status="PUBLISHED",
    packages__current_version__status="PUBLISHED",
)


def destination_queryset() -> QuerySet[Destination]:
    return (
        Destination.objects.filter(is_active=True)
        .select_related("country", "city", "region")
        .prefetch_related("categories")
        .annotate(hotel_count=Count("hotels", filter=Q(hotels__status="ACTIVE"), distinct=True))
    )


def with_package_counts(queryset: QuerySet[Destination]) -> QuerySet[Destination]:
    """Annotate the number of published packages for each destination."""
    return queryset.annotate(
        package_count=Count("packages", filter=PUBLISHED_PACKAGE, distinct=True)
    )


def featured_destinations(limit: int = 4) -> QuerySet[Destination]:
    """Editorially featured destinations, using the existing flag/ordering."""
    return (
        with_package_counts(destination_queryset().filter(is_featured=True))
        .order_by("sort_order", "name")[:limit]
    )


def popular_destinations(limit: int = 6) -> QuerySet[Destination]:
    """Destinations with the most published packages, then editorial order.

    This is derived from real catalogue data, never from invented counts. A
    destination with no published packages still appears, ordered after those
    that have some, so the list is never empty.
    """
    return (
        with_package_counts(destination_queryset())
        .order_by("-package_count", "sort_order", "name")[:limit]
    )


def related_packages_for(destination: Destination, limit: int = 6):
    """Published packages that reference ``destination``.

    ``package_queryset()`` is the single source of truth for public package
    visibility, so drafts, archived versions and unpublished current versions
    can never leak into destination discovery.
    """
    from apps.packages.services import package_queryset

    return (
        package_queryset()
        .filter(destinations=destination)
        .select_related("current_version__cost_sheet__pricing")
        .order_by("-is_featured", "sort_order", "name")[:limit]
    )


def related_destinations_for(destination: Destination, limit: int = 4) -> QuerySet[Destination]:
    """Nearby destinations in the same country, with real package counts."""
    return (
        with_package_counts(
            destination_queryset()
            .filter(country=destination.country)
            .exclude(pk=destination.pk)
        )
        .order_by("-package_count", "sort_order", "name")[:limit]
    )


def search_destinations(query: str = "", *, domestic: bool | None = None,
                        category_slug: str = "") -> QuerySet[Destination]:
    qs = destination_queryset()
    if query:
        qs = qs.filter(
            Q(name__icontains=query)
            | Q(name_bn__icontains=query)
            | Q(country__name__icontains=query)
            | Q(country__name_bn__icontains=query)
            | Q(city__name__icontains=query)
            | Q(city__name_bn__icontains=query)
            | Q(short_description__icontains=query)
            | Q(short_description_bn__icontains=query)
        )
    if domestic is not None:
        qs = qs.filter(is_domestic=domestic)
    if category_slug:
        qs = qs.filter(categories__slug=category_slug)
    return qs.order_by("sort_order", "name")
