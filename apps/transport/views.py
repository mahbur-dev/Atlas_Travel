"""Public transport service views (Airport Transfer / Private Transport)."""
from __future__ import annotations

import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from apps.bookings.services import create_transfer_booking

from .models import TransportCapacitySlot, TransportService
from .readiness import transport_service_readiness


def transfer_list(request):
    qs = TransportService.objects.filter(is_active=True).select_related("route", "vehicle")
    destination = request.GET.get("destination")
    if destination:
        qs = qs.filter(route__destination__slug=destination)
    services = [s for s in qs if transport_service_readiness(s)["ready"]]
    return render(request, "transport/transfer_list.html", {"services": services})


def transfer_detail(request, public_id):
    service = get_object_or_404(
        TransportService.objects.select_related("route", "vehicle"),
        public_id=public_id, is_active=True,
    )
    slots = TransportCapacitySlot.objects.filter(
        transport_service=service, is_active=True
    ).order_by("travel_date", "departure_time")
    readiness = transport_service_readiness(service)
    return render(request, "transport/transfer_detail.html", {
        "service": service,
        "slots": slots,
        "ready": readiness["ready"],
        "problems": readiness["problems"],
        "idempotency_key": uuid.uuid4().hex,
    })


@login_required
@require_POST
def book_transfer(request, public_id):
    service = get_object_or_404(TransportService, public_id=public_id, is_active=True)
    slot = get_object_or_404(
        TransportCapacitySlot.objects.filter(is_active=True),
        pk=request.POST.get("slot"),
        transport_service=service,
    )
    try:
        passengers = max(1, int(request.POST.get("passengers", 1)))
    except (TypeError, ValueError):
        passengers = 1
    try:
        booking = create_transfer_booking(
            customer=request.user,
            transport_service=service,
            slot=slot,
            passengers=passengers,
            contact_name=request.POST.get("contact_name") or request.user.get_full_name(),
            contact_email=request.POST.get("contact_email") or request.user.email,
            contact_phone=request.POST.get("contact_phone", ""),
            special_requests=request.POST.get("special_requests", ""),
            idempotency_key=request.POST.get("idempotency_key") or None,
            actor=request.user,
        )
    except Exception as exc:  # noqa: BLE001
        messages.error(request, str(exc) or _("That transfer cannot be booked."))
        return redirect("transport:transfer_detail", public_id=service.public_id)
    messages.success(request, _("Booking %(reference)s created. Complete payment to confirm.") % {"reference": booking.reference})
    return redirect("bookings:pay", reference=booking.reference)