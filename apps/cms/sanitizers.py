"""Allow-list sanitisation for editorial guide HTML.

Guide bodies are authored by staff but are still treated as untrusted input:
an editor account can be compromised and pasted HTML can contain scripts,
event handlers or ``javascript:`` links. Only a deliberate subset of article
markup is kept; everything else is removed by ``nh3`` (Ammonia bindings).
"""
from __future__ import annotations

import nh3

#: Article markup only. No images, iframes, forms, styles or scripts: the
#: featured image is a separate ImageField and inline media is intentionally
#: out of Phase 03B.
ALLOWED_TAGS: set[str] = {
    "p", "br", "hr",
    "h2", "h3", "h4",
    "strong", "b", "em", "i", "u",
    "ul", "ol", "li",
    "blockquote", "cite",
    "a",
    "code", "pre",
}

ALLOWED_ATTRIBUTES: dict[str, set[str]] = {
    "a": {"href", "title"},
}

ALLOWED_URL_SCHEMES: set[str] = {"http", "https", "mailto"}


def sanitize_rich_text(value: str | None) -> str:
    """Return safe article HTML with unsafe tags, attributes and URLs removed."""
    if not value:
        return ""
    return nh3.clean(
        value,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=ALLOWED_URL_SCHEMES,
        link_rel="noopener noreferrer",
        strip_comments=True,
    )
