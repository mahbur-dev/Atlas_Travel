"""Activity and experience API views."""
from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.services import create_activity_booking, create_experience_booking
from apps.core.response import EnvelopeResponse

from .api_serializers import (
    ActivityDetailSerializer, ActivitySerializer, ActivitySlotSerializer,
    ExperienceSessionSerializer,
)
from .models import Activity, ActivityAvailabilitySlot, ExperienceSession


class ActivityListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = ActivitySerializer

    def get_queryset(self):
        qs = Activity.objects.filter(is_active=True, selling_mode="DIRECT").select_related("destination", "category")
        destination = self.request.query_params.get("destination")
        if destination:
            qs = qs.filter(destination__slug=destination)
        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category__slug=category)
        return qs


class ActivityDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = ActivityDetailSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return Activity.objects.filter(is_active=True).select_related("destination", "category")

    def retrieve(self, request, *args, **kwargs):
        return EnvelopeResponse(self.get_serializer(self.get_object()).data)


class ActivitySlotsAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, slug: str):
        activity = get_object_or_404(Activity.objects.filter(is_active=True), slug=slug)
        slots = ActivityAvailabilitySlot.objects.filter(activity=activity, is_active=True)
        return Response(ActivitySlotSerializer(slots, many=True).data)


class ExperienceListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = ActivitySerializer

    def get_queryset(self):
        qs = Activity.objects.filter(is_active=True, selling_mode="SESSION").select_related("destination", "category")
        destination = self.request.query_params.get("destination")
        if destination:
            qs = qs.filter(destination__slug=destination)
        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category__slug=category)
        return qs


class ExperienceDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = ActivityDetailSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return Activity.objects.filter(is_active=True).select_related("destination", "category")

    def retrieve(self, request, *args, **kwargs):
        return EnvelopeResponse(self.get_serializer(self.get_object()).data)


class ExperienceSessionsAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, slug: str):
        activity = get_object_or_404(Activity.objects.filter(is_active=True), slug=slug)
        sessions = ExperienceSession.objects.filter(activity=activity, is_active=True)
        return Response(ExperienceSessionSerializer(sessions, many=True).data)


class ActivityBookingCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug: str):
        activity = get_object_or_404(Activity.objects.filter(is_active=True), slug=slug)
        slot = get_object_or_404(ActivityAvailabilitySlot, pk=request.data.get("slot"), activity=activity, is_active=True)
        booking = create_activity_booking(
            customer=request.user, activity=activity, slot=slot,
            participants=int(request.data.get("participants", 1)),
            contact_name=request.data.get("contact_name") or request.user.get_full_name(),
            contact_email=request.data.get("contact_email") or request.user.email,
            contact_phone=request.data.get("contact_phone", ""),
            special_requests=request.data.get("special_requests", ""),
            idempotency_key=request.data.get("idempotency_key") or None,
            actor=request.user,
        )
        return Response({"reference": booking.reference, "total_amount": str(booking.total_amount),
                         "currency": booking.currency, "status": booking.status}, status=201)


class ExperienceBookingCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug: str):
        activity = get_object_or_404(Activity.objects.filter(is_active=True), slug=slug)
        session = get_object_or_404(ExperienceSession, pk=request.data.get("session"), activity=activity, is_active=True)
        booking = create_experience_booking(
            customer=request.user, activity=activity, session=session,
            participants=int(request.data.get("participants", 1)),
            contact_name=request.data.get("contact_name") or request.user.get_full_name(),
            contact_email=request.data.get("contact_email") or request.user.email,
            contact_phone=request.data.get("contact_phone", ""),
            special_requests=request.data.get("special_requests", ""),
            idempotency_key=request.data.get("idempotency_key") or None,
            actor=request.user,
        )
        return Response({"reference": booking.reference, "total_amount": str(booking.total_amount),
                         "currency": booking.currency, "status": booking.status}, status=201)