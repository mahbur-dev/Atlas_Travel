"""Inventory admin: nightly availability, holds, reservations and allotments."""
from __future__ import annotations

from django.contrib import admin, messages
from django.utils.html import format_html

from .models import (
    AllotmentSeries,
    InventoryHold,
    RoomAllotmentNight,
    RoomInventoryBlock,
    RoomInventoryDay,
    RoomReservation,
)


class RoomInventoryDayInline(admin.TabularInline):
    model = RoomInventoryDay
    extra = 0
    fields = ("stay_date", "total_rooms", "blocked_rooms", "stop_sell", "note")
    ordering = ("stay_date",)


@admin.register(RoomInventoryDay)
class RoomInventoryDayAdmin(admin.ModelAdmin):
    list_display = ("room_type", "stay_date", "total_rooms", "blocked_rooms", "sellable",
                    "stop_sell")
    list_filter = ("stop_sell", "room_type__hotel")
    search_fields = ("room_type__name", "room_type__hotel__name")
    date_hierarchy = "stay_date"
    ordering = ("-stay_date",)
    fields = ("room_type", "stay_date", "total_rooms", "blocked_rooms", "stop_sell", "note",
              "created_at", "updated_at")
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="Sellable now")
    def sellable(self, obj):
        from .services import sellable_rooms

        return sellable_rooms(obj.room_type_id, obj.stay_date)


@admin.register(RoomInventoryBlock)
class RoomInventoryBlockAdmin(admin.ModelAdmin):
    list_display = ("room_type", "date_from", "date_to", "rooms", "reason")
    list_filter = ("room_type__hotel",)
    search_fields = ("reason", "room_type__name")
    date_hierarchy = "date_from"


@admin.register(RoomReservation)
class RoomReservationAdmin(admin.ModelAdmin):
    list_display = ("room_type", "stay_date", "booking_room", "hold", "status", "source",
                    "allotment")
    list_filter = ("status", "source")
    search_fields = ("booking_room__booking__reference", "room_type__name")
    date_hierarchy = "stay_date"
    readonly_fields = [f.name for f in RoomReservation._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(InventoryHold)
class InventoryHoldAdmin(admin.ModelAdmin):
    list_display = ("public_id", "kind", "status", "booking", "expires_at",
                    "extended_count", "reservation_count")
    list_filter = ("kind", "status")
    search_fields = ("public_id", "booking__reference")
    readonly_fields = ("public_id", "created_at", "updated_at", "released_at",
                       "consumed_at")
    actions = ("release_selected",)

    @admin.display(description="Reservations")
    def reservation_count(self, obj):
        return obj.reservations.filter(status="ACTIVE").count()

    @admin.action(description="Release selected holds")
    def release_selected(self, request, queryset):
        from .services import release_hold

        count = 0
        for hold in queryset:
            release_hold(hold, reason="Released in admin")
            count += 1
        self.message_user(request, f"{count} hold(s) released.", messages.SUCCESS)


@admin.register(RoomAllotmentNight)
class RoomAllotmentNightAdmin(admin.ModelAdmin):
    list_display = ("room_type", "stay_date", "owner", "rooms", "consumed", "released",
                    "remaining", "status", "release_days_before")
    list_filter = ("status", "owner_type")
    search_fields = ("room_type__name", "agency__name", "package_version__package__name")
    date_hierarchy = "stay_date"
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="Owner")
    def owner(self, obj):
        return obj.package_version or obj.agency or "—"


@admin.register(AllotmentSeries)
class AllotmentSeriesAdmin(admin.ModelAdmin):
    list_display = ("name", "room_type", "owner", "starts_on", "ends_on", "weekday_mask",
                    "rooms_per_night", "status")
    list_filter = ("status", "owner_type")
    search_fields = ("name",)
    readonly_fields = ("generated_at", "created_at", "updated_at")
    actions = ("generate",)

    @admin.display(description="Owner")
    def owner(self, obj):
        return obj.package_version or obj.agency or "—"

    @admin.action(description="Generate nightly allotment rows")
    def generate(self, request, queryset):
        from .services import generate_allotment_series

        created = 0
        for series in queryset:
            try:
                created += generate_allotment_series(series)
            except Exception as exc:  # noqa: BLE001 - surfaced to the operator
                self.message_user(request, f"{series.name}: {exc}", messages.ERROR)
        self.message_user(request, f"{created} allotment night(s) created.", messages.SUCCESS)
