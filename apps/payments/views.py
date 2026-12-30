"""Sandbox gateway pages and the signed webhook endpoint.

The sandbox page stands in for an external checkout: it signs the same payload a
real gateway would send, so the webhook path is exercised end to end.
"""
from __future__ import annotations

import json

from django.contrib import messages
from django.utils.translation import gettext as _
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .gateways import get_gateway
from .models import Payment
from .services import handle_webhook, sandbox_payload


@login_required
def sandbox(request, reference: str):
    payment = get_object_or_404(Payment.objects.select_related("booking"), reference=reference)
    booking = payment.booking
    if booking is not None:
        if booking.customer_id != request.user.pk and not request.user.is_staff:
            raise Http404("Payment not found")
    elif payment.created_by_id != request.user.pk and not request.user.is_staff:
        raise Http404("Payment not found")

    if request.method == "POST":
        success = request.POST.get("result", "success") == "success"
        payload = sandbox_payload(payment, success=success)
        signature = get_gateway().sign(payload)
        result = handle_webhook(payload=payload, signature=signature, gateway_code="sandbox")
        outcome = result.get("outcome")

        if booking:
            # The webhook updated the row through its own connection; reload so
            # the message describes the booking's actual state.
            booking.refresh_from_db(fields=["status", "payment_status"])
            if outcome == "APPLIED" and booking.status == "CONFIRMED":
                messages.success(request, _("Payment successful. %(reference)s is confirmed.") % {"reference": booking.reference})
            elif outcome in {"IGNORED_DUPLICATE", "IGNORED_STALE"}:
                messages.info(request, _("This payment was already processed."))
            elif outcome == "APPLIED":
                messages.warning(
                    request,
                    _("Payment captured. The booking is awaiting inventory "
                      "confirmation; our team will confirm it shortly."),
                )
            else:
                messages.error(
                    request,
                    _("The payment could not be applied automatically. "
                      "Our team will reconcile it."),
                )
            return redirect("bookings:detail", reference=booking.reference)
        messages.info(request, _("Payment recorded."))
        return redirect("core:home")

    return render(request, "payments/sandbox.html", {
        "payment": payment,
        "booking": booking,
        "gateway": get_gateway().code,
    })


@csrf_exempt
@require_POST
def webhook(request, gateway_code: str = "sandbox"):
    if gateway_code != "sandbox":
        return JsonResponse({"detail": "Unknown gateway."}, status=404)
    signature = request.headers.get("X-Atlas-Signature", "")
    try:
        payload = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON."}, status=400)

    result = handle_webhook(payload=payload, signature=signature, gateway_code=gateway_code)
    status = 202 if result["outcome"] in {
        "APPLIED", "IGNORED_DUPLICATE", "IGNORED_STALE", "REQUIRES_RECONCILIATION"
    } else 400
    return JsonResponse(result, status=status)
