"""Readiness checks for Activity products (Phase 2)."""
from __future__ import annotations

from .models import ActivityAvailabilitySlot, ExperienceSession


def activity_readiness(activity) -> dict:
    problems: list[str] = []
    if not (activity.name or "").strip():
        problems.append("The activity needs a name.")
    if not activity.slug:
        problems.append("The activity needs a slug.")
    if activity.destination is None:
        problems.append("The activity needs a destination.")
    if not activity.price_per_person or activity.price_per_person <= 0:
        problems.append("Verified pricing is required before publishing.")
    if activity.selling_mode == "DIRECT":
        if not ActivityAvailabilitySlot.objects.filter(activity=activity, is_active=True).exists():
            problems.append("A direct activity needs at least one active availability slot.")
    else:
        if not ExperienceSession.objects.filter(activity=activity, is_active=True).exists():
            problems.append("A session activity needs at least one active session.")
    return {"ready": not problems, "problems": problems}