"""Hybrid package costing (BD-02, ADR-027/ADR-035).

Waterfall:

    components (each converted to the sheet currency, FX snapshot stored)
        → calculated_cost
        → per-component manual overrides + sheet-level adjustment
        → final_cost
        → markup → calculated_selling_price
        → manual b2c price override / b2b price
        → margin check (warn / block)

Nothing here is exposed to customers or unauthorised agency users; the API
serializers omit cost fields entirely (ADR-028) and contract tests assert it.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import CostFxIncomplete, MissingFxRate
from apps.core.money import margin_pct, money, percent
from apps.core.services import record_audit
from apps.pricing.services import resolve_fx

from .immutability import PublishedVersionImmutable, version_is_immutable
from .models import (
    CostComponentType,
    CostSheetStatus,
    PackageCostComponent,
    PackageCostSheet,
    PackagePricing,
    PricingOverrideLog,
)


class MarginError(Exception):
    """Raised when a price would publish below the configured floor."""

    def __init__(self, margin: Decimal, message: str) -> None:
        super().__init__(message)
        self.margin = margin


def assert_sheet_mutable(sheet: PackageCostSheet) -> None:
    """The pricing workspace is closed once its version is published or archived."""
    if version_is_immutable(sheet.version_id):
        raise PublishedVersionImmutable(
            "The cost sheet of a published or archived version is immutable. "
            "Create a new version."
        )


def _component_rows(version) -> list[dict]:
    rows: list[dict] = []

    for hotel in version.hotel_components.select_related("hotel", "room_type"):
        rows.append({
            "component_type": CostComponentType.HOTEL,
            "description": f"{hotel.hotel.name} — {hotel.room_type.name} "
                           f"({hotel.nights} night(s) × {hotel.rooms} room(s))",
            "source_model": "packages.PackageHotelComponent",
            "source_id": str(hotel.pk),
            "quantity": Decimal(hotel.nights * hotel.rooms),
            "unit_cost": money(hotel.cost_per_night),
            "currency": hotel.currency,
        })

    for transport in version.transport_components.select_related("service"):
        rows.append({
            "component_type": CostComponentType.TRANSPORT,
            "description": f"{transport.service.name} × {transport.seats} seat(s)",
            "source_model": "packages.PackageTransportComponent",
            "source_id": str(transport.pk),
            "quantity": Decimal(transport.seats),
            "unit_cost": money(transport.cost_per_seat),
            "currency": transport.currency,
        })

    for activity in version.activity_components.select_related("activity"):
        rows.append({
            "component_type": CostComponentType.ACTIVITY,
            "description": f"{activity.activity.name} × {activity.pax} pax",
            "source_model": "packages.PackageActivityComponent",
            "source_id": str(activity.pk),
            "quantity": Decimal(activity.pax),
            "unit_cost": money(activity.cost_per_person),
            "currency": activity.currency,
        })

    for meal in version.meal_components.select_related("restaurant"):
        where = meal.restaurant.name if meal.restaurant else "Meal"
        rows.append({
            "component_type": CostComponentType.MEAL,
            "description": f"{where} — {meal.meal_type.title()} × {meal.pax} pax",
            "source_model": "packages.PackageMealComponent",
            "source_id": str(meal.pk),
            "quantity": Decimal(meal.pax),
            "unit_cost": money(meal.cost_per_person),
            "currency": meal.currency,
        })

    for guide in version.guide_components.select_related("guide"):
        rows.append({
            "component_type": CostComponentType.GUIDE,
            "description": f"{guide.guide.name} × {guide.days} day(s)",
            "source_model": "packages.PackageGuideComponent",
            "source_id": str(guide.pk),
            "quantity": Decimal(guide.days),
            "unit_cost": money(guide.cost_per_day),
            "currency": guide.currency,
        })

    return rows


@transaction.atomic
def build_cost_sheet(version, *, actor=None, currency: str | None = None,
                     as_of: date | None = None) -> PackageCostSheet:
    """(Re)build the cost sheet from the itinerary. Idempotent per version."""
    as_of = as_of or timezone.localdate()
    sheet, _ = PackageCostSheet.objects.select_for_update().get_or_create(
        version=version,
        defaults={"currency": currency or settings.ATLAS["DEFAULT_CURRENCY"]},
    )
    assert_sheet_mutable(sheet)
    if sheet.status == CostSheetStatus.PUBLISHED:
        raise CostFxIncomplete(
            "A published cost sheet is immutable; create a new version."
        )
    if currency and sheet.currency != currency:
        sheet.currency = currency.upper()

    existing_overrides = {
        (c.source_model, c.source_id): c
        for c in sheet.components.filter(is_manual_override=True)
    }
    sheet.components.all().delete()

    calculated_total = Decimal("0.00")
    for row in _component_rows(version):
        amount = money(row["quantity"] * row["unit_cost"])
        converted = amount
        fx_rate = None
        fx_value = fx_date = None
        derived = False
        if row["currency"].upper() != sheet.currency.upper():
            resolution = resolve_fx(row["currency"], sheet.currency, as_of)
            converted = money(amount * resolution.rate)
            fx_rate_id = resolution.fx_rate_id
            fx_value, fx_date, derived = resolution.rate, resolution.effective_date, resolution.derived
        else:
            fx_rate_id = None

        component = PackageCostComponent.objects.create(
            cost_sheet=sheet,
            component_type=row["component_type"],
            description=row["description"],
            source_model=row["source_model"],
            source_id=row["source_id"],
            quantity=row["quantity"],
            unit_cost=row["unit_cost"],
            amount=amount,
            currency=row["currency"].upper(),
            converted_amount=converted,
            calculated_amount=converted,
            fx_rate_id=fx_rate_id,
            fx_rate_value=fx_value,
            fx_rate_date=fx_date,
            fx_derived=derived,
        )
        calculated_total += converted

        previous = existing_overrides.get((row["source_model"], row["source_id"]))
        if previous is not None:
            component.is_manual_override = True
            component.converted_amount = previous.converted_amount
            component.override_reason = previous.override_reason
            component.override_by = previous.override_by
            component.override_at = previous.override_at
            component.save(update_fields=["is_manual_override", "converted_amount",
                                          "override_reason", "override_by", "override_at",
                                          "updated_at"])

    sheet.calculated_cost = money(calculated_total)
    sheet.computed_at = timezone.now()
    sheet.save()
    recalculate_totals(sheet, actor=actor)
    return sheet


def recalculate_totals(sheet: PackageCostSheet, *, actor=None) -> PackageCostSheet:
    """Recompute final cost and selling prices from the stored components."""
    assert_sheet_mutable(sheet)
    components_total = sum(
        (c.converted_amount for c in sheet.components.all()), Decimal("0.00")
    )
    sheet.calculated_cost = money(
        sum((c.calculated_amount or c.converted_amount for c in sheet.components.all()),
            Decimal("0.00"))
    )
    sheet.final_cost = money(components_total + sheet.manual_adjustment)
    sheet.save(update_fields=["calculated_cost", "final_cost", "updated_at"])

    pricing, _ = PackagePricing.objects.get_or_create(
        cost_sheet=sheet, defaults={"currency": sheet.currency}
    )
    pricing.currency = sheet.currency
    pricing.calculated_selling_price = money(
        sheet.final_cost * (Decimal("1") + sheet.markup_pct / Decimal("100"))
    )
    if not pricing.b2c_selling_price or pricing.calculated_selling_price > 0:
        if not pricing.price_override_reason:
            pricing.b2c_selling_price = pricing.calculated_selling_price
    if not pricing.b2b_selling_price:
        pricing.b2b_selling_price = money(pricing.b2c_selling_price * Decimal("0.92"))
    if not pricing.b2b_floor_price:
        pricing.b2b_floor_price = sheet.final_cost
    pricing.save()
    return sheet


def set_markup(sheet: PackageCostSheet, markup_pct: Decimal, *, actor, reason: str = ""):
    assert_sheet_mutable(sheet)
    previous = sheet.markup_pct
    sheet.markup_pct = percent(markup_pct)
    sheet.save(update_fields=["markup_pct", "updated_at"])
    PricingOverrideLog.objects.create(
        cost_sheet=sheet, field="markup_pct", previous_value=str(previous),
        new_value=str(sheet.markup_pct), reason=reason or "Markup updated", actor=actor,
    )
    recalculate_totals(sheet, actor=actor)
    record_audit(actor=actor, action="pricing.markup_changed", entity=sheet,
                 summary=f"Markup {previous}% → {sheet.markup_pct}%")
    return sheet


def override_component(component: PackageCostComponent, new_amount: Decimal, *,
                       actor, reason: str):
    """Override one component cost. The calculated value is preserved."""
    if not reason:
        raise ValueError("An override requires a reason.")
    assert_sheet_mutable(component.cost_sheet)
    previous = component.converted_amount
    component.is_manual_override = True
    component.converted_amount = money(new_amount)
    component.override_reason = reason
    component.override_by = actor
    component.override_at = timezone.now()
    component.save(update_fields=["is_manual_override", "converted_amount", "override_reason",
                                  "override_by", "override_at", "updated_at"])
    PricingOverrideLog.objects.create(
        cost_sheet=component.cost_sheet, component=component, field="component_cost",
        previous_value=str(previous), new_value=str(component.converted_amount),
        reason=reason, actor=actor,
    )
    recalculate_totals(component.cost_sheet, actor=actor)
    return component


def override_total(sheet: PackageCostSheet, new_total: Decimal, *, actor, reason: str):
    """Set the final cost directly by adjusting the sheet-level adjustment."""
    if not reason:
        raise ValueError("An override requires a reason.")
    assert_sheet_mutable(sheet)
    components_total = sum(
        (c.converted_amount for c in sheet.components.all()), Decimal("0.00")
    )
    previous_final = sheet.final_cost
    sheet.manual_adjustment = money(Decimal(new_total) - components_total)
    sheet.save(update_fields=["manual_adjustment", "updated_at"])
    recalculate_totals(sheet, actor=actor)
    PricingOverrideLog.objects.create(
        cost_sheet=sheet, field="final_cost", previous_value=str(previous_final),
        new_value=str(sheet.final_cost), reason=reason, actor=actor,
    )
    return sheet


def set_selling_price(sheet: PackageCostSheet, price: Decimal, *, actor, reason: str,
                      segment: str = "B2C"):
    assert_sheet_mutable(sheet)
    pricing = sheet.pricing
    field = "b2c_selling_price" if segment == "B2C" else "b2b_selling_price"
    previous = getattr(pricing, field)
    setattr(pricing, field, money(price))
    if segment == "B2C":
        pricing.price_override_reason = reason
    pricing.save()
    PricingOverrideLog.objects.create(
        cost_sheet=sheet, field=field, previous_value=str(previous),
        new_value=str(getattr(pricing, field)), reason=reason or "Selling price set",
        actor=actor,
    )
    recalculate_totals(sheet, actor=actor)
    return pricing


def margin_status(sheet: PackageCostSheet) -> dict:
    pricing = getattr(sheet, "pricing", None)
    if pricing is None:
        return {"margin_pct": Decimal("0.00"), "band": "unknown"}
    margin = margin_pct(pricing.b2c_selling_price, sheet.final_cost)
    warn = Decimal(str(settings.ATLAS["MARGIN_WARN_PCT"]))
    block = Decimal(str(settings.ATLAS["MARGIN_BLOCK_PCT"]))
    if margin < block:
        band = "blocked"
    elif margin < warn:
        band = "warning"
    else:
        band = "healthy"
    return {
        "margin_pct": margin,
        "margin_amount": money(pricing.b2c_selling_price - sheet.final_cost),
        "band": band,
        "warn_threshold": warn,
        "block_threshold": block,
    }


def publish_readiness(sheet: PackageCostSheet, *, user=None) -> dict:
    """Everything the pricing workspace needs to decide "publishable"."""
    from .models import VersionStatus

    problems: list[str] = []
    version = sheet.version

    if not version.days.exists():
        problems.append("The itinerary has no days.")
    if sheet.final_cost <= 0:
        problems.append("The cost sheet totals zero.")

    unconverted = [
        c for c in sheet.components.all()
        if c.currency.upper() != sheet.currency.upper() and not c.fx_rate_value
    ]
    if unconverted:
        problems.append(f"{len(unconverted)} cost component(s) lack an FX conversion.")

    pricing = getattr(sheet, "pricing", None)
    if pricing is None or pricing.b2c_selling_price <= 0:
        problems.append("No B2C selling price has been set.")

    status = margin_status(sheet)
    approved_negative = bool(
        user is not None and user.has_perm("pricing.approve_negative_margin")
    )
    if status["band"] == "blocked" and not approved_negative:
        problems.append(
            f"Margin {status['margin_pct']}% is below the block threshold "
            f"{status['block_threshold']}%; approval is required."
        )

    return {
        "ready": not problems,
        "problems": problems,
        "margin": status,
        "version_status": version.status,
        "must_create_new_version": version.status != VersionStatus.DRAFT,
    }
