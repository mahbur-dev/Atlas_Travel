"""Public XML sitemap and robots.txt.

Only pages a search engine may index are listed:

* published packages and their public detail URL,
* active destinations and hotels,
* the public storefront/search/quote pages.

Drafts, archived records, admin, account, booking, payment, agency and API URLs
are never included. Every entry carries reciprocal ``hreflang`` alternates for
English and Bengali plus an ``x-default`` pointing at English, and every ``loc``
uses the configured canonical domain rather than the request host.
"""
from __future__ import annotations

from datetime import timezone as dt_timezone
from xml.sax.saxutils import escape

from django.conf import settings
from django.http import HttpResponse
from django.urls import reverse
from django.utils import translation

from .seo import site_url, strip_language_prefix

#: (view name, kwargs, changefreq, priority)
STATIC_PAGES = [
    ("core:home", {}, "daily", "1.0"),
    ("destinations:list", {}, "weekly", "0.9"),
    ("packages:list", {}, "daily", "0.9"),
    ("guides:list", {}, "weekly", "0.8"),
    ("hotels:list", {}, "weekly", "0.8"),
    ("quotes:request", {}, "monthly", "0.6"),
]


def _path(viewname: str, kwargs: dict | None = None) -> str:
    """Unprefixed path: ``reverse`` already carries the active language."""
    return strip_language_prefix(reverse(viewname, kwargs=kwargs or None))


def _localized(path: str, language: str) -> str:
    return f"/{language}{path}"


def _entries():
    from apps.cms.models import BlogPost
    from apps.destinations.models import Destination
    from apps.hotels.models import Hotel, HotelStatus
    from apps.packages.models import Package, PackageStatus, VersionStatus

    for viewname, kwargs, changefreq, priority in STATIC_PAGES:
        yield {"path": _path(viewname, kwargs), "lastmod": None,
               "changefreq": changefreq, "priority": priority}

    for guide in BlogPost.objects.published().only(
        "slug", "updated_at", "published_at"
    ).order_by("slug"):
        yield {
            "path": _path("guides:detail", {"slug": guide.slug}),
            "lastmod": guide.updated_at or guide.published_at,
            "changefreq": "monthly", "priority": "0.7",
        }

    from apps.cms.models import BlogCategory, Tag

    for category in BlogCategory.objects.filter(is_active=True).only("slug", "updated_at"):
        yield {
            "path": _path("guides:category", {"slug": category.slug}),
            "lastmod": category.updated_at,
            "changefreq": "weekly", "priority": "0.6",
        }

    for tag in Tag.objects.all().only("slug", "updated_at"):
        yield {
            "path": _path("guides:tag", {"slug": tag.slug}),
            "lastmod": tag.updated_at,
            "changefreq": "weekly", "priority": "0.5",
        }

    for destination in Destination.objects.filter(is_active=True).only(
        "slug", "updated_at"
    ).order_by("slug"):
        yield {
            "path": _path("destinations:detail", {"slug": destination.slug}),
            "lastmod": destination.updated_at,
            "changefreq": "weekly", "priority": "0.8",
        }

    for hotel in Hotel.objects.filter(status=HotelStatus.ACTIVE).only(
        "slug", "updated_at"
    ).order_by("slug"):
        yield {
            "path": _path("hotels:detail", {"slug": hotel.slug}),
            "lastmod": hotel.updated_at,
            "changefreq": "weekly", "priority": "0.7",
        }

    from apps.experiences.models import Activity

    for activity in Activity.objects.filter(is_active=True).only(
        "slug", "updated_at"
    ).order_by("slug"):
        viewname = (
            "experiences:experience_detail"
            if activity.selling_mode == "SESSION"
            else "experiences:activity_detail"
        )
        yield {
            "path": _path(viewname, {"slug": activity.slug}),
            "lastmod": activity.updated_at,
            "changefreq": "weekly", "priority": "0.6",
        }

    for package in (
        Package.objects.filter(
            status=PackageStatus.PUBLISHED,
            current_version__isnull=False,
            current_version__status=VersionStatus.PUBLISHED,
        )
        .only("slug", "updated_at", "published_at")
        .order_by("slug")
    ):
        yield {
            "path": _path("packages:detail", {"slug": package.slug}),
            "lastmod": package.published_at or package.updated_at,
            "changefreq": "daily", "priority": "0.9",
        }


def sitemap_xml(request):
    base = site_url()
    languages = [code for code, _ in settings.LANGUAGES]
    default_language = settings.LANGUAGE_CODE
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    for entry in _entries():
        path = entry["path"]
        for language in languages:
            loc = escape(f"{base}{_localized(path, language)}")
            lines.append("  <url>")
            lines.append(f"    <loc>{loc}</loc>")
            if entry["lastmod"]:
                lines.append(
                    f"    <lastmod>{entry['lastmod'].astimezone(dt_timezone.utc).date()}</lastmod>"
                )
            lines.append(f"    <changefreq>{entry['changefreq']}</changefreq>")
            lines.append(f"    <priority>{entry['priority']}</priority>")
            for alternate in languages:
                href = escape(f"{base}{_localized(path, alternate)}")
                lines.append(
                    f'    <xhtml:link rel="alternate" hreflang="{alternate}" href="{href}"/>'
                )
            href = escape(f"{base}{_localized(path, default_language)}")
            lines.append(
                f'    <xhtml:link rel="alternate" hreflang="x-default" href="{href}"/>'
            )
            lines.append("  </url>")
    lines.append("</urlset>")
    return HttpResponse("\n".join(lines), content_type="application/xml")


def robots_txt(request):
    """Public crawl policy; private and transactional paths stay out."""
    lines = [
        "User-agent: *",
        "Allow: /",
        "Allow: /quotes/request/",
        "Disallow: /admin/",
        "Disallow: /accounts/",
        "Disallow: /dashboard/",
        "Disallow: /portal/",
        "Disallow: /booking/",
        "Disallow: /payments/",
        "Disallow: /agency/",
        "Disallow: /quotes/",
        "Disallow: /api/",
        "Disallow: /i18n/",
        "Disallow: /healthz/",
        "Disallow: /readyz/",
        "",
        f"Sitemap: {site_url()}/sitemap.xml",
        "",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")
