"""Template context shared by every page."""
from __future__ import annotations

from django.conf import settings

from django.templatetags.static import static

from .logging import get_request_id
from .seo import canonical_url, language_alternates, language_switch_url, site_url


def atlas_context(request):
    from apps.core.models import SiteSetting

    path = getattr(request, "path", "/")
    return {
        "ATLAS": {
            "brand": settings.ATLAS.get("BRAND", "Atlas Travel Marketplace"),
            "short_brand": "Atlas",
            "tagline": "Travel, planned properly",
            "version": settings.ATLAS.get("VERSION", "1.0.0"),
            "currency": SiteSetting.get("DEFAULT_CURRENCY", "BDT"),
            "gateway": SiteSetting.get("PAYMENT_GATEWAY", "sandbox"),
            "support_email": settings.ATLAS.get("SUPPORT_EMAIL", "support@atlas.local"),
            # Empty until the owner supplies approved legal documents.
            "terms_url": settings.ATLAS.get("TERMS_URL", ""),
            "privacy_url": settings.ATLAS.get("PRIVACY_URL", ""),
            "refund_policy_url": settings.ATLAS.get("REFUND_POLICY_URL", ""),
        },
        "site_url": site_url(),
        "default_og_image": site_url() + static("img/og-default.png"),
        "canonical_url": canonical_url(request),
        "hreflang_alternates": language_alternates(path),
        "language_switch_urls": language_switch_url(request),
        "request_id": get_request_id(),
        "debug": settings.DEBUG,
    }
