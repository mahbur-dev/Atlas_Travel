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
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.enums import BookingStatus
from apps.core.exceptions import DepartureOnRequest
from apps.hotels.models import MealPlan, RoomType
from apps.payments.services import start_payment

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
        return redirect("payments:sandbox", reference=payment.reference)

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
            f"Cancelled. Penalty {cancellation.penalty_amount} {booking.currency}, "
            f"refund {cancellation.refund_amount} {booking.currency} queued.",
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
    bookings = Booking.objects.filter(customer=request.user).select_related(
        "hotel", "package_version__package"
    ).order_by("-created_at")
    status = request.GET.get("status", "").strip()
    if status in BookingStatus.values:
        bookings = bookings.filter(status=status)
    paginator = Paginator(bookings, 10)
    return render(request, "bookings/my_bookings.html", {
        "page_obj": paginator.get_page(request.GET.get("page")),
        "bookings": paginator.get_page(request.GET.get("page")).object_list,
        "status": status,
        "statuses": BookingStatus.choices,
    })
