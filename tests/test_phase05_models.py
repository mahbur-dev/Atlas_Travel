"""Phase 0.5 shared booking reference models, guards and transitions."""
from __future__ import annotations

from datetime import time, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.agencies.models import Supplier
from apps.bookings.models import Booking, PriceSnapshot
from apps.bookings.transitions import (
    NEW_PRODUCT_COMPLETION_TYPES,
    allowed_next_statuses,
    validate_transition,
)
from apps.core.enums import (
    BookingStatus,
    ProductType,
    ReservationSource,
    ReservationStatus,
)
from apps.core.exceptions import InvalidTransition
from apps.experiences.models import (
    Activity,
    ActivityAvailabilitySlot,
    ActivityProductKind,
    ActivitySellingMode,
    ExperienceSession,
    Guide,
    GuideAvailability,
)
from apps.inventory.models import CapacityReservation
from apps.inventory.services import create_checkout_hold, promote_checkout_hold
from apps.pricing.models import PriceBook, PriceBookRule
from apps.quotes.models import Quote, QuoteRequest
from apps.transport.models import Route, TransportCapacitySlot, TransportService

pytestmark = pytest.mark.django_db

NEW_TYPES = (
    ProductType.ACTIVITY,
    ProductType.EXPERIENCE,
    ProductType.TRANSFER,
    ProductType.GUIDE,
    ProductType.EXCURSION,
)


def _activity(destination, *, name="Snorkeling", kind=ActivityProductKind.ACTIVITY):
    return Activity.objects.create(
        name=name, destination=destination, product_kind=kind,
        selling_mode=ActivitySellingMode.DIRECT,
        price_per_person=Decimal("1000.00"), cost_per_person=Decimal("500.00"),
    )


def _guide():
    return Guide.objects.create(
        name="Test Guide", day_rate=Decimal("3000.00"),
        half_day_rate=Decimal("1800.00"), currency="BDT",
    )


def _transport(destination):
    supplier = Supplier.objects.create(
        name="Test Transport", code="TST-TRN", supplier_type="TRANSPORT",
        destination=destination,
    )
    route = Route.objects.create(name="Airport to hotel")
    return TransportService.objects.create(
        supplier=supplier, route=route, name="Airport transfer",
        price_per_seat=Decimal("500.00"), currency="BDT", seat_capacity=10,
    )


def _slot(activity, **overrides):
    today = timezone.localdate()
    values = dict(
        activity=activity, slot_date=today + timedelta(days=3),
        start_time=time(8, 0), end_time=time(10, 0), capacity=5,
    )
    values.update(overrides)
    return ActivityAvailabilitySlot.objects.create(**values)


def _session(activity, guide=None, **overrides):
    today = timezone.localdate()
    values = dict(
        activity=activity, guide=guide, session_date=today + timedelta(days=3),
        start_time=time(10, 0), end_time=time(12, 0), capacity=5,
    )
    values.update(overrides)
    return ExperienceSession.objects.create(**values)


def _transport_slot(service, **overrides):
    today = timezone.localdate()
    values = dict(
        transport_service=service, travel_date=today + timedelta(days=3),
        departure_time=time(9, 0), capacity=5,
    )
    values.update(overrides)
    return TransportCapacitySlot.objects.create(**values)


def _booking(customer, **overrides):
    today = timezone.localdate() + timedelta(days=3)
    values = dict(
        product_type=ProductType.ACTIVITY,
        status=BookingStatus.PENDING_PAYMENT,
        customer=customer, contact_name="Test Traveller",
        contact_email="traveller@test.local", adults=2, children=1,
        departure_date=today, return_date=today,
        subtotal_amount=Decimal("1000.00"), total_amount=Decimal("1000.00"),
    )
    values.update(overrides)
    return Booking.objects.create(**values)


def _promoted_hold(booking):
    hold = create_checkout_hold()
    promote_checkout_hold(hold, booking)
    return hold


def test_new_enum_values_are_exposed():
    for value in NEW_TYPES:
        assert value in ProductType.values
        assert value in ReservationSource.values


def test_activity_and_tax_defaults():
    assert Activity._meta.get_field("product_kind").default == ActivityProductKind.ACTIVITY
    assert Activity._meta.get_field("selling_mode").default == ActivitySellingMode.DIRECT
    assert Activity._meta.get_field("tax_pct").default == Decimal("0.00")
    assert Guide._meta.get_field("tax_pct").default == Decimal("0.00")
    assert TransportService._meta.get_field("tax_pct").default == Decimal("0.00")


def test_booking_properties_for_new_types(customer, destination):
    activity = _activity(destination)
    guide = _guide()
    cases = {
        ProductType.ACTIVITY: {"activity": activity},
        ProductType.GUIDE: {"guide": guide},
    }
    activity_booking = _booking(customer, product_type=ProductType.ACTIVITY,
                                activity=activity)
    excursion_booking = _booking(customer, product_type=ProductType.EXCURSION,
                                 activity=_activity(destination, name="Excursion",
                                                    kind=ActivityProductKind.EXCURSION))
    guide_booking = _booking(customer, product_type=ProductType.GUIDE, guide=guide)
    assert activity_booking.is_activity and not activity_booking.is_excursion
    assert excursion_booking.is_excursion and not excursion_booking.is_activity
    assert guide_booking.is_guide
    assert not guide_booking.is_package and not guide_booking.is_hotel
    assert cases


def test_activity_slot_constraints(destination):
    activity = _activity(destination)
    slot = _slot(activity)
    assert slot.pk
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _slot(activity)
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _slot(activity, slot_date=slot.slot_date + timedelta(days=1),
                  start_time=time(10, 0), end_time=time(10, 0))


def test_experience_session_constraints(destination):
    activity = _activity(destination)
    guide = _guide()
    session = _session(activity, guide=guide)
    assert session.pk and session.guide_id == guide.pk
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _session(activity, guide=guide)
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _session(activity, session_date=session.session_date + timedelta(days=1),
                     start_time=time(12, 0), end_time=time(11, 0))


def test_transport_capacity_slot_unique(destination):
    service = _transport(destination)
    slot = _transport_slot(service)
    assert slot.pk
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _transport_slot(service)


def test_pricebook_rule_allows_zero_or_one_product_fk(destination, price_book):
    activity = _activity(destination)
    guide = _guide()
    transport = _transport(destination)
    global_rule = PriceBookRule.objects.create(price_book=price_book, kind="BASE")
    activity_rule = PriceBookRule.objects.create(
        price_book=price_book, kind="BASE", activity=activity
    )
    guide_rule = PriceBookRule.objects.create(price_book=price_book, kind="BASE", guide=guide)
    transfer_rule = PriceBookRule.objects.create(
        price_book=price_book, kind="BASE", transport_service=transport
    )
    assert global_rule.pk and activity_rule.pk and guide_rule.pk and transfer_rule.pk
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            PriceBookRule.objects.create(
                price_book=price_book, kind="BASE", activity=activity, guide=guide
            )


def test_valid_booking_per_new_product_type(customer, destination):
    today = timezone.localdate() + timedelta(days=3)
    activity = _activity(destination)
    excursion_activity = _activity(
        destination, name="City walk", kind=ActivityProductKind.EXCURSION
    )
    guide = _guide()
    session = _session(activity, guide=guide)
    transport = _transport(destination)
    rows = [
        _booking(customer, product_type=ProductType.ACTIVITY, activity=activity),
        _booking(customer, product_type=ProductType.EXCURSION, activity=excursion_activity),
        _booking(customer, product_type=ProductType.EXPERIENCE,
                 experience_session=session, quantity=1),
        _booking(customer, product_type=ProductType.TRANSFER,
                 transport_service=transport, quantity=3),
        _booking(customer, product_type=ProductType.GUIDE, guide=guide,
                 departure_date=today, return_date=today + timedelta(days=1), quantity=2),
    ]
    assert {row.product_type for row in rows} == set(NEW_TYPES)
    assert all(row.quantity >= 1 for row in rows)


def test_db_booking_reference_constraint_blocks_wrong_fk(customer, destination, hotel):
    activity = _activity(destination)
    guide = _guide()
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _booking(customer, product_type=ProductType.ACTIVITY, guide=guide)
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _booking(customer, product_type=ProductType.EXPERIENCE, quantity=1)
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _booking(customer, product_type=ProductType.ACTIVITY, activity=activity, quantity=0)
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _booking(
                customer, product_type=ProductType.HOTEL, hotel=hotel, quantity=2,
                check_in=timezone.localdate() + timedelta(days=3),
                check_out=timezone.localdate() + timedelta(days=5),
            )
    # A legacy PACKAGE/HOTEL booking may not carry a new product FK either.
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            _booking(customer, product_type=ProductType.HOTEL, activity=activity,
                     hotel=None, check_in=None, check_out=None)


def test_booking_clean_rejects_product_kind_and_quantity_errors(customer, destination):
    activity = _activity(destination)
    excursion = _activity(destination, name="Walk", kind=ActivityProductKind.EXCURSION)
    bad_kind = _booking(customer, product_type=ProductType.EXCURSION, activity=activity)
    with pytest.raises(ValidationError):
        bad_kind.clean()
    good_kind = _booking(customer, product_type=ProductType.EXCURSION, activity=excursion)
    good_kind.clean()
    bad_quantity = _booking(customer, product_type=ProductType.ACTIVITY,
                            activity=activity, quantity=2)
    with pytest.raises(ValidationError):
        bad_quantity.clean()
    transport = _transport(destination)
    too_few = _booking(customer, product_type=ProductType.TRANSFER,
                       transport_service=transport, quantity=1)
    with pytest.raises(ValidationError):
        too_few.clean()


def test_existing_legacy_booking_still_valid_with_quantity_one(customer, hotel):
    booking = _booking(
        customer, product_type=ProductType.HOTEL, hotel=hotel,
        check_in=timezone.localdate() + timedelta(days=3),
        check_out=timezone.localdate() + timedelta(days=5),
        quantity=1,
    )
    assert booking.quantity == 1
    assert booking.is_hotel
    booking.clean()


def test_booking_clean_enforces_legacy_quantity(customer, hotel, package):
    check_in = timezone.localdate() + timedelta(days=3)
    check_out = check_in + timedelta(days=2)
    hotel_booking = _booking(
        customer, product_type=ProductType.HOTEL, hotel=hotel,
        check_in=check_in, check_out=check_out, quantity=1,
    )
    hotel_booking.clean()
    hotel_booking.quantity = 2
    with pytest.raises(ValidationError):
        hotel_booking.clean()

    version = package.versions.get(version_number=1)
    package_booking = _booking(
        customer, product_type=ProductType.PACKAGE,
        package_version=version, quantity=1,
    )
    package_booking.clean()
    package_booking.quantity = 2
    with pytest.raises(ValidationError):
        package_booking.clean()

    request = QuoteRequest.objects.create(
        customer=customer, contact_name="Test Traveller",
        contact_email="traveller@test.local", adults=1,
    )
    quote = Quote.objects.create(
        request=request, valid_until=timezone.localdate() + timedelta(days=7),
        total_amount=Decimal("1000.00"),
    )
    custom_booking = _booking(
        customer, product_type=ProductType.PACKAGE, is_custom=True, quote=quote,
        package_version=None, quantity=1,
    )
    custom_booking.clean()
    custom_booking.quantity = 2
    with pytest.raises(ValidationError):
        custom_booking.clean()


def test_price_snapshot_new_fks_and_immutability(customer, destination):
    activity = _activity(destination)
    session = _session(activity)
    transport = _transport(destination)
    guide = _guide()
    booking = _booking(customer, product_type=ProductType.ACTIVITY, activity=activity)
    snapshot = PriceSnapshot.objects.create(
        booking=booking, product_type=ProductType.ACTIVITY, activity=activity,
        currency="BDT", base_amount=Decimal("1000.00"), total_amount=Decimal("1000.00"),
        price_components=[{"kind": "ACTIVITY"}],
    )
    assert snapshot.activity_id == activity.pk
    assert session.pk and transport.pk and guide.pk
    with pytest.raises(ValueError):
        snapshot.save()


def test_capacity_reservation_guard_and_valid_targets(customer, destination):
    activity = _activity(destination)
    slot = _slot(activity)
    booking = _booking(customer, product_type=ProductType.ACTIVITY, activity=activity)
    hold = _promoted_hold(booking)
    reservation = CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.ACTIVITY,
        quantity=2, activity_slot=slot,
    )
    assert reservation.status == ReservationStatus.ACTIVE
    assert reservation.active_marker == 1

    other_booking = _booking(customer, product_type=ProductType.ACTIVITY, activity=activity)
    with pytest.raises(ValidationError):
        CapacityReservation.objects.create(
            hold=hold, booking=other_booking, product_type=ProductType.ACTIVITY,
            activity_slot=slot,
        )
    # An unpromoted hold has no booking yet and must be refused.
    unpromoted = create_checkout_hold()
    with pytest.raises(ValidationError):
        CapacityReservation.objects.create(
            hold=unpromoted, booking=booking, product_type=ProductType.ACTIVITY,
            activity_slot=slot,
        )
    with pytest.raises(ValidationError):
        CapacityReservation.objects.bulk_create([
            CapacityReservation(
                hold=hold, booking=other_booking, product_type=ProductType.ACTIVITY,
                activity_slot=slot,
            )
        ])
    with pytest.raises(ValidationError):
        CapacityReservation.objects.filter(pk=reservation.pk).update(quantity=3)
    with pytest.raises(ValidationError):
        CapacityReservation.objects.filter(pk=reservation.pk).delete()


def test_capacity_reservation_marker_and_unique_rules(customer, destination):
    activity = _activity(destination)
    slot = _slot(activity)
    booking = _booking(customer, product_type=ProductType.ACTIVITY, activity=activity)
    hold = _promoted_hold(booking)
    first = CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.ACTIVITY,
        activity_slot=slot,
    )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            CapacityReservation.objects.create(
                hold=hold, booking=booking, product_type=ProductType.ACTIVITY,
                activity_slot=slot,
            )
    first.status = ReservationStatus.RELEASED
    first.active_marker = 1
    with pytest.raises(ValidationError):
        first.save()
    first.release()
    second = CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.ACTIVITY,
        activity_slot=slot,
    )
    second.release()
    third = CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.ACTIVITY,
        activity_slot=slot,
    )
    assert third.pk
    assert CapacityReservation.objects.filter(
        booking=booking, activity_slot=slot,
        status=ReservationStatus.RELEASED, active_marker__isnull=True,
    ).count() == 2


def test_capacity_reservation_released_row_cannot_be_revived_or_reassigned(
    customer, destination
):
    activity = _activity(destination)
    slot = _slot(activity)
    other_slot = _slot(activity, slot_date=timezone.localdate() + timedelta(days=4))
    booking = _booking(customer, product_type=ProductType.ACTIVITY, activity=activity)
    other_booking = _booking(
        customer, product_type=ProductType.ACTIVITY, activity=activity
    )
    hold = _promoted_hold(booking)
    other_hold = _promoted_hold(other_booking)
    reservation = CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.ACTIVITY,
        quantity=2, activity_slot=slot,
    )
    reservation.release()
    assert reservation.status == ReservationStatus.RELEASED

    # A released row cannot be revived as ACTIVE or CONSUMED.
    reservation.status = ReservationStatus.ACTIVE
    reservation.active_marker = 1
    with pytest.raises(ValidationError):
        reservation.save()
    reservation.refresh_from_db()
    assert reservation.status == ReservationStatus.RELEASED
    assert reservation.active_marker is None

    reservation.status = ReservationStatus.CONSUMED
    reservation.active_marker = 1
    with pytest.raises(ValidationError):
        reservation.save()
    reservation.refresh_from_db()
    assert reservation.status == ReservationStatus.RELEASED
    assert reservation.active_marker is None

    # A released row cannot be reassigned to another booking, hold or target.
    reservation.hold = other_hold
    reservation.booking = other_booking
    reservation.activity_slot = other_slot
    reservation.quantity = 3
    with pytest.raises(ValidationError):
        reservation.save()
    reservation.refresh_from_db()
    assert reservation.hold_id == hold.pk
    assert reservation.booking_id == booking.pk
    assert reservation.activity_slot_id == slot.pk
    assert reservation.quantity == 2

    # Ownership fields are also immutable while the row is still active.
    active = CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.ACTIVITY,
        activity_slot=other_slot,
    )
    active.quantity = 3
    with pytest.raises(ValidationError):
        active.save()
    active.refresh_from_db()
    assert active.quantity == 1
    with pytest.raises(ValidationError):
        CapacityReservation.objects.filter(pk=active.pk).update(quantity=3)
    with pytest.raises(ValidationError):
        CapacityReservation.objects.filter(pk=active.pk).bulk_update([active], ["quantity"])
    with pytest.raises(ValidationError):
        CapacityReservation.objects.bulk_create([active], update_conflicts=True)

    # The legitimate ACTIVE -> CONSUMED -> RELEASED lifecycle still works.
    active.consume()
    assert active.status == ReservationStatus.CONSUMED
    active.release()
    active.refresh_from_db()
    assert active.status == ReservationStatus.RELEASED
    assert active.active_marker is None


def test_capacity_reservation_target_mismatch_and_guide_time_range(customer, destination):
    activity = _activity(destination)
    slot = _slot(activity)
    guide = _guide()
    availability = GuideAvailability.objects.create(
        guide=guide, date=timezone.localdate() + timedelta(days=3)
    )
    booking = _booking(customer, product_type=ProductType.ACTIVITY, activity=activity)
    hold = _promoted_hold(booking)
    with pytest.raises(ValidationError):
        CapacityReservation.objects.create(
            hold=hold, booking=booking, product_type=ProductType.EXPERIENCE,
            activity_slot=slot,
        )
    guide_booking = _booking(customer, product_type=ProductType.GUIDE, guide=guide)
    guide_hold = _promoted_hold(guide_booking)
    with pytest.raises(ValidationError):
        CapacityReservation.objects.create(
            hold=guide_hold, booking=guide_booking, product_type=ProductType.GUIDE,
            guide_availability=availability, start_time=time(10, 0), end_time=time(9, 0),
        )
    valid = CapacityReservation.objects.create(
        hold=guide_hold, booking=guide_booking, product_type=ProductType.GUIDE,
        guide_availability=availability, start_time=time(9, 0), end_time=time(12, 0),
    )
    assert valid.pk


def test_completion_transition_is_new_product_only(customer, destination):
    assert NEW_PRODUCT_COMPLETION_TYPES == frozenset(NEW_TYPES)
    today = timezone.localdate()
    for product_type in NEW_TYPES:
        booking = Booking(
            product_type=product_type, status=BookingStatus.CONFIRMED,
            departure_date=today - timedelta(days=1), return_date=today,
        )
        validate_transition(booking, BookingStatus.COMPLETED)
        future = Booking(
            product_type=product_type, status=BookingStatus.CONFIRMED,
            departure_date=today, return_date=today + timedelta(days=1),
        )
        with pytest.raises(InvalidTransition):
            validate_transition(future, BookingStatus.COMPLETED)
    for product_type in (ProductType.PACKAGE, ProductType.HOTEL):
        booking = Booking(
            product_type=product_type, status=BookingStatus.CONFIRMED,
            departure_date=today - timedelta(days=1), return_date=today,
        )
        with pytest.raises(InvalidTransition):
            validate_transition(booking, BookingStatus.COMPLETED)


def test_allowed_next_statuses_includes_completion_for_new_type(customer, destination):
    today = timezone.localdate()
    activity = _activity(destination)
    booking = _booking(
        customer, product_type=ProductType.ACTIVITY, activity=activity,
        status=BookingStatus.CONFIRMED, departure_date=today - timedelta(days=1),
        return_date=today,
    )
    assert BookingStatus.COMPLETED in allowed_next_statuses(booking)
