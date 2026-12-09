"""Core views: storefront entry, role-aware dashboard, health and error pages."""
from __future__ import annotations

import logging

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache

from apps.core.seo import jsonld, organisation
from apps.core.search import (
    PREVIEW_LIMIT,
    unified_destinations,
    unified_hotels,
    unified_packages,
)
from django.views.decorators.http import require_GET

logger = logging.getLogger("atlas.core")


def home(request):
    """Storefront landing page with real, published catalogue content."""
    from apps.cms.services import featured_guides
    from apps.destinations.models import Destination
    from apps.packages.models import PackageType
    from apps.packages.views import published_packages

    guides = list(featured_guides(limit=3))
    destinations = list(
        Destination.objects.filter(is_active=True).order_by("-is_featured", "sort_order")[:4]
    )
    packages = list(published_packages().order_by("-is_featured", "sort_order")[:6])
    context = {
        "featured_destinations": destinations,
        "featured_guides": guides,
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
    """WP06.1 — unified discovery across destinations, packages and hotels."""
    from django.urls import reverse
    from django.utils.translation import gettext as _

    query = request.GET.get("q", "").strip()
    type_filter = request.GET.get("type", "").strip().lower()

    destinations = []
    packages = []
    hotels = []
    if type_filter in ("", "all", "destination", "destinations"):
        destinations = unified_destinations(query)
    if type_filter in ("", "all", "package", "packages"):
        packages = unified_packages(query)
    if type_filter in ("", "all", "hotel", "hotels"):
        hotels = unified_hotels(query)

    empty = not (destinations or packages or hotels)

    context = {
        "query": query,
        "type_filter": type_filter,
        "destinations": destinations,
        "packages": packages,
        "hotels": hotels,
        "preview_limit": PREVIEW_LIMIT,
        "empty": empty,
        "seo_title": str(_("Search travel destinations, packages and hotels")),
        "seo_description": str(_(
            "Search Atlas destinations, travel packages and hotels in one place."
        )),
    }
    return render(request, "core/search.html", context)


@login_required
def dashboard(request):
    """Route each role to the surface it actually works in."""
    user = request.user
    if user.is_staff:
        return redirect("core:staff_dashboard")
    if user.is_agency_user:
        return redirect("agencies:dashboard")
    return redirect("bookings:my_bookings")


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
