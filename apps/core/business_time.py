"""Business reference timezone and date boundaries (OD-04 / OD-05).

The marketplace runs on one business calendar: ``Asia/Dhaka``. Django keeps
storing and comparing timestamps in UTC (``TIME_ZONE = "UTC"``, ``USE_TZ = True``);
this module answers the separate question "what calendar date is it for the
business?" and nothing else.

Approved scope: package discovery, departure-date eligibility and, once it
exists, booking-cutoff calculation. Destination-local *display* of times is a
separate internationalization concern (``BR-I18N-07``) and is deliberately not
handled here.

The zone is fixed in code, not in the database: there is no ``SiteSetting`` and
no Admin field, so changing it is a code change with its own review. No stored
timestamp is ever converted or rewritten by this module.
"""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from django.utils import timezone

BUSINESS_TIME_ZONE = "Asia/Dhaka"

_BUSINESS_TZ = ZoneInfo(BUSINESS_TIME_ZONE)


def business_timezone() -> ZoneInfo:
    """The single business reference zone."""
    return _BUSINESS_TZ


def to_business_timezone(moment: datetime) -> datetime:
    """Render an aware datetime in the business zone.

    A naive datetime is rejected rather than guessed: the project stores aware
    UTC timestamps only, so silently attaching a zone would hide a bug.
    """
    if timezone.is_naive(moment):
        raise ValueError(
            "to_business_timezone() needs an aware datetime; Atlas stores aware UTC."
        )
    return moment.astimezone(_BUSINESS_TZ)


def business_now(*, now: datetime | None = None) -> datetime:
    """The current instant in the business zone.

    ``now`` injects a fixed instant for deterministic tests and is the only way
    to make this function non-clock-dependent.
    """
    return to_business_timezone(now if now is not None else timezone.now())


def business_today(*, now: datetime | None = None) -> date:
    """The business calendar date — "today" for every eligibility decision."""
    return business_now(now=now).date()
