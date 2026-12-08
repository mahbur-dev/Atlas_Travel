from django.contrib import admin
from .models import (
    Agency,
    AgencyMembership,
    AgencyInvitation,
    CreditLedgerEntry,
    CreditLimitChange,
    CreditOverdueHold,
    KycDocument,
    KycReviewAction,
    KycSubmission,
    RetentionPolicy,
    Supplier,
)


class AgencyMembershipInline(admin.TabularInline):
    model = AgencyMembership
    extra = 0
    autocomplete_fields = ("user",)
    fields = ("user", "role", "booking_limit", "can_view_financials", "is_active")


@admin.register(Agency)
class AgencyAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "status", "tier", "billing_mode", "commission_pct",
                    "credit_limit", "credit_used")
    list_filter = ("status", "tier", "billing_mode", "currency")
    search_fields = ("name", "code", "contact_email", "contact_name", "tax_id")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("country", "owner")
    inlines = [AgencyMembershipInline]
    # A credit limit is changed only through the audited service
    # (``agencies.services.credit_limit_change``); an admin field edit would
    # change the limit without an actor, a reason or a change row.
    readonly_fields = ("credit_limit", "credit_used", "approved_at", "created_at",
                       "updated_at")


@admin.register(AgencyMembership)
class AgencyMembershipAdmin(admin.ModelAdmin):
    list_display = ("agency", "user", "role", "booking_limit", "can_view_financials", "is_active")
    list_filter = ("role", "is_active", "can_view_financials")
    search_fields = ("agency__name", "user__email")
    autocomplete_fields = ("agency", "user")


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "supplier_type", "destination", "currency", "is_active")
    list_filter = ("supplier_type", "is_active", "currency")
    search_fields = ("name", "code", "contact_name", "contact_email")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("destination", "country")


class ReadOnlyAdmin(admin.ModelAdmin):
    """Review-only: these rows are written by their services, never edited."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(KycSubmission)
class KycSubmissionAdmin(ReadOnlyAdmin):
    list_display = ("request_reference", "agency", "status", "version",
                    "submitted_by", "reviewed_by", "created_at")
    list_filter = ("status",)
    search_fields = ("request_reference", "agency__name", "applicant_email")
    autocomplete_fields = ("agency",)


@admin.register(KycDocument)
class KycDocumentAdmin(ReadOnlyAdmin):
    list_display = ("original_filename", "submission", "kind", "detected_kind",
                    "byte_size", "uploaded_by", "created_at")
    list_filter = ("detected_kind",)
    search_fields = ("original_filename", "submission__request_reference")
    exclude = ("storage_name", "sha256")


@admin.register(KycReviewAction)
class KycReviewActionAdmin(ReadOnlyAdmin):
    list_display = ("submission", "action", "actor", "before_version",
                    "after_version", "created_at")
    list_filter = ("action",)


@admin.register(AgencyInvitation)
class AgencyInvitationAdmin(ReadOnlyAdmin):
    list_display = ("email", "agency", "role", "status", "token_expires_at",
                    "invited_by", "created_at")
    list_filter = ("status", "role")
    search_fields = ("email", "agency__name")
    exclude = ("token_hash",)


@admin.register(CreditLedgerEntry)
class CreditLedgerEntryAdmin(ReadOnlyAdmin):
    list_display = ("reference", "agency", "entry_kind", "direction", "amount",
                    "balance_after", "currency", "created_at")
    list_filter = ("entry_kind", "direction")
    search_fields = ("reference", "agency__code")
    autocomplete_fields = ("agency",)


@admin.register(CreditLimitChange)
class CreditLimitChangeAdmin(ReadOnlyAdmin):
    list_display = ("agency", "from_limit", "to_limit", "requested_by",
                    "approved_by", "created_at")
    search_fields = ("agency__code", "reason")


@admin.register(CreditOverdueHold)
class CreditOverdueHoldAdmin(ReadOnlyAdmin):
    list_display = ("agency", "is_active", "created_by", "created_at",
                    "released_at")
    list_filter = ("is_active",)


@admin.register(RetentionPolicy)
class RetentionPolicyAdmin(admin.ModelAdmin):
    """A policy is configurable, but deletion itself stays disabled (A-4)."""

    list_display = ("name", "retention_days", "is_active", "created_by",
                    "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "description")

