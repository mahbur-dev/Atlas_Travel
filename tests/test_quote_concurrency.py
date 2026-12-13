"""Audit finding C — one atomic acceptance, one booking, no duplicates."""
from __future__ import annotations

import threading
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import IntegrityError, close_old_connections, connection, transaction
from django.utils import timezone

from apps.bookings.models import Booking, CustomPackageSnapshot, PriceSnapshot
from apps.bookings.services import create_quote_booking
from apps.core.enums import QuoteStatus
from apps.inventory.models import InventoryHold
from apps.quotes.models import QuoteRequest
from apps.quotes.services import (
    QuoteAlreadyAccepted,
    accept_and_convert_quote,
    accept_quote,
    create_quote,
)

pytestmark = pytest.mark.django_db


def _quote(customer, destination):
    request = QuoteRequest.objects.create(
        customer=customer, contact_name="Test", contact_email="traveller@test.local",
        destination=destination, adults=2, children=1, currency="BDT",
        travel_date=timezone.localdate() + timedelta(days=45),
    )
    return create_quote(
        request=request, actor=customer,
        items=[{"description": "Beach house, 4 nights", "quantity": 1,
                "unit_price": Decimal("64000.00")}],
        itinerary={"days": [{"day": 1, "title": "Arrival"}]},
    )


def _convert(quote, customer):
    return accept_and_convert_quote(
        quote, customer=customer, contact_name="Test",
        contact_email="traveller@test.local", actor=customer,
    )


def test_acceptance_and_conversion_are_one_operation(customer, destination):
    quote = _quote(customer, destination)
    booking, created = _convert(quote, customer)
    assert created is True
    assert booking.quote_id == quote.pk
    quote.refresh_from_db()
    assert quote.status == QuoteStatus.CONVERTED
    assert booking.custom_snapshot.pricing_snapshot["total"] == str(quote.total_amount)


def test_repeat_acceptance_is_idempotent(customer, destination):
    quote = _quote(customer, destination)
    first, created = _convert(quote, customer)
    second, created_again = _convert(quote, customer)
    assert created is True and created_again is False
    assert first.pk == second.pk
    assert Booking.objects.filter(quote=quote).count() == 1
    assert PriceSnapshot.objects.filter(booking=first).count() == 1
    assert CustomPackageSnapshot.objects.filter(booking=first).count() == 1
    assert InventoryHold.objects.filter(booking=first).count() == 1


def test_database_rejects_a_second_booking_for_the_same_quote(customer, destination):
    quote = _quote(customer, destination)
    booking, _ = _convert(quote, customer)
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Booking.objects.create(
                product_type="PACKAGE", booking_type="QUOTE", quote=quote, is_custom=True,
                contact_name="Dup", contact_email="dup@example.com", adults=1,
                subtotal_amount=Decimal("10.00"), total_amount=Decimal("10.00"),
            )


def test_accepting_twice_through_the_state_service_is_reported(customer, destination):
    quote = _quote(customer, destination)
    accept_quote(quote, actor=customer)
    with pytest.raises(QuoteAlreadyAccepted):
        accept_quote(quote, actor=customer)


def test_expired_quote_cannot_be_converted(customer, destination):
    quote = _quote(customer, destination)
    quote.valid_until = timezone.localdate() - timedelta(days=1)
    quote.save(update_fields=["valid_until", "updated_at"])
    with pytest.raises(Exception):
        _convert(quote, customer)
    assert not Booking.objects.filter(quote=quote).exists()
    quote.refresh_from_db()
    assert quote.status == QuoteStatus.PROPOSED


def test_failed_conversion_rolls_back_everything(customer, destination, monkeypatch):
    quote = _quote(customer, destination)

    def boom(*args, **kwargs):
        raise RuntimeError("inventory service down")

    monkeypatch.setattr("apps.bookings.services.hold_for_booking", boom)
    with pytest.raises(RuntimeError):
        _convert(quote, customer)

    quote.refresh_from_db()
    assert quote.status == QuoteStatus.PROPOSED
    assert quote.accepted_at is None
    assert not Booking.objects.filter(quote=quote).exists()
    assert not InventoryHold.objects.filter(booking__quote=quote).exists()
    assert not PriceSnapshot.objects.filter(booking__quote=quote).exists()


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_two_threads_accepting_the_same_quote_create_one_booking(customer, destination):
    quote = _quote(customer, destination)
    results: list[tuple[str, bool | None]] = []

    def attempt():
        close_old_connections()
        try:
            booking, created = _convert(quote, customer)
            results.append((booking.reference, created))
        except QuoteAlreadyAccepted:
            results.append(("already", None))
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
    assert sum(1 for _, created in results if created is True) == 1, results
    assert all(not str(ref).startswith("error:") for ref, _ in results), results

    bookings = Booking.objects.filter(quote=quote)
    assert bookings.count() == 1
    assert PriceSnapshot.objects.filter(booking=bookings.first()).count() == 1
    assert CustomPackageSnapshot.objects.filter(booking=bookings.first()).count() == 1
    assert InventoryHold.objects.filter(booking=bookings.first()).count() == 1
    quote.refresh_from_db()
    assert quote.status == QuoteStatus.CONVERTED


def test_create_quote_booking_still_works_after_explicit_accept(customer, destination):
    quote = _quote(customer, destination)
    accept_quote(quote, actor=customer)
    booking = create_quote_booking(
        quote=quote, customer=customer, contact_name="Test",
        contact_email="traveller@test.local",
    )
    assert booking.quote_id == quote.pk
    assert create_quote_booking(
        quote=quote, customer=customer, contact_name="Test",
        contact_email="traveller@test.local",
    ).pk == booking.pk
