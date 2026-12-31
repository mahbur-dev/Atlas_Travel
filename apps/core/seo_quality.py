"""Shared SEO quality helpers for Phase 1C.

These helpers reuse the existing bilingual fields and do not create a second
SEO system. They are read-only: they never change catalogue records.
"""
from __future__ import annotations

import re
from typing import Iterable

RESERVED_SLUGS = {
    "admin", "api", "accounts", "booking", "bookings", "payments", "agency",
    "portal", "quotes", "i18n", "healthz", "readyz", "sitemap", "robots",
    "static", "media", "experiences", "activities", "destinations", "packages",
    "hotels", "guides", "transfers", "notifications",
}

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def normalize(value) -> str:
    return " ".join(str(value or "").strip().lower().split())


def has_text(value) -> bool:
    return bool(str(value or "").strip())


def slug_is_valid(slug) -> bool:
    slug = str(slug or "").strip()
    return bool(slug) and bool(_SLUG_RE.fullmatch(slug))


def slug_issues(slug) -> list[str]:
    issues = []
    slug = str(slug or "").strip()
    if not slug:
        issues.append("empty")
    elif not slug_is_valid(slug):
        issues.append("invalid")
    if slug in RESERVED_SLUGS:
        issues.append("reserved")
    return issues


def duplicate_groups(values: Iterable[str]) -> list[list[str]]:
    groups: dict[str, list[str]] = {}
    for value in values:
        key = normalize(value)
        if not key:
            continue
        groups.setdefault(key, []).append(value)
    return [group for group in groups.values() if len(group) > 1]


def seo_record_complete_en(obj) -> bool:
    """English SEO is complete when its own fields are non-empty."""
    return (
        has_text(getattr(obj, "meta_title", ""))
        and has_text(getattr(obj, "meta_description", ""))
    )


def seo_record_complete_bn(obj, *, reviewed: bool = True) -> bool:
    """Bangla SEO is complete only with real Bangla fields, never fallback."""
    if not reviewed:
        return False
    return (
        has_text(getattr(obj, "meta_title_bn", ""))
        and has_text(getattr(obj, "meta_description_bn", ""))
    )


def image_alt_complete(obj, *, image_field: str, alt_field: str,
                      alt_bn_field: str | None = None) -> tuple[bool, bool]:
    """Return (english_complete, bangla_complete) for an image alt pair."""
    image = getattr(obj, image_field, None)
    has_image = bool(image)
    if not has_image:
        return True, True
    en = has_text(getattr(obj, alt_field, ""))
    bn = True if alt_bn_field is None else has_text(getattr(obj, alt_bn_field, ""))
    return en, bn


def completeness_for_destination(obj) -> dict:
    missing = []
    if not has_text(obj.meta_title):
        missing.append("meta_title")
    if not has_text(obj.meta_description):
        missing.append("meta_description")
    if not has_text(obj.meta_title_bn):
        missing.append("meta_title_bn")
    if not has_text(obj.meta_description_bn):
        missing.append("meta_description_bn")
    if not has_text(obj.name_bn):
        missing.append("name_bn")
    en_alt, bn_alt = image_alt_complete(
        obj, image_field="hero_image", alt_field="hero_image_alt",
        alt_bn_field="hero_image_alt_bn",
    )
    if not en_alt:
        missing.append("hero_image_alt")
    if not bn_alt:
        missing.append("hero_image_alt_bn")
    public = bool(getattr(obj, "is_active", True))
    return {
        "public": public,
        "complete_en": not any(m in missing for m in ("meta_title", "meta_description", "hero_image_alt")),
        "complete_bn": not any(m in missing for m in ("meta_title_bn", "meta_description_bn", "hero_image_alt_bn", "name_bn")),
        "missing": missing,
    }


def completeness_for_package(obj) -> dict:
    missing = []
    if not has_text(obj.meta_title):
        missing.append("meta_title")
    if not has_text(obj.meta_description):
        missing.append("meta_description")
    if not has_text(obj.meta_title_bn):
        missing.append("meta_title_bn")
    if not has_text(obj.meta_description_bn):
        missing.append("meta_description_bn")
    if not has_text(obj.name_bn):
        missing.append("name_bn")
    en_alt, bn_alt = image_alt_complete(
        obj, image_field="hero_image", alt_field="hero_image_alt",
        alt_bn_field="hero_image_alt_bn",
    )
    if not en_alt:
        missing.append("hero_image_alt")
    if not bn_alt:
        missing.append("hero_image_alt_bn")
    public = getattr(obj, "status", None) == "PUBLISHED"
    return {
        "public": public,
        "complete_en": not any(m in missing for m in ("meta_title", "meta_description", "hero_image_alt")),
        "complete_bn": not any(m in missing for m in ("meta_title_bn", "meta_description_bn", "hero_image_alt_bn", "name_bn")),
        "missing": missing,
    }


def completeness_for_hotel(obj) -> dict:
    missing = []
    if not has_text(obj.meta_title):
        missing.append("meta_title")
    if not has_text(obj.meta_description):
        missing.append("meta_description")
    if not has_text(obj.meta_title_bn):
        missing.append("meta_title_bn")
    if not has_text(obj.meta_description_bn):
        missing.append("meta_description_bn")
    if not has_text(obj.name_bn):
        missing.append("name_bn")
    public = getattr(obj, "status", None) == "ACTIVE"
    return {
        "public": public,
        "complete_en": not any(m in missing for m in ("meta_title", "meta_description")),
        "complete_bn": not any(m in missing for m in ("meta_title_bn", "meta_description_bn", "name_bn")),
        "missing": missing,
    }


def completeness_for_activity(obj) -> dict:
    missing = []
    if not has_text(obj.meta_title):
        missing.append("meta_title")
    if not has_text(obj.meta_description):
        missing.append("meta_description")
    if not has_text(obj.meta_title_bn):
        missing.append("meta_title_bn")
    if not has_text(obj.meta_description_bn):
        missing.append("meta_description_bn")
    if not has_text(obj.name_bn):
        missing.append("name_bn")
    en_alt, bn_alt = image_alt_complete(
        obj, image_field="image", alt_field="image_alt",
        alt_bn_field="image_alt_bn",
    )
    if not en_alt:
        missing.append("image_alt")
    if not bn_alt:
        missing.append("image_alt_bn")
    public = bool(getattr(obj, "is_active", True))
    return {
        "public": public,
        "complete_en": not any(m in missing for m in ("meta_title", "meta_description", "image_alt")),
        "complete_bn": not any(m in missing for m in ("meta_title_bn", "meta_description_bn", "image_alt_bn", "name_bn")),
        "missing": missing,
    }


def completeness_for_blogpost(obj) -> dict:
    missing = []
    if not has_text(obj.meta_title):
        missing.append("meta_title")
    if not has_text(obj.meta_description):
        missing.append("meta_description")
    if not has_text(obj.meta_title_bn):
        missing.append("meta_title_bn")
    if not has_text(obj.meta_description_bn):
        missing.append("meta_description_bn")
    if not has_text(obj.title_bn):
        missing.append("title_bn")
    en_alt, bn_alt = image_alt_complete(
        obj, image_field="hero_image", alt_field="hero_image_alt",
        alt_bn_field="hero_image_alt_bn",
    )
    if not en_alt:
        missing.append("hero_image_alt")
    if not bn_alt:
        missing.append("hero_image_alt_bn")
    reviewed = bool(getattr(obj, "bengali_reviewed", False))
    public = getattr(obj, "status", None) == "PUBLISHED"
    complete_bn = (
        reviewed
        and not any(m in missing for m in ("meta_title_bn", "meta_description_bn", "hero_image_alt_bn", "title_bn"))
    )
    return {
        "public": public,
        "complete_en": not any(m in missing for m in ("meta_title", "meta_description", "hero_image_alt")),
        "complete_bn": complete_bn,
        "missing": missing,
    }


COMPLETENESS = {
    "Destination": completeness_for_destination,
    "Package": completeness_for_package,
    "Hotel": completeness_for_hotel,
    "Activity": completeness_for_activity,
    "BlogPost": completeness_for_blogpost,
}


def completeness_for(obj) -> dict:
    fn = COMPLETENESS.get(type(obj).__name__)
    if fn is None:
        raise ValueError(f"No SEO completeness rule for {type(obj).__name__}")
    return fn(obj)
