"""Pricing admin: currencies, FX snapshots, price books, rules and coupons."""
from __future__ import annotations

from django.contrib import admin, messages

from .models import Coupon, Currency, FxRate, PriceBook, PriceBookRule


@admin.register(Currency)
class CurrencyAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "symbol", "decimal_places", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name")


@admin.register(FxRate)
class FxRateAdmin(admin.ModelAdmin):
    list_display = ("base_currency", "quote_currency", "rate", "effective_date", "source",
                    "created_by")
    list_filter = ("base_currency", "quote_currency", "source")
    date_hierarchy = "effective_date"
    search_fields = ("base_currency", "quote_currency")
    readonly_fields = ("created_at", "updated_at")

    def save_model(self, request, obj, form, change):
        if not obj.pk:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


class PriceBookRuleInline(admin.TabularInline):
    model = PriceBookRule
    extra = 0
    fields = ("kind", "name", "adjustment_pct", "fixed_amount", "priority",
              "departure_date_from", "departure_date_to", "is_active")


@admin.register(PriceBook)
class PriceBookAdmin(admin.ModelAdmin):
    list_display = ("name", "segment", "currency", "valid_from", "valid_to", "priority",
                    "agency", "is_active")
    list_filter = ("segment", "currency", "is_active")
    search_fields = ("name",)
    date_hierarchy = "valid_from"
    readonly_fields = ("public_id", "created_at", "updated_at")
    inlines = [PriceBookRuleInline]


@admin.register(PriceBookRule)
class PriceBookRuleAdmin(admin.ModelAdmin):
    list_display = ("price_book", "kind", "name", "adjustment_pct", "fixed_amount",
                    "priority", "is_active")
    list_filter = ("kind", "is_active")
    search_fields = ("name", "price_book__name")


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "discount_pct", "discount_amount", "min_spend",
                    "valid_from", "valid_to", "used_count", "max_uses", "is_active")
    list_filter = ("is_active", "currency")
    search_fields = ("code", "name")
    readonly_fields = ("used_count", "created_at", "updated_at")
