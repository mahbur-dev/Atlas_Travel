"""Payment, refund and inbound webhook endpoints (WP-05.4.6)."""
from __future__ import annotations

import json
from decimal import Decimal

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import AtlasError, DepartureOnRequest
from apps.core.idempotency import claim, complete
from apps.core.money import money
from apps.core.pagination import StandardPagination

from .api_serializers import (
    PaymentInitiateSerializer,
    PaymentSerializer,
    RefundRequestSerializer,
    RefundSerializer,
)
from .gateways import GatewayError, get_gateway
from .models import Payment, Refund
from .services import (
    create_refund,
    handle_webhook,
    payment_checkout_url,
    refundable_available,
    start_payment,
)
from .throttle import WebhookRateThrottle

WEBHOOK_SIGNATURE_HEADER = "X-Atlas-Signature"
WEBHOOK_TIMESTAMP_HEADER = "X-Atlas-Timestamp"


def _owned_booking(request, reference: str):
    from apps.bookings.models import Booking

    booking = get_object_or_404(Booking, reference=reference)
    if booking.customer_id != request.user.pk and not request.user.is_staff:
        raise AtlasError("NOT_FOUND", "No booking matches that reference.",
                         status_code=404)
    return booking


def _owned_payment(request, reference: str) -> Payment:
    payment = get_object_or_404(Payment.objects.select_related("booking"),
                                  reference=reference)
    owner = payment.created_by_id or (
        payment.booking.customer_id if payment.booking_id else None)
    if owner != request.user.pk and not request.user.is_staff:
        raise AtlasError("NOT_FOUND", "No payment matches that reference.",
                         status_code=404)
    return payment


def _owned_refund(request, public_id) -> Refund:
    refund = get_object_or_404(Refund.objects.select_related("booking"),
                                 public_id=public_id)
    if refund.booking.customer_id != request.user.pk and not request.user.is_staff:
        raise AtlasError("NOT_FOUND", "No refund matches that id.", status_code=404)
    return refund


class PaymentInitiateAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "payment"

    @extend_schema(responses={200: PaymentSerializer(many=True)},
                   tags=["payments"], summary="Payment history for a booking")
    def get(self, request, reference: str):
        booking = _owned_booking(request, reference)
        rows = booking.payments.order_by("-created_at")
        return Response({"data": PaymentSerializer(rows, many=True).data,
                         "meta": {}})

    @extend_schema(request=PaymentInitiateSerializer,
                   responses={201: PaymentSerializer}, tags=["payments"],
                   summary="Initiate a payment (Idempotency-Key required)")
    def post(self, request, reference: str):
        booking = _owned_booking(request, reference)
        serializer = PaymentInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        amount = serializer.validated_data.get("amount")

        payload = dict(request.data)
        from django.db import transaction

        with transaction.atomic():
            # The booking reference is part of the fingerprint: the same key on
            # another booking is a conflict, never a replay of this payment.
            record, replay = claim(request, scope="payment", payload=payload,
                                    resource=booking.reference)
            if replay:
                return Response(replay[1], status=replay[0],
                                headers={"Idempotent-Replay": "true"})
            try:
                payment = start_payment(
                    booking,
                    amount=amount,
                    actor=request.user,
                    idempotency_key=request.headers.get("Idempotency-Key"),
                )
            except DepartureOnRequest as exc:
                from apps.quotes.services import quote_request_url

                package = (booking.package_version.package
                           if booking.package_version_id else None)
                raise DepartureOnRequest(
                    str(exc), quote_url=quote_request_url(package=package)
                ) from exc
            except GatewayError as exc:
                raise AtlasError(
                    "PAYMENT_PROVIDER_ERROR", str(exc),
                    status_code=503 if exc.retryable else 400,
                ) from exc
            except ValueError as exc:
                raise AtlasError("VALIDATION_ERROR", str(exc), status_code=400) from exc
            data = PaymentSerializer(payment).data
            body = {"data": {
                **data,
                "checkout_url": payment_checkout_url(payment),
            }, "meta": {}}
            complete(record, status_code=201, body=body)
        return Response(body, status=status.HTTP_201_CREATED)


class PaymentDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "payment"

    @extend_schema(responses={200: PaymentSerializer}, tags=["payments"])
    def get(self, request, reference: str):
        payment = _owned_payment(request, reference)
        return Response({"data": PaymentSerializer(payment).data, "meta": {}})


class BookingPaymentsAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PaymentSerializer
    pagination_class = StandardPagination

    def get_queryset(self):
        booking = _owned_booking(self.request, self.kwargs["reference"])
        return booking.payments.order_by("-created_at")


class RefundRequestAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "payment"

    @extend_schema(request=RefundRequestSerializer,
                   responses={201: RefundSerializer}, tags=["refunds"],
                   summary="Request a refund (Idempotency-Key required)")
    def post(self, request, reference: str):
        booking = _owned_booking(request, reference)
        serializer = RefundRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        requested = data.get("amount")

        payload = dict(request.data)
        from django.db import transaction

        with transaction.atomic():
            # The booking reference is part of the fingerprint: the same key on
            # another booking is a conflict, never a replay of this refund.
            record, replay = claim(request, scope="refund", payload=payload,
                                    resource=booking.reference)
            if replay:
                return Response(replay[1], status=replay[0],
                                headers={"Idempotent-Replay": "true"})
            # Pending refunds reserve their amount, so this check is repeated
            # under the booking lock taken by create_refund; two concurrent
            # requests can never spend the same money twice.
            available = refundable_available(booking)
            amount = money(requested if requested is not None else available)
            if amount <= 0:
                raise AtlasError("VALIDATION_ERROR", "There is nothing refundable.",
                                 status_code=400)
            if amount > available:
                raise AtlasError("VALIDATION_ERROR",
                                 "The amount exceeds the refundable balance.",
                                 status_code=400,
                                 details={"amount": [f"Maximum is {available}."]})
            refund = create_refund(booking, amount, reason=data["reason"],
                                    actor=request.user,
                                    note=data.get("note", ""))
            if refund is None:
                raise AtlasError("VALIDATION_ERROR", "There is nothing refundable.",
                                 status_code=400)
            body = {"data": RefundSerializer(refund).data, "meta": {}}
            complete(record, status_code=201, body=body)
        return Response(body, status=status.HTTP_201_CREATED)


class RefundDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "payment"

    @extend_schema(responses={200: RefundSerializer}, tags=["refunds"])
    def get(self, request, public_id):
        refund = _owned_refund(request, public_id)
        return Response({"data": RefundSerializer(refund).data, "meta": {}})


class PaymentWebhookAPIView(APIView):
    """Inbound provider callback: raw-body HMAC, replay window, idempotent."""

    permission_classes = [AllowAny]
    authentication_classes = []
    # Signature verification is the authentication. A scoped, configurable rate
    # limit per source address bounds abuse before the body is parsed, without
    # blocking legitimate provider retries (which are idempotent).
    throttle_classes = [WebhookRateThrottle]

    @extend_schema(
        request=None,
        responses={
            200: OpenApiResponse(description="Event accepted or already applied"),
            401: OpenApiResponse(description="Invalid signature or replay window"),
        },
        auth=[],
        tags=["payments"],
        summary="Provider webhook (raw-body signature verified)",
        description=(
            "Verified from the raw request body with X-Atlas-Signature and "
            "X-Atlas-Timestamp (5 minute replay window), then processed "
            "idempotently by provider event id."
        ),
    )
    def post(self, request, provider_code: str):
        raw = request.body or b""
        signature = request.headers.get(WEBHOOK_SIGNATURE_HEADER, "")
        timestamp = request.headers.get(WEBHOOK_TIMESTAMP_HEADER, "")
        try:
            gateway = get_gateway(provider_code)
        except ValueError as exc:
            raise AtlasError("NOT_FOUND", "Unknown payment provider.",
                             status_code=404) from exc

        verification = gateway.verify_raw_webhook(raw, signature, timestamp)
        if not verification.valid:
            # 401: never process an unverified callback and log no secret.
            raise AtlasError("WEBHOOK_SIGNATURE_INVALID",
                             "The webhook signature is not valid.",
                             status_code=401)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AtlasError("VALIDATION_ERROR", "The webhook body is not JSON.",
                             status_code=400) from exc
        if not isinstance(payload, dict):
            raise AtlasError("VALIDATION_ERROR", "The webhook body must be an object.",
                             status_code=400)

        result = handle_webhook(payload=payload, signature=signature,
                                gateway_code=provider_code, assume_verified=True)
        return Response({"data": result, "meta": {}})
