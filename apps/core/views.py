"""Core views: storefront entry, role-aware dashboard, health and error pages."""
from __future__ import annotations

import logging
from datetime import date

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache

from apps.core.seo import jsonld, organisation
from apps.core.search import (
    unified_discovery,
    PREVIEW_LIMIT,
    unified_activities,
    unified_destinations,
    unified_guides,
    unified_hotels,
    unified_packages,
)
from django.views.decorators.http import require_GET

logger = logging.getLogger("atlas.core")


def home(request):
    """Storefront landing page with real, published catalogue content."""
    from apps.cms.services import featured_guides
    from apps.community.services import featured_experiences, featured_profiles
    from apps.destinations.models import Destination
    from apps.packages.models import PackageType
    from apps.packages.views import published_packages

    guides = list(featured_guides(limit=3))
    demo_profiles = list(featured_profiles(limit=4))
    demo_experiences = list(featured_experiences(limit=3))
    destinations = list(
        Destination.objects.filter(is_active=True).order_by("-is_featured", "sort_order")[:4]
    )
    packages = list(published_packages().order_by("-is_featured", "sort_order")[:6])
    context = {
        "featured_destinations": destinations,
        "featured_guides": guides,
        "featured_demo_profiles": demo_profiles,
        "featured_demo_experiences": demo_experiences,
        "featured_packages": packages,
        "form_destinations": Destination.objects.filter(is_active=True).order_by("name"),
        "package_types": PackageType.choices,
        "seo_title": str(_("Travel packages, destinations and custom itineraries")),
        "seo_description": str(_(
            "Atlas plans and sells curated travel packages across Bangladesh and "
            "selected international destinations, with day-by-day itineraries, "
            "transparent per-party pricing and human travel designers for custom trips."
        )),
        "seo_jsonld": jsonld(organisation()),
    }
    return render(request, "core/home.html", context)


def unified_search(request):
    """WP06.1 — unified discovery across the public catalogue."""
    from django.urls import reverse
    from django.utils.translation import gettext as _

    query = request.GET.get("q", "").strip()
    type_filter = request.GET.get("type", "").strip().lower()

    destinations = []
    packages = []
    hotels = []
    activities = []
    guides = []
    if type_filter in ("", "all", "destination", "destinations"):
        destinations = unified_destinations(query)
    if type_filter in ("", "all", "package", "packages"):
        packages = unified_packages(query)
    if type_filter in ("", "all", "hotel", "hotels"):
        hotels = unified_hotels(query)
    if type_filter in ("", "all", "activity", "activities"):
        activities = unified_activities(query)
    if type_filter in ("", "all", "guide", "guides"):
        guides = unified_guides(query)

    empty = not (destinations or packages or hotels or activities or guides)

    context = {
        "query": query,
        "type_filter": type_filter,
        "destinations": destinations,
        "packages": packages,
        "hotels": hotels,
        "activities": activities,
        "guides": guides,
        "preview_limit": PREVIEW_LIMIT,
        "empty": empty,
        "seo_title": str(_("Search travel destinations, packages, hotels, activities and guides")),
        "seo_description": str(_(
            "Search Atlas destinations, packages, hotels, activities and travel guides in one place."
        )),
    }
    return render(request, "core/search.html", context)


def discovery(request):
    """Phase 4 unified discovery across all customer product types."""
    from django.core.paginator import Paginator
    from django.utils.translation import gettext as _

    query = request.GET.get("q", "").strip()
    destination = request.GET.get("destination", "").strip()
    product_type = request.GET.get("type", "").strip()
    max_price = request.GET.get("max_price", "").strip()
    duration = request.GET.get("duration", "").strip()
    ordering = request.GET.get("ordering", "featured").strip()

    results = unified_discovery(
        query=query,
        destination=destination,
        product_type=product_type,
        max_price=max_price,
        duration=duration,
        ordering=ordering,
    )
    paginator = Paginator(results, 24)
    page = paginator.get_page(request.GET.get("page"))
    context = {
        "query": query,
        "destination": destination,
        "product_type": product_type,
        "max_price": max_price,
        "duration": duration,
        "ordering": ordering,
        "page_obj": page,
        "results": page.object_list,
        "total": paginator.count,
        "seo_title": str(_("Discover travel products")),
    }
    return render(request, "core/discovery.html", context)


@login_required
def dashboard(request):
    """Customer home: real trips, payments and enquiries for this account.

    Staff and agency users keep their existing landing surfaces. Everything
    below is scoped to ``request.user``; no counter is global.
    """
    user = request.user
    if user.is_staff:
        return redirect("core:staff_dashboard")
    if user.is_agency_user:
        return redirect("agencies:dashboard")

    from apps.bookings.models import Booking
    from apps.core.business_time import business_today
    from apps.quotes.models import QuoteRequest

    bookings = list(
        Booking.objects.filter(customer=user)
        .select_related("package_version__package", "hotel", "departure")
        .prefetch_related("package_version__package__destinations")
        .order_by("-created_at")
    )
    today = business_today()

    def trip_date(booking):
        return booking.departure_date or booking.check_in

    upcoming = [
        b for b in bookings
        if b.status in {"CONFIRMED", "IN_PROGRESS"}
        and (trip_date(b) is None or trip_date(b) >= today)
    ]
    upcoming.sort(key=lambda b: trip_date(b) or date.min)
    past = [
        b for b in bookings
        if b.status in {"COMPLETED", "CHECKED_OUT"}
        or (b.status in {"CONFIRMED", "IN_PROGRESS"}
            and trip_date(b) is not None and trip_date(b) < today)
    ]
    pending = [
        b for b in bookings
        if b.status in {"DRAFT", "PENDING_PAYMENT", "PAYMENT_RECEIVED_UNFULFILLED"}
    ]
    pending_payments = [
        b for b in bookings
        if b.status == "PENDING_PAYMENT" and b.outstanding_amount > 0
    ]
    outstanding_total = sum((b.outstanding_amount for b in pending_payments), 0)

    enquiry_qs = QuoteRequest.objects.filter(
        customer=user, status__in=["REQUESTED", "IN_REVIEW", "PROPOSED"]
    )
    enquiry_count = enquiry_qs.count()
    enquiries = list(
        enquiry_qs.select_related("package").order_by("-updated_at")[:5]
    )
    recent = sorted(bookings, key=lambda b: b.updated_at, reverse=True)[:5]

    context = {
        "upcoming_trips": upcoming[:3],
        "past_trips": past[:3],
        "pending_bookings": pending[:3],
        "pending_payments": pending_payments[:3],
        "outstanding_total": outstanding_total,
        "active_enquiries": enquiries,
        "recent_bookings": recent,
        "counts": {
            "upcoming": len(upcoming),
            "past": len(past),
            "pending": len(pending),
            "pending_payments": len(pending_payments),
            "enquiries": enquiry_count,
        },
        "has_any_booking": bool(bookings),
        "seo_title": str(_("Your Atlas account")),
    }
    with _customer_timezone(user):
        return render(request, "core/dashboard.html", context)


def _customer_timezone(user):
    """Display-only timezone preference as a context manager.

    Stored timestamps and business-date boundaries are never changed. The
    context restores the previous zone when the response is built, so one
    customer's preference cannot leak into another request.
    """
    from contextlib import nullcontext
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    from django.utils import timezone as dj_timezone

    zone = getattr(user, "timezone", "") or ""
    if not zone:
        return nullcontext()
    try:
        ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError):
        return nullcontext()
    return dj_timezone.override(zone)


@login_required
def staff_dashboard(request):
    """Operational overview. Counters are real queries, never placeholders."""
    if not request.user.is_staff:
        return redirect("core:dashboard")

    from apps.bookings.models import Booking
    from apps.inventory.models import InventoryHold
    from apps.payments.models import Payment
    from apps.quotes.models import QuoteRequest

    context = {
        "pending_payments": Payment.objects.filter(status="PENDING").count(),
        "bookings_today": Booking.objects.filter(
            created_at__date=__import__("django.utils.timezone", fromlist=["now"]).now().date()
        ).count(),
        "active_holds": InventoryHold.objects.filter(status="ACTIVE").count(),
        # A quote request is what operations triage; a Quote only exists once
        # someone has priced it, so counting Quote here was always zero.
        "open_quotes": QuoteRequest.objects.filter(
            status__in=["REQUESTED", "IN_REVIEW"]
        ).count(),
        "recent_bookings": (
            Booking.objects.select_related("customer").order_by("-created_at")[:8]
        ),
        "queues": [
            ("Quotes awaiting review", reverse("admin:quotes_quote_changelist")
             + "?status__exact=REQUESTED"),
            ("Payments to verify", reverse("admin:payments_payment_changelist")
             + "?status__exact=PENDING"),
            ("Refunds pending", reverse("admin:payments_refund_changelist")
             + "?status__exact=PENDING"),
            ("Holds expiring", reverse("admin:inventory_inventoryhold_changelist")
             + "?status__exact=ACTIVE"),
        ],
    }
    return render(request, "core/staff_dashboard.html", context)


@require_GET
@never_cache
def healthz(request):
    """Liveness: the process is up. Deliberately checks no dependencies."""
    return JsonResponse({"status": "ok", "service": "atlas", "version": "1.0.0"})


def _check_database() -> tuple[bool, str]:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return True, "ok"
    except Exception as exc:  # noqa: BLE001 - reported, not raised
        return False, str(exc)[:200]


def _check_cache() -> tuple[bool, str]:
    from django.core.cache import cache

    try:
        cache.set("atlas:readyz", "1", 10)
        ok = cache.get("atlas:readyz") == "1"
        return ok, "ok" if ok else "cache write/read mismatch"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)[:200]


def _check_broker() -> tuple[bool, str]:
    try:
        from atlas.celery import app as celery_app

        with celery_app.connection_for_read() as connection:
            connection.ensure_connection(max_retries=1, timeout=3)
        return True, "ok"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)[:200]


@require_GET
@never_cache
def readyz(request):
    """Readiness: every hard dependency answers before we report ready."""
    checks = {
        "database": _check_database(),
        "cache": _check_cache(),
        "broker": _check_broker(),
    }
    payload = {
        "status": "ok" if all(ok for ok, _ in checks.values()) else "degraded",
        "checks": {name: {"ok": ok, "detail": detail} for name, (ok, detail) in checks.items()},
        "environment": settings.DJANGO_ENV if hasattr(settings, "DJANGO_ENV") else "dev",
    }
    return JsonResponse(payload, status=200 if payload["status"] == "ok" else 503)


def error_403(request, exception=None):
    return render(request, "errors/403.html", status=403)


def error_404(request, exception=None):
    return render(request, "errors/404.html", status=404)


def error_500(request):
    return render(request, "errors/500.html", status=500)


@require_GET
def api_health(request):
    return JsonResponse({"status": "ok", "version": "1.0.0"})


@staff_member_required
def content_audit(request):
    """Read-only staff view listing incomplete content across the catalogue."""
    from apps.cms.models import BlogPost
    from apps.destinations.models import Destination
    from apps.packages.models import Package, PackageStatus

    type_filter = (request.GET.get("type") or "all").strip().lower()
    rows = []

    def add_row(kind, obj, name, slug, missing, schema_gaps):
        rows.append({
            "kind": kind,
            "name": name,
            "slug": slug,
            "missing": missing,
            "schema_gaps": schema_gaps,
            "incomplete": bool(missing),
        })

    if type_filter in ("all", "destination", "destinations"):
        for destination in Destination.objects.all().order_by("name"):
            missing = []
            if not (destination.meta_title or "").strip():
                missing.append("SEO title")
            if not (destination.meta_description or "").strip():
                missing.append("SEO description")
            if not destination.hero_image:
                missing.append("Hero image")
            if not (destination.name_bn or "").strip() or not (destination.short_description_bn or "").strip():
                missing.append("Bengali content")
            if not (destination.short_description or "").strip() or not (destination.description or "").strip():
                missing.append("Destination details")
            schema_gaps = ["Bengali SEO fields (D1)"]
            add_row("Destination", destination, destination.display_name, destination.slug,
                    missing, schema_gaps)

    if type_filter in ("all", "package", "packages"):
        for package in Package.objects.all().order_by("name"):
            missing = []
            if not (package.meta_title or "").strip():
                missing.append("SEO title")
            if not (package.meta_description or "").strip():
                missing.append("SEO description")
            if not package.hero_image:
                missing.append("Hero image")
            if not (package.name_bn or "").strip() or not (package.summary_bn or "").strip():
                missing.append("Bengali content")
            if not package.destinations.exists():
                missing.append("Destination links")
            version = package.published_version
            if version is None or not version.days.exists():
                missing.append("Itinerary")
            if hasattr(package, "guides") and not package.guides.exists():
                missing.append("Guide associations")
            schema_gaps = ["Bengali SEO fields (D1)"]
            add_row("Package", package, package.display_name, package.slug,
                    missing, schema_gaps)

    if type_filter in ("all", "guide", "guides"):
        for guide in BlogPost.objects.all().order_by("-created_at"):
            missing = []
            if not (guide.meta_title or "").strip():
                missing.append("SEO title")
            if not (guide.meta_description or "").strip():
                missing.append("SEO description")
            if not guide.hero_image:
                missing.append("Hero image")
            elif not (guide.hero_image_alt or "").strip():
                missing.append("Image alt text")
            if not (guide.title_bn or "").strip() or not (guide.excerpt_bn or "").strip():
                missing.append("Bengali content")
            if not guide.destinations.exists() and not guide.packages.exists():
                missing.append("Catalogue links")
            add_row("Guide", guide, guide.display_title, guide.slug,
                    missing, [])

    incomplete_count = sum(1 for row in rows if row["incomplete"])
    complete_count = len(rows) - incomplete_count

    context = {
        "rows": rows,
        "type_filter": type_filter,
        "incomplete_count": incomplete_count,
        "complete_count": complete_count,
        "seo_title": "Content completeness audit",
        "seo_description": "Staff-only read-only audit of incomplete content.",
        "seo_robots": "noindex,nofollow",
        "seo_jsonld": "",
    }
    return render(request, "core/content_audit.html", context)


# -- Public marketing pages -------------------------------------------------
def about(request):
    """About Atlas. Only verified, repository-backed facts are shown."""
    from django.utils.translation import gettext as __

    context = {
        "seo_title": __("About Atlas"),
        "seo_description": __(
            "Atlas is a Bangladesh-based travel marketplace for packages, hotel "
            "stays and custom itineraries, with instant booking and written quotes."
        ),
        "seo_jsonld": jsonld(organisation()),
        "owner_input_required": [
            __("Registered company name, registration number and address"),
            __("Founding year, team size and office locations"),
            __("Trade licences, IATA/ATAB membership numbers and insurance details"),
            __("Approved brand story, photography and press assets"),
        ],
    }
    return render(request, "core/about.html", context)


def contact(request):
    """Contact page. The form really sends mail through Django's email backend."""
    from django.contrib import messages
    from django.core.mail import send_mail
    from django.utils.translation import gettext as __

    from apps.core.forms import ContactForm

    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        subject = __("Website enquiry: %(subject)s") % {"subject": form.cleaned_data["subject"]}
        body = "\n".join([
            __("Name") + f": {form.cleaned_data['name']}",
            __("Email") + f": {form.cleaned_data['email']}",
            __("Phone") + f": {form.cleaned_data.get('phone') or '—'}",
            "",
            form.cleaned_data["message"],
            "",
            __("Sent from the Atlas contact form."),
        ])
        try:
            send_mail(
                subject,
                body,
                settings.DEFAULT_FROM_EMAIL,
                [settings.ATLAS.get("SUPPORT_EMAIL", settings.DEFAULT_FROM_EMAIL)],
                fail_silently=False,
            )
        except Exception:  # noqa: BLE001 - report, never pretend success
            logger.exception("Contact form delivery failed")
            messages.error(
                request,
                __("We could not send your message right now. Please email us directly."),
            )
        else:
            messages.success(
                request,
                __("Thank you. Your message has been sent and our team will reply by email."),
            )
            return redirect("core:contact")

    context = {
        "form": form,
        "seo_title": __("Contact Atlas"),
        "seo_description": __(
            "Contact Atlas about packages, hotel stays, custom itineraries or an existing booking."
        ),
    }
    return render(request, "core/contact.html", context)
