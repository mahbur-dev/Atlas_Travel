"""Booking, cancellation and status-machine endpoints."""
from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import AtlasError, DepartureOnRequest, InsufficientInventory
from apps.core.idempotency import claim, complete
from apps.core.pagination import StandardPagination
from apps.core.permissions import IsStaffUser
from apps.packages.services import price_party
from apps.pricing.api_utils import price_input_hash

from .api_serializers import (
    BookingSerializer,
    CancellationRequestSerializer,
    HotelBookingCreateSerializer,
    PackageBookingCreateSerializer,
    TransitionSerializer,
)
from .models import Booking, BookingStatus, CancellationStatus
from .services import (
    cancel_booking,
    check_in_booking,
    check_out_booking,
    create_hotel_booking,
    create_package_booking,
    mark_no_show,
    transition_booking,
)
from .transitions import InvalidTransition, allowed_next_statuses


def _page(queryset, request):
    paginator = StandardPagination()
    page = paginator.paginate_queryset(queryset, request)
    return paginator.get_paginated_response(
        BookingSerializer(page, many=True).data
    )


def _owned_booking(request, reference: str) -> Booking:
    queryset = Booking.objects.select_related(
        "package_version__package", "hotel", "quote").prefetch_related(
        "rooms__room_type", "rooms__hotel", "travelers")
    booking = get_object_or_404(queryset, reference=reference)
    if booking.customer_id != request.user.pk and not request.user.is_staff:
        # 404, not 403: an unowned booking must not be enumerable either.
        raise AtlasError("NOT_FOUND", "No booking matches that reference.",
                         status_code=404)
    return booking


def _quote_url(package) -> str:
    """Enquiry URL returned with a DEPARTURE_ON_REQUEST rejection (PRE-2A-01)."""
    from apps.quotes.services import quote_request_url

    return quote_request_url(package=package)


def _service_errors(fn, *args, quote_for=None, **kwargs):
    """Translate service validation errors into the API error contract."""
    try:
        return fn(*args, **kwargs)
    except DepartureOnRequest as exc:
        raise DepartureOnRequest(str(exc), quote_url=_quote_url(quote_for)) from exc
    except InsufficientInventory as exc:
        raise AtlasError("SOLD_OUT", str(exc), status_code=409) from exc
    except DjangoValidationError as exc:
        raise AtlasError("VALIDATION_ERROR", " ".join(exc.messages),
                         status_code=400) from exc


class BookingDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "booking"

    @extend_schema(responses={200: BookingSerializer}, tags=["bookings"],
                   summary="Read a booking")
    def get(self, request, reference: str):
        return Response({"data": BookingSerializer(
            _owned_booking(request, reference)).data, "meta": {}})


class BookingStatusAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "booking"

    @extend_schema(responses={200: OpenApiResponse(description="Lightweight status")},
                   tags=["bookings"], summary="Poll a booking status")
    def get(self, request, reference: str):
        booking = _owned_booking(request, reference)
        return Response({"data": {
            "reference": booking.reference,
            "status": booking.status,
            "payment_status": booking.payment_status,
            "amount_paid": str(booking.amount_paid),
            "outstanding_amount": str(booking.outstanding_amount),
            "expires_at": booking.expires_at,
            "allowed_next_statuses": allowed_next_statuses(booking),
        }, "meta": {}})


class BookingCollectionAPIView(generics.ListAPIView):
    """``/bookings/``: list the caller's bookings (GET) and create one (POST)."""

    permission_classes = [IsAuthenticated]
    serializer_class = BookingSerializer
    pagination_class = StandardPagination
    throttle_scope = "booking"

    def get_queryset(self):
        queryset = Booking.objects.select_related(
            "package_version__package", "hotel", "quote").prefetch_related(
            "rooms__room_type", "rooms__hotel", "travelers")
        if self.request.user.is_staff and self.request.query_params.get("all") == "1":
            return queryset.order_by("-created_at")
        return queryset.filter(customer=self.request.user).order_by("-created_at")

    @extend_schema(request=PackageBookingCreateSerializer,
                   responses={201: BookingSerializer}, tags=["bookings"],
                   summary="Create a package booking (Idempotency-Key required)")
    def post(self, request):
        serializer = PackageBookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        from apps.packages.models import DepartureStatus, Package, VersionStatus
        from apps.packages.models import PackageStatus as CatalogueStatus

        package = get_object_or_404(
            Package.objects.filter(status=CatalogueStatus.PUBLISHED,
                                   current_version__status=VersionStatus.PUBLISHED),
            slug=data["package_slug"],
        )
        version = package.current_version
        departure = version.departures.filter(
            departure_date=data["departure_date"],
            status__in=(DepartureStatus.SCHEDULED, DepartureStatus.ON_REQUEST),
        ).first()
        if departure is None:
            raise AtlasError("NOT_FOUND",
                             "No departure exists for that package and date.",
                             status_code=404)

        agency = None
        if request.user.role in {"AGENCY_OWNER", "AGENCY_MANAGER", "AGENCY_AGENT",
                                  "AGENCY_FINANCE"}:
            from apps.agencies.models import AgencyStatus
            from apps.agencies.services import agency_for_member

            agency = agency_for_member(request.user)
            if agency.status != AgencyStatus.ACTIVE:
                raise AtlasError("AGENCY_NOT_APPROVED",
                                 "The agency is not approved for booking.",
                                 status_code=403)

        price = _service_errors(
            price_party, version, departure=departure, parties=data["parties"],
            adults=data["adults"], children=data["children"], agency=agency,
        )
        expected_hash = price_input_hash(
            kind="package", slug=package.slug,
            departure_date=data["departure_date"].isoformat(),
            adults=data["adults"], children=data["children"],
            parties=data["parties"],
            coupon=(data.get("coupon_code") or "").strip().upper(),
            currency=price["currency"].upper(),
        )
        if data["input_hash"] != expected_hash:
            raise AtlasError("PRICE_CHANGED",
                             "The price inputs changed; request a fresh quote.",
                             status_code=400)

        payload = dict(request.data)
        with transaction.atomic():
            record, replay = claim(request, scope="booking", payload=payload,
                                    resource=package.slug)
            if replay:
                return Response(replay[1], status=replay[0],
                                headers={"Idempotent-Replay": "true"})
            booking = _service_errors(
                create_package_booking,
                quote_for=package,
                customer=request.user,
                version=version,
                departure=departure,
                parties=data["parties"],
                adults=data["adults"],
                children=data["children"],
                contact_name=data["contact_name"],
                contact_email=data["contact_email"],
                contact_phone=data.get("contact_phone", ""),
                agency=agency,
                coupon_code=data.get("coupon_code", ""),
                special_requests=data.get("special_requests", ""),
                idempotency_key=request.headers.get("Idempotency-Key"),
                travelers=data.get("travellers"),
                actor=request.user,
            )
            body = {"data": BookingSerializer(booking).data, "meta": {}}
            complete(record, status_code=201, body=body)
        return Response(body, status=status.HTTP_201_CREATED)


class HotelBookingCreateAPIView(generics.ListAPIView):
    """``/hotel-bookings/``: the caller's hotel bookings (GET) and create (POST)."""

    permission_classes = [IsAuthenticated]
    serializer_class = BookingSerializer
    pagination_class = StandardPagination
    throttle_scope = "booking"

    def get_queryset(self):
        queryset = Booking.objects.select_related("hotel", "quote").prefetch_related(
            "rooms__room_type", "rooms__hotel", "travelers"
        ).filter(product_type="HOTEL")
        if self.request.user.is_staff and self.request.query_params.get("all") == "1":
            return queryset.order_by("-created_at")
        return queryset.filter(customer=self.request.user).order_by("-created_at")

    @extend_schema(request=HotelBookingCreateSerializer,
                   responses={201: BookingSerializer}, tags=["bookings"],
                   summary="Create a standalone hotel booking (Idempotency-Key required)")
    def post(self, request):
        serializer = HotelBookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data["check_out"] <= data["check_in"]:
            raise AtlasError("INVALID_STAY_DATES",
                             "check_out must be after check_in.", status_code=422)

        from apps.hotels.models import Hotel, HotelStatus, MealPlan, RoomType
        from apps.hotels.services import stay_price_breakdown

        hotel = get_object_or_404(Hotel, slug=data["hotel_slug"],
                                  status=HotelStatus.ACTIVE)
        room_type = get_object_or_404(RoomType, public_id=data["room_type_id"],
                                       hotel=hotel, is_active=True)
        meal_plan = None
        if data.get("meal_plan_id"):
            meal_plan = get_object_or_404(MealPlan, code__iexact=data["meal_plan_id"],
                                           is_active=True)

        agency = None
        if request.user.role in {"AGENCY_OWNER", "AGENCY_MANAGER", "AGENCY_AGENT",
                                  "AGENCY_FINANCE"}:
            from apps.agencies.models import AgencyStatus
            from apps.agencies.services import agency_for_member

            agency = agency_for_member(request.user)
            if agency.status != AgencyStatus.ACTIVE:
                raise AtlasError("AGENCY_NOT_APPROVED",
                                 "The agency is not approved for booking.",
                                 status_code=403)

        price = _service_errors(
            stay_price_breakdown, room_type, data["check_in"], data["check_out"],
            rooms=data["rooms"], adults=data["adults"], children=data["children"],
            meal_plan=meal_plan,
        )
        expected_hash = price_input_hash(
            kind="hotel", hotel=hotel.slug, room_type=str(room_type.public_id),
            meal_plan=meal_plan.code if meal_plan else "",
            check_in=data["check_in"].isoformat(),
            check_out=data["check_out"].isoformat(), rooms=data["rooms"],
            adults=data["adults"], children=data["children"],
            coupon=(data.get("coupon_code") or "").strip().upper(),
            currency=price["currency"].upper(),
        )
        if data["input_hash"] != expected_hash:
            raise AtlasError("PRICE_CHANGED",
                             "The price inputs changed; request a fresh quote.",
                             status_code=400)

        payload = dict(request.data)
        with transaction.atomic():
            record, replay = claim(request, scope="hotel-booking", payload=payload,
                                    resource=f"{hotel.slug}:{room_type.public_id}")
            if replay:
                return Response(replay[1], status=replay[0],
                                headers={"Idempotent-Replay": "true"})
            booking = _service_errors(
                create_hotel_booking,
                customer=request.user,
                room_type=room_type,
                check_in=data["check_in"],
                check_out=data["check_out"],
                rooms=data["rooms"],
                adults=data["adults"],
                children=data["children"],
                meal_plan=meal_plan,
                contact_name=data["contact_name"],
                contact_email=data["contact_email"],
                contact_phone=data.get("contact_phone", ""),
                agency=agency,
                coupon_code=data.get("coupon_code", ""),
                special_requests=data.get("special_requests", ""),
                idempotency_key=request.headers.get("Idempotency-Key"),
                travelers=data.get("travellers"),
                actor=request.user,
            )
            body = {"data": BookingSerializer(booking).data, "meta": {}}
            complete(record, status_code=201, body=body)
        return Response(body, status=status.HTTP_201_CREATED)


class BookingCancellationAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "booking"

    @extend_schema(request=CancellationRequestSerializer,
                   responses={200: OpenApiResponse(description="Cancellation applied")},
                   tags=["bookings"], summary="Request cancellation")
    def post(self, request, reference: str):
        booking = _owned_booking(request, reference)
        serializer = CancellationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cancellation = _service_errors(
            cancel_booking, booking, actor=request.user,
            reason=serializer.validated_data["reason"],
        )
        return Response({"data": {
            "reference": booking.reference,
            "status": booking.status,
            "cancellation": {
                "status": cancellation.status,
                "days_before_departure": cancellation.days_before_departure,
                "penalty_pct": str(cancellation.penalty_pct),
                "penalty_amount": str(cancellation.penalty_amount),
                "refund_amount": str(cancellation.refund_amount),
            },
        }, "meta": {}})


class BookingTransitionAPIView(APIView):
    """Staff-only state transitions through the WP-05.2 matrix."""

    permission_classes = [IsAuthenticated, IsStaffUser]
    throttle_scope = "booking"

    @extend_schema(request=TransitionSerializer,
                   responses={200: BookingSerializer}, tags=["bookings"],
                   summary="Apply a staff state transition")
    def post(self, request, reference: str):
        queryset = Booking.objects.select_related(
            "package_version__package", "hotel", "quote").prefetch_related(
            "rooms__room_type", "rooms__hotel", "travelers")
        booking = get_object_or_404(queryset, reference=reference)
        serializer = TransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        to_status = serializer.validated_data["to_status"]
        reason = serializer.validated_data.get("reason") or f"Staff moved to {to_status}"

        try:
            if to_status == BookingStatus.CHECKED_IN:
                booking = check_in_booking(booking, actor=request.user, reason=reason)
            elif to_status == BookingStatus.CHECKED_OUT:
                booking = check_out_booking(booking, actor=request.user, reason=reason)
            elif to_status == BookingStatus.NO_SHOW:
                booking = mark_no_show(booking, actor=request.user, reason=reason)
            else:
                booking = transition_booking(booking, to_status, actor=request.user,
                                              reason=reason)
        except InvalidTransition as exc:
            raise AtlasError("INVALID_TRANSITION", str(exc), status_code=409) from exc
        except DjangoValidationError as exc:
            raise AtlasError("VALIDATION_ERROR", " ".join(exc.messages),
                             status_code=400) from exc
        return Response({"data": BookingSerializer(booking).data, "meta": {}})
