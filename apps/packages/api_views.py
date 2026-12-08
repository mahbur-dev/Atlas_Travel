"""Package catalogue and quote endpoints."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import AtlasError, DepartureOnRequest
from apps.core.money import money
from apps.core.pagination import StandardPagination
from apps.core.response import EnvelopeResponse
from apps.packages.api_serializers import (
    PackageDetailSerializer,
    PackagePriceRequestSerializer,
    PackageSerializer,
)
from apps.packages.models import Package, PackageDeparture, VersionStatus
from apps.packages.services import (
    capacity_for_mix,
    departure_queryset,
    price_party,
    search_packages,
)
from apps.pricing.api_utils import coupon_preview, price_input_hash

from .models import PackageStatus


class PackageListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    pagination_class = StandardPagination
    serializer_class = PackageSerializer
    throttle_scope = "search"

    def get_queryset(self):
        params = self.request.query_params
        duration_min = params.get("duration_min")
        duration_max = params.get("duration_max")
        return search_packages(
            params.get("q", "").strip(),
            destination_slug=params.get("destination", "").strip(),
            package_type=params.get("theme", params.get("package_type", "")).strip(),
            min_days=int(duration_min) if str(duration_min or "").isdigit() else None,
            max_days=int(duration_max) if str(duration_max or "").isdigit() else None,
            ordering=params.get("ordering", params.get("sort", "recommended")),
        )


class PackageDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = PackageDetailSerializer
    lookup_field = "slug"

    def retrieve(self, request, *args, **kwargs):
        return EnvelopeResponse(self.get_serializer(self.get_object()).data)

    def get_queryset(self):
        from .services import package_queryset

        return package_queryset().prefetch_related(
            "destinations", "current_version__days",
            "current_version__hotel_components__hotel",
            "current_version__hotel_components__room_type",
            "current_version__hotel_components__meal_plan",
            "current_version__activity_components__activity__category",
        )


def _published_version(package: Package):
    version = package.published_version
    if version is None or version.status != VersionStatus.PUBLISHED:
        raise AtlasError("NOT_FOUND", "No published package matches this slug.",
                         status_code=404)
    return version


class PackageAvailabilityAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "search"

    @extend_schema(request=None, responses={200: OpenApiResponse(
        description="Sellable departures and capacity")}, tags=["catalogue"])
    def get(self, request, slug: str):
        package = get_object_or_404(
            Package.objects.filter(status=PackageStatus.PUBLISHED,
                                   current_version__status=VersionStatus.PUBLISHED),
            slug=slug,
        )
        version = _published_version(package)
        departures = departure_queryset(version)

        month = request.query_params.get("month", "").strip()
        if month:
            try:
                year, month_number = (int(part) for part in month.split("-"))
                first = date(year, month_number, 1)
            except (ValueError, TypeError):
                raise AtlasError("VALIDATION_ERROR", "month must be YYYY-MM.",
                                 status_code=400, details={"month": "Use YYYY-MM."})
            next_month = date(year + (month_number == 12), (month_number % 12) + 1, 1)
            departures = departures.filter(departure_date__gte=first,
                                           departure_date__lt=next_month)
        rows = []
        for departure in departures:
            row = {
                "public_id": str(departure.public_id),
                "departure_date": departure.departure_date.isoformat(),
                "return_date": departure.return_date.isoformat(),
                "status": departure.status,
                "seats_available": departure.seats_available,
                "sellable_parties": None,
                "sellable_passengers": None,
            }
            if request.query_params.get("date") or request.query_params.get("adults"):
                adults = int(request.query_params.get("adults", 2) or 2)
                children = int(request.query_params.get("children", 0) or 0)
                try:
                    capacity = capacity_for_mix(version, departure, adults=adults,
                                                children=children)
                except DjangoValidationError as exc:
                    raise AtlasError("VALIDATION_ERROR", " ".join(exc.messages),
                                     status_code=400) from exc
                row["sellable_parties"] = capacity["sellable_parties"]
                row["sellable_passengers"] = capacity["sellable_passengers"]
            rows.append(row)
        return Response({
            "data": {
                "package": {"slug": package.slug, "name": package.name},
                "party_pax": version.party_pax,
                "party_rooms": version.party_rooms,
                "seat_capacity": version.seat_capacity,
                "departures": rows,
            },
            "meta": {},
        })


class PackagePriceAPIView(APIView):
    """Server-authoritative package quote. Read-only and idempotent."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "quote"

    @extend_schema(request=PackagePriceRequestSerializer,
                   responses={200: OpenApiResponse(description="Price breakdown")},
                   tags=["pricing"], summary="Price a package for a party")
    def post(self, request, slug: str):
        serializer = PackagePriceRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        package = get_object_or_404(
            Package.objects.filter(status=PackageStatus.PUBLISHED,
                                   current_version__status=VersionStatus.PUBLISHED),
            slug=slug,
        )
        version = _published_version(package)
        departure = version.departures.filter(
            departure_date=data["departure_date"],
            status__in=("SCHEDULED", "ON_REQUEST"),
        ).first()
        if departure is None:
            raise AtlasError("NOT_FOUND",
                             "No departures exist for that package and date.",
                             status_code=404)
        if departure.status == "ON_REQUEST":
            # PRE-2A-01 (OD-01/F): an enquiry-only departure can never mint a
            # booking price or input_hash, so the instant path is closed here
            # as well as in the booking service.
            from apps.quotes.services import quote_request_url

            raise DepartureOnRequest(
                quote_url=quote_request_url(package=package))

        adults = data["adults"]
        children = data["children"]
        parties = data["parties"]
        if adults + children <= 0:
            raise AtlasError("VALIDATION_ERROR", "A party needs at least one traveller.",
                             status_code=400,
                             details={"adults": ["At least one adult is required."]})

        try:
            capacity = capacity_for_mix(version, departure, adults=adults,
                                        children=children)
        except DjangoValidationError as exc:
            raise AtlasError("VALIDATION_ERROR", " ".join(exc.messages),
                             status_code=400) from exc

        price = price_party(version, departure=departure, parties=parties,
                            adults=adults, children=children)
        subtotal = money(price["subtotal"])
        coupon, discount = coupon_preview(data.get("coupon_code", ""), subtotal)
        total = money(subtotal - discount + price["tax_amount"] + price["service_fee"])

        currency = price["currency"]
        requested_currency = (data.get("currency") or currency).upper()
        if requested_currency != currency.upper():
            from apps.pricing.api_utils import convert_amount

            subtotal = convert_amount(subtotal, currency, requested_currency)
            discount = convert_amount(discount, currency, requested_currency)
            tax = convert_amount(price["tax_amount"], currency, requested_currency)
            fee = convert_amount(price["service_fee"], currency, requested_currency)
            total = convert_amount(total, currency, requested_currency)
            unit = convert_amount(price["unit_price"], currency, requested_currency)
            currency = requested_currency
        else:
            tax = money(price["tax_amount"])
            fee = money(price["service_fee"])
            unit = money(price["unit_price"])

        input_hash = price_input_hash(
            kind="package", slug=package.slug,
            departure_date=data["departure_date"].isoformat(),
            adults=adults, children=children, parties=parties,
            coupon=(data.get("coupon_code") or "").strip().upper(),
            currency=requested_currency,
        )
        return Response({
            "data": {
                "currency": currency,
                "package": {"slug": package.slug, "name": package.name},
                "departure": {"public_id": str(departure.public_id),
                              "departure_date": departure.departure_date.isoformat()},
                "pax": {"adults": adults, "children": children, "parties": parties},
                "availability": {
                    "sellable_parties": capacity["sellable_parties"],
                    "sellable_passengers": capacity["sellable_passengers"],
                },
                "package_lines": [{
                    "code": "PKG-PARTY",
                    "quantity": parties,
                    "unit_amount": str(unit),
                    "total_amount": str(subtotal),
                }],
                "discounts": ([{"code": coupon.code, "amount": str(discount)}]
                              if discount else []),
                "taxes": [{"code": "PKG-TAX", "rate": str(price["tax_pct"]),
                           "amount": str(tax)}],
                "service_fee": {"label": "Service fee", "amount": str(fee)},
                "totals": {"subtotal": str(subtotal), "discount": str(discount),
                           "tax": str(tax), "service_fee": str(fee),
                           "grand_total": str(total), "currency": currency},
                "input_hash": input_hash,
            },
            "meta": {},
        })


class PackageReviewsAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    pagination_class = StandardPagination

    @extend_schema(request=None, responses={200: OpenApiResponse(
        description="Approved reviews (empty until the reviews module lands)")},
        tags=["catalogue"])
    def get(self, request, slug: str):
        get_object_or_404(
            Package.objects.filter(status=PackageStatus.PUBLISHED,
                                   current_version__status=VersionStatus.PUBLISHED),
            slug=slug,
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset([], request, view=self)
        return paginator.get_paginated_response(page or [])
