"""Payment service: initiation, idempotent callbacks, allocation, refunds.

Implements REVISION_1.2_RESOLUTIONS.md §2.5 (callbacks) and §5 (ledger).
"""
from __future__ import annotations

import logging
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.bookings.models import Booking
from apps.bookings.services import confirm_booking
from apps.core.enums import (
    BookingStatus,
    PaymentEventOutcome,
    PaymentStatus,
    RefundReason,
    RefundStatus,
)
from apps.core.exceptions import DepartureOnRequest
from apps.core.money import money
from apps.core.services import record_audit

from .gateways import get_gateway
from .models import AllocationKind, Payment, PaymentAllocation, PaymentEvent, Refund

logger = logging.getLogger("atlas.payments")


def _outbox(event_type: str, payload: dict) -> None:
    from apps.core.models import OutboxEvent

    OutboxEvent.objects.create(event_type=event_type, payload=payload)


@transaction.atomic
def _insert_payment(**fields) -> Payment:
    """Insert the payment attempt inside its own savepoint.

    A concurrent double submit of one form token loses only its own insert, so
    the caller replays the winner's payment without calling the gateway twice.
    """
    with transaction.atomic():
        return Payment.objects.create(**fields)


def start_payment(booking: Booking, *, amount: Decimal | None = None, actor=None,
                  idempotency_key: str | None = None) -> Payment:
    """Create a payment attempt and extend the inventory hold (HL-05)."""
    from apps.inventory.models import HoldStatus, InventoryHold
    from apps.inventory.services import extend_hold_for_payment

    if idempotency_key:
        # Scoped to the booking: a key from another booking can never return
        # that booking's payment.
        existing = Payment.objects.filter(
            idempotency_key=idempotency_key, booking=booking
        ).first()
        if existing:
            return existing
        if Payment.objects.filter(idempotency_key=idempotency_key).exists():
            raise ValueError(
                "This payment form was already used. Reload the booking and try again."
            )

    # Payment retry policy: only PENDING_PAYMENT bookings may take a new
    # payment. PAYMENT_RECEIVED_UNFULFILLED is a manual-reconciliation state
    # (payment captured after inventory was lost and refunded) and is refused
    # here, as are confirmed, cancelled, completed and refunded bookings, so
    # money is never taken twice for the same booking.
    if booking.status != BookingStatus.PENDING_PAYMENT:
        raise ValueError("This booking is not awaiting payment.")

    # PRE-2A-01 (OD-06): money may not be taken for a departure the operator
    # has not committed to operate. Only a pending booking is refused; paid or
    # partially processed rows are preserved untouched for manual review (OD-02).
    if booking.status == BookingStatus.PENDING_PAYMENT and booking.departure_id:
        from apps.packages.models import DepartureStatus

        if booking.departure.status == DepartureStatus.ON_REQUEST:
            raise DepartureOnRequest()

    outstanding = booking.outstanding_amount
    amount = money(amount if amount is not None else outstanding)
    if amount <= 0:
        amount = money(outstanding)
    if amount <= 0:
        raise ValueError("This booking has nothing left to pay.")

    # A concurrent double submit of one form token can hit the unique index;
    # roll back to this savepoint and replay the winner's payment instead of
    # answering 500 before the gateway is called twice.
    try:
        payment = _insert_payment(
            booking=booking,
            gateway=get_gateway().code,
            amount=amount,
            currency=booking.currency,
            status=PaymentStatus.PENDING,
            is_sandbox=True,
            created_by=actor,
            idempotency_key=idempotency_key or uuid.uuid4().hex,
        )
    except IntegrityError:
        existing = Payment.objects.filter(
            idempotency_key=idempotency_key, booking=booking
        ).first() if idempotency_key else None
        if existing is None:
            raise
        return existing
    result = get_gateway().initiate(payment)
    payment.gateway_payment_id = result.gateway_payment_id
    payment.raw_response = result.raw
    payment.save(update_fields=["gateway_payment_id", "raw_response", "updated_at"])

    hold = InventoryHold.objects.filter(booking=booking, status=HoldStatus.ACTIVE).first()
    if hold is not None:
        extended = extend_hold_for_payment(hold)
        if extended:
            booking.expires_at = hold.expires_at
            booking.save(update_fields=["expires_at", "updated_at"])

    record_audit(actor=actor, action="payment.started", entity=payment,
                 summary=f"Payment {payment.reference} started for {booking.reference}")
    return payment


def sandbox_payload(payment: Payment, *, success: bool, event_id: str | None = None) -> dict:
    return {
        "event_id": event_id or f"evt_{uuid.uuid4().hex[:16]}",
        "payment_reference": payment.reference,
        "gateway_payment_id": payment.gateway_payment_id,
        "status": "succeeded" if success else "failed",
        "amount": str(payment.amount),
        "currency": payment.currency,
        "event_type": "payment.succeeded" if success else "payment.failed",
    }


@transaction.atomic
def handle_webhook(*, payload: dict, signature: str, gateway_code: str = "sandbox",
                    assume_verified: bool = False) -> dict:
    """Store the event, then interpret it. Safe to call twice (HL-10…HL-14).

    ``assume_verified`` is only set by the API webhook view after it has
    verified the HMAC over the *raw* body and the timestamp replay window;
    every other caller still goes through ``gateway.verify_webhook``.
    """
    gateway = get_gateway(gateway_code)
    if not assume_verified:
        verification = gateway.verify_webhook(payload, signature)
        if not verification.valid:
            logger.warning("Rejected webhook: %s", verification.reason)
            return {"outcome": PaymentEventOutcome.REJECTED,
                    "reason": verification.reason}

    event_id = str(payload.get("event_id", "")).strip()
    if not event_id:
        return {"outcome": PaymentEventOutcome.REJECTED, "reason": "missing event_id"}

    try:
        with transaction.atomic():
            event = PaymentEvent.objects.create(
                gateway=gateway_code,
                event_id=event_id,
                event_type=payload.get("event_type", "payment.unknown"),
                payload=payload,
            )
    except IntegrityError:
        return {"outcome": PaymentEventOutcome.IGNORED_DUPLICATE, "event_id": event_id}

    payment = Payment.objects.filter(reference=payload.get("payment_reference", "")).first()
    event.payment = payment
    outcome = _apply_event(event, payment, payload)
    event.outcome = outcome
    event.processed_at = timezone.now()
    event.save(update_fields=["payment", "outcome", "processed_at"])

    _outbox("payment.event", {"event_id": event_id, "outcome": outcome})
    return {"outcome": outcome, "event_id": event_id}


def _apply_event(event: PaymentEvent, payment: Payment | None, payload: dict) -> str:
    if payment is None:
        return PaymentEventOutcome.REQUIRES_RECONCILIATION

    status = str(payload.get("status", "")).lower()
    if status in {"succeeded", "success", "paid"}:
        return _apply_success(payment, payload)
    if status in {"failed", "failure", "declined"}:
        return _apply_failure(payment, payload)
    return PaymentEventOutcome.REQUIRES_RECONCILIATION


def _apply_success(payment: Payment, payload: dict) -> str:
    locked = Payment.objects.select_for_update().get(pk=payment.pk)
    if locked.status in {PaymentStatus.SUCCEEDED, PaymentStatus.PARTIALLY_REFUNDED,
                         PaymentStatus.REFUNDED}:
        return PaymentEventOutcome.IGNORED_DUPLICATE
    if locked.amount != money(payload.get("amount", locked.amount)):
        logger.warning("Amount mismatch on %s", locked.reference)
        return PaymentEventOutcome.REQUIRES_RECONCILIATION
    if str(payload.get("currency", locked.currency)).upper() != locked.currency.upper():
        return PaymentEventOutcome.REQUIRES_RECONCILIATION

    locked.status = PaymentStatus.SUCCEEDED
    locked.verified_at = timezone.now()
    locked.raw_response = {**locked.raw_response, "callback": payload}
    locked.save(update_fields=["status", "verified_at", "raw_response", "updated_at"])

    booking = locked.booking
    if booking is None:
        _outbox("payment.unmatched", {"payment": locked.reference})
        return PaymentEventOutcome.REQUIRES_RECONCILIATION

    _allocate(locked, booking)
    return _post_payment_state(locked, booking)


def _apply_failure(payment: Payment, payload: dict) -> str:
    locked = Payment.objects.select_for_update().get(pk=payment.pk)
    if locked.status == PaymentStatus.PENDING:
        locked.status = PaymentStatus.FAILED
        locked.failure_reason = str(payload.get("reason", ""))[:255]
        locked.raw_response = {**locked.raw_response, "callback": payload}
        locked.save(update_fields=["status", "failure_reason", "raw_response", "updated_at"])
        if locked.booking_id:
            locked.booking.payment_status = PaymentStatus.FAILED
            locked.booking.save(update_fields=["payment_status", "updated_at"])
        return PaymentEventOutcome.APPLIED
    if locked.status == PaymentStatus.SUCCEEDED:
        logger.warning("Stale failure for a succeeded payment %s", locked.reference)
        _outbox("payment.stale_failure", {"payment": locked.reference})
        return PaymentEventOutcome.IGNORED_STALE
    return PaymentEventOutcome.IGNORED_DUPLICATE


def _allocate(payment: Payment, booking: Booking) -> PaymentAllocation:
    """Apply as much of the payment as the booking still needs (LD-01, LD-04)."""
    outstanding = booking.outstanding_amount
    applied = min(payment.amount, outstanding) if outstanding > 0 else Decimal("0.00")
    if applied <= 0:
        return None

    allocation, created = PaymentAllocation.objects.get_or_create(
        payment=payment, booking=booking, kind=AllocationKind.BOOKING,
        defaults={"amount": applied},
    )
    # Idempotent: a replayed callback must never apply the same money twice.
    if not created:
        return allocation
    booking.amount_paid = money(booking.amount_paid + allocation.amount)
    booking.payment_status = (
        PaymentStatus.SUCCEEDED if booking.amount_paid >= booking.total_amount
        else PaymentStatus.PENDING
    )
    booking.save(update_fields=["amount_paid", "payment_status", "updated_at"])
    return allocation


def _post_payment_state(payment: Payment, booking: Booking) -> str:
    """Confirm, defer, or refund depending on inventory state (HL-12)."""
    from apps.inventory.models import HoldStatus, InventoryHold

    unapplied = payment.unapplied_amount
    if unapplied > 0:
        create_refund(booking, unapplied, reason=RefundReason.OVERPAYMENT,
                      note="Payment exceeded the booking total")

    hold = InventoryHold.objects.filter(booking=booking).order_by("-created_at").first()
    hold_live = hold is not None and (
        hold.status == HoldStatus.CONSUMED
        or (hold.status == HoldStatus.ACTIVE and hold.expires_at > timezone.now())
    )

    if booking.amount_paid < booking.total_amount:
        _outbox("payment.pending", {"booking": booking.reference})
        return PaymentEventOutcome.APPLIED

    if not hold_live:
        booking.set_status(BookingStatus.PAYMENT_RECEIVED_UNFULFILLED,
                           reason="Payment captured after the inventory hold was lost")
        create_refund(booking, payment.amount, reason=RefundReason.INVENTORY_LOST,
                      note="Inventory was no longer held when the payment succeeded")
        _outbox("payment.fulfilment_failed", {"booking": booking.reference})
        return PaymentEventOutcome.REQUIRES_RECONCILIATION

    confirmed = confirm_booking(booking, reason="Payment captured")
    if confirmed.status == BookingStatus.CONFIRMED:
        _outbox("payment.succeeded", {"booking": booking.reference})
        return PaymentEventOutcome.APPLIED
    return PaymentEventOutcome.REQUIRES_RECONCILIATION


# ---------------------------------------------------------------------------
# Refunds
# ---------------------------------------------------------------------------
#: Refunds that have permanently released money from the ledger.
COMMITTED_REFUND_STATUSES = (
    RefundStatus.APPROVED, RefundStatus.PROCESSING, RefundStatus.COMPLETED,
)
#: Refunds that hold a claim on the refundable amount, pending ones included:
#: an unapproved request reserves its amount so a retry cannot spend it again.
RESERVING_REFUND_STATUSES = (RefundStatus.PENDING, *COMMITTED_REFUND_STATUSES)


def refundable_balance(booking: Booking) -> Decimal:
    """Applied money minus refunds that have already been committed."""
    applied = sum(
        (a.amount for a in booking.allocations.filter(kind=AllocationKind.BOOKING)),
        Decimal("0.00"),
    )
    refunded = sum(
        (r.amount for r in booking.refunds.filter(
            status__in=COMMITTED_REFUND_STATUSES
        )),
        Decimal("0.00"),
    )
    return max(applied - refunded, Decimal("0.00"))


def refundable_available(booking: Booking) -> Decimal:
    """Money a *new* refund may still take.

    Every refund that is still pending, approved, processing or completed
    reserves its amount, so concurrent requests cannot both spend the same
    money. The value is only stable while the caller holds the booking row
    lock; :func:`create_refund` takes that lock and recomputes it.
    """
    applied = sum(
        (a.amount for a in booking.allocations.filter(kind=AllocationKind.BOOKING)),
        Decimal("0.00"),
    )
    reserved = sum(
        (r.amount for r in booking.refunds.filter(
            status__in=RESERVING_REFUND_STATUSES
        )),
        Decimal("0.00"),
    )
    return max(applied - reserved, Decimal("0.00"))


@transaction.atomic
def create_refund(booking: Booking, amount: Decimal, *, reason: str, actor=None,
                  note: str = "") -> Refund | None:
    amount = money(amount)
    if amount <= 0:
        return None

    # Lock the booking row first, then recompute what is still available and
    # create the refund inside the same transaction. Two concurrent requests
    # therefore serialise: the second sees the first refund's reservation and
    # cannot over-allocate the balance. The lock order is payment → booking
    # everywhere (the webhook path holds the payment lock before this call), and
    # no path takes a payment lock after a booking lock, so there is no cycle.
    locked = Booking.objects.select_for_update().get(pk=booking.pk)
    available = refundable_available(locked)
    if amount > available:
        amount = available
    if amount <= 0:
        return None

    payment = locked.payments.filter(status__in=[PaymentStatus.SUCCEEDED,
                                                 PaymentStatus.PARTIALLY_REFUNDED]).first()
    refund = Refund.objects.create(
        booking=locked,
        payment=payment,
        amount=amount,
        currency=locked.currency,
        reason=reason,
        status=RefundStatus.PENDING,
        note=note,
        requested_by=actor,
    )
    record_audit(actor=actor, action="refund.requested", entity=refund,
                 summary=f"Refund {amount} {locked.currency} for {locked.reference}")
    _outbox("refund.initiated", {"refund": refund.reference, "booking": locked.reference})
    return refund


@transaction.atomic
def approve_refund(refund: Refund, *, actor) -> Refund:
    locked = Refund.objects.select_for_update().get(pk=refund.pk)
    if locked.status != RefundStatus.PENDING:
        return locked
    locked.status = RefundStatus.APPROVED
    locked.approved_by = actor
    locked.approved_at = timezone.now()
    locked.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])
    return locked


@transaction.atomic
def complete_refund(refund: Refund, *, actor) -> Refund:
    locked = Refund.objects.select_for_update().get(pk=refund.pk)
    if locked.status not in {RefundStatus.APPROVED, RefundStatus.PROCESSING}:
        return locked
    result = get_gateway().refund(locked)
    locked.gateway_refund_id = result.get("gateway_refund_id", "")
    locked.status = RefundStatus.COMPLETED
    locked.completed_at = timezone.now()
    locked.save(update_fields=["gateway_refund_id", "status", "completed_at", "updated_at"])

    # Release the applied amount so the ledger stays additive.
    allocation = locked.booking.allocations.filter(kind=AllocationKind.BOOKING).first()
    if allocation is not None and locked.payment_id:
        PaymentAllocation.objects.create(
            payment_id=locked.payment_id,
            booking=locked.booking,
            amount=-locked.amount,
            kind=AllocationKind.REFUND_DEALLOCATION,
            note=f"Refund {locked.reference}",
            created_by=actor,
        )
        booking = locked.booking
        booking.amount_paid = max(money(booking.amount_paid - locked.amount), Decimal("0.00"))
        refunded_total = sum(
            (r.amount for r in booking.refunds.filter(status=RefundStatus.COMPLETED)),
            Decimal("0.00"),
        )
        booking.payment_status = (
            PaymentStatus.REFUNDED if refunded_total >= booking.total_amount
            else PaymentStatus.PARTIALLY_REFUNDED
        )
        booking.save(update_fields=["amount_paid", "payment_status", "updated_at"])

    record_audit(actor=actor, action="refund.completed", entity=locked,
                 summary=f"Refund {locked.amount} completed for {locked.booking.reference}")
    _outbox("refund.completed", {"refund": locked.reference,
                                 "booking": locked.booking.reference})
    return locked


def reconcile_payments() -> dict:
    """Operational sweep: surface money without a fulfilled booking (LD-03)."""
    overpaid = Payment.objects.filter(status=PaymentStatus.SUCCEEDED).exclude(
        allocations__kind=AllocationKind.BOOKING
    ).count()
    unfulfilled = Booking.objects.filter(
        status=BookingStatus.PAYMENT_RECEIVED_UNFULFILLED
    ).count()
    pending_refunds = Refund.objects.filter(status=RefundStatus.PENDING).count()
    return {
        "payments_without_allocation": overpaid,
        "bookings_unfulfilled": unfulfilled,
        "refunds_pending": pending_refunds,
    }
