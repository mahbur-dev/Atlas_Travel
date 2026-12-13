"""Browser-form idempotency and the contract throttle rate configuration.

The browser forms carry a server-generated ``idempotency_key``. A double submit
must replay the first result; a freshly rendered form (a new token) is a new
intent and must create a new record. Reusing another account's token is refused
instead of replaying that account's record.

The rate regression test matters: the previous login 500 was invisible to the
suite because only the raised *test* ceiling was exercised, while the dev/prod
rate string could not be parsed at all.
"""
from __future__ import annotations

import threading
import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import close_old_connections, connection
from django.test import Client
from django.utils import timezone
from rest_framework.test import APIClient

from apps.bookings.models import Booking
from apps.bookings.services import create_hotel_booking
from apps.core.throttling import WindowedScopedRateThrottle
from apps.payments.models import Payment
from apps.quotes.models import QuoteRequest
from apps.quotes.services import create_request

pytestmark = pytest.mark.django_db

User = get_user_model()


def _web(user) -> Client:
    client = Client()
    client.force_login(user)
    return client


def _verified_customer(email: str):
    return User.objects.create_user(
        email=email, password="TestPass!2026",
        email_verified_at=timezone.now(),
    )


def _package_payload(departure, key: str) -> dict:
    return {
        "departure": departure.pk,
        "parties": 1,
        "contact_name": "Test Traveller",
        "contact_email": "traveller@test.local",
        "idempotency_key": key,
    }


def _hotel_payload(room_type, stay_dates, key: str) -> dict:
    check_in, check_out = stay_dates
    return {
        "room_type": room_type.pk,
        "check_in": check_in.isoformat(),
        "check_out": check_out.isoformat(),
        "rooms": 1,
        "adults": 2,
        "children": 0,
        "contact_name": "Test Traveller",
        "contact_email": "traveller@test.local",
        "idempotency_key": key,
    }


# ---------------------------------------------------------------------------
# Throttle rate configuration
# ---------------------------------------------------------------------------

def test_contract_window_parses():
    throttle = WindowedScopedRateThrottle()
    assert throttle.parse_rate("5/15min") == (5, 900)
    assert throttle.parse_rate("30/min") == (30, 60)
    assert throttle.parse_rate("10/hour") == (10, 3600)
    assert throttle.parse_rate("3/day") == (3, 86400)
    with pytest.raises(ImproperlyConfigured):
        throttle.parse_rate("5/15parsecs")


def test_every_configured_contract_rate_parses():
    """Every dev/prod rate must parse; only the test ceiling was ever used."""
    throttle = WindowedScopedRateThrottle()
    for rates in (settings_rates()):
        assert rates
        for scope, rate in rates.items():
            num_requests, duration = throttle.parse_rate(rate)
            assert num_requests > 0 and duration > 0, (scope, rate)


def settings_rates():
    from atlas.settings import CONTRACT_THROTTLE_RATES, CONTRACT_THROTTLE_RATES_TEST

    return [CONTRACT_THROTTLE_RATES, CONTRACT_THROTTLE_RATES_TEST]


def test_scoped_requests_use_the_windowed_throttle():
    from django.conf import settings

    assert settings.REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] == [
        "apps.core.throttling.WindowedScopedRateThrottle"
    ]


def test_login_answers_200_and_then_429_under_the_contract_rate(customer):
    """The real login endpoint must not 500 with the contract rate."""
    from apps.accounts.api_views import LoginAPIView

    class ContractAuthThrottle(WindowedScopedRateThrottle):
        """The documented dev/prod rate, exercised end to end."""

        THROTTLE_RATES = {"auth": "5/15min"}

    original = LoginAPIView.throttle_classes
    LoginAPIView.throttle_classes = [ContractAuthThrottle]
    try:
        cache.clear()
        login = APIClient()
        good = login.post("/api/v1/auth/login/", {
            "email": customer.email, "password": "TestPass!2026",
        }, format="json")
        assert good.status_code == 200, good.content
        # Four different unknown emails: each records one failure, so the
        # account lock never fires and only the rate limit can answer.
        for index in range(4):
            response = login.post("/api/v1/auth/login/", {
                "email": f"unknown-{index}@test.local", "password": "nope",
            }, format="json")
            assert response.status_code == 401, response.content
        limited = login.post("/api/v1/auth/login/", {
            "email": "unknown-9@test.local", "password": "nope",
        }, format="json")
        assert limited.status_code == 429, limited.content
        assert limited.data["error"]["code"] == "RATE_LIMITED"
        assert int(limited["Retry-After"]) >= 0
    finally:
        LoginAPIView.throttle_classes = original
        cache.clear()


# ---------------------------------------------------------------------------
# Language switcher
# ---------------------------------------------------------------------------

def test_language_switcher_targets_the_chosen_language(client):
    """A stale language cookie must not make the switch a no-op.

    Each option carries its own target URL, so the switch lands on the chosen
    language even when the cookie already holds it (Django's ``set_language``
    translated the current prefixed path back to that same language).
    """
    client.cookies["django_language"] = "bn"
    page = client.get("/en/packages/")
    html = page.content.decode()
    assert 'data-url="/bn/packages/"' in html
    assert 'data-url="/en/packages/"' in html

    switched = client.post("/i18n/setlang/",
                            {"language": "bn", "next": "/bn/packages/"})
    assert switched.status_code == 302
    assert switched["Location"] == "/bn/packages/"


# ---------------------------------------------------------------------------
# Package booking form
# ---------------------------------------------------------------------------

def test_package_form_double_submit_creates_one_booking(customer, package):
    departure = package.current_version.departures.first()
    key = uuid.uuid4().hex
    web = _web(customer)
    payload = _package_payload(departure, key)

    first = web.post("/en/packages/test-package/book/", payload)
    second = web.post("/en/packages/test-package/book/", payload)

    assert first.status_code == 302, first.content
    assert second.status_code == 302, second.content
    assert first["Location"] == second["Location"]
    assert Booking.objects.filter(idempotency_key=key).count() == 1


def test_a_fresh_package_form_is_a_new_intent(customer, package):
    departure = package.current_version.departures.first()
    web = _web(customer)
    first = web.post("/en/packages/test-package/book/",
                     _package_payload(departure, uuid.uuid4().hex))
    second = web.post("/en/packages/test-package/book/",
                      _package_payload(departure, uuid.uuid4().hex))
    assert first.status_code == second.status_code == 302
    assert first["Location"] != second["Location"]


# ---------------------------------------------------------------------------
# Hotel booking form
# ---------------------------------------------------------------------------

def test_hotel_form_double_submit_creates_one_booking(customer, inventory,
                                                       stay_dates):
    key = uuid.uuid4().hex
    web = _web(customer)
    payload = _hotel_payload(inventory, stay_dates, key)

    first = web.post("/en/booking/hotel/", payload)
    second = web.post("/en/booking/hotel/", payload)

    assert first.status_code == 302, first.content
    assert second.status_code == 302, second.content
    assert first["Location"] == second["Location"]
    assert Booking.objects.filter(idempotency_key=key).count() == 1


def test_another_customers_token_is_refused_not_replayed(customer, inventory,
                                                          stay_dates):
    key = uuid.uuid4().hex
    web = _web(customer)
    payload = _hotel_payload(inventory, stay_dates, key)
    assert web.post("/en/booking/hotel/", payload).status_code == 302
    mine = Booking.objects.get(idempotency_key=key)
    assert mine.customer_id == customer.pk

    intruder = _verified_customer("intruder@test.local")
    response = _web(intruder).post("/en/booking/hotel/", payload)
    # The form is rejected as reused; it never returns or re-opens my booking.
    assert response.status_code == 302
    assert Booking.objects.filter(idempotency_key=key).count() == 1
    assert Booking.objects.get(idempotency_key=key).customer_id == customer.pk


# ---------------------------------------------------------------------------
# Payment initiation form
# ---------------------------------------------------------------------------

def test_pay_form_double_submit_creates_one_payment(customer, inventory,
                                                     stay_dates):
    check_in, check_out = stay_dates
    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in,
        check_out=check_out, rooms=1, adults=2,
        contact_name="Test", contact_email=customer.email,
    )
    key = uuid.uuid4().hex
    web = _web(customer)
    url = f"/en/booking/{booking.reference}/pay/"

    first = web.post(url, {"idempotency_key": key})
    second = web.post(url, {"idempotency_key": key})

    assert first.status_code == 302, first.content
    assert second.status_code == 302, second.content
    assert first["Location"] == second["Location"]
    assert Payment.objects.filter(booking=booking).count() == 1


# ---------------------------------------------------------------------------
# Quote request form
# ---------------------------------------------------------------------------

def _quote_payload(key: str) -> dict:
    return {
        "contact_name": "Rafi Traveller",
        "contact_email": "rafi@test.local",
        "message": "QA duplicate check.",
        "adults": 2,
        "children": 0,
        "currency": "BDT",
        "idempotency_key": key,
    }


def test_quote_request_double_submit_files_one_request(client):
    key = uuid.uuid4().hex
    payload = _quote_payload(key)
    first = client.post("/en/quotes/request/", payload)
    second = client.post("/en/quotes/request/", payload)
    assert first.status_code == 302, first.content
    assert second.status_code == 302, second.content
    assert QuoteRequest.objects.filter(idempotency_key=key).count() == 1


def test_one_customers_token_never_returns_anothers_request(customer):
    other = _verified_customer("quote-other@test.local")
    key = uuid.uuid4().hex
    mine = create_request(
        data={"contact_name": "Mine", "contact_email": customer.email},
        customer=customer, idempotency_key=key,
    )
    with pytest.raises(ValidationError):
        create_request(
            data={"contact_name": "Other", "contact_email": other.email},
            customer=other, idempotency_key=key,
        )
    assert QuoteRequest.objects.get(idempotency_key=key).pk == mine.pk


# ---------------------------------------------------------------------------
# Concurrency: one token, two in-flight submits, one business operation
# ---------------------------------------------------------------------------

@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_concurrent_package_submits_create_one_booking(customer, package):
    departure = package.current_version.departures.first()
    key = uuid.uuid4().hex
    results: list[int | str] = []

    def attempt():
        close_old_connections()
        try:
            response = _web(customer).post("/en/packages/test-package/book/",
                                            _package_payload(departure, key))
            results.append(response.status_code)
        except Exception as exc:  # noqa: BLE001 - reported by the assertion
            results.append(f"error:{exc}")
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(results) == 2, results
    assert all(code == 302 for code in results), results
    assert Booking.objects.filter(idempotency_key=key).count() == 1
