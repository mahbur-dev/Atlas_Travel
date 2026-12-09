"""Storefront hotel pages: search, details, room availability and pricing."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.core.i18n import localized
from apps.core.seo import breadcrumbs, jsonld, lodging_business, site_url
from apps.destinations.models import Destination
from apps.hotels.models import HotelFacility, HotelStatus, MealPlan, PropertyType, RoomType
from apps.hotels.services import (
    hotel_queryset,
    nights_between,
    rooms_required,
    search_hotels,
    stay_price_breakdown,
)

DATE_FORMAT = "%Y-%m-%d"


def _parse_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _int(raw, default: int, minimum: int = 0, maximum: int = 20) -> int:
    try:
        return max(minimum, min(int(raw), maximum))
    except (TypeError, ValueError):
        return default


def hotel_list(request):
    query = request.GET.get("q", "").strip()
    destination_slug = request.GET.get("destination", "").strip()
    check_in = _parse_date(request.GET.get("check_in"))
    check_out = _parse_date(request.GET.get("check_out"))
    adults = _int(request.GET.get("adults"), 2, 1, 12)
    children = _int(request.GET.get("children"), 0, 0, 8)
    min_star = _int(request.GET.get("min_star"), 0, 0, 5) or None
    property_type = request.GET.get("property_type", "").strip()
    facility_slugs = [s for s in request.GET.getlist("facility") if s]
    ordering = request.GET.get("sort", "recommended")

    if check_in and check_out and check_out <= check_in:
        messages.error(request, _("Check-out must be after check-in."))
        check_out = None

    qs = search_hotels(
        query,
        destination_slug=destination_slug,
        min_star=min_star,
        facility_slugs=facility_slugs,
        property_type=property_type,
        ordering=ordering,
    )

    availability_by_hotel: dict[int, int] = {}
    nights = nights_between(check_in, check_out) if check_in and check_out else []
    if nights:
        from apps.inventory.services import hotel_availability

        hotel_ids = list(qs.values_list("pk", flat=True))
        availability_by_hotel = hotel_availability(hotel_ids, check_in, check_out, adults, children)
        qs = qs.filter(pk__in=[pk for pk, rooms in availability_by_hotel.items() if rooms > 0])

    paginator = Paginator(qs, 9)
    page = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page,
        "hotels": page.object_list,
        "query": query,
        "destination_slug": destination_slug,
        "check_in": check_in.isoformat() if check_in else "",
        "check_out": check_out.isoformat() if check_out else "",
        "adults": adults,
        "children": children,
        "min_star": min_star or "",
        "property_type": property_type,
        "selected_facilities": facility_slugs,
        "ordering": ordering,
        "destinations": Destination.objects.filter(is_active=True).order_by("name"),
        "facilities": HotelFacility.objects.filter(is_filterable=True),
        "property_types": PropertyType.choices,
        "availability": availability_by_hotel,
        "nights": len(nights),
        "total": paginator.count,
        "seo_title": str(_("Hotels in Bangladesh and abroad")),
        "seo_description": str(_(
            "Compare Atlas hotels and resorts with live room availability, "
            "meal plans and per-night pricing."
        )),
        "seo_jsonld": jsonld(breadcrumbs([
            (str(_("Home")), "/"),
            (str(_("Hotels")), reverse("hotels:list")),
        ])),
    }
    return render(request, "hotels/list.html", context)


def hotel_detail(request, slug: str):
    hotel = get_object_or_404(
        hotel_queryset().prefetch_related("facilities", "images", "room_types__amenities"),
        slug=slug,
    )
    today = timezone.localdate()
    check_in = _parse_date(request.GET.get("check_in")) or today + timedelta(days=7)
    check_out = _parse_date(request.GET.get("check_out")) or check_in + timedelta(days=2)
    adults = _int(request.GET.get("adults"), 2, 1, 12)
    children = _int(request.GET.get("children"), 0, 0, 8)

    if check_out <= check_in:
        messages.error(request, _("Check-out must be after check-in."))
        check_out = check_in + timedelta(days=1)

    room_types = list(hotel.room_types.filter(is_active=True).prefetch_related("amenities",
                                                                             "meal_plans"))
    rooms_needed = None
    rooms_offers = []
    availability = {}

    if room_types:
        from apps.inventory.services import room_availability

        availability = room_availability(
            [rt.pk for rt in room_types], check_in, check_out
        )
        for room_type in room_types:
            needed = rooms_required(room_type, adults, children)
            if rooms_needed is None:
                rooms_needed = needed
            sellable = min(
                (availability.get((room_type.pk, night), 0)
                 for night in nights_between(check_in, check_out)),
                default=0,
            )
            try:
                price = stay_price_breakdown(
                    room_type, check_in, check_out,
                    rooms=max(needed, 1), adults=adults, children=children,
                )
            except ValueError:
                price = None
            rooms_offers.append({
                "room_type": room_type,
                "sellable": sellable,
                "rooms_needed": needed,
                "available": sellable >= needed,
                "price": price,
                "meal_plans": room_type.meal_plans.filter(is_active=True),
            })

    title = localized(hotel.name, hotel.name_bn)
    description = (
        localized(hotel.short_description, hotel.short_description_bn)
        or localized(hotel.description, hotel.description_bn)[:160]
    )
    seo_payload = [
        breadcrumbs([
            (str(_("Home")), "/"),
            (str(_("Hotels")), reverse("hotels:list")),
            (title, hotel.get_absolute_url()),
        ]),
        lodging_business(
            name=title,
            description=description,
            url=hotel.get_absolute_url(),
            image=site_url() + hotel.hero_image.url if hotel.hero_image else None,
            address=hotel.address,
            city=hotel.city.name if hotel.city else "",
            country=hotel.destination.country.name if hotel.destination_id else "",
            latitude=hotel.latitude,
            longitude=hotel.longitude,
            telephone=hotel.phone,
            email=hotel.email,
            star_rating=hotel.star_rating,
        ),
    ]
    context = {
        "hotel": hotel,
        "seo_title": str(_("%(hotel)s — rooms, rates and policies") % {"hotel": title}),
        "seo_description": description,
        "seo_image": site_url() + hotel.hero_image.url if hotel.hero_image else None,
        "seo_image_alt": hotel.display_name if hotel.hero_image else None,
        "seo_jsonld": jsonld(seo_payload),
        "room_offers": rooms_offers,
        "room_types": room_types,
        "check_in": check_in,
        "check_out": check_out,
        "nights": len(nights_between(check_in, check_out)),
        "adults": adults,
        "children": children,
        "rooms_needed": rooms_needed,
        "meal_plans": MealPlan.objects.filter(is_active=True),
        "gallery": hotel.images.all(),
        "policies": hotel.effective_cancellation_policy,
        "today": today.isoformat(),
    }
    return render(request, "hotels/detail.html", context)


def _require_dates(request):
    check_in = _parse_date(request.GET.get("check_in"))
    check_out = _parse_date(request.GET.get("check_out"))
    if not check_in or not check_out or check_out <= check_in:
        messages.error(request, _("Choose a valid check-in and check-out date first."))
        return None, None
    return check_in, check_out


def select_room(request, slug: str, room_type_id: int):
    """Step 1 of the hotel booking flow: confirm dates, room and meal plan."""
    hotel = get_object_or_404(hotel_queryset(), slug=slug)
    room_type = get_object_or_404(RoomType, pk=room_type_id, hotel=hotel, is_active=True)
    check_in, check_out = _require_dates(request)
    if not check_in:
        return redirect(f"{hotel.get_absolute_url()}")

    adults = _int(request.GET.get("adults"), 2, 1, 12)
    children = _int(request.GET.get("children"), 0, 0, 8)
    rooms = _int(request.GET.get("rooms"), rooms_required(room_type, adults, children), 1, 9)
    meal_plan = None
    meal_plan_id = request.GET.get("meal_plan")
    if meal_plan_id:
        meal_plan = MealPlan.objects.filter(pk=meal_plan_id, is_active=True).first()

    from apps.inventory.services import room_availability

    availability = room_availability([room_type.pk], check_in, check_out)
    sellable = min(
        (availability.get((room_type.pk, night), 0)
         for night in nights_between(check_in, check_out)),
        default=0,
    )
    if sellable < rooms:
        messages.error(
            request,
            _("Only %(count)s room(s) of this type are available for those dates.") % {"count": sellable},
        )
        return redirect(f"{hotel.get_absolute_url()}?check_in={check_in}&check_out={check_out}"
                        f"&adults={adults}&children={children}")

    price = stay_price_breakdown(
        room_type, check_in, check_out, rooms=rooms,
        adults=adults, children=children, meal_plan=meal_plan,
    )
    context = {
        "hotel": hotel,
        "room_type": room_type,
        "check_in": check_in,
        "check_out": check_out,
        "nights": len(nights_between(check_in, check_out)),
        "adults": adults,
        "children": children,
        "rooms": rooms,
        "meal_plan": meal_plan,
        "price": price,
        # One token per rendered booking form: a double submit replays the
        # booking instead of creating a second one.
        "idempotency_key": uuid.uuid4().hex,
    }
    return render(request, "hotels/select_room.html", context)
