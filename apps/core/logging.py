"""Request-scoped logging context and PII scrubbing (WP-05.1).

Every log record passes through :class:`PIIFilter`: passport-style numbers,
card/bank numbers, stored document paths and ciphertext are replaced before the
record reaches a handler, so a log line can never contain them even when a view
logs a broken object by mistake.
"""
from __future__ import annotations

import logging
import re
import threading
import uuid

_local = threading.local()

REDACTED = "[redacted]"

#: Passport-style value: one or two letters followed by 6–9 digits.
_PASSPORT_RE = re.compile(r"\b[A-Z]{1,2}\d{6,9}\b")
#: Long digit runs with optional spaces/dashes: card and bank account numbers.
_NUMBER_RE = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")
#: Anything that points at a stored upload or the private document tree.
_DOCUMENT_PATH_RE = re.compile(
    r"(?:https?://[^\s'\"]+)?(?:/(?:media|private_media|documents)/[^\s'\"]*)"
)
#: Versioned ciphertext must not reach an operator's log either.
_CIPHERTEXT_RE = re.compile(r"fernet:v1:[0-9a-f]{8}:[A-Za-z0-9_=-]+")


def get_request_id() -> str:
    return getattr(_local, "request_id", "-")


def set_request_id(value: str | None = None) -> str:
    _local.request_id = value or uuid.uuid4().hex[:12]
    return _local.request_id


def scrub(value: str) -> str:
    """Remove identity-document values from a single string."""
    if not value:
        return value
    value = _CIPHERTEXT_RE.sub(REDACTED, value)
    value = _DOCUMENT_PATH_RE.sub(REDACTED, value)
    value = _PASSPORT_RE.sub(REDACTED, value)
    value = _NUMBER_RE.sub(REDACTED, value)
    return value


class RequestIDFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003
        record.request_id = get_request_id()
        return True


class PIIFilter(logging.Filter):
    """Scrub PII from the message and its arguments before formatting."""

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003
        if isinstance(record.msg, str):
            record.msg = scrub(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {key: scrub(value) if isinstance(value, str) else value
                               for key, value in record.args.items()}
            else:
                record.args = tuple(scrub(value) if isinstance(value, str) else value
                                    for value in record.args)
        return True
