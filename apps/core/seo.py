"""Technical SEO helpers: canonical URLs, hreflang alternates, JSON-LD.

Every absolute URL is built from ``ATLAS_SITE_URL`` (``DJANGO_SITE_URL``), never
from the request host, so a sitemap generated behind a proxy or in a local test
run still points at the configured canonical domain.
"""
from __future__ import annotations

import json
from typing import Iterable

from django.conf import settings
from django.urls import reverse
from django.utils import translation
from django.utils.safestring import mark_safe

from .i18n import current_language


def site_url() -> str:
    return settings.ATLAS_SITE_URL.rstrip("/")


def absolute(path: str) -> str:
    if not path.startswith("/"):
        path = "/" + path
    return f"{site_url()}{path}"


def strip_language_prefix(path: str) -> str:
    """Return ``/packages/x/`` for ``/en/packages/x/`` (and ``/bn/...``)."""
    parts = path.split("?", 1)[0].split("/")
    codes = {code for code, _ in settings.LANGUAGES}
    if len(parts) > 1 and parts[1] in codes:
        rest = "/".join(parts[2:])
        return "/" + rest
    return path.split("?", 1)[0]


def localized_path(path: str, language: str) -> str:
    stripped = strip_language_prefix(path)
    if not stripped.endswith("/"):
        stripped += "/"
    return f"/{language}{stripped}" if stripped != "/" else f"/{language}/"


def language_alternates(path: str) -> list[dict]:
    """Reciprocal alternates plus an ``x-default`` pointing at English."""
    alternates = []
    for code, label in settings.LANGUAGES:
        alternates.append({
            "code": code,
            "label": label,
            "url": absolute(localized_path(path, code)),
            "current": code == current_language(),
        })
    alternates.append({
        "code": "x-default",
        "label": "Default",
        "url": absolute(localized_path(path, settings.LANGUAGE_CODE)),
        "current": False,
    })
    return alternates


def canonical_url(request) -> str:
    return absolute(localized_path(request.path, current_language()))


def language_switch_url(request) -> list[dict]:
    return [
        {"code": code, "label": label,
         "url": localized_path(request.path, code) + (
             ("?" + request.META["QUERY_STRING"]) if request.META.get("QUERY_STRING") else ""
         )}
        for code, label in settings.LANGUAGES
    ]


def jsonld(payload: dict | list) -> str:
    """Serialise structured data safely for a ``<script type=application/ld+json>``."""
    return mark_safe(json.dumps(payload, ensure_ascii=False).replace("</", "<\\/"))


def organisation() -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "TravelAgency",
        "name": settings.ATLAS.get("BRAND", "Atlas Travel Marketplace"),
        "url": site_url() + "/",
        "email": "support@atlas.local",
        "areaServed": ["BD", "TH"],
        "currenciesAccepted": "BDT",
        "paymentAccepted": "Sandbox gateway (demo)",
        "description": (
            "Atlas plans and sells travel packages and hotel stays across "
            "Bangladesh and selected international destinations."
        ),
    }


def breadcrumbs(items: Iterable[tuple[str, str]]) -> dict:
    """``items`` is (name, absolute-or-relative-url) pairs, outermost first."""
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": index, "name": name, "item": absolute(url)}
            for index, (name, url) in enumerate(items, start=1)
        ],
    }


def article(*, headline: str, description: str, url: str, image: str | None = None,
            date_published=None, date_modified=None, author: str = "",
            section: str = "", tags: Iterable[str] | None = None) -> dict:
    """Editorial ``Article`` structured data without invented ratings or reviews."""
    payload = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": (headline or "")[:110],
        "description": (description or "")[:500],
        "url": absolute(url),
        "mainEntityOfPage": {"@type": "WebPage", "@id": absolute(url)},
        "publisher": {
            "@type": "Organization",
            "name": settings.ATLAS.get("BRAND", "Atlas Travel Marketplace"),
            "url": site_url() + "/",
        },
    }
    if image:
        payload["image"] = [image] if isinstance(image, str) else list(image)
    if date_published:
        payload["datePublished"] = date_published.isoformat()
    if date_modified:
        payload["dateModified"] = date_modified.isoformat()
    if author:
        payload["author"] = {"@type": "Person", "name": author}
    if section:
        payload["articleSection"] = section
    if tags:
        payload["keywords"] = list(tags)
    return payload


def tourist_destination(*, name: str, description: str, url: str, country: str = "",
                        region: str = "", latitude=None, longitude=None,
                        attractions: Iterable[dict] | None = None) -> dict:
    """Structured data for a destination page, without invented ratings."""
    payload = {
        "@context": "https://schema.org",
        "@type": "TouristDestination",
        "name": name,
        "description": (description or "")[:500],
        "url": absolute(url),
    }
    if country:
        payload["address"] = {"@type": "PostalAddress", "addressCountry": country}
    if region:
        payload["containedInPlace"] = {"@type": "AdministrativeArea", "name": region}
    if latitude is not None and longitude is not None:
        payload["geo"] = {
            "@type": "GeoCoordinates",
            "latitude": str(latitude),
            "longitude": str(longitude),
        }
    if attractions:
        payload["includesAttraction"] = list(attractions)
    return payload


def product_offer(*, name: str, description: str, url: str, price, currency: str,
                  available: bool, category: str = "Travel package") -> dict:
    """A real, currently-bookable offer.

    Only call this where an actual price and availability are known; ratings and
    reviews are deliberately never invented.
    """
    payload = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": name,
        "description": description[:500],
        "url": absolute(url),
        "category": category,
        "brand": {"@type": "Brand", "name": settings.ATLAS.get("BRAND", "Atlas")},
    }
    if price is not None:
        payload["offers"] = {
            "@type": "Offer",
            "price": str(price),
            "priceCurrency": currency,
            "availability": (
                "https://schema.org/InStock" if available
                else "https://schema.org/SoldOut"
            ),
            "url": absolute(url),
        }
    return payload


def lodging_business(*, name: str, description: str, url: str, image: str | None = None,
                    address: str = "", city: str = "", country: str = "",
                    latitude=None, longitude=None, telephone: str = "",
                    email: str = "", star_rating=None) -> dict:
    """Structured data for a hotel detail page, using only stored facts."""
    payload = {
        "@context": "https://schema.org",
        "@type": "LodgingBusiness",
        "name": name,
        "description": (description or "")[:500],
        "url": absolute(url),
    }
    if image:
        payload["image"] = image
    address_payload = {}
    if address:
        address_payload["streetAddress"] = address
    if city:
        address_payload["addressLocality"] = city
    if country:
        address_payload["addressCountry"] = country
    if address_payload:
        address_payload["@type"] = "PostalAddress"
        payload["address"] = address_payload
    if latitude is not None and longitude is not None:
        payload["geo"] = {
            "@type": "GeoCoordinates",
            "latitude": str(latitude),
            "longitude": str(longitude),
        }
    if telephone:
        payload["telephone"] = telephone
    if email:
        payload["email"] = email
    if star_rating is not None:
        payload["starRating"] = {
            "@type": "Rating",
            "ratingValue": str(star_rating),
        }
    return payload


def tourist_trip(*, name: str, description: str, url: str,
                 itinerary: list[dict] | None = None, image: str | None = None) -> dict:
    """Structured data for a package itinerary, using only stored day data."""
    payload = {
        "@context": "https://schema.org",
        "@type": "TouristTrip",
        "name": name,
        "description": (description or "")[:500],
        "url": absolute(url),
    }
    if image:
        payload["image"] = image
    if itinerary:
        items = []
        for index, day in enumerate(itinerary, start=1):
            item = {
                "@type": "ListItem",
                "position": index,
                "name": (day.get("title") or f"Day {day.get('number', index)}")[:120],
            }
            if day.get("description"):
                item["description"] = str(day["description"])[:300]
            items.append(item)
        payload["itinerary"] = {"@type": "ItemList", "itemListElement": items}
    return payload


def view_url(viewname: str, **kwargs) -> str:
    """Reverse with the active language so alternates stay consistent."""
    return reverse(viewname, kwargs=kwargs or None)


def with_language(language: str, factory):
    with translation.override(language):
        return factory()
