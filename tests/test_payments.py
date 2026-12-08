"""Payment ledger: idempotent callbacks, late capture, overpayment, refunds."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.bookings.services import create_hotel_booking
from apps.core.enums import BookingStatus, PaymentStatus, RefundStatus
from apps.payments.gateways import get_gateway
from apps.payments.models import Payment, PaymentEvent
from apps.payments.services import (
    approve_refund,
    complete_refund,
    handle_webhook,
    refundable_balance,
    sandbox_payload,
    start_payment,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def booking(customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    return create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test", contact_email="traveller@test.local",
    )


def _pay(payment, *, success=True, event_id=None, signature=None, payload=None):
    payload = payload or sandbox_payload(payment, success=success, event_id=event_id)
    signature = signature if signature is not None else get_gateway().sign(payload)
    return handle_webhook(payload=payload, signature=signature)


def test_successful_payment_confirms_the_booking(booking):
    payment = start_payment(booking, actor=None)
    result = _pay(payment)

    booking.refresh_from_db()
    payment.refresh_from_db()
    assert result["outcome"] == "APPLIED"
    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.verified_at is not None
    assert booking.status == BookingStatus.CONFIRMED
    assert booking.amount_paid == booking.total_amount
    assert payment.allocations.count() == 1
    assert sum(a.amount for a in payment.allocations.all()) == booking.total_amount
    assert booking.documents.filter(document_type="INVOICE").exists()


def test_sandbox_payment_is_labelled(booking):
    payment = start_payment(booking)
    assert payment.is_sandbox is True
    assert payment.gateway == "sandbox"


def test_duplicate_webhook_is_ignored(booking):
    payment = start_payment(booking)
    first = _pay(payment, event_id="evt_fixed_1")
    second = _pay(payment, event_id="evt_fixed_1")

    assert first["outcome"] == "APPLIED"
    assert second["outcome"] == "IGNORED_DUPLICATE"
    assert PaymentEvent.objects.filter(event_id="evt_fixed_1").count() == 1
    assert booking.documents.filter(document_type="INVOICE").count() == 1
    assert booking.payments.count() == 1


def test_a_second_success_event_for_the_same_payment_is_ignored(booking):
    payment = start_payment(booking)
    _pay(payment, event_id="evt_a")
    result = _pay(payment, event_id="evt_b")
    assert result["outcome"] == "IGNORED_DUPLICATE"


def test_invalid_signature_is_rejected(booking):
    payment = start_payment(booking)
    result = _pay(payment, signature="deadbeef")
    assert result["outcome"] == "REJECTED"
    assert PaymentEvent.objects.count() == 0
    booking.refresh_from_db()
    assert booking.status == BookingStatus.PENDING_PAYMENT


def test_amount_mismatch_needs_reconciliation(booking):
    payment = start_payment(booking)
    payload = sandbox_payload(payment, success=True)
    payload["amount"] = "1.00"
    result = handle_webhook(payload=payload, signature=get_gateway().sign(payload))
    assert result["outcome"] == "REQUIRES_RECONCILIATION"
    payment.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING


def test_failed_payment_keeps_the_booking_pending(booking):
    payment = start_payment(booking)
    result = _pay(payment, success=False)
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert result["outcome"] == "APPLIED"
    assert payment.status == PaymentStatus.FAILED
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert booking.payment_status == PaymentStatus.FAILED


def test_payment_after_the_hold_expired_is_refunded(booking):
    payment = start_payment(booking)
    hold = booking.holds.first()
    hold.expires_at = timezone.now() - timedelta(minutes=1)
    hold.save(update_fields=["expires_at"])
    from apps.inventory.services import expire_holds

    expire_holds()

    result = _pay(payment)
    booking.refresh_from_db()

    assert result["outcome"] == "REQUIRES_RECONCILIATION"
    assert booking.status == BookingStatus.PAYMENT_RECEIVED_UNFULFILLED
    refund = booking.refunds.first()
    assert refund is not None
    assert refund.reason == "INVENTORY_LOST"
    assert refund.amount == payment.amount


def test_overpayment_creates_a_refund_for_the_excess(booking):
    over = booking.total_amount + Decimal("5000.00")
    payment = start_payment(booking, amount=over)
    _pay(payment)

    booking.refresh_from_db()
    payment.refresh_from_db()
    assert payment.status == PaymentStatus.SUCCEEDED
    assert booking.amount_paid == booking.total_amount
    refund = booking.refunds.get()
    assert refund.amount == Decimal("5000.00")
    assert refund.reason == "OVERPAYMENT"
    assert booking.status == BookingStatus.CONFIRMED


def test_refund_completion_updates_the_ledger(booking):
    from apps.bookings.services import cancel_booking

    payment = start_payment(booking)
    _pay(payment)
    booking.refresh_from_db()
    cancel_booking(booking, actor=None, reason="Test")
    booking.refresh_from_db()

    refund = booking.refunds.get()
    assert refundable_balance(booking) == refund.amount + booking.amount_paid - booking.amount_paid
    approve_refund(refund, actor=None)
    complete_refund(refund, actor=None)

    refund.refresh_from_db()
    booking.refresh_from_db()
    assert refund.status == RefundStatus.COMPLETED
    assert refund.gateway_refund_id
    assert booking.amount_paid < booking.total_amount
    assert booking.payment_status in {PaymentStatus.PARTIALLY_REFUNDED, PaymentStatus.REFUNDED}


def test_payment_requires_something_to_pay(booking):
    from apps.bookings.services import confirm_booking

    booking.amount_paid = booking.total_amount
    booking.save(update_fields=["amount_paid"])
    confirm_booking(booking)
    booking.refresh_from_db()
    with pytest.raises(ValueError):
        start_payment(booking)


def test_start_payment_extends_a_short_checkout_hold(booking):
    from apps.inventory.services import create_checkout_hold

    hold = create_checkout_hold()
    hold.expires_at = timezone.now() + timedelta(minutes=3)
    hold.save(update_fields=["expires_at"])
    before = hold.expires_at
    from apps.inventory.services import extend_hold_for_payment

    assert extend_hold_for_payment(hold) is True
    hold.refresh_from_db()
    assert hold.expires_at > before
    assert hold.extended_count == 1


def test_unknown_gateway_is_refused():
    from apps.payments.gateways import get_gateway as get

    with pytest.raises(ValueError):
        get("stripe_live")
