"""Booking services: create, confirm, cancel — for packages and hotel stays.

Both product types share the same aggregate, the same inventory reservation
service and the same hold lifecycle (ADR-023, ADR-025, ADR-030).
"""
from __future__ import annotations

import uuid
from datetime import date, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.enums import (
    BookingStatus,
    BookingType,
    PaymentStatus,
    ProductType,
    ReservationSource,
)
from apps.core.exceptions import DepartureOnRequest, InsufficientInventory
from apps.core.money import margin_pct, money
from apps.core.services import record_audit
from apps.hotels.models import MealPlan, RoomType
from apps.hotels.services import nights_between, rooms_required, stay_price_breakdown
from apps.inventory.services import (
    consume_hold,
    create_checkout_hold,
    hold_for_booking,
    promote_checkout_hold,
    release_hold,
    reserve_rooms,
)

from .models import (
    Booking,
    BookingRoom,
    BookingTraveler,
    CancellationRequest,
    CancellationStatus,
    PriceSnapshot,
    TravelerType,
)


def _insert_booking(**fields) -> Booking:
    """Insert the booking row inside its own savepoint.

    A concurrent double submit of one form token loses only its own insert, so
    the surrounding transaction survives and the caller can replay the winner's
    booking instead of answering 500.
    """
    with transaction.atomic():
        return Booking.objects.create(**fields)


def _existing_owned_booking(idempotency_key: str, customer) -> Booking | None:
    """Return this customer's booking for the form token, if it exists.

    The lookup is scoped to the customer, so a token from another account can
    never return that account's booking. A token already used by a *different*
    account is refused loudly instead of surfacing a unique-index error as 500.
    """
    existing = Booking.objects.filter(
        idempotency_key=idempotency_key, customer=customer
    ).first()
    if existing:
        return existing
    if Booking.objects.filter(idempotency_key=idempotency_key).exists():
        raise ValidationError(
            "This form was already used. Reload the page and try again."
        )
    return None


def _outbox(event_type: str, payload: dict) -> None:
    from apps.core.models import OutboxEvent

    OutboxEvent.objects.create(event_type=event_type, payload=payload)


def _attach_travelers(booking: Booking, travelers: list[dict] | None) -> None:
    for index, traveler in enumerate(travelers or []):
        BookingTraveler.objects.create(
            booking=booking,
            traveler_type=traveler.get("traveler_type", TravelerType.ADULT),
            first_name=traveler.get("first_name", ""),
            last_name=traveler.get("last_name", ""),
            date_of_birth=traveler.get("date_of_birth"),
            nationality=traveler.get("nationality", ""),
            passport_number=traveler.get("passport_number", ""),
            is_lead=index == 0,
        )


def _apply_coupon(booking: Booking, code: str) -> Decimal:
    from apps.pricing.models import Coupon

    if not code:
        return Decimal("0.00")
    coupon = Coupon.objects.filter(code__iexact=code.strip(), is_active=True).first()
    if coupon is None or not coupon.is_redeemable():
        raise ValidationError("This coupon is not valid.")
    discount = coupon.discount_for(booking.subtotal_amount)
    if discount <= 0:
        raise ValidationError("This coupon does not apply to this booking.")
    booking.coupon = coupon
    booking.coupon_code = coupon.code
    booking.discount_amount = discount
    booking.total_amount = money(
        booking.subtotal_amount - discount + booking.tax_amount + booking.service_fee_amount
    )
    booking.save(update_fields=["coupon", "coupon_code", "discount_amount", "total_amount",
                                "updated_at"])
    return discount


@transaction.atomic
def create_hotel_booking(
    *,
    customer,
    room_type: RoomType,
    check_in: date,
    check_out: date,
    rooms: int,
    adults: int,
    children: int = 0,
    meal_plan: MealPlan | None = None,
    contact_name: str,
    contact_email: str,
    contact_phone: str = "",
    agency=None,
    booking_type: str = BookingType.INSTANT,
    coupon_code: str = "",
    special_requests: str = "",
    idempotency_key: str | None = None,
    travelers: list[dict] | None = None,
    actor=None,
) -> Booking:
    """Standalone hotel booking: price → hold → reserve → pending payment."""
    if check_out <= check_in:
        raise ValidationError("Check-out must be after check-in.")
    if idempotency_key:
        existing = _existing_owned_booking(idempotency_key, customer)
        if existing:
            return existing

    from apps.accounts.services import assert_email_verified

    assert_email_verified(customer)

    price = stay_price_breakdown(
        room_type, check_in, check_out, rooms=rooms, adults=adults, children=children,
        meal_plan=meal_plan,
    )

    if agency is not None:
        # The agency row lock is taken before the booking row is inserted:
        # the foreign key insert would otherwise take a shared lock and a
        # later upgrade would deadlock two concurrent bookings.
        from apps.agencies.services import lock_agency_credit

        lock_agency_credit(agency)
    hold = create_checkout_hold()
    # A concurrent double submit of one form token can hit the unique index;
    # roll back to this savepoint and replay the winner's booking instead of
    # answering 500.
    try:
        booking = _insert_booking(
        product_type=ProductType.HOTEL,
        booking_type=booking_type,
        status=BookingStatus.PENDING_PAYMENT,
        payment_status=PaymentStatus.PENDING,
        customer=customer,
        agency=agency,
        created_by=actor or customer,
        hotel=room_type.hotel,
        contact_name=contact_name,
        contact_email=contact_email,
        contact_phone=contact_phone,
        adults=adults,
        children=children,
        rooms_total=rooms,
        check_in=check_in,
        check_out=check_out,
        departure_date=check_in,
        return_date=check_out,
        currency=price["currency"],
        subtotal_amount=price["room_subtotal"] + price["meal_amount"]
        + price["extra_bed_amount"],
        tax_amount=price["tax_amount"],
        service_fee_amount=price["service_fee"],
        total_amount=price["total_amount"],
        special_requests=special_requests,
        idempotency_key=idempotency_key or uuid.uuid4().hex,
        expires_at=hold.expires_at,
        )
    except IntegrityError:
        existing = _existing_owned_booking(idempotency_key, customer) \
            if idempotency_key else None
        if existing is None:
            raise
        release_hold(hold)
        return existing

    booking_room = BookingRoom.objects.create(
        booking=booking,
        hotel=room_type.hotel,
        room_type=room_type,
        rooms=rooms,
        check_in=check_in,
        check_out=check_out,
        adults=adults,
        children=children,
        meal_plan=meal_plan,
        nightly_rate=price["nightly"][0]["rate"] if price["nightly"] else Decimal("0.00"),
        line_total=price["room_subtotal"],
        rate_snapshot={"nightly": [
            {"date": row["date"].isoformat(), "rate": str(row["rate"])}
            for row in price["nightly"]
        ]},
    )

    if coupon_code:
        # A coupon changes the payable total, so it must be applied before
        # credit is authorised and before inventory is reserved: the ledger
        # debit and the hold are based on the final, discounted amount.
        # A failed coupon raises here and rolls the booking and the
        # checkout hold back with the surrounding transaction.
        _apply_coupon(booking, coupon_code)

    # Agency credit is authorised before the inventory hold is reserved,
    # under the agency row lock, so an over-limit booking leaves nothing
    # held. A customer-paid or prepaid agency booking posts no entry.
    # This is the final total, after the coupon above.
    from apps.agencies.services import authorise_booking_credit

    authorise_booking_credit(booking, actor=actor or customer)
    reserve_rooms(hold, booking_room, source=ReservationSource.HOTEL)

    PriceSnapshot.objects.create(
        booking=booking,
        product_type=ProductType.HOTEL,
        hotel=room_type.hotel,
        currency=price["currency"],
        base_amount=money(booking.subtotal_amount),
        discount_amount=booking.discount_amount,
        tax_amount=booking.tax_amount,
        service_fee_amount=booking.service_fee_amount,
        total_amount=booking.total_amount,
        cost_total_amount=Decimal("0.00"),
        cost_breakdown={"note": "Supplier cost not recorded for standalone hotel stays."},
        margin_amount=booking.total_amount,
        margin_pct=margin_pct(booking.total_amount, Decimal("0.00")),
        price_components=[
            {"date": row["date"].isoformat(), "rate": str(row["rate"]),
             "rooms": row["rooms"], "amount": str(row["amount"])}
            for row in price["nightly"]
        ],
        price_book_name="",
    )

    hold = promote_checkout_hold(hold, booking)
    booking.expires_at = hold.expires_at
    booking.save(update_fields=["expires_at", "updated_at"])

    _attach_travelers(booking, travelers)
    record_audit(actor=actor or customer, action="booking.created", entity=booking,
                 summary=f"Hotel booking {booking.reference} created")
    _outbox("booking.created", {"booking": booking.reference})
    return booking


@transaction.atomic
def create_package_booking(
    *,
    customer,
    version,
    departure,
    parties: int,
    adults: int,
    children: int,
    contact_name: str,
    contact_email: str,
    contact_phone: str = "",
    agency=None,
    booking_type: str = BookingType.INSTANT,
    coupon_code: str = "",
    special_requests: str = "",
    idempotency_key: str | None = None,
    travelers: list[dict] | None = None,
    actor=None,
) -> Booking:
    """Instant package booking: capacity → price → hold → reserve rooms → pending."""
    from apps.packages.services import capacity_for_mix, price_party
    from apps.packages.models import DepartureStatus

    if idempotency_key:
        existing = _existing_owned_booking(idempotency_key, customer)
        if existing:
            return existing

    from apps.accounts.services import assert_email_verified
    from apps.packages.models import VersionStatus

    assert_email_verified(customer)
    if version.status != VersionStatus.PUBLISHED:
        raise ValidationError("This package version is not published for sale.")
    if departure.status == DepartureStatus.CANCELLED:
        raise ValidationError("This departure has been cancelled.")
    if departure.status == DepartureStatus.SOLD_OUT:
        raise InsufficientInventory("This departure is sold out.")
    if departure.status == DepartureStatus.ON_REQUEST:
        # PRE-2A-01 (OD-01): one authoritative guard for every instant-booking
        # path. An on-request departure is sold through the quote/enquiry flow,
        # so it is refused before any hold, reservation, price snapshot,
        # held-seat increment or Booking row exists.
        raise DepartureOnRequest()

    capacity = capacity_for_mix(version, departure, adults=adults, children=children)
    if capacity["sellable_parties"] < parties:
        raise InsufficientInventory(
            "Not enough seats or rooms left for that party size on this departure."
        )

    from apps.pricing.models import PriceSegment

    price = price_party(
        version, departure=departure, parties=parties, adults=adults,
        children=children, agency=agency,
        segment=PriceSegment.B2B if agency is not None else PriceSegment.B2C,
    )
    if agency is not None:
        from apps.agencies.services import lock_agency_credit

        lock_agency_credit(agency)
    hold = create_checkout_hold()

    # A concurrent double submit of one form token can hit the unique index;
    # roll back to this savepoint and replay the winner's booking instead of
    # answering 500.
    try:
        booking = _insert_booking(
        product_type=ProductType.PACKAGE,
        booking_type=booking_type,
        status=BookingStatus.PENDING_PAYMENT,
        payment_status=PaymentStatus.PENDING,
        customer=customer,
        agency=agency,
        created_by=actor or customer,
        package_version=version,
        departure=departure,
        contact_name=contact_name,
        contact_email=contact_email,
        contact_phone=contact_phone,
        adults=adults,
        children=children,
        rooms_total=version.party_rooms * parties,
        departure_date=departure.departure_date,
        return_date=departure.return_date,
        check_in=departure.departure_date,
        check_out=departure.return_date,
        currency=price["currency"],
        subtotal_amount=price["subtotal"],
        tax_amount=price["tax_amount"],
        service_fee_amount=price["service_fee"],
        total_amount=price["total_amount"],
        special_requests=special_requests,
        idempotency_key=idempotency_key or uuid.uuid4().hex,
        expires_at=hold.expires_at,
        )
    except IntegrityError:
        existing = _existing_owned_booking(idempotency_key, customer) \
            if idempotency_key else None
        if existing is None:
            raise
        release_hold(hold)
        return existing

    if coupon_code:
        # A coupon changes the payable total, so it is applied before
        # credit is authorised and before inventory is reserved: the ledger
        # debit and the hold use the final, discounted amount. A failed
        # coupon rolls the booking back with the surrounding transaction.
        _apply_coupon(booking, coupon_code)

    # Authorise agency credit before any inventory is reserved, on the
    # final total after any coupon above.
    from apps.agencies.services import authorise_booking_credit

    authorise_booking_credit(booking, actor=actor or customer)

    # Reserve every hotel segment night, in itinerary order.
    for component in version.hotel_components.select_related("hotel", "room_type"):
        stay_check_in = departure.departure_date + timedelta(days=component.day_from - 1)
        stay_check_out = departure.departure_date + timedelta(days=component.day_to - 1)
        booking_room = BookingRoom.objects.create(
            booking=booking,
            hotel_component=component,
            hotel=component.hotel,
            room_type=component.room_type,
            rooms=component.rooms * parties,
            check_in=stay_check_in,
            check_out=stay_check_out,
            adults=adults,
            children=children,
            meal_plan=component.meal_plan,
            nightly_rate=component.cost_per_night,
            line_total=money(component.cost_per_night * component.nights
                             * component.rooms * parties),
            rate_snapshot={"component": str(component.pk)},
        )
        reserve_rooms(hold, booking_room, source=ReservationSource.PACKAGE,
                      owner_package_version=version)

    cost_sheet = getattr(version, "cost_sheet", None)
    cost_total = cost_sheet.final_cost * parties if cost_sheet else Decimal("0.00")
    PriceSnapshot.objects.create(
        booking=booking,
        product_type=ProductType.PACKAGE,
        package_version=version,
        currency=price["currency"],
        base_amount=money(booking.subtotal_amount),
        discount_amount=booking.discount_amount,
        tax_amount=booking.tax_amount,
        service_fee_amount=booking.service_fee_amount,
        total_amount=booking.total_amount,
        cost_total_amount=cost_total,
        cost_breakdown=(
            {"components": [
                {"type": c.component_type, "description": c.description,
                 "amount": str(c.converted_amount)}
                for c in cost_sheet.components.all()
            ]} if cost_sheet else {}
        ),
        margin_amount=money(booking.subtotal_amount - cost_total),
        margin_pct=margin_pct(booking.subtotal_amount, cost_total),
        price_book_id=price["price_book_id"],
        price_book_name=price["price_book_name"],
        rule_kind=price["rule_kind"] or "",
        price_components=[price["price_resolution"]],
    )

    departure.held_seats += adults + children
    departure.save(update_fields=["held_seats", "updated_at"])

    hold = promote_checkout_hold(hold, booking)
    booking.expires_at = hold.expires_at
    booking.save(update_fields=["expires_at", "updated_at"])

    _attach_travelers(booking, travelers)
    record_audit(actor=actor or customer, action="booking.created", entity=booking,
                 summary=f"Package booking {booking.reference} created")
    _outbox("booking.created", {"booking": booking.reference})
    return booking


@transaction.atomic
def create_quote_booking(*, quote, customer, contact_name: str, contact_email: str,
                         contact_phone: str = "", actor=None) -> Booking:
    """Convert an accepted custom quote into a booking (Rev 1.2 §4).

    The quote row is locked and its state re-checked while the lock is held; an
    existing booking is returned instead of creating a second one. The unique
    index on ``Booking.quote`` is the last line of defence.
    """
    from django.db import IntegrityError

    from apps.accounts.services import assert_email_verified
    from apps.core.exceptions import QuoteExpired
    from apps.quotes.models import Quote

    from .models import CustomPackageSnapshot

    quote = Quote.objects.select_for_update().get(pk=quote.pk)
    if Booking.objects.filter(quote=quote).exists():
        return Booking.objects.get(quote=quote)
    if quote.status not in {"ACCEPTED", "CONVERTED"} or quote.is_expired:
        raise QuoteExpired()
    assert_email_verified(customer)

    request_agency = quote.request.agency
    if request_agency is not None:
        from apps.agencies.services import lock_agency_credit

        lock_agency_credit(request_agency)
    hold = create_checkout_hold()
    try:
        with transaction.atomic():
            booking = Booking.objects.create(
                product_type=ProductType.PACKAGE,
                booking_type=BookingType.QUOTE,
                status=BookingStatus.PENDING_PAYMENT,
                customer=customer,
                created_by=actor or customer,
                quote=quote,
                agency=request_agency,
                is_custom=True,
                contact_name=contact_name,
                contact_email=contact_email,
                contact_phone=contact_phone,
                adults=quote.request.adults,
                children=quote.request.children,
                departure_date=quote.request.travel_date,
                return_date=quote.request.return_date,
                currency=quote.currency,
                subtotal_amount=quote.subtotal_amount,
                tax_amount=quote.tax_amount,
                total_amount=quote.total_amount,
                expires_at=hold.expires_at,
                idempotency_key=uuid.uuid4().hex,
            )
    except IntegrityError:
        # A concurrent worker won the unique(quote) race; return its booking.
        existing = Booking.objects.filter(quote=quote).first()
        if existing is not None:
            return existing
        raise
    CustomPackageSnapshot.objects.create(
        booking=booking,
        quote=quote,
        itinerary_snapshot=quote.itinerary_snapshot,
        component_snapshot=quote.component_snapshot,
        pricing_snapshot={
            "subtotal": str(quote.subtotal_amount),
            "tax": str(quote.tax_amount),
            "total": str(quote.total_amount),
            "currency": quote.currency,
            "lines": [
                {"description": item.description, "amount": str(item.amount)}
                for item in quote.items.all()
            ],
        },
    )
    PriceSnapshot.objects.create(
        booking=booking,
        product_type=ProductType.PACKAGE,
        currency=quote.currency,
        base_amount=quote.subtotal_amount,
        tax_amount=quote.tax_amount,
        total_amount=quote.total_amount,
        price_components=[{"source": "QUOTE", "quote": quote.reference}],
    )
    from apps.agencies.services import authorise_booking_credit

    authorise_booking_credit(booking, actor=actor or customer)
    hold_for_booking(booking)
    quote.status = "CONVERTED"
    quote.save(update_fields=["status", "updated_at"])
    record_audit(actor=actor or customer, action="quote.converted", entity=booking,
                 summary=f"Quote {quote.reference} converted to {booking.reference}")
    return booking


@transaction.atomic
def confirm_booking(booking: Booking, *, actor=None, reason: str = "Payment received") -> Booking:
    """Confirm only with a live hold, then issue the invoice (HL-07)."""
    locked = Booking.objects.select_for_update().get(pk=booking.pk)
    if locked.status == BookingStatus.CONFIRMED:
        return locked

    # Idempotent: a booking created before this rule, or confirmed through
    # another path, is authorised here before the hold is consumed. A
    # customer-paid or prepaid booking posts nothing.
    from apps.agencies.services import authorise_booking_credit

    authorise_booking_credit(locked, actor=actor)

    from apps.inventory.models import HoldStatus, InventoryHold

    hold = InventoryHold.objects.filter(booking=locked, status=HoldStatus.ACTIVE).first()
    if hold is None:
        consuming = InventoryHold.objects.filter(
            booking=locked, status=HoldStatus.CONSUMED
        ).exists()
        if consuming:
            locked.set_status(BookingStatus.CONFIRMED, actor=actor, reason=reason)
            locked.confirmed_at = timezone.now()
            locked.payment_status = PaymentStatus.SUCCEEDED
            locked.save(update_fields=["confirmed_at", "payment_status", "updated_at"])
            _finalise_confirmation(locked)
            return locked
        locked.set_status(BookingStatus.PAYMENT_RECEIVED_UNFULFILLED, actor=actor,
                          reason="No live inventory hold at confirmation")
        return locked

    consume_hold(hold)
    locked.set_status(BookingStatus.CONFIRMED, actor=actor, reason=reason)
    locked.confirmed_at = timezone.now()
    locked.payment_status = PaymentStatus.SUCCEEDED
    locked.expires_at = None
    locked.save(update_fields=["confirmed_at", "payment_status", "expires_at", "updated_at"])
    _finalise_confirmation(locked)
    return locked


def _finalise_confirmation(booking: Booking) -> None:
    """Post-confirmation side effects: departure counters, invoice, notification."""
    from apps.finance.services import issue_invoice

    if booking.is_package and booking.departure_id:
        departure = booking.departure
        pax = booking.adults + booking.children
        departure.held_seats = max(departure.held_seats - pax, 0)
        departure.booked_seats += pax
        departure.save(update_fields=["held_seats", "booked_seats", "updated_at"])

    if booking.coupon_id:
        coupon = booking.coupon
        coupon.used_count += 1
        coupon.save(update_fields=["used_count", "updated_at"])

    try:
        issue_invoice(booking)
    except Exception:  # noqa: BLE001 - invoice failure must not lose the confirmation
        import logging

        logging.getLogger("atlas.bookings").exception(
            "Invoice generation failed for %s", booking.reference
        )

    try:
        from apps.finance.services import issue_voucher

        issue_voucher(booking, actor=None)
    except Exception:  # noqa: BLE001 - voucher failure must not lose the confirmation
        import logging

        logging.getLogger("atlas.bookings").exception(
            "Voucher generation failed for %s", booking.reference
        )

    _outbox("booking.confirmed", {"booking": booking.reference})


@transaction.atomic
def cancel_booking(booking: Booking, *, actor, reason: str, waive_penalty: bool = False
                   ) -> CancellationRequest:
    """Request + immediately apply a cancellation with the frozen policy."""
    locked = Booking.objects.select_for_update().get(pk=booking.pk)
    if not locked.can_be_cancelled:
        raise ValidationError("This booking cannot be cancelled in its current state.")

    policy = _cancellation_policy(locked)
    days_before = 0
    if locked.departure_date:
        days_before = (locked.departure_date - timezone.localdate()).days

    penalty_pct = Decimal("0.00")
    if not waive_penalty:
        for tier in policy:
            if days_before >= int(tier["days_before"]):
                penalty_pct = Decimal(str(tier["penalty_pct"]))
                break

    penalty_base = money(locked.subtotal_amount - locked.discount_amount)
    penalty_amount = money(penalty_base * penalty_pct / Decimal("100"))
    refundable = max(money(locked.amount_paid - penalty_amount), Decimal("0.00"))

    request = CancellationRequest.objects.create(
        booking=locked,
        requested_by=actor,
        reason=reason,
        status=CancellationStatus.APPROVED,
        days_before_departure=days_before,
        penalty_pct=penalty_pct,
        penalty_amount=penalty_amount,
        refund_amount=refundable,
        reviewed_by=actor,
        reviewed_at=timezone.now(),
        review_note="Auto-approved with the booking's cancellation policy",
    )

    # The credit the booking consumed is released by a compensating entry
    # before any inventory or money is returned. The agency lock is taken
    # before an inventory lock, the same order as booking creation, so the
    # two paths cannot deadlock each other.
    from apps.agencies.services import release_booking_credit

    release_booking_credit(locked, actor=actor,
                            reason=f"Booking cancelled: {reason[:120]}")

    from apps.inventory.services import release_booking_capacity, release_booking_rooms

    for hold in locked.holds.filter(status="ACTIVE"):
        release_hold(hold, reason="booking cancelled")
    release_booking_rooms(locked, reason="booking cancelled")
    release_booking_capacity(locked, reason="booking cancelled")

    if locked.is_package and locked.departure_id:
        departure = locked.departure
        pax = locked.adults + locked.children
        if locked.status == BookingStatus.CONFIRMED:
            departure.booked_seats = max(departure.booked_seats - pax, 0)
        else:
            departure.held_seats = max(departure.held_seats - pax, 0)
        departure.save(update_fields=["booked_seats", "held_seats", "updated_at"])

    locked.set_status(BookingStatus.CANCELLED, actor=actor, reason=reason)
    locked.cancelled_at = timezone.now()
    locked.cancellation_reason = reason[:255]
    locked.save(update_fields=["cancelled_at", "cancellation_reason", "updated_at"])

    if refundable > 0:
        from apps.payments.services import create_refund

        create_refund(locked, refundable, reason="BOOKING_CANCELLED", actor=actor,
                      note=f"Penalty {penalty_pct}% ({penalty_amount}) applied")

    from apps.finance.services import issue_credit_note

    if locked.documents.filter(document_type="INVOICE").exists():
        issue_credit_note(locked, penalty_amount, actor=actor,
                          reason="Booking cancelled")

    record_audit(actor=actor, action="booking.cancelled", entity=locked,
                 summary=f"{locked.reference} cancelled: {reason}")
    _outbox("booking.cancelled", {"booking": locked.reference})
    return request


def transition_booking(booking: Booking, new_status: str, *, actor=None,
                       reason: str = "") -> Booking:
    """Generic staff transition through the WP-05.2 matrix.

    The row is locked, then ``Booking.set_status`` validates the move and writes
    the status history, so the API cannot write a status the matrix refuses.
    """
    with transaction.atomic():
        locked = Booking.objects.select_for_update().get(pk=booking.pk)
        locked.set_status(new_status, actor=actor, reason=reason)
        record_audit(actor=actor, action=f"booking.{str(new_status).lower()}",
                     entity=locked,
                     summary=f"{locked.reference} moved to {new_status}: {reason}")
        _outbox(f"booking.{str(new_status).lower()}", {"booking": locked.reference})
        return locked


def _stay_transition(booking: Booking, new_status: str, *, actor, reason: str) -> Booking:
    """Lock the row, apply the matrix and record the stay action."""
    with transaction.atomic():
        locked = Booking.objects.select_for_update().get(pk=booking.pk)
        locked.set_status(new_status, actor=actor, reason=reason)
        record_audit(actor=actor, action=f"booking.{new_status.lower()}", entity=locked,
                     summary=f"{locked.reference} {new_status.lower().replace('_', ' ')}: {reason}")
        _outbox(f"booking.{new_status.lower()}", {"booking": locked.reference})
        return locked


def check_in_booking(booking: Booking, *, actor=None,
                     reason: str = "Guest checked in") -> Booking:
    """Hotel check-in, only for a confirmed stay on or after the check-in date."""
    return _stay_transition(booking, BookingStatus.CHECKED_IN, actor=actor, reason=reason)


def check_out_booking(booking: Booking, *, actor=None,
                      reason: str = "Guest checked out") -> Booking:
    """Hotel check-out, only after check-in and no later than the check-out date."""
    return _stay_transition(booking, BookingStatus.CHECKED_OUT, actor=actor, reason=reason)


def mark_no_show(booking: Booking, *, actor=None,
                 reason: str = "Guest did not arrive") -> Booking:
    """Record a no-show for a confirmed hotel stay after the check-in date."""
    return _stay_transition(booking, BookingStatus.NO_SHOW, actor=actor, reason=reason)


def _cancellation_policy(booking: Booking) -> list[dict]:
    if booking.is_hotel and booking.rooms.exists():
        room = booking.rooms.first()
        return room.room_type.effective_cancellation_policy
    if booking.package_version_id and booking.package_version.package.cancellation_policy:
        return booking.package_version.package.cancellation_policy
    return settings.ATLAS["PACKAGE_CANCEL_TIERS"]


def _activity_sellable(slot) -> int:
    from apps.inventory.models import CapacityReservation, ReservationStatus
    used = CapacityReservation.objects.filter(
        activity_slot=slot,
        status__in=[ReservationStatus.ACTIVE, ReservationStatus.CONSUMED],
    ).aggregate(q=__import__("django.db.models", fromlist=["Sum"]).Sum("quantity"))["q"] or 0
    return max(slot.capacity - used, 0)


def _experience_sellable(session) -> int:
    from apps.inventory.models import CapacityReservation, ReservationStatus
    used = CapacityReservation.objects.filter(
        experience_session=session,
        status__in=[ReservationStatus.ACTIVE, ReservationStatus.CONSUMED],
    ).aggregate(q=__import__("django.db.models", fromlist=["Sum"]).Sum("quantity"))["q"] or 0
    return max(session.capacity - used, 0)


@transaction.atomic
def create_activity_booking(
    *,
    customer,
    activity,
    slot,
    participants: int,
    contact_name: str,
    contact_email: str,
    contact_phone: str = "",
    agency=None,
    coupon_code: str = "",
    special_requests: str = "",
    idempotency_key: str | None = None,
    travelers: list[dict] | None = None,
    actor=None,
) -> Booking:
    """Instant activity booking against an ActivityAvailabilitySlot."""
    from apps.accounts.services import assert_email_verified
    from apps.core.enums import PriceSegment
    from apps.experiences.models import ActivitySellingMode

    if idempotency_key:
        existing = _existing_owned_booking(idempotency_key, customer)
        if existing:
            return existing

    assert_email_verified(customer)
    if not activity.is_active:
        raise ValidationError("This activity is not available.")
    from apps.experiences.readiness import activity_readiness
    if not activity_readiness(activity).get("ready"):
        raise ValidationError("This activity is not ready to book.")
    if activity.selling_mode != ActivitySellingMode.DIRECT:
        raise ValidationError("This activity is not bookable directly.")
    if slot.activity_id != activity.pk:
        raise ValidationError("The selected slot does not belong to this activity.")
    if not slot.is_active:
        raise ValidationError("This slot is not open for booking.")
    if participants < max(activity.min_pax, 1):
        raise ValidationError("Not enough participants for this activity.")
    if activity.max_pax and participants > activity.max_pax:
        raise ValidationError("Too many participants for this activity.")

    slot = _lock_capacity_target(slot)
    if _activity_sellable(slot) < participants:
        raise InsufficientInventory("Not enough capacity left for that slot.")

    price_per = activity.price_per_person
    subtotal = (price_per * participants).quantize(Decimal("0.01"))
    tax = (subtotal * activity.tax_pct / Decimal("100")).quantize(Decimal("0.01"))
    from django.conf import settings as _s
    fee = Decimal(str(_s.ATLAS["SERVICE_FEE"]))
    total = subtotal + tax + fee

    if agency is not None:
        from apps.agencies.services import lock_agency_credit
        lock_agency_credit(agency)
    hold = create_checkout_hold()

    try:
        booking = _insert_booking(
            product_type=ProductType.ACTIVITY,
            booking_type=BookingType.INSTANT,
            status=BookingStatus.PENDING_PAYMENT,
            payment_status=PaymentStatus.PENDING,
            customer=customer,
            agency=agency,
            created_by=actor or customer,
            activity=activity,
            contact_name=contact_name,
            contact_email=contact_email,
            contact_phone=contact_phone,
            adults=participants,
            children=0,
            rooms_total=0,
            departure_date=slot.slot_date,
            return_date=slot.slot_date,
            check_in=None,
            check_out=None,
            currency=activity.currency,
            subtotal_amount=subtotal,
            tax_amount=tax,
            service_fee_amount=fee,
            total_amount=total,
            special_requests=special_requests,
            idempotency_key=idempotency_key or uuid.uuid4().hex,
            expires_at=hold.expires_at,
        )
    except IntegrityError:
        existing = _existing_owned_booking(idempotency_key, customer) if idempotency_key else None
        if existing is None:
            raise
        release_hold(hold)
        return existing

    if coupon_code:
        _apply_coupon(booking, coupon_code)

    from apps.agencies.services import authorise_booking_credit
    authorise_booking_credit(booking, actor=actor or customer)

    from apps.inventory.models import CapacityReservation, ReservationStatus
    hold = promote_checkout_hold(hold, booking)
    CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.ACTIVITY,
        quantity=participants, activity_slot=slot,
    )

    PriceSnapshot.objects.create(
        booking=booking,
        product_type=ProductType.ACTIVITY,
        activity=activity,
        currency=activity.currency,
        base_amount=money(booking.subtotal_amount),
        discount_amount=booking.discount_amount,
        tax_amount=booking.tax_amount,
        service_fee_amount=booking.service_fee_amount,
        total_amount=booking.total_amount,
        cost_total_amount=Decimal("0.00"),
        cost_breakdown={},
        margin_amount=booking.total_amount,
        margin_pct=margin_pct(booking.total_amount, Decimal("0.00")),
        price_components=[{"slot": str(slot.public_id), "participants": participants}],
    )

    booking.expires_at = hold.expires_at
    booking.save(update_fields=["expires_at", "updated_at"])

    _attach_travelers(booking, travelers)
    record_audit(actor=actor or customer, action="booking.created", entity=booking,
                 summary=f"Activity booking {booking.reference} created")
    _outbox("booking.created", {"booking": booking.reference})
    return booking


@transaction.atomic
def create_experience_booking(
    *,
    customer,
    activity,
    session,
    participants: int,
    contact_name: str,
    contact_email: str,
    contact_phone: str = "",
    agency=None,
    coupon_code: str = "",
    special_requests: str = "",
    idempotency_key: str | None = None,
    travelers: list[dict] | None = None,
    actor=None,
) -> Booking:
    """Instant experience booking against an ExperienceSession."""
    from apps.accounts.services import assert_email_verified
    from apps.experiences.models import ActivitySellingMode

    if idempotency_key:
        existing = _existing_owned_booking(idempotency_key, customer)
        if existing:
            return existing

    assert_email_verified(customer)
    if not activity.is_active:
        raise ValidationError("This experience is not available.")
    from apps.experiences.readiness import activity_readiness
    if not activity_readiness(activity).get("ready"):
        raise ValidationError("This experience is not ready to book.")
    if activity.selling_mode != ActivitySellingMode.SESSION:
        raise ValidationError("This experience is not bookable as a session.")
    if session.activity_id != activity.pk:
        raise ValidationError("The selected session does not belong to this experience.")
    if not session.is_active:
        raise ValidationError("This session is not open for booking.")
    if participants < max(activity.min_pax, 1):
        raise ValidationError("Not enough participants for this experience.")
    if activity.max_pax and participants > activity.max_pax:
        raise ValidationError("Too many participants for this experience.")

    session = _lock_capacity_target(session)
    if _experience_sellable(session) < participants:
        raise InsufficientInventory("Not enough capacity left for that session.")

    unit = session.price_override if session.price_override is not None else activity.price_per_person
    subtotal = (unit * participants).quantize(Decimal("0.01"))
    tax = (subtotal * activity.tax_pct / Decimal("100")).quantize(Decimal("0.01"))
    from django.conf import settings as _s
    fee = Decimal(str(_s.ATLAS["SERVICE_FEE"]))
    total = subtotal + tax + fee

    if agency is not None:
        from apps.agencies.services import lock_agency_credit
        lock_agency_credit(agency)
    hold = create_checkout_hold()

    try:
        booking = _insert_booking(
            product_type=ProductType.EXPERIENCE,
            booking_type=BookingType.INSTANT,
            status=BookingStatus.PENDING_PAYMENT,
            payment_status=PaymentStatus.PENDING,
            customer=customer,
            agency=agency,
            created_by=actor or customer,
            experience_session=session,
            contact_name=contact_name,
            contact_email=contact_email,
            contact_phone=contact_phone,
            adults=participants,
            children=0,
            rooms_total=0,
            departure_date=session.session_date,
            return_date=session.session_date,
            check_in=None,
            check_out=None,
            currency=activity.currency,
            subtotal_amount=subtotal,
            tax_amount=tax,
            service_fee_amount=fee,
            total_amount=total,
            special_requests=special_requests,
            idempotency_key=idempotency_key or uuid.uuid4().hex,
            expires_at=hold.expires_at,
        )
    except IntegrityError:
        existing = _existing_owned_booking(idempotency_key, customer) if idempotency_key else None
        if existing is None:
            raise
        release_hold(hold)
        return existing

    if coupon_code:
        _apply_coupon(booking, coupon_code)

    from apps.agencies.services import authorise_booking_credit
    authorise_booking_credit(booking, actor=actor or customer)

    from apps.inventory.models import CapacityReservation
    hold = promote_checkout_hold(hold, booking)
    CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.EXPERIENCE,
        quantity=participants, experience_session=session,
    )

    PriceSnapshot.objects.create(
        booking=booking,
        product_type=ProductType.EXPERIENCE,
        activity=activity,
        experience_session=session,
        currency=activity.currency,
        base_amount=money(booking.subtotal_amount),
        discount_amount=booking.discount_amount,
        tax_amount=booking.tax_amount,
        service_fee_amount=booking.service_fee_amount,
        total_amount=booking.total_amount,
        cost_total_amount=Decimal("0.00"),
        cost_breakdown={},
        margin_amount=booking.total_amount,
        margin_pct=margin_pct(booking.total_amount, Decimal("0.00")),
        price_components=[{"session": str(session.public_id), "participants": participants}],
    )

    booking.expires_at = hold.expires_at
    booking.save(update_fields=["expires_at", "updated_at"])

    _attach_travelers(booking, travelers)
    record_audit(actor=actor or customer, action="booking.created", entity=booking,
                 summary=f"Experience booking {booking.reference} created")
    _outbox("booking.created", {"booking": booking.reference})
    return booking


def _lock_capacity_target(obj):
    """Lock a capacity target row for the rest of the transaction.

    Uses SELECT ... FOR UPDATE where the database supports it (MySQL/MariaDB)
    and a no-op UPDATE to take SQLite's database write lock. The row is
    re-read after locking so the capacity check sees committed reservations.
    """
    from django.db import connection
    model = type(obj)
    with connection.cursor() as cursor:
        cursor.execute(
            f'UPDATE "{model._meta.db_table}" SET "updated_at" = "updated_at" WHERE "id" = %s',
            [obj.pk],
        )
    return model.objects.select_for_update().get(pk=obj.pk)


def _transport_sellable(slot) -> int:
    from apps.inventory.models import CapacityReservation, ReservationStatus
    used = CapacityReservation.objects.filter(
        transport_slot=slot,
        status__in=[ReservationStatus.ACTIVE, ReservationStatus.CONSUMED],
    ).aggregate(q=__import__("django.db.models", fromlist=["Sum"]).Sum("quantity"))["q"] or 0
    return max(slot.capacity - used, 0)


def _guide_sellable(avail) -> int:
    from apps.inventory.models import CapacityReservation, ReservationStatus
    used = CapacityReservation.objects.filter(
        guide_availability=avail,
        status__in=[ReservationStatus.ACTIVE, ReservationStatus.CONSUMED],
    ).count()
    return 1 if used == 0 else 0


@transaction.atomic
def create_transfer_booking(
    *,
    customer,
    transport_service,
    slot,
    passengers: int,
    contact_name: str,
    contact_email: str,
    contact_phone: str = "",
    agency=None,
    coupon_code: str = "",
    special_requests: str = "",
    idempotency_key: str | None = None,
    travelers: list[dict] | None = None,
    actor=None,
) -> Booking:
    from apps.accounts.services import assert_email_verified

    if idempotency_key:
        existing = _existing_owned_booking(idempotency_key, customer)
        if existing:
            return existing

    assert_email_verified(customer)
    from apps.transport.readiness import transport_service_readiness
    if not transport_service.is_active or not transport_service_readiness(transport_service).get("ready"):
        raise ValidationError("This transport service is not available.")
    if slot.transport_service_id != transport_service.pk:
        raise ValidationError("The selected slot does not belong to this service.")
    if not slot.is_active:
        raise ValidationError("This slot is not open for booking.")
    if passengers < 1:
        raise ValidationError("At least one passenger is required.")
    if transport_service.seats and passengers > transport_service.seats:
        raise ValidationError("Too many passengers for this vehicle.")

    slot = _lock_capacity_target(slot)
    if _transport_sellable(slot) < passengers:
        raise InsufficientInventory("Not enough capacity left for that slot.")

    price_per = transport_service.price_per_seat
    subtotal = (price_per * passengers).quantize(Decimal("0.01"))
    tax = (subtotal * transport_service.tax_pct / Decimal("100")).quantize(Decimal("0.01"))
    from django.conf import settings as _s
    fee = Decimal(str(_s.ATLAS["SERVICE_FEE"]))
    total = subtotal + tax + fee

    if agency is not None:
        from apps.agencies.services import lock_agency_credit
        lock_agency_credit(agency)
    hold = create_checkout_hold()

    try:
        booking = _insert_booking(
            product_type=ProductType.TRANSFER,
            booking_type=BookingType.INSTANT,
            status=BookingStatus.PENDING_PAYMENT,
            payment_status=PaymentStatus.PENDING,
            customer=customer,
            agency=agency,
            created_by=actor or customer,
            transport_service=transport_service,
            contact_name=contact_name,
            contact_email=contact_email,
            contact_phone=contact_phone,
            adults=passengers,
            children=0,
            rooms_total=0,
            departure_date=slot.travel_date,
            return_date=slot.travel_date,
            check_in=None,
            check_out=None,
            currency=transport_service.currency,
            subtotal_amount=subtotal,
            tax_amount=tax,
            service_fee_amount=fee,
            total_amount=total,
            special_requests=special_requests,
            idempotency_key=idempotency_key or uuid.uuid4().hex,
            expires_at=hold.expires_at,
        )
    except IntegrityError:
        existing = _existing_owned_booking(idempotency_key, customer) if idempotency_key else None
        if existing is None:
            raise
        release_hold(hold)
        return existing

    if coupon_code:
        _apply_coupon(booking, coupon_code)

    from apps.agencies.services import authorise_booking_credit
    authorise_booking_credit(booking, actor=actor or customer)

    hold = promote_checkout_hold(hold, booking)
    from apps.inventory.models import CapacityReservation
    CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.TRANSFER,
        quantity=passengers, transport_slot=slot,
    )

    PriceSnapshot.objects.create(
        booking=booking,
        product_type=ProductType.TRANSFER,
        transport_service=transport_service,
        currency=transport_service.currency,
        base_amount=money(booking.subtotal_amount),
        discount_amount=booking.discount_amount,
        tax_amount=booking.tax_amount,
        service_fee_amount=booking.service_fee_amount,
        total_amount=booking.total_amount,
        cost_total_amount=Decimal("0.00"),
        cost_breakdown={},
        margin_amount=booking.total_amount,
        margin_pct=margin_pct(booking.total_amount, Decimal("0.00")),
        price_components=[{"slot": str(slot.pk), "passengers": passengers}],
    )

    booking.expires_at = hold.expires_at
    booking.save(update_fields=["expires_at", "updated_at"])

    _attach_travelers(booking, travelers)
    record_audit(actor=actor or customer, action="booking.created", entity=booking,
                 summary=f"Transfer booking {booking.reference} created")
    _outbox("booking.created", {"booking": booking.reference})
    return booking


@transaction.atomic
def create_guide_booking(
    *,
    customer,
    guide,
    availability,
    start_time,
    end_time,
    contact_name: str,
    contact_email: str,
    contact_phone: str = "",
    agency=None,
    coupon_code: str = "",
    special_requests: str = "",
    idempotency_key: str | None = None,
    travelers: list[dict] | None = None,
    actor=None,
) -> Booking:
    from apps.accounts.services import assert_email_verified
    from datetime import time as _time

    if not (isinstance(start_time, _time) and isinstance(end_time, _time)):
        raise ValidationError("Guide booking requires explicit start and end times.")
    if start_time >= end_time:
        raise ValidationError("Guide booking end time must be after start time.")

    if idempotency_key:
        existing = _existing_owned_booking(idempotency_key, customer)
        if existing:
            return existing

    assert_email_verified(customer)
    from apps.experiences.readiness import guide_readiness
    if not guide.is_active or not guide_readiness(guide).get("ready"):
        raise ValidationError("This guide is not available.")
    if availability.guide_id != guide.pk:
        raise ValidationError("The selected date does not belong to this guide.")
    if not availability.is_available:
        raise ValidationError("This guide is not available on that date.")

    availability = _lock_capacity_target(availability)
    from apps.inventory.models import CapacityReservation, ReservationStatus
    overlapping = CapacityReservation.objects.filter(
        guide_availability=availability,
        status__in=[ReservationStatus.ACTIVE, ReservationStatus.CONSUMED],
        start_time__lt=end_time,
        end_time__gt=start_time,
    ).exists()
    if overlapping:
        raise InsufficientInventory("This guide is already booked for that time range.")

    price_per = guide.day_rate
    subtotal = price_per.quantize(Decimal("0.01"))
    tax = (subtotal * guide.tax_pct / Decimal("100")).quantize(Decimal("0.01"))
    from django.conf import settings as _s
    fee = Decimal(str(_s.ATLAS["SERVICE_FEE"]))
    total = subtotal + tax + fee

    if agency is not None:
        from apps.agencies.services import lock_agency_credit
        lock_agency_credit(agency)
    hold = create_checkout_hold()

    try:
        booking = _insert_booking(
            product_type=ProductType.GUIDE,
            booking_type=BookingType.INSTANT,
            status=BookingStatus.PENDING_PAYMENT,
            payment_status=PaymentStatus.PENDING,
            customer=customer,
            agency=agency,
            created_by=actor or customer,
            guide=guide,
            contact_name=contact_name,
            contact_email=contact_email,
            contact_phone=contact_phone,
            adults=1,
            children=0,
            rooms_total=0,
            departure_date=availability.date,
            return_date=availability.date,
            check_in=None,
            check_out=None,
            currency=guide.currency,
            subtotal_amount=subtotal,
            tax_amount=tax,
            service_fee_amount=fee,
            total_amount=total,
            special_requests=special_requests,
            idempotency_key=idempotency_key or uuid.uuid4().hex,
            expires_at=hold.expires_at,
        )
    except IntegrityError:
        existing = _existing_owned_booking(idempotency_key, customer) if idempotency_key else None
        if existing is None:
            raise
        release_hold(hold)
        return existing

    if coupon_code:
        _apply_coupon(booking, coupon_code)

    from apps.agencies.services import authorise_booking_credit
    authorise_booking_credit(booking, actor=actor or customer)

    hold = promote_checkout_hold(hold, booking)
    from apps.inventory.models import CapacityReservation
    CapacityReservation.objects.create(
        hold=hold, booking=booking, product_type=ProductType.GUIDE,
        quantity=1, guide_availability=availability,
        start_time=start_time, end_time=end_time,
    )

    PriceSnapshot.objects.create(
        booking=booking,
        product_type=ProductType.GUIDE,
        guide=guide,
        currency=guide.currency,
        base_amount=money(booking.subtotal_amount),
        discount_amount=booking.discount_amount,
        tax_amount=booking.tax_amount,
        service_fee_amount=booking.service_fee_amount,
        total_amount=booking.total_amount,
        cost_total_amount=Decimal("0.00"),
        cost_breakdown={},
        margin_amount=booking.total_amount,
        margin_pct=margin_pct(booking.total_amount, Decimal("0.00")),
        price_components=[{"guide": str(guide.public_id), "date": str(availability.date)}],
    )

    booking.expires_at = hold.expires_at
    booking.save(update_fields=["expires_at", "updated_at"])

    _attach_travelers(booking, travelers)
    record_audit(actor=actor or customer, action="booking.created", entity=booking,
                 summary=f"Guide booking {booking.reference} created")
    _outbox("booking.created", {"booking": booking.reference})
    return booking
