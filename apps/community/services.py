from __future__ import annotations

from django.db.models import QuerySet

from .models import DemoCustomerProfile, TravellerExperience


def published_profiles() -> QuerySet[DemoCustomerProfile]:
    return DemoCustomerProfile.objects.filter(is_demo=True).prefetch_related("visited_destinations")


def featured_profiles(limit: int = 6) -> QuerySet[DemoCustomerProfile]:
    return published_profiles().filter(is_featured=True).order_by("name")[:limit]


def published_experiences() -> QuerySet[TravellerExperience]:
    return (
        TravellerExperience.objects.filter(is_demo=True)
        .select_related("profile", "destination")
        .prefetch_related("gallery")
    )


def featured_experiences(limit: int = 6) -> QuerySet[TravellerExperience]:
    return published_experiences().filter(is_featured=True).order_by("-created_at")[:limit]


def experiences_for_destination(destination, limit: int = 6) -> QuerySet[TravellerExperience]:
    return published_experiences().filter(destination=destination).order_by("-created_at")[:limit]


def experiences_for_profile(profile, limit: int = 12) -> QuerySet[TravellerExperience]:
    return published_experiences().filter(profile=profile).order_by("-created_at")[:limit]
