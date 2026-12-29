"""Customer package discovery, details and the instant-booking entry point."""
from __future__ import annotations

import uuid
from datetime import date

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.bookings.models import Booking
from apps.bookings.services import create_package_booking
from django.core.exceptions import PermissionDenied, ValidationError

from apps.core.business_time import business_today
from apps.core.exceptions import DepartureOnRequest, InsufficientInventory, PriceBookNotFound
from apps.core.i18n import localized
from apps.core.seo import breadcrumbs, jsonld, product_offer, site_url, tourist_trip
from apps.destinations.models import Destination
from apps.pricing.models import PriceSegment

from .models import Package, PackageStatus, PackageType, VersionStatus
from .services import capacity_for_mix, itinerary_days, price_party


def published_packages():
    """Public storefront: both the package and its current version are published."""
    return (
        Package.objects.filter(
            Q(
                status=PackageStatus.PUBLISHED,
                current_version__isnull=False,
                current_version__status=VersionStatus.PUBLISHED,
            )
            | Q(
                is_sample=True,
                status=PackageStatus.DRAFT,
                versions__status=VersionStatus.DRAFT,
            )
        )
        .distinct()
        .select_related("current_version__cost_sheet__pricing", "category")
        .prefetch_related("destinations")
    )


def package_list(request):
    query = request.GET.get("q", "").strip()
    destination = request.GET.get("destination", "").strip()
    ptype = request.GET.get("type", "").strip()
    duration = request.GET.get("duration", "").strip()
    max_price = request.GET.get("max_price", "").strip()
    ordering = request.GET.get("sort", "featured")

    published_qs = published_packages()
    published_count = published_qs.count()
    # Actual (booking-ready) published packages, used for the pricing disclaimer.
    real_published_count = Package.objects.filter(
        status=PackageStatus.PUBLISHED,
        current_version__isnull=False,
        current_version__status=VersionStatus.PUBLISHED,
    ).count()
    qs = published_qs
    if query:
        qs = qs.filter(
            Q(name__icontains=query) | Q(summary__icontains=query)
            | Q(description__icontains=query) | Q(code__icontains=query)
        )
    if destination:
        qs = qs.filter(destinations__slug=destination)
    if ptype in PackageType.values:
        qs = qs.filter(package_type=ptype)
    if duration == "short":
        qs = qs.filter(current_version__duration_days__lte=4)
    elif duration == "medium":
        qs = qs.filter(current_version__duration_days__gte=5,
                       current_version__duration_days__lte=8)
    elif duration == "long":
        qs = qs.filter(current_version__duration_days__gte=9)

    packages = list(qs.distinct())
    if max_price:
        try:
            ceiling = float(max_price)
            packages = [p for p in packages if p.from_price and float(p.from_price) <= ceiling]
        except ValueError:
            pass

    if ordering == "price_low":
        packages.sort(key=lambda p: p.from_price or 0)
    elif ordering == "price_high":
        packages.sort(key=lambda p: -(p.from_price or 0))
    elif ordering == "duration":
        packages.sort(key=lambda p: -p.duration_days)
    else:
        packages.sort(key=lambda p: (-int(p.is_featured), p.sort_order))

    paginator = Paginator(packages, 9)
    page = paginator.get_page(request.GET.get("page"))

    return render(request, "packages/list.html", {
        "page_obj": page,
        "packages": page.object_list,
        "seo_title": str(_("Travel packages — curated itineraries being prepared")),
        "seo_description": str(_(
            "Atlas is preparing curated travel packages. Itineraries, departure "
            "dates, and prices are confirmed before publication. Request a "
            "custom itinerary in the meantime."
        )),
        "seo_jsonld": jsonld(breadcrumbs([
            (str(_("Home")), "/"),
            (str(_("Packages")), reverse("packages:list")),
        ])),
        "query": query,
        "destination": destination,
        "ptype": ptype,
        "duration": duration,
        "max_price": max_price,
        "ordering": ordering,
        "destinations": Destination.objects.filter(is_active=True).order_by("name"),
        "package_types": PackageType.choices,
        "total": paginator.count,
        "published_count": published_count,
        "has_published_packages": real_published_count > 0,
        "has_published": published_count > 0,
        "total_published": real_published_count,
    })


def package_detail(request, slug: str):
    package = get_object_or_404(
        published_packages().prefetch_related(
            "destinations", "current_version__days",
            "current_version__hotel_components__hotel",
            "current_version__hotel_components__room_type",
            "current_version__transport_components__service",
            "current_version__activity_components__activity",
            "current_version__meal_components__restaurant",
            "current_version__guide_components__guide",
        ),
        slug=slug,
    )
    version = package.published_version
    if version is None:
        messages.error(request, _("This package is not available for booking yet."))
        return redirect("packages:list")

    departures = version.departures.filter(
        status__in=["SCHEDULED", "ON_REQUEST"], departure_date__gte=business_today()
    ).order_by("departure_date")

    selected_departure = None
    departure_id = request.GET.get("departure")
    if departure_id:
        selected_departure = departures.filter(pk=departure_id).first()
    if selected_departure is None:
        selected_departure = departures.first()

    # A dated departure is "priced" only when an active published price book
    # covers its travel date (A-06-16, BR-PRC-36). The catalogue list price is
    # never a substitute: an uncovered date is reachable through Request a
    # Quote only. Any other pricing fault must still surface instead of being
    # hidden behind a price-less page.
    price = capacity = None
    priced = False
    if selected_departure is not None:
        try:
            price = price_party(
                version, departure=selected_departure, parties=1,
                adults=version.party_adults, children=version.party_children,
                segment=PriceSegment.B2B if request.user.is_authenticated
                and getattr(request.user, "agency_memberships", None)
                and request.user.agency_memberships.exists() else PriceSegment.B2C,
            )
            priced = True
        except PriceBookNotFound:
            price = None
        capacity = capacity_for_mix(version, selected_departure,
                                    adults=version.party_adults,
                                    children=version.party_children)

    coverage_missing = selected_departure is not None and not priced
    sold_out = bool(capacity is not None and capacity.get("sellable_parties", 0) <= 0)

    title = localized(package.name, package.name_bn)
    summary = localized(package.summary, package.summary_bn)
    description = localized(package.meta_description, "") or summary or localized(
        package.description, package.description_bn
    )[:160]
    itinerary = itinerary_days(version)
    offer_price = price["unit_price"] if priced else None
    seo_title = package.meta_title.strip() or title
    seo_payload = [
        breadcrumbs([
            (str(_("Home")), "/"),
            (str(_("Packages")), reverse("packages:list")),
            (title, package.get_absolute_url()),
        ]),
    ]
    # Structured data may only claim an offer when a dated departure is both
    # priced and eligible for instant booking. ON_REQUEST (PRE-2A-01), an
    # uncovered date and a sold-out departure never emit an Offer.
    if (not package.is_sample and selected_departure is not None and priced
            and selected_departure.status != "ON_REQUEST" and not sold_out):
        seo_payload.append(product_offer(
            name=title,
            description=description,
            url=package.get_absolute_url(),
            price=offer_price,
            currency="BDT",
            available=bool(selected_departure.is_bookable),
            category=str(_("Travel package")),
        ))
    # TouristTrip structured data from the existing itinerary (Phase 03C).
    if itinerary:
        seo_payload.append(tourist_trip(
            name=title,
            description=description,
            url=package.get_absolute_url(),
            itinerary=[
                {"number": entry["number"], "title": entry["title"],
                 "description": entry["description"]}
                for entry in itinerary
            ],
            image=site_url() + package.hero_image.url if package.hero_image else None,
        ))

    from apps.cms.services import guides_for_package

    return render(request, "packages/detail.html", {
        "package": package,
        "version": version,
        "related_guides": list(guides_for_package(package, limit=3)),
        "days": version.days.all(),
        "itinerary_days": itinerary,
        "hotel_components": version.hotel_components.select_related("hotel", "room_type"),
        "departures": departures,
        "selected_departure": selected_departure,
        "price": price,
        "priced": priced,
        "coverage_missing": coverage_missing,
        "sold_out": sold_out,
        "capacity": capacity,
        "max_parties": 9,
        # One token per rendered booking form: a double submit replays the
        # booking instead of creating a second one.
        "idempotency_key": uuid.uuid4().hex,
        "seo_title": seo_title,
        "seo_description": description,
        "seo_type": "product",
        "seo_image": site_url() + package.hero_image.url if package.hero_image else None,
        "seo_image_alt": (package.display_hero_alt or None) if package.hero_image else None,
        "seo_jsonld": jsonld(seo_payload),
    })


@login_required
@require_POST
def book_package(request, slug: str):
    package = get_object_or_404(published_packages(), slug=slug)
    version = package.published_version
    if version is None:
        messages.error(request, _("This package is not bookable."))
        return redirect("packages:detail", slug=slug)

    if version.status != VersionStatus.PUBLISHED:
        messages.error(request, _("This package is not available for booking yet."))
        return redirect("packages:detail", slug=slug)
    departure = get_object_or_404(version.departures, pk=request.POST.get("departure"))
    if departure.status in {"CANCELLED", "SOLD_OUT", "COMPLETED"}:
        messages.error(request, _("That departure is not open for booking."))
        return redirect(f"{package.get_absolute_url()}?departure={departure.pk}")
    try:
        parties = max(1, min(int(request.POST.get("parties", 1)), 9))
    except ValueError:
        parties = 1
    adults = request.POST.get("adults")
    children = request.POST.get("children")
    adults = int(adults) if adults else version.party_adults * parties
    children = int(children) if children else version.party_children * parties

    # An active agency membership books at the contracted B2B price.
    membership = request.user.agency_memberships.filter(is_active=True).select_related(
        "agency"
    ).first()

    try:
        booking = create_package_booking(
            customer=request.user,
            version=version,
            departure=departure,
            agency=membership.agency if membership else None,
            parties=parties,
            adults=adults,
            children=children,
            contact_name=request.POST.get("contact_name") or request.user.get_full_name(),
            contact_email=request.POST.get("contact_email") or request.user.email,
            contact_phone=request.POST.get("contact_phone", ""),
            special_requests=request.POST.get("special_requests", ""),
            coupon_code=request.POST.get("coupon_code", ""),
            idempotency_key=request.POST.get("idempotency_key") or None,
            actor=request.user,
        )
    except DepartureOnRequest as exc:
        # PRE-2A-01 (OD-01): an on-request departure is enquiry-only, so send
        # the customer to the real quote form instead of a dead end.
        messages.info(request, str(exc))
        return redirect(f"{reverse('quotes:request')}?package={package.pk}")
    except PriceBookNotFound:
        # A departure outside every active price book (for example a date the
        # current season's book does not cover) must not raise a 500: the
        # catalogue can show it, so send the customer to the human path.
        messages.error(
            request,
            _("This departure cannot be priced online right now. Request a quote "
              "and our travel designers will confirm the price before you pay."),
        )
        return redirect(f"{reverse('quotes:request')}?package={package.pk}")
    except (InsufficientInventory, ValidationError, ValueError) as exc:
        messages.error(request, str(exc) or _("That departure cannot take this party size."))
        return redirect(f"{package.get_absolute_url()}?departure={departure.pk}")

    messages.success(request, _("Booking %(reference)s created. Complete payment to confirm.") % {"reference": booking.reference})
    return redirect("bookings:pay", reference=booking.reference)


@staff_member_required
def package_preview(request, public_id: str):
    """Staff-only preview of an unpublished package; never indexed."""
    if not (
        request.user.has_perm("packages.change_package")
        or request.user.has_perm("packages.view_package")
        or request.user.is_superuser
    ):
        raise PermissionDenied("Package preview requires package access.")
    package = get_object_or_404(
        Package.objects.prefetch_related(
            "destinations", "current_version__days",
            "current_version__hotel_components__hotel",
            "current_version__hotel_components__room_type",
        ),
        public_id=public_id,
    )
    version = package.current_version
    if version is None:
        version = package.versions.order_by("-version_number").first()
    if version is None:
        messages.error(request, _("This package has no version to preview."))
        return redirect("packages:list")

    from apps.cms.services import guides_for_package

    related_guides = list(guides_for_package(package, limit=3))
    itinerary = itinerary_days(version)
    hotel_components = version.hotel_components.select_related("hotel", "room_type")
    title = localized(package.name, package.name_bn)
    summary = localized(package.summary, package.summary_bn)
    description = localized(package.meta_description, "") or summary or localized(
        package.description, package.description_bn
    )[:160]
    seo_title = package.meta_title.strip() or title

    return render(request, "packages/detail.html", {
        "package": package,
        "version": version,
        "related_guides": related_guides,
        "days": version.days.all(),
        "itinerary_days": itinerary,
        "hotel_components": hotel_components,
        "departures": version.departures.all(),
        "selected_departure": None,
        "price": None,
        "priced": False,
        "coverage_missing": False,
        "sold_out": False,
        "capacity": None,
        "max_parties": 9,
        "idempotency_key": uuid.uuid4().hex,
        "preview": True,
        "seo_title": seo_title,
        "seo_description": description,
        "seo_type": "product",
        "seo_image": site_url() + package.hero_image.url if package.hero_image else None,
        "seo_image_alt": (package.display_hero_alt or None) if package.hero_image else None,
        "seo_robots": "noindex,nofollow",
        "seo_jsonld": "",
    })
