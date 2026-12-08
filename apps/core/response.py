"""The documented success envelope (WP-05.4, API_CONTRACTS §4).

Every successful Commerce API response is::

    {"data": {...}, "meta": {}}
    {"data": [...], "meta": {"page": ..., ...}}

:class:`EnvelopeResponse` is the one place that applies the envelope to a DRF
response. It deliberately refuses to wrap a payload that already carries a
``data`` or ``error`` key, so a view (or a future refactor) cannot double-wrap
a response:

* pagination returns an already-enveloped ``{"data", "meta"}`` body;
* the exception handler returns ``{"error": {...}}``;
* a bare serializer payload is wrapped exactly once.

A ``None`` payload (``204 No Content``) stays bodyless.
"""
from __future__ import annotations

from rest_framework.response import Response

#: Keys that mean the payload already follows the contract.
_ALREADY_ENVELOPED = ("data", "error")


class EnvelopeResponse(Response):
    """Wrap a successful DRF payload in ``{"data": ..., "meta": {...}}``."""

    def __init__(self, data=None, *, meta=None, **kwargs):
        if data is None:
            super().__init__(None, **kwargs)
            return
        if isinstance(data, dict) and any(key in data for key in _ALREADY_ENVELOPED):
            payload = data
        else:
            payload = {"data": data, "meta": dict(meta or {})}
        super().__init__(payload, **kwargs)
