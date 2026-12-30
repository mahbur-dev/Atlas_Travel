from __future__ import annotations

from datetime import time, timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Booking, PriceSnapshot
from apps.core.enums import ProductType
from apps.experiences.models import Guide, GuideAvailability
from apps.transport.models import (
    TransportService, TransportCapacitySlot, TransportType, Route, Vehicle,
)
from apps.inventory.models import CapacityReservation

pytestmark = pytest.mark.django_db


def _transport(destination):
    from apps.agencies.models import Supplier
    supplier = Supplier.objects.create(name="S1")
    ttype = TransportType.objects.create(name="Car", mode="CAR")
    vehicle = Vehicle.objects.create(supplier=supplier, transport_type=ttype, name="Van", seat_capacity=6)
    route = Route.objects.create(name="Airport-Dhaka", origin_destination=destination, destination=destination)
    service = TransportService.objects.create(
        supplier=supplier, vehicle=vehicle, route=route, name="Airport Transfer",
        price_per_seat=Decimal("500.00"), tax_pct=Decimal("5.00"), seat_capacity=6, is_active=True,
    )
    slot = TransportCapacitySlot.objects.create(
        transport_service=service, travel_date=timezone.localdate()+timedelta(days=2),
        departure_time=time(9, 0), capacity=6, is_active=True,
    )
    return service, slot


def _guide():
    guide = Guide.objects.create(name="G1", day_rate=Decimal("2000.00"), currency="BDT", is_active=True)
    avail = GuideAvailability.objects.create(guide=guide, date=timezone.localdate()+timedelta(days=2), is_available=True)
    return guide, avail


def test_transfer_booking_success(customer, destination):
    from apps.bookings.services import create_transfer_booking
    service, slot = _transport(destination)
    booking = create_transfer_booking(
        customer=customer, transport_service=service, slot=slot, passengers=2,
        contact_name="T", contact_email="traveller@test.local",
    )
    assert booking.product_type == ProductType.TRANSFER
    assert PriceSnapshot.objects.filter(booking=booking).exists()
    assert CapacityReservation.objects.filter(booking=booking).count() == 1


def test_guide_booking_success(customer, destination):
    from apps.bookings.services import create_guide_booking
    guide, avail = _guide()
    from datetime import time as t
    booking = create_guide_booking(
        customer=customer, guide=guide, availability=avail,
        start_time=t(9, 0), end_time=t(11, 0),
        contact_name="T", contact_email="traveller@test.local",
    )
    assert booking.product_type == ProductType.GUIDE
    assert PriceSnapshot.objects.filter(booking=booking).exists()
    assert CapacityReservation.objects.filter(booking=booking).count() == 1


def test_transfer_overbooking(customer, destination):
    from apps.bookings.services import create_transfer_booking
    from apps.core.exceptions import InsufficientInventory
    service, slot = _transport(destination)
    create_transfer_booking(customer=customer, transport_service=service, slot=slot, passengers=6,
                           contact_name="T", contact_email="traveller@test.local")
    with pytest.raises(InsufficientInventory):
        create_transfer_booking(customer=customer, transport_service=service, slot=slot, passengers=1,
                               contact_name="T", contact_email="traveller@test.local")


def test_guide_double_booking(customer, destination):
    from apps.bookings.services import create_guide_booking
    from apps.core.exceptions import InsufficientInventory
    guide, avail = _guide()
    from datetime import time as t
    create_guide_booking(customer=customer, guide=guide, availability=avail,
                        start_time=t(9, 0), end_time=t(11, 0),
                        contact_name="T", contact_email="traveller@test.local")
    with pytest.raises(InsufficientInventory):
        create_guide_booking(customer=customer, guide=guide, availability=avail,
                            start_time=t(10, 0), end_time=t(12, 0),
                            contact_name="T", contact_email="traveller@test.local")


def test_transfer_invalid_slot(customer, destination):
    from apps.bookings.services import create_transfer_booking
    from django.core.exceptions import ValidationError
    service, slot = _transport(destination)
    slot.is_active = False
    slot.save()
    with pytest.raises(ValidationError):
        create_transfer_booking(customer=customer, transport_service=service, slot=slot, passengers=1,
                               contact_name="T", contact_email="traveller@test.local")


def test_api_transfer_list(client, destination):
    _transport(destination)
    resp = client.get("/api/v1/transfers/")
    assert resp.status_code == 200


def test_customer_permission_transfer(client, customer, destination):
    service, slot = _transport(destination)
    from apps.bookings.services import create_transfer_booking
    booking = create_transfer_booking(customer=customer, transport_service=service, slot=slot, passengers=1,
                                     contact_name="T", contact_email="traveller@test.local")
    c = Client()
    resp = c.get(reverse("bookings:detail", args=[booking.reference]))
    assert resp.status_code in (302, 403, 404)

def test_guide_overlap_rejection(customer, destination):
    from apps.bookings.services import create_guide_booking
    from apps.core.exceptions import InsufficientInventory
    from datetime import time as t
    guide, avail = _guide()
    create_guide_booking(
        customer=customer, guide=guide, availability=avail,
        start_time=t(9, 0), end_time=t(11, 0),
        contact_name="T", contact_email="traveller@test.local",
    )
    with pytest.raises(InsufficientInventory):
        create_guide_booking(
            customer=customer, guide=guide, availability=avail,
            start_time=t(10, 0), end_time=t(12, 0),
            contact_name="T", contact_email="traveller@test.local",
        )


def test_transfer_idempotent_retry(customer, destination):
    from apps.bookings.services import create_transfer_booking
    service, slot = _transport(destination)
    key = "idem-transfer-1"
    b1 = create_transfer_booking(
        customer=customer, transport_service=service, slot=slot, passengers=1,
        contact_name="T", contact_email="traveller@test.local", idempotency_key=key,
    )
    b2 = create_transfer_booking(
        customer=customer, transport_service=service, slot=slot, passengers=1,
        contact_name="T", contact_email="traveller@test.local", idempotency_key=key,
    )
    assert b1.reference == b2.reference


def test_transfer_capacity_exhaustion_no_partial(customer, destination):
    from apps.bookings.services import create_transfer_booking
    from apps.core.exceptions import InsufficientInventory
    service, slot = _transport(destination)
    create_transfer_booking(
        customer=customer, transport_service=service, slot=slot, passengers=6,
        contact_name="T", contact_email="traveller@test.local",
    )
    before = Booking.objects.count()
    with pytest.raises(InsufficientInventory):
        create_transfer_booking(
            customer=customer, transport_service=service, slot=slot, passengers=1,
            contact_name="T", contact_email="traveller@test.local",
        )
    assert Booking.objects.count() == before
