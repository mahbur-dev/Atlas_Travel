"""Public activity and experience views."""
from __future__ import annotations

import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from apps.bookings.services import (
    create_activity_booking, create_experience_booking, create_guide_booking,
)
from .models import (
    Activity, ActivityAvailabilitySlot, ExperienceSession, Guide, GuideAvailability,
)
from .readiness import GuideReadiness


def activity_list(request):
    qs = Activity.objects.filter(is_active=True, selling_mode="DIRECT").select_related(
        "destination", "destination__country", "category"
    )
    destination = request.GET.get("destination")
    if destination:
        qs = qs.filter(destination__slug=destination)
    category = request.GET.get("category")
    if category:
        qs = qs.filter(category__slug=category)
    return render(request, "experiences/activity_list.html", {
        "activities": qs,
        "query": request.GET.get("q", ""),
    })


def experience_list(request):
    qs = Activity.objects.filter(is_active=True, selling_mode="SESSION").select_related(
        "destination", "destination__country", "category"
    )
    destination = request.GET.get("destination")
    if destination:
        qs = qs.filter(destination__slug=destination)
    category = request.GET.get("category")
    if category:
        qs = qs.filter(category__slug=category)
    return render(request, "experiences/experience_list.html", {
        "experiences": qs,
        "query": request.GET.get("q", ""),
    })


def activity_detail(request, slug):
    activity = get_object_or_404(
        Activity.objects.filter(
            is_active=True, selling_mode="DIRECT"
        ).select_related(
            "destination", "destination__country", "category"
        ),
        slug=slug,
    )
    slots = ActivityAvailabilitySlot.objects.filter(
        activity=activity, is_active=True
    ).order_by("slot_date", "start_time")
    return render(request, "experiences/activity_detail.html", {
        "activity": activity,
        "slots": slots,
        "idempotency_key": uuid.uuid4().hex,
        "seo_title": activity.display_meta_title,
        "seo_description": activity.display_meta_description,
    })


def experience_detail(request, slug):
    activity = get_object_or_404(
        Activity.objects.filter(
            is_active=True, selling_mode="SESSION"
        ).select_related(
            "destination", "destination__country", "category"
        ),
        slug=slug,
    )
    sessions = ExperienceSession.objects.filter(
        activity=activity, is_active=True
    ).order_by("session_date", "start_time")
    return render(request, "experiences/experience_detail.html", {
        "activity": activity,
        "sessions": sessions,
        "idempotency_key": uuid.uuid4().hex,
        "seo_title": activity.display_meta_title,
        "seo_description": activity.display_meta_description,
    })


@login_required
@require_POST
def book_activity(request, slug):
    activity = get_object_or_404(
        Activity.objects.filter(is_active=True, selling_mode="DIRECT"), slug=slug
    )
    slot = get_object_or_404(
        ActivityAvailabilitySlot.objects.filter(is_active=True),
        pk=request.POST.get("slot"),
        activity=activity,
    )
    try:
        participants = max(1, int(request.POST.get("participants", 1)))
    except (TypeError, ValueError):
        participants = 1
    membership = request.user.agency_memberships.filter(is_active=True).select_related(
        "agency"
    ).first() if hasattr(request.user, "agency_memberships") else None
    try:
        booking = create_activity_booking(
            customer=request.user,
            activity=activity,
            slot=slot,
            participants=participants,
            contact_name=request.POST.get("contact_name") or request.user.get_full_name(),
            contact_email=request.POST.get("contact_email") or request.user.email,
            contact_phone=request.POST.get("contact_phone", ""),
            agency=membership.agency if membership else None,
            coupon_code=request.POST.get("coupon_code", ""),
            special_requests=request.POST.get("special_requests", ""),
            idempotency_key=request.POST.get("idempotency_key") or None,
            actor=request.user,
        )
    except (ValidationError, ValueError, Exception) as exc:  # noqa: BLE001
        messages.error(request, str(exc) or _("That slot cannot be booked."))
        return redirect("experiences:activity_detail", slug=slug)
    messages.success(request, _("Booking %(reference)s created. Complete payment to confirm.") % {"reference": booking.reference})
    return redirect("bookings:pay", reference=booking.reference)


@login_required
@require_POST
def book_experience(request, slug):
    activity = get_object_or_404(
        Activity.objects.filter(is_active=True, selling_mode="SESSION"), slug=slug
    )
    session = get_object_or_404(
        ExperienceSession.objects.filter(is_active=True),
        pk=request.POST.get("session"),
        activity=activity,
    )
    try:
        participants = max(1, int(request.POST.get("participants", 1)))
    except (TypeError, ValueError):
        participants = 1
    membership = request.user.agency_memberships.filter(is_active=True).select_related(
        "agency"
    ).first() if hasattr(request.user, "agency_memberships") else None
    try:
        booking = create_experience_booking(
            customer=request.user,
            activity=activity,
            session=session,
            participants=participants,
            contact_name=request.POST.get("contact_name") or request.user.get_full_name(),
            contact_email=request.POST.get("contact_email") or request.user.email,
            contact_phone=request.POST.get("contact_phone", ""),
            agency=membership.agency if membership else None,
            coupon_code=request.POST.get("coupon_code", ""),
            special_requests=request.POST.get("special_requests", ""),
            idempotency_key=request.POST.get("idempotency_key") or None,
            actor=request.user,
        )
    except (ValidationError, ValueError, Exception) as exc:  # noqa: BLE001
        messages.error(request, str(exc) or _("That session cannot be booked."))
        return redirect("experiences:experience_detail", slug=slug)
    messages.success(request, _("Booking %(reference)s created. Complete payment to confirm.") % {"reference": booking.reference})
    return redirect("bookings:pay", reference=booking.reference)


def guide_list(request):
    qs = Guide.objects.filter(is_active=True)
    guides = [g for g in qs if GuideReadiness(g)["ready"]]
    return render(request, "experiences/guide_list.html", {"guides": guides})


def guide_detail(request, slug):
    guide = get_object_or_404(Guide.objects.filter(is_active=True), slug=slug)
    availability = GuideAvailability.objects.filter(guide=guide, is_available=True).order_by("date")
    readiness = GuideReadiness(guide)
    return render(request, "experiences/guide_detail.html", {
        "guide": guide,
        "availability": availability,
        "ready": readiness["ready"],
        "problems": readiness["problems"],
        "idempotency_key": uuid.uuid4().hex,
    })


@login_required
@require_POST
def book_guide(request, slug):
    guide = get_object_or_404(Guide.objects.filter(is_active=True), slug=slug)
    avail = get_object_or_404(
        GuideAvailability.objects.filter(is_available=True),
        pk=request.POST.get("availability"),
        guide=guide,
    )
    from datetime import time as _time
    def _parse(t):
        try:
            h, m = t.split(":")
            return _time(int(h), int(m))
        except Exception:
            return None
    st = _parse(request.POST.get("start_time"))
    et = _parse(request.POST.get("end_time"))
    if st is None or et is None:
        messages.error(request, _("Start and end times are required."))
        return redirect("experiences:guide_detail", slug=guide.slug)
    try:
        booking = create_guide_booking(
            customer=request.user,
            guide=guide,
            availability=avail,
            start_time=st,
            end_time=et,
            contact_name=request.POST.get("contact_name") or request.user.get_full_name(),
            contact_email=request.POST.get("contact_email") or request.user.email,
            contact_phone=request.POST.get("contact_phone", ""),
            special_requests=request.POST.get("special_requests", ""),
            idempotency_key=request.POST.get("idempotency_key") or None,
            actor=request.user,
        )
    except Exception as exc:  # noqa: BLE001
        messages.error(request, str(exc) or _("That guide cannot be booked."))
        return redirect("experiences:guide_detail", slug=guide.slug)
    messages.success(request, _("Booking %(reference)s created. Complete payment to confirm.") % {"reference": booking.reference})
    return redirect("bookings:pay", reference=booking.reference)


def excursion_list(request):
    qs = Activity.objects.filter(is_active=True, product_kind="EXCURSION").select_related(
        "destination", "destination__country", "category"
    )
    return render(request, "experiences/excursion_list.html", {"excursions": qs})
