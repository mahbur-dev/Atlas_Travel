"""Rate limit for the public provider webhook endpoint.

The inbound webhook cannot authenticate with a bearer token — the HMAC signature
over the raw body is its authentication — so an unauthenticated attacker could
otherwise make the process verify signatures without bound. This scoped throttle
caps requests per source address before the body is parsed or verified.

The rate is read from ``REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["webhook"]`` at
request time (not bound at import), so it stays configurable per environment and
``override_settings`` in tests takes effect. The default allowance is high enough
for legitimate provider retries: a retry is idempotent and cheap, and a provider
that retries a transient failure a handful of times stays well inside it.
"""
from __future__ import annotations

import time

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from rest_framework.settings import api_settings
from rest_framework.throttling import SimpleRateThrottle

_WINDOW_UNITS = {
    "s": 1, "sec": 1, "second": 1, "seconds": 1,
    "m": 60, "min": 60, "minute": 60, "minutes": 60,
    "h": 3600, "hour": 3600, "hours": 3600,
    "d": 86400, "day": 86400, "days": 86400,
}


def _parse_windowed_rate(rate: str) -> tuple[int, int]:
    raw = str(rate or "").strip()
    num, _, period = raw.partition("/")
    period = period.strip().lower()
    try:
        num_requests = int(num.strip())
    except ValueError as exc:
        raise ImproperlyConfigured(
            f"Rate {raw!r} must look like '120/min' or '10/15min'."
        ) from exc
    for unit, seconds in sorted(_WINDOW_UNITS.items(), key=lambda item: -len(item[0])):
        if period.endswith(unit) and period[:-len(unit)].isdigit():
            return num_requests, int(period[:-len(unit)]) * seconds
    if period in _WINDOW_UNITS:
        return num_requests, _WINDOW_UNITS[period]
    raise ImproperlyConfigured(
        f"Rate {raw!r} has an unknown period; use s, min, h or d."
    )


def check_sslcommerz_rate_limit(request, scope: str) -> tuple[bool, int]:
    """Per-source-address fixed-window limit for public SSLCommerz endpoints.

    Returns ``(allowed, retry_after_seconds)``. A blocked request must return
    HTTP 429 before any provider validation call or payment state change.
    The default allowance leaves room for normal provider retries.
    """
    config = getattr(settings, "ATLAS", {}).get("SSLCOMMERZ", {})
    rate = config.get(
        "IPN_RATE_LIMIT" if scope == "ipn" else "CALLBACK_RATE_LIMIT",
        "120/min",
    )
    limit, window = _parse_windowed_rate(rate)
    ident = request.META.get("REMOTE_ADDR") or "unknown"
    now = int(time.time())
    bucket = now // window
    key = f"sslcommerz-rate:{scope}:{ident}:{bucket}"
    if cache.add(key, 1, timeout=window):
        count = 1
    else:
        try:
            count = cache.incr(key)
        except ValueError:
            cache.set(key, 1, timeout=window)
            count = 1
    if count > limit:
        return False, max(1, window - (now % window))
    return True, 0


class WebhookRateThrottle(SimpleRateThrottle):
    """Per-source-address rate limit for inbound webhooks."""

    scope = "webhook"

    def get_rate(self):
        # Read at request time so the rate is configurable, not frozen at import.
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope) or None

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }
