"""Destination queries shared by the storefront and the API."""
from __future__ import annotations

from django.db.models import Count, Q, QuerySet

from .models import Destination


def destination_queryset() -> QuerySet[Destination]:
    return (
        Destination.objects.filter(is_active=True)
        .select_related("country", "city", "region")
        .prefetch_related("categories")
        .annotate(hotel_count=Count("hotels", filter=Q(hotels__status="ACTIVE"), distinct=True))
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
