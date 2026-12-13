"""Quote services: requests, proposals, acceptance and conversion.

Acceptance and conversion are **one** atomic business operation
(``accept_and_convert_quote``): the quote row is locked with ``SELECT ... FOR
UPDATE``, its state and expiry are re-checked after the lock is held, the booking
is created inside the same transaction, and ``Booking.quote`` is unique at the
database level. A retry therefore returns the existing booking instead of
creating a duplicate.
"""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.enums import QuoteStatus
from apps.core.money import money
from apps.core.services import record_audit

from .models import Quote, QuoteLineItem, QuoteMessage, QuoteRequest


def quote_request_url(*, package=None) -> str:
    """Canonical customer enquiry URL (PRE-2A-01).

    Used by the ``ON_REQUEST`` rejection so a refused instant booking routes the
    customer to the real enquiry form rather than a dead end.
    """
    from django.urls import reverse

    url = reverse("quotes:request")
    pk = getattr(package, "pk", package)
    return f"{url}?package={pk}" if pk else url


class QuoteAlreadyAccepted(Exception):
    """Raised when a quote that is already accepted/converted is accepted again."""

    def __init__(self, quote: Quote, booking=None) -> None:
        self.quote = quote
        self.booking = booking
        super().__init__(
            f"Quote {quote.reference} has already been accepted"
            + (f" (booking {booking.reference})." if booking else ".")
        )


def create_request(*, data: dict, customer=None, agency=None,
                   idempotency_key: str | None = None) -> QuoteRequest:
    """File a quote request, once per rendered form token.

    The token comes from the public form, so a double submit or a resubmitted
    page returns the request the first submit created rather than filing a
    second one. The lookup is scoped to the signed-in customer, so one
    customer's token can never return another customer's request.
    """
    if idempotency_key:
        existing = QuoteRequest.objects.filter(
            idempotency_key=idempotency_key, customer=customer
        ).first()
        if existing is not None:
            return existing
    try:
        # The nested atomic block keeps the unique-index failure from poisoning
        # an outer transaction: two concurrent submits of one token serialise on
        # the index and the loser reads the winner's row.
        with transaction.atomic():
            request = QuoteRequest.objects.create(
                idempotency_key=idempotency_key or None,
                customer=customer,
                agency=agency,
                package_id=data.get("package_id"),
                destination_id=data.get("destination_id"),
                contact_name=data["contact_name"],
                contact_email=data["contact_email"],
                contact_phone=data.get("contact_phone", ""),
                travel_date=data.get("travel_date"),
                return_date=data.get("return_date"),
                adults=data.get("adults", 2),
                children=data.get("children", 0),
                budget_amount=data.get("budget_amount"),
                currency=data.get("currency", "BDT"),
                message=data.get("message", ""),
            )
    except IntegrityError:
        # Scoped to the customer: the loser of a concurrent double submit reads
        # the winner's request. A token owned by another account is a conflict,
        # never a cross-account replay.
        existing = QuoteRequest.objects.filter(
            idempotency_key=idempotency_key, customer=customer
        ).first() if idempotency_key else None
        if existing is None:
            raise ValidationError(
                "This form was already used. Reload the page and try again."
            )
        return existing
    record_audit(actor=customer, action="quote.requested", entity=request,
                 summary=f"Quote request {request.reference}")
    # Same transactional outbox as bookings: the customer is told the enquiry
    # arrived, and the notification cannot block or undo the request.
    from apps.core.models import OutboxEvent

    OutboxEvent.objects.create(
        event_type="enquiry.received", payload={"quote_request": request.reference}
    )
    return request


@transaction.atomic
def create_quote(*, request: QuoteRequest, items: list[dict], valid_days: int = 7,
                 notes: str = "", actor=None, tax_pct: Decimal = Decimal("5.00"),
                 itinerary: dict | None = None) -> Quote:
    version = request.quotes.count() + 1
    quote = Quote.objects.create(
        request=request,
        version_number=version,
        status=QuoteStatus.PROPOSED,
        currency=request.currency,
        valid_until=timezone.localdate() + timedelta(days=valid_days),
        notes=notes,
        created_by=actor,
        itinerary_snapshot=itinerary or {},
    )
    subtotal = Decimal("0.00")
    for index, item in enumerate(items):
        line = QuoteLineItem.objects.create(
            quote=quote,
            description=item["description"],
            quantity=Decimal(str(item.get("quantity", 1))),
            unit_price=money(item.get("unit_price", 0)),
            sort_order=index,
        )
        subtotal += line.amount

    quote.subtotal_amount = money(subtotal)
    quote.tax_amount = money(subtotal * tax_pct / Decimal("100"))
    quote.total_amount = money(quote.subtotal_amount + quote.tax_amount)
    quote.component_snapshot = {"items": [
        {"description": item["description"],
         "quantity": str(item.get("quantity", 1)),
         "unit_price": str(item.get("unit_price", 0))}
        for item in items
    ]}
    quote.save(update_fields=["subtotal_amount", "tax_amount", "total_amount",
                              "component_snapshot", "updated_at"])

    request.status = QuoteStatus.PROPOSED
    request.save(update_fields=["status", "updated_at"])
    record_audit(actor=actor, action="quote.proposed", entity=quote,
                 summary=f"Quote {quote.reference} proposed at {quote.total_amount}")
    from apps.core.models import OutboxEvent

    OutboxEvent.objects.create(
        event_type="quote.proposed", payload={"quote": quote.reference}
    )
    return quote


def _locked_quote(quote: Quote) -> Quote:
    return Quote.objects.select_for_update().get(pk=quote.pk)


def _assert_acceptable(locked: Quote) -> None:
    if locked.status not in {QuoteStatus.PROPOSED, QuoteStatus.ACCEPTED}:
        raise ValidationError("Only a proposed quote can be accepted.")
    if locked.is_expired:
        raise ValidationError("This quote has expired.")


@transaction.atomic
def accept_quote(quote: Quote, *, actor=None) -> Quote:
    """Mark a quote accepted. Locks the row and re-checks state after the lock."""
    locked = _locked_quote(quote)
    if locked.status in {QuoteStatus.ACCEPTED, QuoteStatus.CONVERTED}:
        raise QuoteAlreadyAccepted(locked)
    _assert_acceptable(locked)
    locked.status = QuoteStatus.ACCEPTED
    locked.accepted_at = timezone.now()
    locked.accepted_by = actor
    locked.save(update_fields=["status", "accepted_at", "accepted_by", "updated_at"])
    locked.request.status = QuoteStatus.ACCEPTED
    locked.request.save(update_fields=["status", "updated_at"])
    record_audit(actor=actor, action="quote.accepted", entity=locked,
                 summary=f"Quote {locked.reference} accepted")
    return locked


@transaction.atomic
def accept_and_convert_quote(
    quote: Quote,
    *,
    actor=None,
    customer,
    contact_name: str,
    contact_email: str,
    contact_phone: str = "",
):
    """Accept the quote and create its booking atomically.

    Returns ``(booking, created)``. A repeat call for the same quote returns the
    existing booking with ``created=False`` — the predictable already-accepted
    response. Any failure rolls back acceptance, booking, snapshot and hold
    together, so no partial state remains.
    """
    from apps.bookings.models import Booking
    from apps.bookings.services import create_quote_booking

    locked = _locked_quote(quote)

    existing = Booking.objects.filter(quote=locked).first()
    if existing is not None:
        if locked.status != QuoteStatus.CONVERTED:
            locked.status = QuoteStatus.CONVERTED
            locked.save(update_fields=["status", "updated_at"])
        return existing, False
    if locked.status == QuoteStatus.CONVERTED:
        raise QuoteAlreadyAccepted(locked)

    _assert_acceptable(locked)
    if locked.status != QuoteStatus.ACCEPTED:
        locked.status = QuoteStatus.ACCEPTED
        locked.accepted_at = timezone.now()
        locked.accepted_by = actor
        locked.save(update_fields=["status", "accepted_at", "accepted_by", "updated_at"])
        locked.request.status = QuoteStatus.ACCEPTED
        locked.request.save(update_fields=["status", "updated_at"])

    booking = create_quote_booking(
        quote=locked,
        customer=customer,
        contact_name=contact_name,
        contact_email=contact_email,
        contact_phone=contact_phone,
        actor=actor,
    )
    return booking, True


def _request_scope(request_obj: QuoteRequest, user, *, manager: bool = False):
    """Resolve access from the caller, never from a supplied agency id."""
    if user is not None and user.is_staff:
        return
    if request_obj.customer_id and request_obj.customer_id == user.pk:
        return
    if request_obj.agency_id:
        membership = user.agency_memberships.filter(
            agency_id=request_obj.agency_id, is_active=True).first()
        if membership is not None:
            if not manager or membership.role in {"AGENCY_OWNER", "AGENCY_MANAGER"}:
                return
    raise ValidationError("This quote request is not available to your account.")


@transaction.atomic
def decline_quote(quote: Quote, *, actor=None, reason: str = "") -> Quote:
    """Decline an offer. Accepted or converted quotes cannot be declined."""
    locked = _locked_quote(quote)
    if locked.status in {QuoteStatus.ACCEPTED, QuoteStatus.CONVERTED}:
        raise ValidationError("An accepted quote cannot be declined.")
    if locked.status == QuoteStatus.REJECTED:
        return locked
    locked.status = QuoteStatus.REJECTED
    locked.save(update_fields=["status", "updated_at"])
    locked.request.status = QuoteStatus.REJECTED
    locked.request.save(update_fields=["status", "updated_at"])
    record_audit(actor=actor, action="quote.declined", entity=locked,
                 summary=f"Quote {locked.reference} declined: {reason[:200]}")
    return locked


def add_message(*, request: QuoteRequest, body: str, author=None,
                internal: bool = False) -> QuoteMessage:
    return QuoteMessage.objects.create(request=request, body=body, author=author,
                                       is_internal=internal)
