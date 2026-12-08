"""Quote requests, offers and acceptance endpoints."""
from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.api_serializers import BookingSerializer
from apps.core.exceptions import AtlasError
from apps.core.idempotency import claim, complete

from .api_serializers import (
    QuoteAcceptSerializer,
    QuoteDeclineSerializer,
    QuoteMessageCreateSerializer,
    QuoteMessageSerializer,
    QuoteRequestCreateSerializer,
    QuoteRequestSerializer,
    QuoteSerializer,
)
from .models import Quote, QuoteRequest
from .services import (
    QuoteAlreadyAccepted,
    _request_scope,
    accept_and_convert_quote,
    add_message,
    create_request,
    decline_quote,
)


def _scoped_request(request, public_id, *, manager: bool = False) -> QuoteRequest:
    quote_request = get_object_or_404(
        QuoteRequest.objects.select_related("package", "destination").prefetch_related(
            "quotes__items"),
        public_id=public_id,
    )
    try:
        _request_scope(quote_request, request.user, manager=manager)
    except DjangoValidationError as exc:
        # 404, not 403: another customer's request is not enumerable.
        raise AtlasError("NOT_FOUND", "No quote request matches that id.",
                         status_code=404) from exc
    return quote_request


class QuoteRequestCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "quote"

    @extend_schema(request=QuoteRequestCreateSerializer,
                   responses={201: QuoteRequestSerializer}, tags=["quotes"],
                   summary="Submit a quote request")
    def post(self, request):
        serializer = QuoteRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)

        package = None
        if data.get("package_slug"):
            from apps.packages.models import PackageStatus
            from apps.packages.services import package_queryset

            package = package_queryset().filter(slug=data.pop("package_slug")).first()
            if package is None:
                raise AtlasError("NOT_FOUND", "No published package matches that slug.",
                                 status_code=404)
        destination = None
        if data.get("destination_slug"):
            from apps.destinations.models import Destination

            destination = Destination.objects.filter(
                slug=data.pop("destination_slug"), is_active=True).first()
            if destination is None:
                raise AtlasError("NOT_FOUND", "No destination matches that slug.",
                                 status_code=404)

        quote_request = create_request(
            data={
                "package_id": package.pk if package else None,
                "destination_id": destination.pk if destination else None,
                "contact_name": data["contact_name"],
                "contact_email": data["contact_email"],
                "contact_phone": data.get("contact_phone", ""),
                "travel_date": data.get("travel_date"),
                "return_date": data.get("return_date"),
                "adults": data["adults"],
                "children": data["children"],
                "budget_amount": data.get("budget_amount"),
                "currency": data["currency"],
                "message": data.get("message", ""),
            },
            customer=request.user,
        )
        return Response({"data": QuoteRequestSerializer(quote_request).data,
                          "meta": {}}, status=status.HTTP_201_CREATED)


class QuoteRequestDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "quote"

    @extend_schema(responses={200: QuoteRequestSerializer}, tags=["quotes"])
    def get(self, request, public_id):
        quote_request = _scoped_request(request, public_id)
        return Response({"data": QuoteRequestSerializer(quote_request).data,
                         "meta": {}})


class QuoteMessageAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "quote"

    @extend_schema(request=QuoteMessageCreateSerializer,
                   responses={200: QuoteMessageSerializer(many=True)},
                   tags=["quotes"], summary="Messages on a quote request")
    def get(self, request, public_id):
        quote_request = _scoped_request(request, public_id)
        return Response({"data": QuoteMessageSerializer(
            quote_request.messages.order_by("created_at"), many=True).data,
            "meta": {}})

    @extend_schema(request=QuoteMessageCreateSerializer,
                   responses={201: QuoteMessageSerializer}, tags=["quotes"])
    def post(self, request, public_id):
        manager = request.user.is_staff
        quote_request = _scoped_request(request, public_id, manager=manager)
        serializer = QuoteMessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        internal = serializer.validated_data["internal"]
        if internal:
            membership = request.user.agency_memberships.filter(is_active=True).first()
            if not request.user.is_staff and not (
                membership and quote_request.agency_id == membership.agency_id
            ):
                raise AtlasError("FORBIDDEN",
                                 "Internal notes are limited to the agency.",
                                 status_code=403)
        message = add_message(request=quote_request,
                              body=serializer.validated_data["body"],
                              author=request.user, internal=internal)
        return Response({"data": QuoteMessageSerializer(message).data, "meta": {}},
                        status=status.HTTP_201_CREATED)


def _scoped_quote(request, public_id) -> Quote:
    quote = get_object_or_404(Quote.objects.select_related("request__customer",
                                                           "request__agency"),
                                public_id=public_id)
    try:
        _request_scope(quote.request, request.user)
    except DjangoValidationError as exc:
        raise AtlasError("NOT_FOUND", "No quote matches that id.",
                         status_code=404) from exc
    return quote


class QuoteDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "quote"

    @extend_schema(responses={200: QuoteSerializer}, tags=["quotes"])
    def get(self, request, public_id):
        quote = _scoped_quote(request, public_id)
        return Response({"data": QuoteSerializer(quote).data, "meta": {}})


class QuoteAcceptAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "quote"

    @extend_schema(request=QuoteAcceptSerializer,
                   responses={200: BookingSerializer}, tags=["quotes"],
                   summary="Accept and convert a quote (Idempotency-Key required)")
    def post(self, request, public_id):
        quote = _scoped_quote(request, public_id)
        # Accepting converts into a booking and posts credit: only the requesting
        # customer or a manager of the owning agency may accept.
        manager = bool(quote.request.agency_id and request.user.agency_memberships.filter(
            agency_id=quote.request.agency_id, is_active=True,
            role__in=("AGENCY_OWNER", "AGENCY_MANAGER")).exists())
        if quote.request.customer_id != request.user.pk and not (
            request.user.is_staff or manager
        ):
            raise AtlasError("FORBIDDEN", "You cannot accept this quote.",
                             status_code=403)
        # CONVERTED stays acceptable: the service returns the booking it already
        # created (created=False), so a repeat acceptance is predictable and
        # never produces a second booking.
        if quote.status not in {"PROPOSED", "ACCEPTED", "CONVERTED"}:
            raise AtlasError("INVALID_TRANSITION",
                             "Only a proposed quote can be accepted.",
                             status_code=409)

        serializer = QuoteAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        customer = quote.request.customer or request.user

        payload = dict(request.data)
        with transaction.atomic():
            record, replay = claim(request, scope="quote-accept", payload=payload,
                                    resource=str(quote.public_id))
            if replay:
                return Response(replay[1], status=replay[0],
                                headers={"Idempotent-Replay": "true"})
            try:
                booking, created = accept_and_convert_quote(
                    quote,
                    actor=request.user,
                    customer=customer,
                    contact_name=data.get("contact_name")
                    or quote.request.contact_name,
                    contact_email=data.get("contact_email")
                    or quote.request.contact_email,
                    contact_phone=data.get("contact_phone")
                    or quote.request.contact_phone,
                )
            except QuoteAlreadyAccepted as exc:
                raise AtlasError("QUOTE_ALREADY_ACCEPTED", str(exc),
                                 status_code=409) from exc
            except DjangoValidationError as exc:
                raise AtlasError("VALIDATION_ERROR", " ".join(exc.messages),
                                 status_code=400) from exc
            body = {"data": BookingSerializer(booking).data, "meta": {}}
            complete(record, status_code=200, body=body)
        return Response(body)


class QuoteDeclineAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "quote"

    @extend_schema(request=QuoteDeclineSerializer,
                   responses={200: QuoteSerializer}, tags=["quotes"])
    def post(self, request, public_id):
        quote = _scoped_quote(request, public_id)
        serializer = QuoteDeclineSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            quote = decline_quote(quote, actor=request.user,
                                   reason=serializer.validated_data.get("reason", ""))
        except DjangoValidationError as exc:
            raise AtlasError("INVALID_TRANSITION", " ".join(exc.messages),
                             status_code=409) from exc
        return Response({"data": QuoteSerializer(quote).data, "meta": {}})
