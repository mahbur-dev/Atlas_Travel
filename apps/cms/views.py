"""Public travel-guide pages and staff-only draft preview."""
from __future__ import annotations

from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.core.seo import article, breadcrumbs, jsonld, site_url
from apps.destinations.models import Destination

from .models import BlogCategory, BlogPost, Tag
from .services import (
    categories_with_guides,
    featured_guides,
    increment_view_count,
    published_guides,
    related_guides,
    related_packages_for_guide,
    tags_with_guides,
)


def _guide_queryset(*, query: str = "", category=None, tag=None, destination=None):
    qs = published_guides()
    if query:
        qs = qs.filter(
            Q(title__icontains=query)
            | Q(title_bn__icontains=query)
            | Q(excerpt__icontains=query)
            | Q(excerpt_bn__icontains=query)
            | Q(body__icontains=query)
            | Q(body_bn__icontains=query)
        ).distinct()
    if category is not None:
        qs = qs.filter(category=category)
    if tag is not None:
        qs = qs.filter(tags=tag)
    if destination is False:
        qs = qs.none()
    elif destination is not None:
        qs = qs.filter(destinations=destination)
    return qs


def _index_context(
    request,
    *,
    qs,
    query: str = "",
    category=None,
    tag=None,
    destination=None,
    has_filters: bool = False,
):
    page = Paginator(qs, 9).get_page(request.GET.get("page"))
    categories = list(categories_with_guides())
    tags = list(tags_with_guides())

    featured = [] if has_filters else list(featured_guides(limit=3))
    popular = []
    if not has_filters:
        popular_qs = published_guides().order_by("-view_count", "-published_at")
        if featured:
            popular_qs = popular_qs.exclude(pk__in=[guide.pk for guide in featured])
        popular = list(popular_qs[:6])

    category_sections = []
    if not has_filters:
        for section in categories[:4]:
            guides = list(
                published_guides()
                .filter(category=section)
                .order_by("-is_featured", "-published_at")[:3]
            )
            if guides:
                category_sections.append({"category": section, "guides": guides})

    if category is not None:
        seo_title = str(_("%(category)s travel guides") % {"category": category.display_name})
        seo_description = category.display_description or str(_(
            "Destination guides, travel tips and travel experiences from Atlas."
        ))
    elif tag is not None:
        seo_title = str(_("Travel guides tagged %(tag)s") % {"tag": tag.display_name})
        seo_description = str(_(
            "Travel guides, tips and experiences tagged %(tag)s."
        ) % {"tag": tag.display_name})
    else:
        seo_title = str(_("Travel guides — destination guides, tips and experiences"))
        seo_description = str(_(
            "Practical destination guides, travel tips and real travel experiences "
            "from Atlas, connected to packages you can book."
        ))

    crumb_items = [
        (str(_("Home")), "/"),
        (str(_("Travel guides")), reverse("guides:list")),
    ]
    if category is not None:
        crumb_items.append((category.display_name, category.get_absolute_url()))
    elif tag is not None:
        crumb_items.append((tag.display_name, tag.get_absolute_url()))

    return {
        "page_obj": page,
        "guides": page.object_list,
        "total": page.paginator.count,
        "query": query,
        "selected_category": category,
        "selected_tag": tag,
        "selected_destination": destination if destination is not False else None,
        "has_filters": has_filters,
        "categories": categories,
        "tags": tags,
        "featured_guides": featured,
        "popular_guides": popular,
        "category_sections": category_sections,
        "seo_title": seo_title,
        "seo_description": seo_description,
        "seo_jsonld": jsonld(breadcrumbs(crumb_items)),
    }


def guide_list(request):
    query = request.GET.get("q", "").strip()
    category_slug = request.GET.get("category", "").strip()
    tag_slug = request.GET.get("tag", "").strip()
    destination_slug = request.GET.get("destination", "").strip()

    category = (
        get_object_or_404(BlogCategory, slug=category_slug, is_active=True)
        if category_slug else None
    )
    tag = get_object_or_404(Tag, slug=tag_slug) if tag_slug else None
    destination = None
    destination_missing = False
    if destination_slug:
        destination = Destination.objects.filter(
            slug=destination_slug, is_active=True
        ).first()
        destination_missing = destination is None

    qs = _guide_queryset(
        query=query,
        category=category,
        tag=tag,
        destination=destination if destination else (False if destination_missing else None),
    )
    context = _index_context(
        request,
        qs=qs,
        query=query,
        category=category,
        tag=tag,
        destination=destination,
        has_filters=bool(query or category or tag or destination_slug),
    )
    return render(request, "cms/guide_list.html", context)


def guide_category(request, slug: str):
    category = get_object_or_404(BlogCategory, slug=slug, is_active=True)
    qs = _guide_queryset(category=category)
    context = _index_context(
        request, qs=qs, category=category, has_filters=True
    )
    return render(request, "cms/guide_list.html", context)


def guide_tag(request, slug: str):
    tag = get_object_or_404(Tag, slug=slug)
    qs = _guide_queryset(tag=tag)
    context = _index_context(request, qs=qs, tag=tag, has_filters=True)
    return render(request, "cms/guide_list.html", context)


def guide_detail(request, slug: str):
    guide = get_object_or_404(published_guides(), slug=slug)
    increment_view_count(guide)

    destinations = list(guide.destinations.filter(is_active=True)[:4])
    packages = list(related_packages_for_guide(guide, limit=6))
    related = list(related_guides(guide, limit=3))
    category = guide.category
    title = guide.display_title
    description = guide.display_meta_description
    image = site_url() + guide.hero_image.url if guide.hero_image else None

    seo_payload = [
        breadcrumbs([
            (str(_("Home")), "/"),
            (str(_("Travel guides")), reverse("guides:list")),
            (category.display_name, category.get_absolute_url()),
            (title, guide.get_absolute_url()),
        ]),
        article(
            headline=title,
            description=description,
            url=guide.get_absolute_url(),
            image=image,
            date_published=guide.published_at,
            date_modified=guide.updated_at,
            author=guide.author_name,
            section=category.display_name,
            tags=[tag.display_name for tag in guide.tags.all()],
        ),
    ]

    return render(request, "cms/guide_detail.html", {
        "guide": guide,
        "guide_destinations": destinations,
        "related_packages": packages,
        "related_guides": related,
        "preview": False,
        "seo_title": guide.display_meta_title,
        "seo_description": description,
        "seo_image": image,
        "seo_image_alt": guide.display_hero_alt or None,
        "seo_type": "article",
        "seo_jsonld": jsonld(seo_payload),
        "seo_published_at": guide.published_at,
        "seo_modified_at": guide.updated_at,
    })


@staff_member_required
def guide_preview(request, public_id):
    """Draft preview for authorized staff; never indexed or counted as a view."""
    if not (
        request.user.has_perm("cms.change_blogpost")
        or request.user.has_perm("cms.view_blogpost")
        or request.user.is_superuser
    ):
        raise PermissionDenied("Guide preview requires CMS access.")
    guide = get_object_or_404(BlogPost, public_id=public_id)
    destinations = list(guide.destinations.filter(is_active=True)[:4])
    packages = list(related_packages_for_guide(guide, limit=6))
    related = list(related_guides(guide, limit=3))
    return render(request, "cms/guide_detail.html", {
        "guide": guide,
        "guide_destinations": destinations,
        "related_packages": packages,
        "related_guides": related,
        "preview": True,
        "seo_title": guide.display_meta_title,
        "seo_description": guide.display_meta_description,
        "seo_image": site_url() + guide.hero_image.url if guide.hero_image else None,
        "seo_image_alt": guide.display_hero_alt or None,
        "seo_type": "article",
        "seo_robots": "noindex,nofollow",
        "seo_jsonld": "",
    })
