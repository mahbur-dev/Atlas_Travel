"""Scoped rate limiting that understands the windows the API contract uses.

Django REST Framework's built-in ``SimpleRateThrottle.parse_rate`` only accepts
a single-letter period (``s``, ``m``, ``h`` or ``d``). The documented contract
writes the login window as ``5/15min``, which DRF cannot parse: it raises
``KeyError: '1'`` from inside the throttle on the request itself, so every call
that needed the ``auth`` scope answered 500 instead of being throttled.

This subclass keeps ``ScopedRateThrottle`` behaviour (per-view ``throttle_scope``
and per-scope cache keys) and parses whole-window periods such as ``15min``,
``2hours`` or ``30sec``. A rate it cannot understand fails loudly with
``ImproperlyConfigured`` instead of turning a request into a server error.
"""
from __future__ import annotations

from django.core.exceptions import ImproperlyConfigured
from rest_framework.throttling import ScopedRateThrottle

#: Unit spellings, in seconds. Single letters first, then the long forms.
UNITS = {
    "s": 1, "sec": 1, "second": 1, "seconds": 1,
    "m": 60, "min": 60, "minute": 60, "minutes": 60,
    "h": 3600, "hour": 3600, "hours": 3600,
    "d": 86400, "day": 86400, "days": 86400,
}

#: Longest unit first so ``15minutes`` is not read as ``15min`` + ``utes``.
_ORDERED_UNITS = sorted(UNITS.items(), key=lambda item: -len(item[0]))


class WindowedScopedRateThrottle(ScopedRateThrottle):
    """``ScopedRateThrottle`` with ``N/<count><unit>`` window support."""

    def parse_rate(self, rate):
        if rate is None:
            return (None, None)
        raw = str(rate).strip()
        num, _, period = raw.partition("/")
        period = period.strip().lower()
        try:
            num_requests = int(num.strip())
        except ValueError as exc:
            raise ImproperlyConfigured(
                f"Rate {raw!r} must look like '5/min', '5/15min' or '10/hour'."
            ) from exc
        for unit, seconds in _ORDERED_UNITS:
            count = period[: -len(unit)]
            if period.endswith(unit) and count.isdigit():
                return num_requests, int(count) * seconds
        if period in UNITS:
            return num_requests, UNITS[period]
        raise ImproperlyConfigured(
            f"Rate {raw!r} has an unknown period; use s, min, h or d."
        )
