"""Quote request pages for customers and agency staff."""
from __future__ import annotations

import uuid
from datetime import date

from django.contrib import messages
from django.utils.translation import gettext as _
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.destinations.models import Destination
from apps.packages.models import Package, PackageDeparture, PackageStatus

from .models import Quote, QuoteRequest
from .services import QuoteAlreadyAccepted, accept_and_convert_quote, create_request


def _parse_iso_date(value: str | None) -> date | None:
    """A posted date, or None when it is blank or not an ISO date."""
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def quote_request(request):
    packages = Package.objects.filter(status=PackageStatus.PUBLISHED).order_by("name")
    destinations = Destination.objects.filter(is_active=True).order_by("name")

    if request.method == "POST":
        data = {
            "package_id": request.POST.get("package") or None,
            "destination_id": request.POST.get("destination") or None,
            "contact_name": request.POST.get("contact_name", "").strip(),
            "contact_email": request.POST.get("contact_email", "").strip(),
            "contact_phone": request.POST.get("contact_phone", "").strip(),
            "travel_date": request.POST.get("travel_date") or None,
            "return_date": request.POST.get("return_date") or None,
            "adults": int(request.POST.get("adults") or 2),
            "children": int(request.POST.get("children") or 0),
            "currency": request.POST.get("currency", "BDT"),
            "message": request.POST.get("message", "").strip(),
        }
        budget = request.POST.get("budget_amount")
        data["budget_amount"] = budget or None
        travel = _parse_iso_date(data["travel_date"])
        back = _parse_iso_date(data["return_date"])
        if ((data["travel_date"] and travel is None)
                or (data["return_date"] and back is None)):
            messages.error(request, _("Enter valid travel and return dates."))
        elif travel and back and back < travel:
            # An impossible window would reach a designer as an unworkable brief.
            messages.error(request, _("The return date cannot be before the travel date."))
        elif not data["contact_name"] or not data["contact_email"]:
            messages.error(request, _("Please give us your name and email so we can reply."))
        else:
            quote_request_obj = create_request(
                data=data,
                customer=request.user if request.user.is_authenticated else None,
                idempotency_key=request.POST.get("idempotency_key") or None,
            )
            messages.success(
                request,
                _("Request %(reference)s received. Our travel designers reply "
                  "within one business day.") % {"reference": quote_request_obj.reference},
            )
            return redirect("quotes:request")
    # The package detail page links here with the selected departure so the
    # customer does not retype dates they already chose.
    initial_travel_date = initial_return_date = ""
    departure_id = request.GET.get("departure", "")
    if departure_id.isdigit():
        departure = PackageDeparture.objects.filter(pk=departure_id).first()
        if departure is not None:
            initial_travel_date = departure.departure_date.isoformat()
            initial_return_date = departure.return_date.isoformat()
    return render(request, "quotes/request.html", {
        "packages": packages,
        "destinations": destinations,
        "selected_package": request.GET.get("package", ""),
        "initial_travel_date": initial_travel_date,
        "initial_return_date": initial_return_date,
        # One token per rendered form: a double submit replays instead of
        # filing a second request.
        "idempotency_key": uuid.uuid4().hex,
    })


def my_quotes(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    requests_qs = (
        QuoteRequest.objects.filter(customer=request.user)
        .select_related("package")
        .prefetch_related("quotes")
        .order_by("-updated_at")
    )
    page = Paginator(requests_qs, 10).get_page(request.GET.get("page"))
    rows = []
    for quote_request in page.object_list:
        latest = quote_request.latest_quote
        latest_update = quote_request.updated_at
        if latest is not None and latest.updated_at > latest_update:
            latest_update = latest.updated_at
        rows.append({
            "request": quote_request,
            "latest_quote": latest,
            "latest_update": latest_update,
        })
    return render(request, "quotes/my_quotes.html", {
        "rows": rows,
        "requests": page.object_list,
        "page_obj": page,
        "total": page.paginator.count,
    })


def quote_detail(request, reference: str):
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    quote_request_obj = get_object_or_404(QuoteRequest, reference=reference)
    if quote_request_obj.customer_id != request.user.pk and not request.user.is_staff:
        messages.error(request, _("That quote does not belong to your account."))
        return redirect("quotes:my_quotes")
    quote = quote_request_obj.quotes.order_by("-version_number").first()
    return render(request, "quotes/detail.html", {"request_obj": quote_request_obj,
                                                  "quote": quote,
                                                  "today": timezone.localdate()})


def accept(request, reference: str):
    if request.method != "POST":
        return redirect("quotes:my_quotes")
    quote = get_object_or_404(Quote, reference=reference)
    if quote.request.customer_id != request.user.pk and not request.user.is_staff:
        messages.error(request, _("That quote does not belong to your account."))
        return redirect("quotes:my_quotes")
    try:
        # One atomic operation: lock, re-check, accept and convert. A repeated
        # request returns the same booking instead of creating a second one.
        booking, created = accept_and_convert_quote(
            quote,
            customer=quote.request.customer or request.user,
            contact_name=quote.request.contact_name,
            contact_email=quote.request.contact_email,
            contact_phone=quote.request.contact_phone,
            actor=request.user,
        )
    except QuoteAlreadyAccepted as exc:
        messages.info(request, str(exc))
        if exc.booking is not None:
            return redirect("bookings:detail", reference=exc.booking.reference)
        return redirect("quotes:detail", reference=quote.request.reference)
    except Exception as exc:  # noqa: BLE001 - surfaced to the customer
        messages.error(request, str(exc))
    else:
        message = (
            f"Quote accepted — booking {booking.reference} created. "
            "Complete payment to confirm your trip."
            if created else
            f"This quote was already accepted — booking {booking.reference} "
            "is waiting for payment."
        )
        messages.success(request, message)
        return redirect("bookings:pay", reference=booking.reference)
    return redirect("quotes:detail", reference=quote.request.reference)
