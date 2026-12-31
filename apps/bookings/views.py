"""Checkout, booking detail, payment entry and cancellation views."""
from __future__ import annotations

import uuid
from datetime import date

from django.contrib import messages
from django.utils.translation import gettext as _
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.enums import BookingStatus
from apps.core.exceptions import DepartureOnRequest
from apps.hotels.models import MealPlan, RoomType
from apps.payments.services import payment_checkout_url, start_payment

from .models import Booking
from .services import (
    cancel_booking,
    check_in_booking,
    check_out_booking,
    create_hotel_booking,
    mark_no_show,
)
from .transitions import is_allowed


def _can_view(user, booking: Booking) -> bool:
    if user.is_staff:
        return True
    if booking.customer_id and booking.customer_id == user.pk:
        return True
    if booking.agency_id and booking.agency.memberships.filter(user=user).exists():
        return True
    return False


@login_required
@require_POST
def create_hotel(request):
    """POST from the room-selection page: price, hold and reserve the stay."""
    room_type = get_object_or_404(
        RoomType.objects.select_related("hotel"), pk=request.POST.get("room_type")
    )
    try:
        check_in = date.fromisoformat(request.POST.get("check_in", ""))
        check_out = date.fromisoformat(request.POST.get("check_out", ""))
    except ValueError:
        messages.error(request, _("Choose valid dates."))
        return redirect(room_type.hotel.get_absolute_url())

    try:
        rooms = max(1, min(int(request.POST.get("rooms", 1)), 9))
        adults = max(1, min(int(request.POST.get("adults", 2)), 20))
        children = max(0, min(int(request.POST.get("children", 0)), 12))
    except ValueError:
        messages.error(request, _("Check the guest counts."))
        return redirect(room_type.hotel.get_absolute_url())

    meal_plan = None
    if request.POST.get("meal_plan"):
        meal_plan = MealPlan.objects.filter(pk=request.POST.get("meal_plan"),
                                            is_active=True).first()

    try:
        booking = create_hotel_booking(
            customer=request.user,
            room_type=room_type,
            check_in=check_in,
            check_out=check_out,
            rooms=rooms,
            adults=adults,
            children=children,
            meal_plan=meal_plan,
            contact_name=request.POST.get("contact_name") or request.user.get_full_name(),
            contact_email=request.POST.get("contact_email") or request.user.email,
            contact_phone=request.POST.get("contact_phone", ""),
            special_requests=request.POST.get("special_requests", ""),
            coupon_code=request.POST.get("coupon_code", ""),
            idempotency_key=request.POST.get("idempotency_key") or None,
            actor=request.user,
        )
    except (ValidationError, ValueError) as exc:
        messages.error(request, " ".join(exc.messages) if hasattr(exc, "messages") else str(exc))
        return redirect(room_type.hotel.get_absolute_url())

    messages.success(request, _("Rooms held for 20 minutes — booking %(reference)s.") % {"reference": booking.reference})
    return redirect("bookings:pay", reference=booking.reference)


STAY_ACTIONS = (
    ("check-in", _("Check in"), BookingStatus.CHECKED_IN),
    ("check-out", _("Check out"), BookingStatus.CHECKED_OUT),
    ("no-show", _("Mark no-show"), BookingStatus.NO_SHOW),
)


def _stay_actions(user, booking: Booking) -> list[dict]:
    """Front-desk actions the actor may take now, from the transition matrix."""
    if not user.has_perm("bookings.operate_stay") or not booking.is_hotel:
        return []
    return [
        {"action": slug, "label": label}
        for slug, label, target in STAY_ACTIONS
        if is_allowed(booking, target)
    ]


def _detail_context(user, booking: Booking, *, error: str = "") -> dict:
    return {
        "booking": booking,
        "documents": booking.documents.order_by("-issued_at"),
        "payments": booking.payments.order_by("-created_at"),
        "refunds": booking.refunds.order_by("-created_at"),
        "can_pay": booking.status == BookingStatus.PENDING_PAYMENT
        and booking.outstanding_amount > 0
        and not (booking.departure_id is not None
                 and getattr(booking.departure, "status", None) == "ON_REQUEST"),
        "can_cancel": booking.can_be_cancelled,
        "stay_actions": _stay_actions(user, booking),
        "error": error,
    }


@login_required
def booking_detail(request, reference: str):
    booking = get_object_or_404(
        Booking.objects.select_related(
            "hotel", "package_version__package", "departure", "customer", "agency"
        ).prefetch_related("rooms__room_type", "travelers", "documents", "payments",
                           "refunds", "status_history"),
        reference=reference,
    )
    if not _can_view(request.user, booking):
        raise Http404("Booking not found")
    return render(request, "bookings/detail.html",
                  _detail_context(request.user, booking))


@login_required
@require_POST
def stay_action(request, reference: str, action: str):
    """Staff check-in/check-out/no-show; a refused move returns 409."""
    from apps.core.exceptions import AtlasError

    booking = get_object_or_404(
        Booking.objects.select_related(
            "hotel", "package_version__package", "departure", "customer", "agency"
        ).prefetch_related("rooms__room_type", "travelers", "documents", "payments",
                           "refunds", "status_history"),
        reference=reference,
    )
    if not _can_view(request.user, booking) or not request.user.has_perm(
        "bookings.operate_stay"
    ):
        raise Http404("Booking not found")

    handlers = {
        "check-in": check_in_booking,
        "check-out": check_out_booking,
        "no-show": mark_no_show,
    }
    handler = handlers.get(action)
    if handler is None:
        raise Http404("Unknown stay action")

    reason = request.POST.get("reason", "").strip()
    try:
        # Re-read the row fresh: the prefetched object may be stale after an
        # earlier query in the same request, and the matrix must be evaluated
        # against the current committed state.
        booking = type(booking).objects.get(pk=booking.pk)
        # The handler must be the *service* function, which re-reads the row
        # under a lock and writes through the transition matrix.
        if action == "check-in":
            from .services import check_in_booking as _check_in

            handler = _check_in
        elif action == "check-out":
            from .services import check_out_booking as _check_out

            handler = _check_out
        else:
            from .services import mark_no_show as _no_show

            handler = _no_show

        if reason:
            handler(booking, actor=request.user, reason=reason)
        else:
            handler(booking, actor=request.user)
    except AtlasError as exc:
        return render(request, "bookings/detail.html",
                      _detail_context(request.user, booking, error=exc.message),
                      status=409)

    # Use the explicit path: inside a namespaced view, the first argument of
    # `redirect()` is the URL, so `reverse()` is used to avoid an ambiguous
    # redirect back to the action URL.
    messages.success(request, _("Stay status updated to %(status)s.") %
                     {"status": booking.get_status_display()})
    return redirect("bookings:detail", reference=booking.reference)


@login_required
def pay(request, reference: str):
    booking = get_object_or_404(Booking, reference=reference)
    if not _can_view(request.user, booking):
        raise Http404("Booking not found")

    if (booking.departure_id is not None
            and getattr(booking.departure, "status", None) == "ON_REQUEST"):
        messages.info(request, _("This booking is on request and cannot be paid online. "
                                "Our travel designers will confirm availability and price."))
        return redirect("bookings:detail", reference=booking.reference)

    if booking.status != BookingStatus.PENDING_PAYMENT or booking.outstanding_amount <= 0:
        messages.info(request, _("This booking does not need a payment right now."))
        return redirect("bookings:detail", reference=booking.reference)

    if request.method == "POST":
        try:
            payment = start_payment(booking, actor=request.user,
                                    idempotency_key=request.POST.get("idempotency_key") or None)
        except DepartureOnRequest as exc:
            # PRE-2A-01 (OD-06): an on-request booking cannot be paid.
            messages.error(request, str(exc))
            return redirect("bookings:detail", reference=booking.reference)
        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect("bookings:detail", reference=booking.reference)
        checkout_url = payment_checkout_url(payment)
        if checkout_url:
            return redirect(checkout_url)
        messages.error(
            request,
            _("The payment could not be applied automatically. "
              "Our team will reconcile it."),
        )
        return redirect("bookings:detail", reference=booking.reference)

    return render(request, "bookings/pay.html", {
        "booking": booking,
        "hold_expires_at": booking.holds.filter(status="ACTIVE").first(),
        "now": timezone.now(),
        # One token per rendered payment form: a double submit replays the
        # payment attempt instead of creating a second one.
        "idempotency_key": uuid.uuid4().hex,
    })


@login_required
@require_POST
def cancel(request, reference: str):
    booking = get_object_or_404(Booking, reference=reference)
    if not _can_view(request.user, booking):
        raise Http404("Booking not found")
    reason = request.POST.get("reason", "").strip() or "Customer request"
    try:
        cancellation = cancel_booking(booking, actor=request.user, reason=reason)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(
            request,
            _("Cancelled. Penalty %(penalty)s %(currency)s, refund %(refund)s "
              "%(currency)s queued.") % {
                "penalty": cancellation.penalty_amount,
                "refund": cancellation.refund_amount,
                "currency": booking.currency,
            },
        )
    return redirect("bookings:detail", reference=booking.reference)


@login_required
def download_document(request, reference: str, document_id: str):
    booking = get_object_or_404(Booking, reference=reference)
    if not _can_view(request.user, booking):
        raise Http404("Booking not found")
    document = get_object_or_404(booking.documents, public_id=document_id)
    if not document.pdf_file:
        from apps.finance.services import attach_pdf

        attach_pdf(document)
    response = FileResponse(document.pdf_file.open("rb"), content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="{document.number or document.get_document_type_display()}.pdf"'
    )
    return response


@login_required
def my_bookings(request):
    """My Trips: the customer's own bookings, grouped by journey stage.

    Grouping is presentation only. Cancellation eligibility, payment state and
    refund rules still come from the booking model and services.
    """
    from apps.core.business_time import business_today
    from apps.core.views import _customer_timezone

    status_filter = (request.GET.get("status") or "").strip()
    if status_filter not in {value for value, _ in BookingStatus.choices}:
        status_filter = ""

    base_qs = Booking.objects.filter(customer=request.user)
    if status_filter:
        base_qs = base_qs.filter(status=status_filter)
    base_qs = (
        base_qs.select_related("hotel", "package_version__package", "departure",
                              "activity", "experience_session")
        .prefetch_related("package_version__package__destinations")
        .order_by("-created_at")
    )

    bookings = list(base_qs)
    today = business_today()

    def trip_date(booking):
        return booking.departure_date or booking.check_in

    # Every valid BookingStatus lands in exactly one group. CONFIRMED and
    # IN_PROGRESS are Upcoming while the trip is still ahead (or its date is
    # unknown); once the trip date is in the past they move to Completed/Past
    # instead of disappearing from every group. No booking is ever dropped.
    upcoming = [
        b for b in bookings
        if b.status == "CHECKED_IN"
        or (b.status in {"CONFIRMED", "IN_PROGRESS"}
            and (trip_date(b) is None or trip_date(b) >= today))
    ]
    upcoming.sort(key=lambda b: (trip_date(b) is None, trip_date(b) or date.min))
    pending = [
        b for b in bookings
        if b.status in {"DRAFT", "PENDING_PAYMENT", "PAYMENT_RECEIVED_UNFULFILLED"}
    ]
    completed = [
        b for b in bookings
        if b.status in {"COMPLETED", "CHECKED_OUT", "NO_SHOW"}
        or (b.status in {"CONFIRMED", "IN_PROGRESS"}
            and trip_date(b) is not None and trip_date(b) < today)
    ]
    cancelled = [
        b for b in bookings if b.status in {"CANCELLED", "EXPIRED", "REFUNDED"}
    ]

    groups = [
        {"key": "upcoming", "title": _("Upcoming"), "bookings": upcoming},
        {"key": "pending", "title": _("Pending confirmation"), "bookings": pending},
        {"key": "completed", "title": _("Completed"), "bookings": completed},
        {"key": "cancelled", "title": _("Cancelled"), "bookings": cancelled},
    ]
    for group in groups:
        for booking in group["bookings"]:
            booking.customer_next_action = _customer_next_action(booking)
            booking.customer_destination = _booking_destination(booking)

    # Independent pagination per group. A legacy ``?page=`` parameter is applied
    # to the first non-empty group so old links keep working.
    from django.core.paginator import Paginator

    page_size = 10
    first_nonempty = next(
        (group["key"] for group in groups if group["bookings"]), None
    )
    legacy_page = request.GET.get("page")
    for group in groups:
        paginator = Paginator(group["bookings"], page_size)
        page_param = f"{group['key']}_page"
        page_number = request.GET.get(page_param)
        if page_number is None and legacy_page is not None and group["key"] == first_nonempty:
            page_number = legacy_page
        page = paginator.get_page(page_number)
        group["page_obj"] = page
        group["bookings"] = list(page.object_list)

    total = len(bookings)
    has_any_booking = Booking.objects.filter(customer=request.user).exists()

    top_page = (
        next(group["page_obj"] for group in groups if group["key"] == first_nonempty)
        if first_nonempty else Paginator([], page_size).get_page(1)
    )

    with _customer_timezone(request.user):
        return render(request, "bookings/my_bookings.html", {
            "groups": groups,
            "total": total,
            "has_any_booking": has_any_booking,
            "status": status_filter,
            "statuses": BookingStatus.choices,
            "page_obj": top_page,
            "bookings": list(top_page.object_list),
        })


def _booking_destination(booking: Booking) -> str:
    if booking.is_hotel and booking.hotel_id:
        return booking.hotel.display_name
    if booking.package_version_id:
        destination = booking.package_version.package.destinations.first()
        if destination is not None:
            return destination.display_name
        return booking.package_version.package.display_name
    return ""


def _customer_next_action(booking: Booking) -> dict:
    """The one action a customer can take now, using existing rules."""
    if booking.status == BookingStatus.PENDING_PAYMENT and booking.outstanding_amount > 0:
        return {"label": _("Pay now"), "url": reverse("bookings:pay", args=[booking.reference]),
                "style": "primary"}
    if booking.can_be_cancelled:
        return {"label": _("View and cancel"),
                "url": reverse("bookings:detail", args=[booking.reference]),
                "style": "outline"}
    return {"label": _("View booking"),
            "url": reverse("bookings:detail", args=[booking.reference]),
            "style": "outline"}
