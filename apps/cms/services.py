"""Public guide queries and the small aggregate popularity counter."""
from __future__ import annotations

from django.db.models import Count, F, Q, QuerySet

from .models import BlogCategory, BlogPost, Tag


def published_guides() -> QuerySet[BlogPost]:
    """Public guides only, with the relations every card/article needs."""
    return (
        BlogPost.objects.published()
        .select_related("category", "author")
        .prefetch_related("destinations", "tags")
    )


def featured_guides(limit: int = 3) -> QuerySet[BlogPost]:
    return published_guides().filter(is_featured=True).order_by("-published_at")[:limit]


def search_guides(query: str) -> QuerySet[BlogPost]:
    """Published guides matching ``query`` in the public bilingual fields."""
    qs = published_guides().prefetch_related(None).select_related(None)
    if query:
        qs = qs.filter(
            Q(title__icontains=query)
            | Q(title_bn__icontains=query)
            | Q(excerpt__icontains=query)
            | Q(excerpt_bn__icontains=query)
        )
    return qs.order_by("-is_featured", "-published_at", "title")


def popular_guides(limit: int = 6) -> QuerySet[BlogPost]:
    return published_guides().order_by("-view_count", "-published_at")[:limit]


def latest_guides(limit: int = 12) -> QuerySet[BlogPost]:
    return published_guides().order_by("-published_at")[:limit]


def related_guides(guide: BlogPost, limit: int = 3) -> QuerySet[BlogPost]:
    """Same-category published guides; never include the current article."""
    return (
        published_guides()
        .filter(category=guide.category)
        .exclude(pk=guide.pk)
        .order_by("-is_featured", "-published_at")[:limit]
    )


def guides_for_destination(destination, limit: int = 3) -> QuerySet[BlogPost]:
    return (
        published_guides()
        .filter(destinations=destination)
        .order_by("-is_featured", "-published_at")[:limit]
    )


def guides_for_package(package, limit: int = 3) -> QuerySet[BlogPost]:
    return (
        published_guides()
        .filter(packages=package)
        .order_by("-is_featured", "-published_at")[:limit]
    )


def related_packages_for_guide(guide: BlogPost, limit: int = 6):
    """A guide may only link to packages that are publicly bookable."""
    from apps.packages.services import package_queryset

    return package_queryset().filter(guides=guide)[:limit]


def categories_with_guides() -> QuerySet[BlogCategory]:
    return (
        BlogCategory.objects.filter(is_active=True, posts__status=BlogPost.Status.PUBLISHED)
        .annotate(
            published_count=Count(
                "posts", filter=Q(posts__status=BlogPost.Status.PUBLISHED)
            )
        )
        .distinct()
        .order_by("display_order", "name")
    )


def tags_with_guides() -> QuerySet[Tag]:
    return (
        Tag.objects.filter(posts__status=BlogPost.Status.PUBLISHED)
        .annotate(
            published_count=Count(
                "posts", filter=Q(posts__status=BlogPost.Status.PUBLISHED)
            )
        )
        .distinct()
        .order_by("name")
    )


def increment_view_count(guide: BlogPost) -> None:
    """Increment one aggregate column; no IP address or user identity is stored."""
    BlogPost.objects.filter(pk=guide.pk).update(view_count=F("view_count") + 1)
