"""Sandbox gateway pages and the signed webhook endpoint.

The sandbox page stands in for an external checkout: it signs the same payload a
real gateway would send, so the webhook path is exercised end to end.
"""
from __future__ import annotations

import json
import logging

from django.contrib import messages
from django.utils.translation import gettext as _
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .gateways import GatewayError, get_gateway
from .models import Payment
from .services import (
    handle_sslcommerz_notification,
    handle_webhook,
    sandbox_payload,
)
from .throttle import check_sslcommerz_rate_limit

logger = logging.getLogger("atlas.payments")


@login_required
def sandbox(request, reference: str):
    payment = get_object_or_404(Payment.objects.select_related("booking"), reference=reference)
    if payment.gateway != "sandbox":
        raise Http404("Payment not found")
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


@csrf_exempt
@require_POST
def sslcommerz_callback(request, result: str):
    """Browser return endpoint. The provider is always re-queried server-side."""
    result = str(result).lower()
    if result not in {"success", "fail", "cancel"}:
        return JsonResponse({"detail": "Unknown callback."}, status=404)
    allowed, retry_after = check_sslcommerz_rate_limit(request, "callback")
    if not allowed:
        response = JsonResponse(
            {"detail": "Too many payment callback requests."}, status=429
        )
        response["Retry-After"] = str(retry_after)
        return response
    try:
        outcome = handle_sslcommerz_notification(
            request.POST.dict(), expected_outcome=result
        )
    except GatewayError:
        logger.warning("SSLCommerz callback verification unavailable: %s", result)
        return JsonResponse(
            {"detail": "Payment verification is temporarily unavailable."},
            status=503,
        )
    if outcome.get("outcome") == "REJECTED":
        logger.warning(
            "SSLCommerz callback rejected: %s (%s)",
            result, outcome.get("reason", "invalid notification"),
        )
        return JsonResponse({"detail": "Payment could not be verified."}, status=400)

    tran_id = str(request.POST.get("tran_id") or "").strip()
    payment = (
        Payment.objects.select_related("booking")
        .filter(reference=tran_id, gateway="sslcommerz")
        .first()
    )
    if payment and payment.booking_id:
        booking = payment.booking
        booking.refresh_from_db(fields=["status", "payment_status"])
        if outcome.get("outcome") == "APPLIED" and booking.status == "CONFIRMED":
            messages.success(
                request,
                _("Payment successful. %(reference)s is confirmed.")
                % {"reference": booking.reference},
            )
        elif outcome.get("outcome") in {"IGNORED_DUPLICATE", "IGNORED_STALE"}:
            messages.info(request, _("This payment was already processed."))
        elif outcome.get("outcome") == "APPLIED" and booking.payment_status == "FAILED":
            messages.error(
                request,
                _("The payment could not be applied automatically. "
                  "Our team will reconcile it."),
            )
        elif outcome.get("outcome") == "APPLIED":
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


@csrf_exempt
@require_POST
def sslcommerz_ipn(request):
    """Provider IPN endpoint. Returns 200 for duplicates; 503 for retryable errors."""
    allowed, retry_after = check_sslcommerz_rate_limit(request, "ipn")
    if not allowed:
        response = HttpResponse(
            "Too many payment notification requests", status=429,
            content_type="text/plain",
        )
        response["Retry-After"] = str(retry_after)
        return response
    try:
        outcome = handle_sslcommerz_notification(request.POST.dict())
    except GatewayError:
        logger.warning("SSLCommerz IPN verification unavailable")
        return HttpResponse(
            "Temporary verification failure", status=503,
            content_type="text/plain",
        )
    if outcome.get("outcome") == "REJECTED":
        logger.warning(
            "SSLCommerz IPN rejected: %s", outcome.get("reason", "invalid notification")
        )
        return HttpResponse("Invalid notification", status=400, content_type="text/plain")
    return HttpResponse("OK", status=200, content_type="text/plain")
