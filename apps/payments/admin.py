"""Payment and refund ledger admin — append-only access to money rows."""
from __future__ import annotations

from django.contrib import admin, messages

from apps.core.admin_mixins import AppendOnlyAdminMixin

from .models import Payment, PaymentAllocation, PaymentEvent, Refund


class PaymentAllocationInline(admin.TabularInline):
    model = PaymentAllocation
    extra = 0
    can_delete = False
    readonly_fields = ("kind", "amount", "booking", "note", "created_by", "created_at")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Payment)
class PaymentAdmin(AppendOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("reference", "booking", "gateway", "amount", "currency", "status",
                    "is_sandbox", "created_at", "verified_at")
    list_filter = ("status", "gateway", "is_sandbox", "currency")
    search_fields = ("reference", "gateway_payment_id", "booking__reference")
    date_hierarchy = "created_at"
    readonly_fields = [f.name for f in Payment._meta.fields]
    inlines = [PaymentAllocationInline]

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = ("reference", "booking", "amount", "currency", "status", "reason",
                    "requested_by", "created_at")
    list_filter = ("status", "reason")
    search_fields = ("reference", "booking__reference")
    readonly_fields = ("reference", "public_id", "booking", "payment", "amount", "currency",
                       "reason", "note", "requested_by", "approved_by", "approved_at",
                       "gateway_refund_id", "completed_at", "created_at", "updated_at")
    actions = ("approve_refunds", "complete_refunds")

    @admin.action(description="Approve selected refunds")
    def approve_refunds(self, request, queryset):
        from .services import approve_refund

        count = 0
        for refund in queryset:
            approve_refund(refund, actor=request.user)
            count += 1
        self.message_user(request, f"{count} refund(s) approved.", messages.SUCCESS)

    @admin.action(description="Send approved refunds to the gateway")
    def complete_refunds(self, request, queryset):
        from .services import complete_refund

        count = 0
        for refund in queryset:
            complete_refund(refund, actor=request.user)
            count += 1
        self.message_user(request, f"{count} refund(s) completed.", messages.SUCCESS)


@admin.register(PaymentEvent)
class PaymentEventAdmin(AppendOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("gateway", "event_id", "event_type", "payment", "outcome", "processed_at")
    list_filter = ("gateway", "outcome", "event_type")
    search_fields = ("event_id", "event_type", "payment__reference")
    readonly_fields = [f.name for f in PaymentEvent._meta.fields]


@admin.register(PaymentAllocation)
class PaymentAllocationAdmin(AppendOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("payment", "booking", "kind", "amount", "created_at")
    list_filter = ("kind",)
    search_fields = ("payment__reference", "booking__reference")
    readonly_fields = [f.name for f in PaymentAllocation._meta.fields]
