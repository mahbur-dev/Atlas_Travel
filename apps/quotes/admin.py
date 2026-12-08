"""Quote desk: requests, proposals, line items and the conversation."""
from __future__ import annotations

from decimal import Decimal

from django.contrib import admin, messages

from apps.core.enums import QuoteStatus
from apps.core.money import money

from .models import Quote, QuoteLineItem, QuoteMessage, QuoteRequest


class QuoteLineItemInline(admin.TabularInline):
    model = QuoteLineItem
    extra = 0
    fields = ("description", "quantity", "unit_price", "amount", "sort_order")
    readonly_fields = ("amount",)


class QuoteInline(admin.TabularInline):
    model = Quote
    extra = 0
    fields = ("reference", "version_number", "status", "currency", "total_amount",
              "valid_until")
    readonly_fields = ("reference", "version_number", "status", "currency", "total_amount",
                       "valid_until")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(QuoteRequest)
class QuoteRequestAdmin(admin.ModelAdmin):
    list_display = ("reference", "contact_name", "contact_email", "travel_date", "adults",
                    "children", "status", "created_at")
    list_filter = ("status", "currency")
    search_fields = ("reference", "contact_name", "contact_email", "message")
    date_hierarchy = "created_at"
    readonly_fields = ("reference", "public_id", "created_at", "updated_at")
    inlines = [QuoteInline]


@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):
    list_display = ("reference", "request", "version_number", "status", "currency",
                    "total_amount", "valid_until", "accepted_at")
    list_filter = ("status", "currency")
    search_fields = ("reference", "request__reference", "request__contact_email")
    readonly_fields = ("reference", "public_id", "accepted_at", "accepted_by",
                       "itinerary_snapshot", "component_snapshot", "created_at",
                       "updated_at")
    inlines = [QuoteLineItemInline]
    actions = ("mark_accepted", "mark_expired")

    def save_related(self, request, form, formsets, change):
        """Recompute totals from the inline items so an admin quote is really priced."""
        super().save_related(request, form, formsets, change)
        quote = form.instance
        subtotal = sum((item.amount for item in quote.items.all()), Decimal("0.00"))
        quote.subtotal_amount = money(subtotal)
        quote.tax_amount = money(subtotal * Decimal("5.00") / Decimal("100"))
        quote.total_amount = money(quote.subtotal_amount + quote.tax_amount)
        quote.save(update_fields=["subtotal_amount", "tax_amount", "total_amount",
                                  "updated_at"])
        if quote.request.status != QuoteStatus.PROPOSED:
            quote.request.status = QuoteStatus.PROPOSED
            quote.request.save(update_fields=["status", "updated_at"])

    @admin.action(description="Mark selected quotes accepted")
    def mark_accepted(self, request, queryset):
        from .services import accept_quote

        count = 0
        for quote in queryset:
            try:
                accept_quote(quote, actor=request.user)
                count += 1
            except Exception as exc:  # noqa: BLE001
                self.message_user(request, f"{quote.reference}: {exc}", messages.ERROR)
        self.message_user(request, f"{count} quote(s) accepted.", messages.SUCCESS)

    @admin.action(description="Mark selected quotes expired")
    def mark_expired(self, request, queryset):
        updated = queryset.update(status="EXPIRED")
        self.message_user(request, f"{updated} quote(s) expired.", messages.SUCCESS)


@admin.register(QuoteMessage)
class QuoteMessageAdmin(admin.ModelAdmin):
    list_display = ("request", "author", "is_internal", "created_at")
    list_filter = ("is_internal",)
    search_fields = ("request__reference", "body")
