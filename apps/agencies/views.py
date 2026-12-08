"""Agency portal: dashboard, booking list, KYC status and ledger statement.

Every view resolves the agency from the caller's membership, never from a
query parameter, and the statement is read from the credit ledger, which is
the financial source of truth.
"""
from __future__ import annotations

from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpResponse
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_http_methods


def _membership_or_none(request):
    if not request.user.is_authenticated:
        return None
    return (
        request.user.agency_memberships.filter(is_active=True)
        .select_related("agency")
        .first()
    )


@login_required
def agency_dashboard(request):
    membership = _membership_or_none(request)
    if membership is None:
        messages.error(request, _("Your account is not linked to an agency."))
        return redirect("core:dashboard")

    from apps.agencies.kyc import KycSubmission
    from apps.bookings.models import Booking

    agency = membership.agency
    bookings = Booking.objects.filter(agency=agency)
    context = {
        "membership": membership,
        "agency": agency,
        "booking_count": bookings.count(),
        "confirmed_count": bookings.filter(status="CONFIRMED").count(),
        "recent_bookings": bookings.order_by("-created_at")[:8],
        "available_credit": agency.available_credit,
        # The agency sees its own KYC status without an admin edit; the
        # review decision itself stays with the staff reviewer.
        "kyc_submission": (KycSubmission.objects.filter(agency=agency)
                          .order_by("-created_at").first()),
    }
    return render(request, "agencies/dashboard.html", context)


@login_required
def agency_bookings(request):
    membership = _membership_or_none(request)
    if membership is None:
        return redirect("agencies:dashboard")

    from apps.bookings.models import Booking

    qs = (
        Booking.objects.filter(agency=membership.agency)
        .select_related("customer")
        .order_by("-created_at")
    )
    status = request.GET.get("status", "").strip()
    if status:
        qs = qs.filter(status=status)
    paginator = Paginator(qs, 20)
    page = paginator.get_page(request.GET.get("page"))
    return render(request, "agencies/bookings.html", {
        "membership": membership,
        "agency": membership.agency,
        "page_obj": page,
        "bookings": page.object_list,
        "status": status,
        "statuses": [c for c in Booking._meta.get_field("status").choices],
    })


def _ledger_csv(agency, statement, entries) -> HttpResponse:
    """The statement as CSV: the same ledger total, one row per entry."""
    import csv

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    today = timezone.localdate().isoformat()
    response["Content-Disposition"] = (
        f'attachment; filename="atlas-credit-statement-{agency.code}-{today}.csv"')
    writer = csv.writer(response)
    writer.writerow(["agency", agency.code, "currency", agency.currency])
    writer.writerow(["limit", statement["limit"], "outstanding",
                     statement["outstanding"], "available", statement["available"]])
    writer.writerow([])
    writer.writerow(["reference", "created_at", "kind", "direction", "amount",
                     "signed_amount", "balance_after", "booking", "reason"])
    for entry in reversed(entries):
        writer.writerow([
            entry.reference, entry.created_at.isoformat(), entry.entry_kind,
            entry.direction, entry.amount, entry.signed_amount,
            entry.balance_after,
            entry.booking.reference if entry.booking_id else "",
            entry.reason.replace("\n", " "),
        ])
    return response


@login_required
def agency_statement(request):
    membership = _membership_or_none(request)
    if membership is None:
        return redirect("agencies:dashboard")
    if not (membership.can_view_financials or membership.role in {"AGENCY_OWNER", "AGENCY_FINANCE"}):
        messages.error(request, _("You do not have access to agency financials."))
        return redirect("agencies:dashboard")

    from apps.agencies.kyc import CreditLedgerEntry
    from apps.agencies.services import ledger_statement
    from apps.payments.models import PaymentAllocation

    agency = membership.agency
    statement = ledger_statement(agency)
    entries = list(
        CreditLedgerEntry.objects.filter(agency=agency)
        .select_related("booking")
        .order_by("-created_at")[:500]
    )
    if request.GET.get("format") == "csv":
        return _ledger_csv(agency, statement, entries)

    allocations = (
        PaymentAllocation.objects.filter(booking__agency=agency, kind="BOOKING")
        .select_related("booking", "payment")
        .order_by("-created_at")[:200]
    )
    total_billed = sum((a.booking.total_amount for a in allocations), Decimal("0.00"))
    total_paid = sum((a.amount for a in allocations), Decimal("0.00"))
    return render(request, "agencies/statement.html", {
        "membership": membership,
        "agency": agency,
        "statement": statement,
        "entries": entries,
        "allocations": allocations,
        "total_billed": total_billed,
        "total_paid": total_paid,
        "outstanding": statement["outstanding"],
    })


@login_required
@require_http_methods(["GET", "POST"])
def agency_kyc(request):
    """SW-15: submit and track the agency's KYC bundle from the portal.

    The portal only collects and displays; ``submit_kyc`` owns validation,
    private storage, duplicate-byte refusal, the one-open-submission rule and
    the audit trail. Documents are never served from this page: the existing
    signed-link endpoint remains the only way to read one back.
    """
    membership = _membership_or_none(request)
    if membership is None:
        messages.error(request, _("Your account is not linked to an agency."))
        return redirect("core:dashboard")

    from apps.agencies.forms import KycSubmissionForm
    from apps.agencies.kyc import KycSubmission
    from apps.agencies.services import (
        OPEN_KYC_STATUSES,
        AccessDenied,
        AgencyNotApproved,
        StateConflict,
        submit_kyc,
    )

    agency = membership.agency
    submissions = KycSubmission.objects.filter(agency=agency).order_by("-created_at")
    open_submission = submissions.filter(
        status__in=[s.value for s in OPEN_KYC_STATUSES]).first()
    latest = open_submission or submissions.first()
    can_submit = agency.status in {"PENDING", "ACTIVE"} and open_submission is None

    form = KycSubmissionForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if not can_submit:
            messages.error(
                request,
                _("A submission is already under review; you cannot start another one."),
            )
            return redirect("agencies:kyc")
        if form.is_valid():
            try:
                submission = submit_kyc(
                    agency, actor=request.user, documents=form.documents()
                )
            except AgencyNotApproved as exc:
                messages.error(request, str(exc))
            except StateConflict as exc:
                messages.error(request, str(exc))
            except AccessDenied as exc:
                messages.error(request, str(exc))
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
            else:
                messages.success(
                    request,
                    _("Your KYC documents were submitted for review (%(reference)s).") % {
                        "reference": submission.request_reference,
                    },
                )
                return redirect("agencies:dashboard")

    return render(request, "agencies/kyc.html", {
        "membership": membership,
        "agency": agency,
        "form": form,
        "submission": latest,
        "can_submit": can_submit,
        "documents": latest.documents.order_by("created_at") if latest else [],
    })


@login_required
def agency_kyc_document(request, token):
    """Serve one private KYC file through a signed link and an access check.

    A member of another agency gets a 404, exactly like a missing document,
    and the file is never served from a public URL.
    """
    from apps.agencies.services import NotFound as AgencyNotFound
    from apps.agencies.services import resolve_document_token
    from apps.core.files import private_storage

    try:
        document = resolve_document_token(token, actor=request.user, max_age=900)
    except AgencyNotFound as exc:
        raise Http404("Document not found.") from exc
    content_type = {"pdf": "application/pdf", "png": "image/png",
                    "jpeg": "image/jpeg",
                    "webp": "image/webp"}.get(document.detected_kind,
                                               "application/octet-stream")
    response = FileResponse(
        open(private_storage().path(document.storage_name), "rb"),
        content_type=content_type,
    )
    filename = (document.original_filename or "document").replace('"', "")
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    response["Cache-Control"] = "private, no-store"
    return response
