"""Agency (B2B) partner endpoints. Scope always comes from the membership."""
from __future__ import annotations

import csv

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.api_serializers import BookingSerializer
from apps.bookings.models import Booking
from apps.bookings.services import create_package_booking
from apps.core.exceptions import AtlasError, DepartureOnRequest, InsufficientInventory
from apps.core.idempotency import claim, complete
from apps.core.pagination import StandardPagination
from apps.packages.models import DepartureStatus, VersionStatus
from apps.packages.services import price_party
from apps.pricing.api_utils import price_input_hash
from apps.quotes.api_serializers import QuoteRequestSerializer
from apps.quotes.models import QuoteRequest

from .api_serializers import (
    AgencyCreditSerializer,
    AgencyProfileSerializer,
    LedgerEntrySerializer,
    PartnerPackageBookingCreateSerializer,
)
from .kyc import CreditLedgerEntry
from .models import Agency, AgencyMembership, AgencyStatus
from .services import (
    available_credit,
    has_active_hold,
    is_prepaid,
    ledger_balance,
    reconcile,
)

FINANCE_ROLES = {"AGENCY_OWNER", "AGENCY_MANAGER", "AGENCY_FINANCE"}
STAFF_ROLES = FINANCE_ROLES | {"AGENCY_AGENT"}


def membership_for(request, *, roles=STAFF_ROLES) -> AgencyMembership:
    membership = (request.user.agency_memberships
                  .filter(is_active=True).select_related("agency").first())
    if membership is None:
        raise AtlasError("FORBIDDEN", "Your account is not linked to an agency.",
                         status_code=403)
    if not request.user.is_staff and membership.role not in roles:
        raise AtlasError("FORBIDDEN", "Your agency role does not allow this.",
                         status_code=403)
    if membership.agency.status != AgencyStatus.ACTIVE:
        raise AtlasError("AGENCY_NOT_APPROVED",
                         "The agency is not approved for this operation.",
                         status_code=403)
    return membership


class AgencyProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: AgencyProfileSerializer}, tags=["partner"],
                   summary="The caller's agency profile")
    def get(self, request):
        membership = membership_for(request)
        agency = membership.agency
        return Response({"data": AgencyProfileSerializer(
            agency, context={"request": request}).data, "meta": {}})


class AgencyCreditAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "search"

    @extend_schema(responses={200: AgencyCreditSerializer}, tags=["partner"],
                   summary="Read-only credit availability")
    def get(self, request):
        agency = membership_for(request, roles=FINANCE_ROLES).agency
        return Response({"data": AgencyCreditSerializer({
            "currency": agency.currency,
            "limit": agency.credit_limit,
            "outstanding": ledger_balance(agency),
            "available": available_credit(agency),
            "prepaid": is_prepaid(agency),
            "held": has_active_hold(agency),
            "reconciled": reconcile(agency)["ok"],
        }).data, "meta": {}})


class AgencyLedgerAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "search"

    @extend_schema(responses={200: LedgerEntrySerializer(many=True)},
                   tags=["partner"], summary="Read-only credit ledger")
    def get(self, request):
        agency = membership_for(request, roles=FINANCE_ROLES).agency
        entries = CreditLedgerEntry.objects.filter(agency=agency).order_by(
            "created_at", "id")
        paginator = StandardPagination()
        page = paginator.paginate_queryset(entries, request)
        return paginator.get_paginated_response(
            LedgerEntrySerializer(page, many=True).data)


class AgencyStatementAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "search"

    @extend_schema(responses={200: OpenApiResponse(description="Statement totals")},
                   tags=["partner"], summary="Agency statement")
    def get(self, request):
        agency = membership_for(request, roles=FINANCE_ROLES).agency
        reconciliation = reconcile(agency)
        return Response({"data": {
            "agency": agency.code,
            "currency": agency.currency,
            "limit": str(agency.credit_limit),
            "outstanding": str(ledger_balance(agency)),
            "available": str(available_credit(agency)),
            "entries": CreditLedgerEntry.objects.filter(agency=agency).count(),
            "reconciled": reconciliation["ok"],
        }, "meta": {}})


class AgencyStatementCSVAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={(200, "text/csv"): OpenApiResponse(
        description="Statement ledger export")}, tags=["partner"],
        summary="Export the agency statement as CSV")
    def get(self, request):
        agency = membership_for(request, roles=FINANCE_ROLES).agency
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = (
            f'attachment; filename="atlas-statement-{agency.code}.csv"')
        writer = csv.writer(response)
        writer.writerow(["date", "reference", "kind", "direction", "amount",
                         "balance_after", "reason"])
        for entry in CreditLedgerEntry.objects.filter(agency=agency).order_by(
            "created_at", "id"
        ):
            writer.writerow([
                entry.created_at.isoformat(), entry.reference, entry.entry_kind,
                entry.direction, entry.amount, entry.balance_after,
                entry.reason,
            ])
        return response


class AgencyBookingsAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BookingSerializer
    pagination_class = StandardPagination

    def get_queryset(self):
        agency = membership_for(self.request).agency
        return Booking.objects.filter(agency=agency).select_related(
            "package_version__package", "hotel", "quote").prefetch_related(
            "rooms__room_type", "rooms__hotel", "travelers").order_by(
            "-created_at")


class AgencyQuotesAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: QuoteRequestSerializer(many=True)},
                   tags=["partner"], summary="Agency quote requests")
    def get(self, request):
        agency = membership_for(request).agency
        rows = QuoteRequest.objects.filter(agency=agency).prefetch_related(
            "quotes__items").order_by("-created_at")
        paginator = StandardPagination()
        page = paginator.paginate_queryset(rows, request)
        return paginator.get_paginated_response(
            QuoteRequestSerializer(page, many=True).data)


class AgencyBookingCreateAPIView(AgencyBookingsAPIView):
    """``/partner/bookings/``: the agency's bookings (GET) and create one (POST).

    The agency is always resolved from the caller's active membership, never
    read from the request body.
    """

    throttle_scope = "booking"

    @extend_schema(request=PartnerPackageBookingCreateSerializer,
                   responses={201: BookingSerializer}, tags=["partner"],
                   summary="Create an agency package booking (Idempotency-Key required)")
    def post(self, request):
        membership = membership_for(request)
        agency = membership.agency
        serializer = PartnerPackageBookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        package = get_object_or_404(
            __import__("apps.packages.models", fromlist=["Package"]).Package.objects.filter(
                status="PUBLISHED", current_version__status=VersionStatus.PUBLISHED),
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

        try:
            price = price_party(version, departure=departure, parties=data["parties"],
                                 adults=data["adults"], children=data["children"],
                                 agency=agency, segment="B2B")
        except DjangoValidationError as exc:
            raise AtlasError("VALIDATION_ERROR", " ".join(exc.messages),
                             status_code=400) from exc
        expected_hash = price_input_hash(
            kind="package", slug=package.slug,
            departure_date=data["departure_date"].isoformat(),
            adults=data["adults"], children=data["children"], parties=data["parties"],
            coupon=(data.get("coupon_code") or "").strip().upper(),
            currency=price["currency"].upper(),
        )
        if data["input_hash"] != expected_hash:
            raise AtlasError("PRICE_CHANGED",
                             "The price inputs changed; request a fresh quote.",
                             status_code=400)

        payload = dict(request.data)
        with transaction.atomic():
            record, replay = claim(request, scope="agency-booking", payload=payload,
                                    resource=package.slug)
            if replay:
                return Response(replay[1], status=replay[0],
                                headers={"Idempotent-Replay": "true"})
            try:
                booking = create_package_booking(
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
            except DepartureOnRequest as exc:
                from apps.quotes.services import quote_request_url

                # 409 + stable code + the enquiry URL: a partner is routed to
                # the quote flow, never to a silent failure (PRE-2A-01).
                raise DepartureOnRequest(
                    str(exc), quote_url=quote_request_url(package=package)
                ) from exc
            except InsufficientInventory as exc:
                raise AtlasError("SOLD_OUT", str(exc), status_code=409) from exc
            except DjangoValidationError as exc:
                raise AtlasError("VALIDATION_ERROR", " ".join(exc.messages),
                                 status_code=400) from exc
            body = {"data": BookingSerializer(booking).data, "meta": {}}
            complete(record, status_code=201, body=body)
        return Response(body, status=status.HTTP_201_CREATED)
