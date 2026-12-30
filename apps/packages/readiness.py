"""The single authoritative gate for publishing a package version.

``publish_readiness`` in ``costing.py`` covers the pricing workspace; this module
adds package identity, itinerary completeness and capacity, and is called by
``PackageVersion.publish()``. Admin actions, seeds, scripts and future APIs all
go through that one method, so no entry point can skip the checks.
"""
from __future__ import annotations

from django.core.exceptions import ValidationError

from .costing import publish_readiness as cost_readiness
from .models import PackageStatus, VersionStatus
from .services import validate_itinerary


def version_readiness(version, *, user=None) -> dict:
    problems: list[str] = []
    package = version.package

    if package is None or not package.pk:
        problems.append("The version has no package.")
    elif not package.name.strip() or not package.code.strip():
        problems.append("The package needs a name and a code.")

    days = list(version.days.all())
    expected = set(range(1, version.duration_days + 1))
    present = {day.day_number for day in days}
    if not days:
        problems.append("The itinerary has no days.")
    elif present != expected:
        missing = sorted(expected - present)
        extra = sorted(present - expected)
        if missing:
            problems.append(f"The itinerary is missing day(s): {missing}.")
        if extra:
            problems.append(f"The itinerary has day(s) outside the duration: {extra}.")
    for day in days:
        if not day.title.strip():
            problems.append(f"Day {day.day_number} has no title.")

    if version.seat_capacity < 1:
        problems.append("Set a departure seat capacity of at least 1.")

    if not version.departures.exists():
        problems.append("The version has no departures.")

    problems.extend(validate_itinerary(version))

    sheet = getattr(version, "cost_sheet", None)
    if sheet is None:
        problems.append("The version has no cost sheet.")
    else:
        if sheet.status not in {"APPROVED", "PUBLISHED"}:
            problems.append("The cost sheet must be approved before publishing.")
        result = cost_readiness(sheet, user=user)
        problems.extend(result["problems"])

    if not version.hotel_components.exists() and not sheet:
        problems.append("A package needs accommodation or a cost sheet.")

    return {
        "ready": not problems,
        "problems": problems,
        "version_status": version.status,
    }


def assert_publishable(version, *, user=None) -> None:
    result = version_readiness(version, user=user)
    if not result["ready"]:
        raise ValidationError(result["problems"])


def is_publicly_visible(package) -> bool:
    """Only a PUBLISHED package whose current version is PUBLISHED is public."""
    if package.status != PackageStatus.PUBLISHED:
        return False
    version = package.current_version
    return bool(version and version.status == VersionStatus.PUBLISHED)
