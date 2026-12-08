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

from rest_framework.settings import api_settings
from rest_framework.throttling import SimpleRateThrottle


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
