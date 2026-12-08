"""Admin helpers shared by the restrictive parts of Jazzmin."""
from __future__ import annotations

from django.contrib import admin

INTERNAL_COST_PERMISSION = "packages.view_internal_cost"


class PIIRevealAdminMixin:
    """Mask identity-document fields; reveal only with an explicit permission.

    The raw column is never shown in a form or list. Staff with
    ``<app>.view_pii`` see the full number on a change page only, and each
    reveal writes an append-only ``AuditEvent`` that records the action, never
    the value itself.
    """

    pii_field = "passport_number"
    masked_field = "masked_passport"
    reveal_permission = "accounts.view_pii"

    @admin.display(description="Passport")
    def revealed_passport(self, obj):
        request = getattr(self, "_pii_request", None)
        if request is not None and request.user.has_perm(self.reveal_permission):
            from apps.core.models import AuditEvent

            AuditEvent.objects.create(
                actor=request.user,
                action="pii.reveal_passport",
                entity_type=obj._meta.label_lower,
                entity_id=str(obj.pk),
                summary="Full identity-document number revealed in admin",
            )
            return getattr(obj, self.pii_field)
        return getattr(obj, self.masked_field)

    def get_fields(self, request, obj=None):
        fields = [f for f in super().get_fields(request, obj) if f != self.pii_field]
        if "revealed_passport" not in fields:
            fields.append("revealed_passport")
        return fields

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        for name in (self.pii_field, "revealed_passport"):
            if name not in readonly:
                readonly.append(name)
        return readonly

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        self._pii_request = request
        return super().changeform_view(request, object_id, form_url, extra_context)


class InternalCostAdminMixin:
    """Hide supplier cost and margin from anyone without the cost permission."""

    internal_fields: tuple[str, ...] = (
        "amount", "unit_cost", "converted_amount", "final_cost", "calculated_cost",
        "cost_total_amount", "margin_amount", "margin_pct", "margin_readout",
    )

    def has_internal_access(self, request) -> bool:
        return request.user.is_superuser or request.user.has_perm(INTERNAL_COST_PERMISSION)

    def get_fields(self, request, obj=None):
        fields = list(super().get_fields(request, obj))
        if self.has_internal_access(request):
            return fields
        return [f for f in fields if f not in self.internal_fields]

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if not self.has_internal_access(request):
            readonly += [f for f in self.internal_fields if f not in readonly]
        return readonly

    def get_list_display(self, request):
        columns = list(super().get_list_display(request))
        if self.has_internal_access(request):
            return columns
        return [c for c in columns if c not in self.internal_fields]


class AppendOnlyAdminMixin:
    """Ledger rows are written by services, never hand-edited in the admin."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
