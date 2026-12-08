"""Core admin: settings, audit trail and the notification outbox."""
from __future__ import annotations

from django.contrib import admin, messages
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from .models import AuditEvent, OutboxEvent, SiteSetting
from .services import record_audit


@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    list_display = ("key", "value_preview", "is_public", "updated_at", "updated_by")
    list_filter = ("is_public",)
    search_fields = ("key", "label", "help_text")
    readonly_fields = ("updated_at", "updated_by")
    list_per_page = 50

    @admin.display(description=_("Value"))
    def value_preview(self, obj):
        text = str(obj.value)
        return text[:70] + ("…" if len(text) > 70 else "")

    def save_model(self, request, obj, form, change):
        before = {}
        if change and obj.pk:
            before = {"value": SiteSetting.objects.get(pk=obj.pk).value}
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
        record_audit(
            actor=request.user,
            action="setting.changed",
            entity=obj,
            summary=f"Setting {obj.key} updated",
            before=before,
            after={"value": obj.value},
            request=request,
        )


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "entity_type", "entity_id", "actor", "ip_address")
    list_filter = ("action", "entity_type")
    search_fields = ("action", "entity_id", "summary", "actor__email")
    date_hierarchy = "created_at"
    readonly_fields = tuple(f.name for f in AuditEvent._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OutboxEvent)
class OutboxEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "event_type", "status", "attempts", "available_at")
    list_filter = ("status", "event_type")
    search_fields = ("event_type",)
    readonly_fields = ("created_at", "processed_at", "attempts", "last_error",
                       "payload", "event_type", "available_at")
    actions = ["requeue"]

    @admin.action(description=_("Requeue selected events"))
    def requeue(self, request, queryset):
        updated = queryset.update(status=OutboxEvent.Status.PENDING, last_error="")
        self.message_user(request, f"{updated} event(s) requeued.", messages.SUCCESS)
        record_audit(actor=request.user, action="outbox.requeued",
                     summary=f"{updated} outbox events requeued", request=request)
