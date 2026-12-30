"""Transport admin with readiness indicators."""
from __future__ import annotations

from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from .models import (
    Route, TransportCapacitySlot, TransportService, TransportType, Vehicle,
)
from .readiness import transport_service_readiness


class TransportServiceReadinessFilter(admin.SimpleListFilter):
    title = _("Publish readiness")
    parameter_name = "readiness"

    def lookups(self, request, model_admin):
        return [("ready", _("Ready")), ("incomplete", _("Incomplete"))]

    def queryset(self, request, queryset):
        value = self.value()
        if value not in ("ready", "incomplete"):
            return queryset
        ids = []
        for svc in queryset:
            try:
                is_ready = bool(transport_service_readiness(svc).get("ready"))
            except Exception:
                is_ready = False
            if (value == "ready") == is_ready:
                ids.append(svc.pk)
        return queryset.filter(pk__in=ids)


@admin.register(TransportType)
class TransportTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "mode", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("name", "transport_type", "seat_capacity", "is_active")
    list_filter = ("is_active", "transport_type")
    search_fields = ("name",)


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ("name", "origin_destination", "destination", "is_active")
    list_filter = ("is_active",)


@admin.register(TransportService)
class TransportServiceAdmin(admin.ModelAdmin):
    list_display = ("name", "route", "price_per_seat", "currency", "seats", "is_active", "readiness")
    list_filter = ("is_active", TransportServiceReadinessFilter)
    search_fields = ("name",)
    readonly_fields = ("readiness", "readiness_problems")

    def readiness(self, obj):
        if not obj or not obj.pk:
            return "-"
        r = transport_service_readiness(obj)
        if r["ready"]:
            return format_html('<span style="color:green">Ready</span>')
        return format_html('<span style="color:red">Incomplete</span>')

    def readiness_problems(self, obj):
        if not obj or not obj.pk:
            return "-"
        return "; ".join(transport_service_readiness(obj)["problems"]) or "None"


@admin.register(TransportCapacitySlot)
class TransportCapacitySlotAdmin(admin.ModelAdmin):
    list_display = ("transport_service", "travel_date", "departure_time", "capacity", "is_active")
    list_filter = ("is_active", "travel_date")