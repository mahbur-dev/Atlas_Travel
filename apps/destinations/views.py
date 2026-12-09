"""Storefront destination pages."""
from __future__ import annotations

from django.core.paginator import Paginator
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.core.i18n import localized
from apps.core.seo import breadcrumbs, jsonld, site_url, tourist_destination

from .models import Destination, DestinationCategory
from .services import (
    featured_destinations,
    popular_destinations,
    related_destinations_for,
    related_packages_for,
    search_destinations,
    with_package_counts,
)


def destination_list(request):
    query = request.GET.get("q", "").strip()
    domestic_param = request.GET.get("domestic", "")
    category = request.GET.get("category", "").strip()

    domestic = None
    if domestic_param in {"1", "true"}:
        domestic = True
    elif domestic_param in {"0", "false"}:
        domestic = False

    has_filters = bool(query or domestic_param or category)
    qs = with_package_counts(
        search_destinations(query, domestic=domestic, category_slug=category)
    )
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
        "has_filters": has_filters,
        # Editorial rails only make sense before the customer narrows the list.
        "featured_destinations": [] if has_filters else list(featured_destinations(limit=3)),
        "popular_destinations": [] if has_filters else list(popular_destinations(limit=6)),
        "seo_title": str(_("Destinations in Bangladesh and abroad")),
        "seo_description": str(_(
            "Explore Atlas destinations across Bangladesh and selected "
            "international places, with curated travel packages, seasons and attractions."
        )),
        "seo_jsonld": jsonld(breadcrumbs([
            (str(_("Home")), "/"),
            (str(_("Destinations")), reverse("destinations:list")),
        ])),
    }
    return render(request, "destinations/list.html", context)


def destination_detail(request, slug: str):
    destination = get_object_or_404(
        with_package_counts(
            Destination.objects.select_related("country", "city", "region").prefetch_related(
                "categories", "attractions"
            )
        ),
        slug=slug,
        is_active=True,
    )
    attractions = destination.attractions.filter(is_active=True).order_by(
        "sort_order", "name"
    )[:8]
    from apps.cms.services import guides_for_destination

    related_packages = list(related_packages_for(destination, limit=6))
    related_guides = list(guides_for_destination(destination, limit=3))
    siblings = list(related_destinations_for(destination, limit=4))

    title = localized(destination.name, destination.name_bn)
    description = (
        destination.meta_description.strip()
        or localized(destination.short_description, destination.short_description_bn)
        or localized(destination.description, destination.description_bn)[:160]
    )
    seo_title = destination.meta_title.strip() or str(
        _("%(place)s travel guide") % {"place": title}
    )

    attraction_payload = [
        {
            "@type": "TouristAttraction",
            "name": attraction.display_name,
            **({"description": attraction.description[:300]} if attraction.description else {}),
        }
        for attraction in attractions
    ]
    seo_payload = [
        breadcrumbs([
            (str(_("Home")), "/"),
            (str(_("Destinations")), reverse("destinations:list")),
            (title, destination.get_absolute_url()),
        ]),
        tourist_destination(
            name=title,
            description=description,
            url=destination.get_absolute_url(),
            country=destination.country.name,
            region=destination.region.name if destination.region else "",
            latitude=destination.latitude,
            longitude=destination.longitude,
            attractions=attraction_payload,
        ),
    ]

    context = {
        "destination": destination,
        "attractions": attractions,
        "related_packages": related_packages,
        "related_guides": related_guides,
        "sibling_destinations": siblings,
        "has_hero_image": bool(destination.hero_image),
        "preview": False,
        "seo_title": seo_title,
        "seo_description": description,
        "seo_image": site_url() + destination.hero_image.url
        if destination.hero_image else None,
        "seo_image_alt": (destination.display_hero_alt or None) if destination.hero_image else None,
        "seo_jsonld": jsonld(seo_payload),
    }
    return render(request, "destinations/detail.html", context)


@staff_member_required
def destination_preview(request, public_id: str):
    from django.core.exceptions import PermissionDenied

    if not (
        request.user.has_perm("destinations.change_destination")
        or request.user.has_perm("destinations.view_destination")
        or request.user.is_superuser
    ):
        raise PermissionDenied("Destination preview requires destination access.")
    destination = get_object_or_404(
        Destination.objects.select_related("country", "city", "region").prefetch_related(
            "categories", "attractions"
        ),
        public_id=public_id,
    )
    attractions = destination.attractions.filter(is_active=True).order_by(
        "sort_order", "name"
    )[:8]
    from apps.cms.services import guides_for_destination

    related_packages = list(related_packages_for(destination, limit=6))
    related_guides = list(guides_for_destination(destination, limit=3))
    siblings = list(related_destinations_for(destination, limit=4))

    title = localized(destination.name, destination.name_bn)
    description = (
        destination.meta_description.strip()
        or localized(destination.short_description, destination.short_description_bn)
        or localized(destination.description, destination.description_bn)[:160]
    )
    seo_title = destination.meta_title.strip() or str(
        _("%(place)s travel guide") % {"place": title}
    )

    context = {
        "destination": destination,
        "attractions": attractions,
        "related_packages": related_packages,
        "related_guides": related_guides,
        "sibling_destinations": siblings,
        "has_hero_image": bool(destination.hero_image),
        "preview": True,
        "seo_title": seo_title,
        "seo_description": description,
        "seo_image": site_url() + destination.hero_image.url
        if destination.hero_image else None,
        "seo_image_alt": (destination.display_hero_alt or None) if destination.hero_image else None,
        "seo_robots": "noindex,nofollow",
        "seo_jsonld": "",
    }
    return render(request, "destinations/detail.html", context)
