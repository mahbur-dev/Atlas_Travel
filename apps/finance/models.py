"""Financial documents: invoices, credit notes, refund notes, receipts.

A booking has many documents; issued rows are immutable (Rev 1.2 §6).
"""
from __future__ import annotations

from decimal import Decimal

from django.db import models
from django.utils import timezone

from apps.core.enums import DocumentStatus, DocumentType
from apps.core.exceptions import DocumentImmutable
from apps.core.models import UUIDModel
from apps.core.models import DocumentSequence


class FinancialDocument(UUIDModel, models.Model):
    booking = models.ForeignKey("bookings.Booking", on_delete=models.PROTECT,
                                related_name="documents")
    document_type = models.CharField(max_length=16, choices=DocumentType.choices,
                                     db_index=True)
    number = models.CharField(max_length=32)
    revision = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=12, choices=DocumentStatus.choices,
                              default=DocumentStatus.DRAFT, db_index=True)
    supersedes = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="superseded_by")
    currency = models.CharField(max_length=3, default="BDT")
    subtotal_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                          default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    issued_to_name = models.CharField(max_length=160, blank=True)
    issued_to_email = models.EmailField(blank=True)
    issued_to_address = models.CharField(max_length=255, blank=True)
    fiscal_year = models.CharField(max_length=9, blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    issued_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="+")
    pdf_file = models.FileField(upload_to="documents/", blank=True, null=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = [("document_type", "number"),
                           ("booking", "document_type", "revision")]
        indexes = [models.Index(fields=["booking", "document_type", "issued_at"])]

    def __str__(self) -> str:
        return f"{self.get_document_type_display()} {self.number}"

    def save(self, *args, **kwargs):
        if self.pk:
            previous = FinancialDocument.objects.get(pk=self.pk)
            if previous.status in {DocumentStatus.ISSUED, DocumentStatus.SUPERSEDED,
                                   DocumentStatus.VOID}:
                immutable = {"number", "total_amount", "subtotal_amount", "tax_amount",
                             "document_type", "revision", "currency"}
                if any(getattr(self, f) != getattr(previous, f) for f in immutable):
                    raise DocumentImmutable()
        super().save(*args, **kwargs)

    # -- numbering ---------------------------------------------------------
    PREFIXES = {
        DocumentType.VOUCHER: "ATL-VCH",
        DocumentType.INVOICE: "ATL-INV",
        DocumentType.CREDIT_NOTE: "ATL-CRN",
        DocumentType.REFUND_NOTE: "ATL-REF",
        DocumentType.RECEIPT: "ATL-RCP",
        DocumentType.ADJUSTMENT: "ATL-ADJ",
    }

    @classmethod
    def next_number(cls, document_type: str) -> tuple[str, str]:
        today = timezone.localdate()
        start_month = 7
        start_year = today.year if today.month >= start_month else today.year - 1
        fiscal_year = f"{start_year}-{(start_year + 1) % 100:02d}"
        prefix = cls.PREFIXES.get(document_type, "ATL-DOC")
        number = DocumentSequence.next_number(document_type, fiscal_year, prefix)
        return number, fiscal_year

    def issue(self, *, user) -> "FinancialDocument":
        if self.status == DocumentStatus.ISSUED:
            return self
        self.number, self.fiscal_year = self.next_number(self.document_type)
        self.status = DocumentStatus.ISSUED
        self.issued_at = timezone.now()
        self.issued_by = user
        self.save()
        return self
