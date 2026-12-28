"""Static asset URLs with a content-hash cache-busting query parameter.

``STATIC_URL`` files are served with a long client cache and are not
fingerprinted by filename, so a deploy that changes ``atlas.css`` or
``atlas.js`` can leave returning browsers on the old copy for days. This tag
appends ``?v=<first 12 hex characters of the file SHA-256>`` to the normal
Django static URL. The hash changes only when that file changes, so no release
number or environment variable has to be written in templates.
"""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static as django_static

register = template.Library()


@lru_cache(maxsize=128)
def _asset_version(path: str) -> str:
    absolute = finders.find(path)
    if not absolute:
        return ""
    digest = sha256()
    try:
        with open(absolute, "rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
    except OSError:
        return ""
    return digest.hexdigest()[:12]


@register.simple_tag
def versioned_static(path: str) -> str:
    """Return the static URL for ``path`` with ``?v=<content hash>``."""
    if path.startswith(("http://", "https://", "//")):
        return path
    url = django_static(path)
    version = _asset_version(path)
    if not version:
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}v={version}"
