"""Readiness checks for TransportService (Phase 3)."""
from __future__ import annotations

from .models import TransportCapacitySlot


def transport_service_readiness(service) -> dict:
    problems: list[str] = []
    if not (service.name or "").strip():
        problems.append("The transport service needs a name.")
    if service.route_id is None:
        problems.append("The transport service needs a route.")
    if not service.price_per_seat or service.price_per_seat <= 0:
        problems.append("Verified pricing is required before publishing.")
    if service.seats < 1:
        problems.append("The transport service needs a seat capacity.")
    if not TransportCapacitySlot.objects.filter(
        transport_service=service, is_active=True
    ).exists():
        problems.append("The service needs at least one active capacity slot.")
    return {"ready": not problems, "problems": problems}