"""Hotel catalogue, availability and stay-pricing endpoints (BD-01)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.conf import settings
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import AtlasError
from apps.core.money import money
from apps.core.pagination import StandardPagination
from apps.core.response import EnvelopeResponse
from apps.pricing.api_utils import coupon_preview, price_input_hash

from .models import Hotel, MealPlan, RoomType
from .serializers import HotelDetailSerializer, HotelSerializer
from .services import (
    hotel_queryset,
    nights_between,
    rooms_required,
    search_hotels,
    stay_price_breakdown,
)


def _room_type(slug: str, room_type_public_id) -> RoomType:
    room_type = RoomType.objects.filter(
        public_id=room_type_public_id, hotel__slug=slug, is_active=True,
        hotel__status="ACTIVE",
    ).select_related("hotel", "hotel__destination").first()
    if room_type is None:
        raise AtlasError("NOT_FOUND", "No room type matches that hotel and id.",
                         status_code=404)
    return room_type


def _stay_guards(room_type: RoomType, check_in: date, check_out: date, *,
                 rooms: int, adults: int, children: int) -> None:
    today = timezone.localdate()
    if check_out <= check_in:
        raise AtlasError("INVALID_STAY_DATES", "check_out must be after check_in.",
                         status_code=422)
    if check_in < today:
        raise AtlasError("INVALID_STAY_DATES", "check_in cannot be in the past.",
                         status_code=422)
    max_nights = int(settings.ATLAS.get("MAX_HOTEL_NIGHTS", 30))
    if len(nights_between(check_in, check_out)) > max_nights:
        raise AtlasError("STAY_TOO_LONG", f"A stay may not exceed {max_nights} nights.",
                         status_code=422)
    needed = rooms_required(room_type, adults, children)
    if needed > rooms:
        raise AtlasError(
            "OCCUPANCY_EXCEEDED",
            f"This party needs {needed} room(s) of this type.",
            status_code=422, details={"rooms_required": needed},
        )


def _parse_date(value, field: str) -> date:
    try:
        return date.fromisoformat(str(value or ""))
    except ValueError as exc:
        raise AtlasError("VALIDATION_ERROR", f"{field} must be an ISO date.",
                         status_code=400, details={field: ["Use YYYY-MM-DD."]}) from exc


class HotelListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    pagination_class = StandardPagination
    serializer_class = HotelSerializer
    throttle_scope = "search"

    def get_queryset(self):
        params = self.request.query_params
        min_star = params.get("min_star")
        stars = [s.strip() for s in params.get("star_rating", "").split(",") if s.strip()]
        if stars and all(s.isdigit() for s in stars):
            min_star = min(int(s) for s in stars)
        queryset = search_hotels(
            params.get("q", "").strip(),
            destination_slug=params.get("destination", "").strip(),
            min_star=int(min_star) if str(min_star or "").isdigit() else None,
            facility_slugs=[s for s in params.getlist("facility") if s],
            property_type=params.get("property_type", "").strip(),
            ordering=params.get("sort", params.get("ordering", "recommended")),
        )
        min_price = params.get("min_price")
        max_price = params.get("max_price")
        if str(min_price or "").replace(".", "", 1).isdigit():
            queryset = queryset.filter(from_price__gte=Decimal(min_price))
        if str(max_price or "").replace(".", "", 1).isdigit():
            queryset = queryset.filter(from_price__lte=Decimal(max_price))
        return queryset


class HotelDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = HotelDetailSerializer
    lookup_field = "slug"
    queryset = hotel_queryset()

    def retrieve(self, request, *args, **kwargs):
        return EnvelopeResponse(self.get_serializer(self.get_object()).data)


class HotelAvailabilityAPIView(APIView):
    """Per-night availability and priced offers for a stay."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "search"

    @extend_schema(request=None, responses={200: OpenApiResponse(
        description="Sellable room types for every night")}, tags=["catalogue"])
    def get(self, request, slug: str):
        hotel = generics.get_object_or_404(hotel_queryset(), slug=slug)
        check_in = _parse_date(request.query_params.get("check_in"), "check_in")
        check_out = _parse_date(request.query_params.get("check_out"), "check_out")
        try:
            adults = max(int(request.query_params.get("adults", 2)), 1)
            children = max(int(request.query_params.get("children", 0)), 0)
            rooms = max(int(request.query_params.get("rooms", 1)), 1)
        except (TypeError, ValueError) as exc:
            raise AtlasError("VALIDATION_ERROR", "Guest counts must be integers.",
                             status_code=400) from exc
        if check_out <= check_in:
            raise AtlasError("INVALID_STAY_DATES", "check_out must be after check_in.",
                             status_code=422)

        from apps.inventory.services import room_availability

        room_types = list(hotel.room_types.filter(is_active=True))
        availability = room_availability([rt.pk for rt in room_types], check_in, check_out)
        offers = []
        for room_type in room_types:
            needed = rooms_required(room_type, adults, children)
            sellable = min(
                (availability.get((room_type.pk, night), 0)
                 for night in nights_between(check_in, check_out)),
                default=0,
            )
            if sellable < needed:
                continue
            price = stay_price_breakdown(room_type, check_in, check_out,
                                          rooms=needed, adults=adults,
                                          children=children)
            offers.append({
                "room_type": room_type.name,
                "room_type_public_id": str(room_type.public_id),
                "rooms_needed": needed,
                "sellable_rooms": sellable,
                "available": True,
                "total_amount": str(price["total_amount"]),
                "currency": price["currency"],
            })
        return Response({
            "data": {
                "hotel": {"slug": hotel.slug, "name": hotel.name},
                "check_in": check_in.isoformat(),
                "check_out": check_out.isoformat(),
                "nights": len(nights_between(check_in, check_out)),
                "offers": offers,
            },
            "meta": {},
        })


class HotelPriceAPIView(APIView):
    """Server-authoritative stay price. Read-only; never reserves inventory."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "quote"

    @extend_schema(request=None, responses={200: OpenApiResponse(
        description="Nightly price lines and totals")}, tags=["pricing"],
        summary="Price a hotel stay")
    def post(self, request, slug: str):
        payload = request.data
        room_type = _room_type(slug, payload.get("room_type_id") or payload.get(
            "room_type_public_id"))
        check_in = _parse_date(payload.get("check_in"), "check_in")
        check_out = _parse_date(payload.get("check_out"), "check_out")
        try:
            rooms = max(int(payload.get("rooms", 1)), 1)
            adults = max(int(payload.get("adults", 2)), 1)
            children = max(int(payload.get("children", 0)), 0)
        except (TypeError, ValueError) as exc:
            raise AtlasError("VALIDATION_ERROR", "Guest counts must be integers.",
                             status_code=400) from exc
        _stay_guards(room_type, check_in, check_out, rooms=rooms, adults=adults,
                     children=children)

        meal_plan = None
        meal_plan_id = payload.get("meal_plan_id") or payload.get("meal_plan_code")
        if meal_plan_id:
            meal_plan = room_type.meal_plans.filter(
                code__iexact=str(meal_plan_id)).first()
            if meal_plan is None:
                raise AtlasError("VALIDATION_ERROR", "Unknown meal plan for this room.",
                                 status_code=400)

        from apps.inventory.services import room_availability

        availability = room_availability([room_type.pk], check_in, check_out)
        if any(availability.get((room_type.pk, night), 0) < rooms
               for night in nights_between(check_in, check_out)):
            raise AtlasError("ROOM_SOLD_OUT",
                             "This room type is not sellable for every night.",
                             status_code=409)

        price = stay_price_breakdown(room_type, check_in, check_out, rooms=rooms,
                                      adults=adults, children=children,
                                      meal_plan=meal_plan)
        subtotal = money(price["room_subtotal"] + price["meal_amount"]
                         + price["extra_bed_amount"])
        coupon, discount = coupon_preview(payload.get("coupon_code", ""), subtotal)
        total = money(subtotal - discount + price["tax_amount"] + price["service_fee"])

        currency = price["currency"]
        requested_currency = (payload.get("currency") or currency).upper()
        if requested_currency != currency.upper():
            from apps.pricing.api_utils import convert_amount

            subtotal = convert_amount(subtotal, currency, requested_currency)
            discount = convert_amount(discount, currency, requested_currency)
            tax = convert_amount(price["tax_amount"], currency, requested_currency)
            fee = convert_amount(price["service_fee"], currency, requested_currency)
            total = convert_amount(total, currency, requested_currency)
            currency = requested_currency
        else:
            tax = money(price["tax_amount"])
            fee = money(price["service_fee"])

        input_hash = price_input_hash(
            kind="hotel", hotel=room_type.hotel.slug,
            room_type=str(room_type.public_id),
            meal_plan=meal_plan.code if meal_plan else "",
            check_in=check_in.isoformat(), check_out=check_out.isoformat(),
            rooms=rooms, adults=adults, children=children,
            coupon=(payload.get("coupon_code") or "").strip().upper(),
            currency=requested_currency,
        )
        return Response({
            "data": {
                "currency": currency,
                "hotel": {"slug": room_type.hotel.slug, "name": room_type.hotel.name},
                "room_type": {"public_id": str(room_type.public_id),
                              "name": room_type.name,
                              "max_occupancy": room_type.max_occupancy},
                "meal_plan": meal_plan.code if meal_plan else None,
                "stay": {"check_in": check_in.isoformat(),
                         "check_out": check_out.isoformat(),
                         "nights": len(nights_between(check_in, check_out))},
                "pax": {"adults": adults, "children": children, "rooms": rooms},
                "nightly_lines": [{
                    "date": row["date"].isoformat(),
                    "rate": str(row["rate"]),
                    "rooms": row["rooms"],
                    "unit_amount": str(row["rate"]),
                    "total_amount": str(row["amount"]),
                } for row in price["nightly"]],
                "discounts": ([{"code": coupon.code, "amount": str(discount)}]
                              if discount else []),
                "taxes": [{"code": "HOTEL-TAX", "rate": str(price["tax_pct"]),
                           "amount": str(tax)}],
                "service_fee": {"label": "Service fee", "amount": str(fee)},
                "stay_charges": {
                    "room_subtotal": str(price["room_subtotal"]),
                    "meal_amount": str(price["meal_amount"]),
                    "extra_beds": max(0, adults + children - room_type.max_adults * rooms),
                    "extra_bed_amount": str(price["extra_bed_amount"]),
                },
                "totals": {"subtotal": str(subtotal), "discount": str(discount),
                           "tax": str(tax), "service_fee": str(fee),
                           "grand_total": str(total), "currency": currency},
                "cancellation_policy": {
                    "tiers": room_type.effective_cancellation_policy,
                },
                "input_hash": input_hash,
            },
            "meta": {},
        })


class HotelCalendarAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "search"

    @extend_schema(request=None, responses={200: OpenApiResponse(
        description="Nightly rates and availability")}, tags=["catalogue"])
    def get(self, request, slug: str, room_public_id: str):
        room_type = _room_type(slug, room_public_id)
        start = _parse_date(request.query_params.get("from"), "from")
        end = _parse_date(request.query_params.get("to"), "to")
        if end < start:
            raise AtlasError("VALIDATION_ERROR", "to must be on or after from.",
                             status_code=400)
        if (end - start).days > 62:
            raise AtlasError("VALIDATION_ERROR",
                             "A calendar request is limited to 62 nights.",
                             status_code=400)
        from apps.inventory.services import inventory_calendar

        rows = [
            {**row, "date": row["date"].isoformat()}
            for row in inventory_calendar(room_type, start, end)
        ]
        return Response({
            "data": {"room_type": str(room_type.public_id),
                     "hotel": room_type.hotel.slug, "nights": rows},
            "meta": {},
        })
