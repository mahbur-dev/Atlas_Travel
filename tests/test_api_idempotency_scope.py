"""WP-05.4 remediation: an ``Idempotency-Key`` is bound to its target resource.

The payment and refund endpoints are scoped by the booking reference in the
canonical fingerprint, so the same key on Booking A can never replay Booking B's
result. Real threads exercise the unique-index serialisation on MySQL.
"""
from __future__ import annotations

import json
import threading
import uuid

import pytest
from django.db import close_old_connections, connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.payments.gateways import SandboxGateway
from apps.payments.models import Payment, Refund

pytestmark = pytest.mark.django_db


def _client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def _book(api, customer, package) -> str:
    departure = package.current_version.departures.first().departure_date
    price = APIClient().post(
        "/api/v1/packages/test-package/price/",
        {"departure_date": departure.isoformat(), "adults": 2, "children": 1,
         "parties": 1},
        format="json",
    ).data["data"]
    response = api.post("/api/v1/bookings/", {
        "package_slug": "test-package",
        "departure_date": departure.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
        "contact_name": "Payer", "contact_email": customer.email,
        "input_hash": price["input_hash"],
    }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert response.status_code == 201, response.content
    return response.data["data"]["reference"]


def _initiate(api, reference: str, key: str):
    return api.post(f"/api/v1/bookings/{reference}/payments/", {},
                    format="json", HTTP_IDEMPOTENCY_KEY=key)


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


def _pay(api, reference: str) -> None:
    payment = _initiate(api, reference, str(uuid.uuid4()))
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


def _post_refund(api, reference: str, key: str, amount: str):
    return api.post(f"/api/v1/bookings/{reference}/refunds/", {
        "amount": amount, "reason": "CUSTOMER_REQUEST",
    }, format="json", HTTP_IDEMPOTENCY_KEY=key)


def test_a_payment_key_is_bound_to_the_booking_it_paid(customer, package, fx_rate):
    api = _client(customer)
    first = _book(api, customer, package)
    second = _book(api, customer, package)
    key = str(uuid.uuid4())

    original = _initiate(api, first, key)
    other = _initiate(api, second, key)

    assert original.status_code == 201, original.content
    assert other.status_code == 400, other.content
    assert other.data["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert Payment.objects.filter(booking__reference=second).count() == 0


def test_a_refund_key_is_bound_to_the_booking_it_refunds(customer, package, fx_rate):
    api = _client(customer)
    first = _book(api, customer, package)
    second = _book(api, customer, package)
    _pay(api, first)
    _pay(api, second)
    key = str(uuid.uuid4())

    original = _post_refund(api, first, key, "1000.00")
    other = _post_refund(api, second, key, "1000.00")

    assert original.status_code == 201, original.content
    assert other.status_code == 400, other.content
    assert other.data["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert Refund.objects.filter(booking__reference=second).count() == 0


def test_the_same_resource_retry_returns_the_original_result(customer, package, fx_rate):
    api = _client(customer)
    reference = _book(api, customer, package)

    key = str(uuid.uuid4())
    first = _initiate(api, reference, key)
    again = _initiate(api, reference, key)
    assert first.status_code == 201
    assert again.status_code == 201
    assert again["Idempotent-Replay"] == "true"
    assert first.data["data"]["reference"] == again.data["data"]["reference"]
    assert Payment.objects.filter(booking__reference=reference).count() == 1

    _pay(api, reference)
    refund_key = str(uuid.uuid4())
    refund = _post_refund(api, reference, refund_key, "1000.00")
    replay = _post_refund(api, reference, refund_key, "1000.00")
    assert refund.status_code == 201, refund.content
    assert replay.status_code == 201, replay.content
    assert replay["Idempotent-Replay"] == "true"
    assert refund.data["data"]["public_id"] == replay.data["data"]["public_id"]
    assert Refund.objects.filter(booking__reference=reference).count() == 1


def test_the_same_key_with_a_changed_payload_is_a_conflict(customer, package, fx_rate):
    api = _client(customer)
    reference = _book(api, customer, package)
    key = str(uuid.uuid4())

    first = _initiate(api, reference, key)
    assert first.status_code == 201
    changed = api.post(f"/api/v1/bookings/{reference}/payments/",
                       {"amount": "100.00"}, format="json",
                       HTTP_IDEMPOTENCY_KEY=key)

    assert changed.status_code == 400
    assert changed.data["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert Payment.objects.filter(booking__reference=reference).count() == 1


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_concurrent_same_resource_requests_create_one_payment(customer, package,
                                                                fx_rate):
    reference = _book(_client(customer), customer, package)
    key = str(uuid.uuid4())
    results: list[tuple[int | str, dict | None]] = []

    def attempt():
        close_old_connections()
        try:
            response = _initiate(_client(customer), reference, key)
            results.append((response.status_code, response.data))
        except Exception as exc:  # noqa: BLE001 - reported by the assertion
            results.append((f"error:{exc}", None))
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(results) == 2, results
    codes = [code for code, _ in results]
    assert codes.count(201) == 2, results

    references = {body["data"]["reference"] for _, body in results}
    assert len(references) == 1, results
    assert Payment.objects.filter(booking__reference=reference).count() == 1


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_concurrent_requests_for_different_bookings_do_not_cross_replay(
    customer, package, fx_rate
):
    api = _client(customer)
    first = _book(api, customer, package)
    second = _book(api, customer, package)
    key = str(uuid.uuid4())
    results: list[tuple[str, int | str, dict | None]] = []

    def attempt(reference: str):
        close_old_connections()
        try:
            response = _initiate(_client(customer), reference, key)
            results.append((reference, response.status_code, response.data))
        except Exception as exc:  # noqa: BLE001 - reported by the assertion
            results.append((reference, f"error:{exc}", None))
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=(reference,))
               for reference in (first, second)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(results) == 2, results
    codes = sorted(code for _, code, _ in results)
    assert codes == [201, 400], results
    assert all(code != "error" for _, code, _ in results)

    rejected = [(reference, body) for reference, code, body in results
                if code == 400]
    assert len(rejected) == 1
    assert rejected[0][1]["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    # Exactly one payment exists, and it belongs to the booking that won.
    payments = Payment.objects.filter(booking__reference__in=[first, second])
    assert payments.count() == 1
    winner = payments.first()
    assert winner.booking.reference in {first, second}
    assert payments.get().allocations.count() <= 1
