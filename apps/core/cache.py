"""Keyed, versioned fragment cache for public catalogue pages (WP-05.7).

The cache is deliberately *optional* and *safe*: every key carries the active
language, the visibility (published only) and a monotonically increasing
catalogue version. Bumping the version on any publish/archive/content change
invalidates every cached public fragment without having to enumerate keys.

The helpers never raise: a cache failure degrades to a direct query, so a
broken Redis cannot take the storefront down.
"""

from __future__ import annotations

import logging
from typing import Any

from django.core.cache import cache
from django.utils import translation

logger = logging.getLogger("atlas.core.cache")

CATALOGUE_VERSION_KEY = "atlas:catalogue:version"
DEFAULT_TIMEOUT = 300


def get_catalogue_version() -> int:
    """Return the current catalogue version, defaulting to 1."""
    try:
        value = cache.get(CATALOGUE_VERSION_KEY)
        if value is None:
            cache.set(CATALOGUE_VERSION_KEY, 1, None)
            return 1
        return int(value)
    except Exception:  # noqa: BLE001 - cache must never break a request
        logger.debug("cache read failed", exc_info=True)
        return 1


def bump_catalogue_version() -> int:
    """Increment the catalogue version, invalidating all public fragments."""
    try:
        # Use add to seed, then incr; fall back to set on any backend quirk.
        if not cache.add(CATALOGUE_VERSION_KEY, 1, None):
            try:
                return cache.incr(CATALOGUE_VERSION_KEY)
            except ValueError:
                pass
        current = get_catalogue_version()
        cache.set(CATALOGUE_VERSION_KEY, current + 1, None)
        return current + 1
    except Exception:  # noqa: BLE001
        logger.debug("cache bump failed", exc_info=True)
        return get_catalogue_version()


def public_cache_key(*parts: Any, **kwargs: Any) -> str:
    """Build a cache key that includes language, visibility and version."""
    lang = translation.get_language() or "en"
    version = get_catalogue_version()
    joined = ":".join(str(p) for p in parts)
    if kwargs:
        joined += ":" + ":".join(f"{k}={v}" for k, v in sorted(kwargs.items()))
    return f"atlas:public:{lang}:published:v{version}:{joined}"


def cache_get(key: str) -> Any:
    try:
        return cache.get(key)
    except Exception:  # noqa: BLE001
        logger.debug("cache get failed", exc_info=True)
        return None


def cache_set(key: str, value: Any, timeout: int = DEFAULT_TIMEOUT) -> None:
    try:
        cache.set(key, value, timeout)
    except Exception:  # noqa: BLE001
        logger.debug("cache set failed", exc_info=True)


def cache_delete(key: str) -> None:
    try:
        cache.delete(key)
    except Exception:  # noqa: BLE001
        logger.debug("cache delete failed", exc_info=True)
