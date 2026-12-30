"""Activity and experience API views."""
from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.services import (
    create_activity_booking, create_experience_booking, create_guide_booking,
)
from apps.core.response import EnvelopeResponse

from .api_serializers import (
    ActivityDetailSerializer, ActivitySerializer, ActivitySlotSerializer,
    ExperienceSessionSerializer, GuideSerializer, GuideAvailabilitySerializer,
)
from .models import (
    Activity, ActivityAvailabilitySlot, ExperienceSession, Guide, GuideAvailability,
)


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

class GuideListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = GuideSerializer

    def get_queryset(self):
        from django.db.models import Exists, OuterRef
        avail = GuideAvailability.objects.filter(guide=OuterRef("pk"), is_available=True)
        return Guide.objects.filter(
            is_active=True, day_rate__gt=0,
        ).annotate(has_availability=Exists(avail)).filter(has_availability=True)


class GuideDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = GuideSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return Guide.objects.filter(is_active=True)

    def retrieve(self, request, *args, **kwargs):
        return EnvelopeResponse(self.get_serializer(self.get_object()).data)


class GuideAvailabilityAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, slug: str):
        guide = get_object_or_404(Guide, slug=slug, is_active=True)
        avails = GuideAvailability.objects.filter(guide=guide, is_available=True)
        return Response(GuideAvailabilitySerializer(avails, many=True).data)


class GuideBookingCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug: str):
        guide = get_object_or_404(Guide, slug=slug, is_active=True)
        avail = get_object_or_404(
            GuideAvailability, pk=request.data.get("availability"),
            guide=guide, is_available=True,
        )
        from datetime import time as _time
        def _parse(t, default):
            if not t:
                return None if default is None else default
            try:
                h, m = str(t).split(":")
                return _time(int(h), int(m))
            except Exception:
                return default
        st = _parse(request.data.get("start_time"), None)
        et = _parse(request.data.get("end_time"), None)
        if st is None or et is None:
            return Response({"detail": "start_time and end_time are required."}, status=400)
        booking = create_guide_booking(
            customer=request.user, guide=guide, availability=avail,
            start_time=st, end_time=et,
            contact_name=request.data.get("contact_name") or request.user.get_full_name(),
            contact_email=request.data.get("contact_email") or request.user.email,
            contact_phone=request.data.get("contact_phone", ""),
            special_requests=request.data.get("special_requests", ""),
            idempotency_key=request.data.get("idempotency_key") or None,
            actor=request.user,
        )
        return Response({"reference": booking.reference, "total_amount": str(booking.total_amount),
                         "currency": booking.currency, "status": booking.status}, status=201)
