"""API error contract.

Every business error carries a stable machine code (see API_CONTRACTS §4) so
clients can branch on it without parsing prose. All errors use one envelope::

    {"error": {"code": "...", "message": "...", "fields": {...}, "request_id": "..."}}

``fields`` carries per-field validation messages; ``request_id`` is the same
value returned in ``X-Request-Id``.
"""
from __future__ import annotations

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

#: DRF exception class → stable API code.
_CODES = (
    (exceptions.ValidationError, "VALIDATION_ERROR", status.HTTP_400_BAD_REQUEST),
    (exceptions.NotAuthenticated, "AUTH_REQUIRED", status.HTTP_401_UNAUTHORIZED),
    (exceptions.AuthenticationFailed, "AUTH_REQUIRED", status.HTTP_401_UNAUTHORIZED),
    (exceptions.PermissionDenied, "FORBIDDEN", status.HTTP_403_FORBIDDEN),
    (exceptions.NotFound, "NOT_FOUND", status.HTTP_404_NOT_FOUND),
    (exceptions.MethodNotAllowed, "METHOD_NOT_ALLOWED", status.HTTP_405_METHOD_NOT_ALLOWED),
    (exceptions.NotAcceptable, "NOT_ACCEPTABLE", status.HTTP_406_NOT_ACCEPTABLE),
    (exceptions.UnsupportedMediaType, "UNSUPPORTED_MEDIA_TYPE",
     status.HTTP_415_UNSUPPORTED_MEDIA_TYPE),
    (exceptions.Throttled, "RATE_LIMITED", status.HTTP_429_TOO_MANY_REQUESTS),
)


class AtlasError(Exception):
    """Raised by services; translated to an API response by the handler."""

    status_code = status.HTTP_400_BAD_REQUEST

    def __init__(self, code: str, message: str, *, details: dict | None = None,
                 status_code: int | None = None, extra: dict | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}
        # Top-level keys added beside ``code``/``message`` (for example a
        # ``quote_request_url``); ``details`` keeps its per-field meaning.
        self.extra = extra or {}
        if status_code is not None:
            self.status_code = status_code

    def as_dict(self) -> dict:
        payload = {"code": self.code, "message": self.message}
        if self.details:
            payload["fields"] = self.details
        payload.update(self.extra)
        return payload


class InventoryHoldExpired(AtlasError):
    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message: str = "The inventory hold has expired.") -> None:
        super().__init__("INVENTORY_HOLD_EXPIRED", message)


class InsufficientInventory(AtlasError):
    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message: str = "Not enough inventory for the requested dates.") -> None:
        super().__init__("INSUFFICIENT_INVENTORY", message)


class DepartureOnRequest(AtlasError):
    """A departure sold on request only refuses instant booking and payment.

    PRE-2A-01 (OD-01): the guard is raised by the booking service so every
    instant-booking entry point inherits it. ``quote_url`` is supplied at the
    API boundary, where the enquiry route is known, and is returned as
    ``error.quote_request_url``.
    """

    status_code = status.HTTP_409_CONFLICT
    default_message = (
        "This departure is available on request only. Request a quote and our "
        "travel designers will confirm availability before any payment."
    )

    def __init__(self, message: str = "", *, quote_url: str = "") -> None:
        extra = {"quote_request_url": quote_url} if quote_url else {}
        super().__init__("DEPARTURE_ON_REQUEST",
                         message or self.default_message, extra=extra)


class MissingFxRate(AtlasError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY

    def __init__(self, base: str, quote: str, as_of) -> None:
        super().__init__(
            "FX_RATE_MISSING",
            f"No FX rate from {base} to {quote} effective on or before {as_of}.",
            details={"base": base, "quote": quote, "as_of": str(as_of)},
        )


class PriceBookNotFound(AtlasError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY

    def __init__(self, message: str = "No valid price book for this booking.") -> None:
        super().__init__("PRICE_BOOK_NOT_FOUND", message)


class CostFxIncomplete(AtlasError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY

    def __init__(self, message: str = "Cost sheet has components without currency conversion.") -> None:
        super().__init__("COST_FX_INCOMPLETE", message)


class QuoteExpired(AtlasError):
    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message: str = "The quote has expired.") -> None:
        super().__init__("QUOTE_EXPIRED", message)


class AllotmentConflict(AtlasError):
    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message: str = "Allotment ownership conflict for this night.") -> None:
        super().__init__("ALLOTMENT_CONFLICT", message)


class InvalidTransition(AtlasError):
    status_code = status.HTTP_409_CONFLICT

    def __init__(self, from_status, to_status, *, reason: str = "") -> None:
        message = f"A booking cannot move from {from_status} to {to_status}."
        if reason:
            message = f"{message} {reason}"
        super().__init__(
            "INVALID_TRANSITION",
            message,
            details={"from": str(from_status), "to": str(to_status)},
        )


class DocumentImmutable(AtlasError):
    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message: str = "Issued documents are immutable.") -> None:
        super().__init__("DOCUMENT_IMMUTABLE", message)


def _request_id(request) -> str:
    if request is None:
        return ""
    return str(getattr(request, "request_id", "") or "")


def _message(detail) -> str:
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list) and detail and isinstance(detail[0], str):
        return detail[0]
    return "Request could not be processed."


def _fields(detail):
    return detail if isinstance(detail, dict) else {}


def atlas_exception_handler(exc, context):
    request = context.get("request") if context else None
    request_id = _request_id(request)

    if isinstance(exc, AtlasError):
        payload = {"error": {**exc.as_dict(), "request_id": request_id}}
        return Response(payload, status=exc.status_code)

    # DRF's handler converts these Django exceptions to their API equivalents;
    # do it here as well so the stable code is looked up on the converted class.
    if isinstance(exc, Http404):
        exc = exceptions.NotFound(*exc.args)
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied(*exc.args)

    response = exception_handler(exc, context)
    if response is None:
        return None

    code = "INTERNAL_ERROR"
    for klass, klass_code, klass_status in _CODES:
        if isinstance(exc, klass):
            code = klass_code
            if isinstance(exc, exceptions.NotAuthenticated):
                response.status_code = klass_status
            break

    detail = response.data
    body = {
        "code": code,
        "message": _message(detail),
        "fields": _fields(detail),
        "request_id": request_id,
    }
    response.data = {"error": body}
    if isinstance(exc, exceptions.Throttled) and getattr(exc, "wait", None) is not None:
        response["Retry-After"] = str(int(exc.wait))
    return response
