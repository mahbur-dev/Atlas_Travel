"""Storefront destination pages."""
from __future__ import annotations

from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.core.i18n import localized
from apps.core.seo import breadcrumbs, jsonld, site_url
from apps.hotels.models import Hotel

from .models import Destination, DestinationCategory
from .services import search_destinations


def destination_list(request):
    query = request.GET.get("q", "").strip()
    domestic_param = request.GET.get("domestic", "")
    category = request.GET.get("category", "").strip()

    domestic = None
    if domestic_param in {"1", "true"}:
        domestic = True
    elif domestic_param in {"0", "false"}:
        domestic = False

    qs = search_destinations(query, domestic=domestic, category_slug=category)
    paginator = Paginator(qs, 12)
    page = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page,
        "destinations": page.object_list,
        "query": query,
        "domestic": domestic_param,
        "category": category,
        "categories": DestinationCategory.objects.all(),
        "total": paginator.count,
        "seo_title": str(_("Destinations in Bangladesh and abroad")),
        "seo_description": str(_(
            "Explore Atlas destinations across Bangladesh and selected "
            "international cities, with seasons, attractions and hotels."
        )),
        "seo_jsonld": jsonld(breadcrumbs([
            (str(_("Home")), "/"),
            (str(_("Destinations")), reverse("destinations:list")),
        ])),
    }
    return render(request, "destinations/list.html", context)


def destination_detail(request, slug: str):
    destination = get_object_or_404(
        Destination.objects.select_related("country", "city", "region").prefetch_related(
            "categories", "attractions"
        ),
        slug=slug,
        is_active=True,
    )
    hotels = (
        Hotel.objects.filter(destination=destination, status="ACTIVE")
        .prefetch_related("images")
        .order_by("-star_rating", "name")[:6]
    )
    title = localized(destination.name, destination.name_bn)
    description = (localized(destination.short_description, destination.short_description_bn)
                   or localized(destination.meta_description, "")[:160])
    context = {
        "destination": destination,
        "hotels": hotels,
        "attractions": destination.attractions.filter(is_active=True)[:8],
        "sibling_destinations": (
            Destination.objects.filter(is_active=True, country=destination.country)
            .exclude(pk=destination.pk)[:4]
        ),
        "seo_title": str(_("%(place)s travel guide") % {"place": title}),
        "seo_description": description,
        "seo_image": site_url() + destination.hero_image.url
        if destination.hero_image else None,
        "seo_jsonld": jsonld(breadcrumbs([
            (str(_("Home")), "/"),
            (str(_("Destinations")), reverse("destinations:list")),
            (title, destination.get_absolute_url()),
        ])),
    }
    return render(request, "destinations/detail.html", context)
