from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.services import create_transfer_booking

from .api_serializers import TransportServiceSerializer, TransportSlotSerializer
from .models import TransportCapacitySlot, TransportService
from .readiness import transport_service_readiness


class TransportServiceListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = TransportServiceSerializer

    def get_queryset(self):
        from django.db.models import Exists, OuterRef, Q
        from .models import TransportCapacitySlot
        slot_exists = TransportCapacitySlot.objects.filter(
            transport_service=OuterRef("pk"), is_active=True
        )
        qs = TransportService.objects.filter(is_active=True).filter(
            route__isnull=False,
            price_per_seat__gt=0,
        ).filter(
            Q(seat_capacity__gt=0) | Q(vehicle__seat_capacity__gt=0)
        ).annotate(
            has_slot=Exists(slot_exists)
        ).filter(has_slot=True)
        return qs


class TransportServiceDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = TransportServiceSerializer
    lookup_field = "public_id"

    def get_queryset(self):
        return TransportService.objects.filter(is_active=True)

    def retrieve(self, request, *args, **kwargs):
        from apps.core.response import EnvelopeResponse
        return EnvelopeResponse(self.get_serializer(self.get_object()).data)


class TransportSlotsAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, public_id: str):
        service = get_object_or_404(TransportService, public_id=public_id, is_active=True)
        slots = TransportCapacitySlot.objects.filter(transport_service=service, is_active=True)
        return Response(TransportSlotSerializer(slots, many=True).data)


class TransportBookingCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, public_id: str):
        service = get_object_or_404(TransportService, public_id=public_id, is_active=True)
        slot = get_object_or_404(
            TransportCapacitySlot, pk=request.data.get("slot"),
            transport_service=service, is_active=True,
        )
        booking = create_transfer_booking(
            customer=request.user, transport_service=service, slot=slot,
            passengers=int(request.data.get("passengers", 1)),
            contact_name=request.data.get("contact_name") or request.user.get_full_name(),
            contact_email=request.data.get("contact_email") or request.user.email,
            contact_phone=request.data.get("contact_phone", ""),
            special_requests=request.data.get("special_requests", ""),
            idempotency_key=request.data.get("idempotency_key") or None,
            actor=request.user,
        )
        return Response({"reference": booking.reference, "total_amount": str(booking.total_amount),
                         "currency": booking.currency, "status": booking.status}, status=201)