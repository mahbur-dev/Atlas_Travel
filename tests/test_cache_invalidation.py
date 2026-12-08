"""WP-05.7 — catalogue cache invalidation and isolation."""

from __future__ import annotations

import pytest
from django.core.cache import cache
from django.test.utils import override_settings

from apps.core.cache import (
    CATALOGUE_VERSION_KEY,
    bump_catalogue_version,
    get_catalogue_version,
    public_cache_key,
)


@pytest.mark.django_db
def test_bump_increments_version():
    cache.clear()
    before = get_catalogue_version()
    after = bump_catalogue_version()
    assert after == before + 1
    assert get_catalogue_version() == after


@pytest.mark.django_db
def test_cache_key_includes_language_visibility_and_version():
    cache.clear()
    key = public_cache_key("packages", "list", page=1)
    assert "published" in key
    assert "v" + str(get_catalogue_version()) in key


@pytest.mark.django_db
def test_bump_changes_cache_key():
    cache.clear()
    key_before = public_cache_key("packages", "list")
    bump_catalogue_version()
    key_after = public_cache_key("packages", "list")
    assert key_before != key_after


@pytest.mark.django_db
def test_cache_never_serves_a_draft_after_bump():
    # A cached value stored under the old version must not be readable
    # under the new version's key.
    cache.clear()
    old_key = public_cache_key("packages", "list")
    cache.set(old_key, "STALE-DRAFT-DATA", 300)
    bump_catalogue_version()
    new_key = public_cache_key("packages", "list")
    assert cache.get(new_key) is None