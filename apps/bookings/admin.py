"""Booking admin: read-mostly, with the status history always visible."""
from __future__ import annotations

from django.contrib import admin

from apps.core.admin_mixins import InternalCostAdminMixin, PIIRevealAdminMixin

from .models import (
    Booking,
    BookingRoom,
    BookingStatusHistory,
    BookingTraveler,
    CancellationRequest,
    PriceSnapshot,
)


class BookingRoomInline(admin.TabularInline):
    model = BookingRoom
    extra = 0
    fields = ("hotel_component", "hotel", "room_type", "rooms", "check_in", "check_out",
              "adults", "children", "meal_plan", "nightly_rate", "line_total")
    readonly_fields = ("nightly_rate", "line_total")


class BookingTravelerInline(admin.TabularInline):
    model = BookingTraveler
    extra = 0
    fields = ("traveler_type", "first_name", "last_name", "date_of_birth", "nationality",
              "masked_passport", "is_lead")
    readonly_fields = ("masked_passport",)


class StatusHistoryInline(admin.TabularInline):
    model = BookingStatusHistory
    extra = 0
    can_delete = False
    readonly_fields = ("from_status", "to_status", "actor", "reason", "created_at")

    def has_add_permission(self, request, obj=None):
        return False


class PriceSnapshotInline(InternalCostAdminMixin, admin.StackedInline):
    model = PriceSnapshot
    extra = 0
    can_delete = False
    fields = ("currency", "base_amount", "discount_amount", "tax_amount",
              "service_fee_amount", "total_amount", "cost_total_amount", "margin_amount",
              "margin_pct", "price_book_name", "rule_kind", "inputs_hash", "created_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Booking)
class BookingAdmin(InternalCostAdminMixin, admin.ModelAdmin):
    list_display = ("reference", "product_type", "status", "payment_status", "customer",
                    "total_amount", "amount_paid", "departure_date", "created_at")
    list_filter = ("status", "payment_status", "product_type", "booking_type")
    search_fields = ("reference", "contact_name", "contact_email", "customer__email")
    date_hierarchy = "created_at"
    readonly_fields = ("reference", "public_id", "amount_paid", "created_at", "updated_at",
                       "confirmed_at", "cancelled_at", "expires_at", "idempotency_key",
                       "status")
    autocomplete_fields = ("customer", "agency", "package_version", "departure", "quote",
                           "hotel")
    inlines = [BookingRoomInline, BookingTravelerInline, StatusHistoryInline,
               PriceSnapshotInline]
    fieldsets = (
        ("Reference", {"fields": ("reference", "product_type", "booking_type", "status",
                                  "payment_status")}),
        ("Parties", {"fields": ("customer", "agency", "created_by")}),
        ("Product", {"fields": ("package_version", "departure", "quote", "is_custom", "hotel")}),
        ("Travellers", {"fields": ("contact_name", "contact_email", "contact_phone", "adults",
                                   "children", "infants", "rooms_total")}),
        ("Dates", {"fields": ("check_in", "check_out", "departure_date", "return_date")}),
        ("Money", {"fields": ("currency", "subtotal_amount", "discount_amount", "coupon_code",
                              "tax_amount", "service_fee_amount", "total_amount",
                              "amount_paid")}),
        ("Lifecycle", {"fields": ("expires_at", "confirmed_at", "cancelled_at",
                                  "cancellation_reason", "special_requests", "locale",
                                  "source", "idempotency_key")}),
    )
    actions = ("mark_confirmed", "act_check_in", "act_check_out", "act_mark_no_show")

    def _run_stay_action(self, request, queryset, handler, label: str) -> None:
        from django.contrib import messages

        from apps.core.exceptions import AtlasError

        if not request.user.has_perm("bookings.operate_stay"):
            self.message_user(
                request, "You do not have permission to operate a stay.", messages.ERROR
            )
            return
        done = 0
        for booking in queryset:
            try:
                handler(booking, actor=request.user, reason=f"{label} in admin")
                done += 1
            except AtlasError as exc:  # refusal is reported, never hidden
                self.message_user(request, f"{booking.reference}: {exc.message}",
                                  messages.ERROR)
        self.message_user(request, f"{done} booking(s) {label.lower()}.", messages.SUCCESS)

    @admin.action(description="Check in selected hotel bookings")
    def act_check_in(self, request, queryset):
        from .services import check_in_booking

        self._run_stay_action(request, queryset, check_in_booking, "Checked in")

    @admin.action(description="Check out selected hotel bookings")
    def act_check_out(self, request, queryset):
        from .services import check_out_booking

        self._run_stay_action(request, queryset, check_out_booking, "Checked out")

    @admin.action(description="Mark selected hotel bookings as a no-show")
    def act_mark_no_show(self, request, queryset):
        from .services import mark_no_show

        self._run_stay_action(request, queryset, mark_no_show, "Marked no-show")

    @admin.action(description="Confirm selected bookings with a live inventory hold")
    def mark_confirmed(self, request, queryset):
        from django.contrib import messages

        from .services import confirm_booking

        done = 0
        for booking in queryset:
            try:
                confirm_booking(booking, actor=request.user, reason="Confirmed in admin")
                done += 1
            except Exception as exc:  # noqa: BLE001 - reported to the operator
                self.message_user(request, f"{booking.reference}: {exc}", messages.ERROR)
        self.message_user(request, f"{done} booking(s) confirmed.", messages.SUCCESS)


@admin.register(BookingRoom)
class BookingRoomAdmin(admin.ModelAdmin):
    list_display = ("booking", "hotel", "room_type", "rooms", "check_in", "check_out",
                    "line_total")
    list_filter = ("hotel",)
    search_fields = ("booking__reference",)


@admin.register(BookingTraveler)
class BookingTravelerAdmin(PIIRevealAdminMixin, admin.ModelAdmin):
    list_display = ("booking", "first_name", "last_name", "traveler_type", "nationality",
                    "masked_passport", "is_lead")
    list_filter = ("traveler_type",)
    search_fields = ("booking__reference", "first_name", "last_name")
    reveal_permission = "bookings.view_pii"
    readonly_fields = ("masked_passport",)


@admin.register(CancellationRequest)
class CancellationRequestAdmin(admin.ModelAdmin):
    list_display = ("booking", "status", "requested_by", "days_before_departure",
                    "penalty_pct", "penalty_amount", "refund_amount", "created_at")
    list_filter = ("status",)
    search_fields = ("booking__reference", "reason")
    readonly_fields = ("public_id", "created_at", "updated_at", "reviewed_at")


@admin.register(BookingStatusHistory)
class BookingStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ("booking", "from_status", "to_status", "actor", "created_at")
    list_filter = ("to_status",)
    search_fields = ("booking__reference",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
