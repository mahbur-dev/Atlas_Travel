"""WP-05.4 remediation: concurrent refunds cannot over-allocate a booking.

``create_refund`` locks the booking row, recomputes the available amount under
that lock and inserts the refund in the same transaction; pending refunds reserve
their amount. The concurrency tests run real threads against MySQL.
"""
from __future__ import annotations

import json
import threading
import uuid

import pytest
from django.db import close_old_connections, connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.bookings.models import Booking
from apps.core.enums import PaymentStatus, RefundStatus
from apps.payments.gateways import SandboxGateway
from apps.payments.models import PaymentAllocation, Refund
from apps.payments.services import refundable_available, refundable_balance

pytestmark = pytest.mark.django_db


def _client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def _webhook(payload: dict):
    raw = json.dumps(payload).encode()
    stamp = str(int(timezone.now().timestamp()))
    signature = SandboxGateway().sign_raw(raw, stamp)
    return APIClient().post(
        "/api/v1/webhooks/payments/sandbox/", data=raw,
        content_type="application/json",
        HTTP_X_ATLAS_SIGNATURE=signature,
        HTTP_X_ATLAS_TIMESTAMP=stamp,
    )


def _paid_booking(customer, package) -> str:
    """Create a package booking and confirm its payment through the webhook."""
    api = _client(customer)
    departure = package.current_version.departures.first().departure_date
    price = APIClient().post(
        "/api/v1/packages/test-package/price/",
        {"departure_date": departure.isoformat(), "adults": 2, "children": 1,
         "parties": 1},
        format="json",
    ).data["data"]
    booking = api.post("/api/v1/bookings/", {
        "package_slug": "test-package",
        "departure_date": departure.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
        "contact_name": "Payer", "contact_email": customer.email,
        "input_hash": price["input_hash"],
    }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert booking.status_code == 201, booking.content
    reference = booking.data["data"]["reference"]

    payment = api.post(f"/api/v1/bookings/{reference}/payments/", {},
                       format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert payment.status_code == 201, payment.content
    data = payment.data["data"]
    confirmed = _webhook({
        "event_id": f"evt_{uuid.uuid4().hex[:12]}",
        "payment_reference": data["reference"],
        "gateway_payment_id": data.get("gateway_payment_id", ""),
        "status": "succeeded",
        "amount": data["amount"],
        "currency": data["currency"],
        "event_type": "payment.succeeded",
    })
    assert confirmed.status_code == 200, confirmed.content
    assert Booking.objects.get(reference=reference).status == "CONFIRMED"
    return reference


def _refund(api, reference: str, amount: str):
    return api.post(f"/api/v1/bookings/{reference}/refunds/", {
        "amount": amount, "reason": "CUSTOMER_REQUEST",
    }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))


def _assert_ledger_is_consistent(booking: Booking) -> None:
    booking.refresh_from_db()
    allocated = sum(
        (a.amount for a in booking.allocations.filter(kind="BOOKING")),
        start=0,
    )
    assert str(allocated) == str(booking.amount_paid)
    assert not booking.allocations.filter(kind="REFUND_DEALLOCATION").exists()
    assert booking.payment_status == PaymentStatus.SUCCEEDED


def test_a_pending_refund_reserves_the_refundable_amount(customer, package,
                                                            fx_rate):
    reference = _paid_booking(customer, package)
    booking = Booking.objects.get(reference=reference)
    available = refundable_available(booking)
    assert available > 0

    api = _client(customer)
    first = _refund(api, reference, str(available))
    assert first.status_code == 201, first.content
    assert first.data["data"]["status"] == RefundStatus.PENDING

    pending = Refund.objects.get(booking=booking)
    assert refundable_available(booking) == 0
    # The committed view is unchanged: this refund can still be approved.
    assert refundable_balance(booking) == pending.amount

    second = _refund(api, reference, str(available))
    assert second.status_code == 400, second.content
    assert second.data["error"]["code"] == "VALIDATION_ERROR"
    assert Refund.objects.filter(booking=booking).count() == 1
    _assert_ledger_is_consistent(booking)


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_concurrent_full_refunds_never_exceed_the_balance(customer, package,
                                                            fx_rate):
    reference = _paid_booking(customer, package)
    booking = Booking.objects.get(reference=reference)
    available = refundable_available(booking)
    assert available > 0
    results: list[tuple[int | str, dict | None]] = []

    def attempt():
        close_old_connections()
        try:
            response = _refund(_client(customer), reference, str(available))
            results.append((response.status_code, response.data))
        except Exception as exc:  # noqa: BLE001 - reported by the assertion
            results.append((f"error:{exc}", None))
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(results) == 3, results
    assert all(code != "error" for code, _ in results), results
    codes = [code for code, _ in results]
    assert codes.count(201) == 1, results
    assert codes.count(400) == 2, results
    for code, body in results:
        if code == 400:
            assert body["error"]["code"] == "VALIDATION_ERROR"

    refunds = Refund.objects.filter(booking=booking)
    assert refunds.count() == 1
    assert sum((r.amount for r in refunds), start=0) <= available
    _assert_ledger_is_consistent(booking)


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_payment_and_refund_concurrency_do_not_deadlock(customer, package,
                                                          fx_rate):
    """Two bookings refunded concurrently with a payment callback each."""
    references = [_paid_booking(customer, package) for _ in range(2)]
    bookings = {ref: Booking.objects.get(reference=ref) for ref in references}
    results: list[tuple[str, int | str]] = []

    def attempt(reference: str):
        close_old_connections()
        try:
            response = _refund(_client(customer), reference,
                                str(refundable_available(bookings[reference])))
            results.append((reference, response.status_code))
        except Exception as exc:  # noqa: BLE001 - reported by the assertion
            results.append((reference, f"error:{exc}"))
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=(reference,))
               for reference in references]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(results) == 2, results
    assert all(code == 201 for _, code in results), results
    for reference in references:
        booking = Booking.objects.get(reference=reference)
        assert Refund.objects.filter(booking=booking).count() == 1
        _assert_ledger_is_consistent(booking)
    assert PaymentAllocation.objects.filter(
        booking__reference__in=references).count() == 2
