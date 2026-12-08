"""Financial documents: issued by services, downloadable, never edited."""
from __future__ import annotations

from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html

from .models import FinancialDocument


@admin.register(FinancialDocument)
class FinancialDocumentAdmin(admin.ModelAdmin):
    list_display = ("number", "document_type", "booking", "status", "currency",
                    "total_amount", "issued_at", "pdf_link")
    list_filter = ("document_type", "status", "currency")
    search_fields = ("number", "booking__reference", "issued_to_name", "issued_to_email")
    date_hierarchy = "issued_at"
    readonly_fields = ("public_id", "number", "fiscal_year", "issued_at", "issued_by",
                       "created_at", "metadata", "pdf_link")
    actions = ("void_documents",)

    @admin.display(description="PDF")
    def pdf_link(self, obj):
        if not obj.pdf_file:
            return "—"
        return format_html("<a href='{}' target='_blank' rel='noopener'>Download</a>",
                           obj.pdf_file.url)

    @admin.action(description="Void selected documents")
    def void_documents(self, request, queryset):
        from .services import void_document

        count = 0
        for document in queryset:
            try:
                void_document(document, actor=request.user, reason="Voided in admin")
                count += 1
            except ValueError as exc:
                self.message_user(request, f"{document.number}: {exc}", messages.ERROR)
        self.message_user(request, f"{count} document(s) voided.", messages.SUCCESS)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
