"""Financial document services: issue, credit, void and render PDFs."""
from __future__ import annotations

import io
from decimal import Decimal

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from apps.bookings.models import Booking
from apps.core.enums import BookingStatus, DocumentStatus, DocumentType
from apps.core.money import money
from apps.core.services import record_audit

from .models import FinancialDocument


@transaction.atomic
def issue_invoice(booking: Booking, *, actor=None) -> FinancialDocument:
    """Issue the booking's invoice. Idempotent per booking (one active invoice)."""
    existing = booking.documents.filter(
        document_type=DocumentType.INVOICE, status=DocumentStatus.ISSUED
    ).first()
    if existing:
        return existing

    document = FinancialDocument(
        booking=booking,
        document_type=DocumentType.INVOICE,
        number="",
        revision=booking.documents.filter(document_type=DocumentType.INVOICE).count() + 1,
        currency=booking.currency,
        subtotal_amount=money(booking.subtotal_amount - booking.discount_amount),
        tax_amount=booking.tax_amount,
        total_amount=booking.total_amount,
        issued_to_name=booking.contact_name,
        issued_to_email=booking.contact_email,
        metadata={
            "reference": booking.reference,
            "service_fee": str(booking.service_fee_amount),
            "discount": str(booking.discount_amount),
            "product_type": booking.product_type,
        },
    )
    document.number, document.fiscal_year = FinancialDocument.next_number(DocumentType.INVOICE)
    document.status = DocumentStatus.ISSUED
    document.issued_at = timezone.now()
    document.issued_by = actor
    document.save()

    attach_pdf(document)
    record_audit(actor=actor, action="document.issued", entity=document,
                 summary=f"Invoice {document.number} issued for {booking.reference}")
    return document


@transaction.atomic
def issue_voucher(booking: Booking, *, actor=None) -> FinancialDocument:
    """Issue the booking's travel voucher. Idempotent per booking."""
    existing = booking.documents.filter(
        document_type=DocumentType.VOUCHER, status=DocumentStatus.ISSUED
    ).first()
    if existing:
        return existing

    if booking.status != BookingStatus.CONFIRMED:
        raise ValueError("A voucher is only issued for a confirmed booking.")

    lead = booking.travelers.filter(is_lead=True).first() or booking.travelers.first()
    lead_name = (
        f"{lead.first_name} {lead.last_name}".strip() if lead else booking.contact_name
    )
    if booking.is_package:
        if booking.is_custom:
            product_name = "Custom itinerary"
        elif booking.package_version_id:
            product_name = booking.package_version.package.display_name
        else:
            product_name = "Travel package"
    else:
        product_name = booking.hotel.display_name if booking.hotel_id else "Hotel stay"

    if booking.is_hotel:
        stay = f"{booking.check_in:%d %b %Y} to {booking.check_out:%d %b %Y}"
    else:
        dep = booking.departure_date
        ret = booking.return_date
        stay = (
            f"{dep:%d %b %Y} to {ret:%d %b %Y}" if dep and ret else ""
        )

    document = FinancialDocument(
        booking=booking,
        document_type=DocumentType.VOUCHER,
        number="",
        revision=booking.documents.filter(document_type=DocumentType.VOUCHER).count() + 1,
        currency=booking.currency,
        subtotal_amount=booking.total_amount,
        tax_amount=Decimal("0.00"),
        total_amount=booking.total_amount,
        issued_to_name=booking.contact_name,
        issued_to_email=booking.contact_email,
        metadata={
            "reference": booking.reference,
            "product_type": booking.product_type,
            "product_name": product_name,
            "lead_traveller": lead_name,
            "stay": stay,
            "adults": booking.adults,
            "children": booking.children,
            "contact_email": booking.contact_email,
        },
    )
    document.number, document.fiscal_year = FinancialDocument.next_number(
        DocumentType.VOUCHER
    )
    document.status = DocumentStatus.ISSUED
    document.issued_at = timezone.now()
    document.issued_by = actor
    document.save()

    attach_pdf(document)
    record_audit(actor=actor, action="document.issued", entity=document,
                 summary=f"Voucher {document.number} issued for {booking.reference}")
    return document


@transaction.atomic
def issue_credit_note(booking: Booking, amount: Decimal, *, actor=None,
                      reason: str = "") -> FinancialDocument:
    amount = money(amount)
    invoice = booking.documents.filter(
        document_type=DocumentType.INVOICE, status=DocumentStatus.ISSUED
    ).order_by("-issued_at").first()

    document = FinancialDocument(
        booking=booking,
        document_type=DocumentType.CREDIT_NOTE,
        number="",
        revision=booking.documents.filter(document_type=DocumentType.CREDIT_NOTE).count() + 1,
        currency=booking.currency,
        subtotal_amount=amount,
        tax_amount=Decimal("0.00"),
        total_amount=amount,
        issued_to_name=booking.contact_name,
        issued_to_email=booking.contact_email,
        metadata={"invoice_id": invoice.pk if invoice else None, "reason": reason},
    )
    document.number, document.fiscal_year = FinancialDocument.next_number(
        DocumentType.CREDIT_NOTE
    )
    document.status = DocumentStatus.ISSUED
    document.issued_at = timezone.now()
    document.issued_by = actor
    document.save()

    if invoice is not None:
        invoice.metadata = {**invoice.metadata, "credited_by": document.number}
        invoice.status = DocumentStatus.SUPERSEDED if amount >= invoice.total_amount else invoice.status
        invoice.save(update_fields=["metadata", "status"])

    attach_pdf(document)
    record_audit(actor=actor, action="document.credit_note", entity=document,
                 summary=f"Credit note {document.number} for {amount} {booking.currency}")
    return document


@transaction.atomic
def issue_receipt(payment, *, actor=None) -> FinancialDocument:
    booking = payment.booking
    document = FinancialDocument(
        booking=booking,
        document_type=DocumentType.RECEIPT,
        number="",
        revision=booking.documents.filter(document_type=DocumentType.RECEIPT).count() + 1,
        currency=payment.currency,
        subtotal_amount=payment.amount,
        total_amount=payment.amount,
        issued_to_name=booking.contact_name,
        issued_to_email=booking.contact_email,
        metadata={"payment": payment.reference, "gateway": payment.gateway,
                  "sandbox": payment.is_sandbox},
    )
    document.number, document.fiscal_year = FinancialDocument.next_number(DocumentType.RECEIPT)
    document.status = DocumentStatus.ISSUED
    document.issued_at = timezone.now()
    document.issued_by = actor
    document.save()
    attach_pdf(document)
    return document


def void_document(document: FinancialDocument, *, actor, reason: str) -> FinancialDocument:
    if document.status != DocumentStatus.ISSUED:
        raise ValueError("Only issued documents can be voided.")
    document.status = DocumentStatus.VOID
    document.metadata = {**document.metadata, "void_reason": reason,
                         "voided_at": timezone.now().isoformat()}
    document.save(update_fields=["status", "metadata"])
    record_audit(actor=actor, action="document.voided", entity=document,
                 summary=f"{document.number} voided: {reason}")
    return document


def attach_pdf(document: FinancialDocument) -> FinancialDocument:
    pdf = render_document_pdf(document)
    filename = f"{document.number or 'draft'}.pdf".replace("/", "-")
    document.pdf_file.save(filename, ContentFile(pdf), save=True)
    return document


def render_document_pdf(document: FinancialDocument) -> bytes:
    """Minimal, readable document PDF (reportlab, no external services)."""
    if document.document_type == DocumentType.VOUCHER:
        return _render_voucher_pdf(document)
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4, pageCompression=0)
    width, height = A4

    page.setFont("Helvetica-Bold", 18)
    page.drawString(20 * mm, height - 25 * mm, "Atlas Travel Marketplace")
    page.setFont("Helvetica", 9)
    page.drawString(20 * mm, height - 31 * mm, "Dhaka, Bangladesh · support@atlas.local")

    page.setFont("Helvetica-Bold", 14)
    page.drawString(20 * mm, height - 50 * mm, document.get_document_type_display())
    page.setFont("Helvetica", 10)
    page.drawString(20 * mm, height - 57 * mm, f"Number: {document.number or 'DRAFT'}")
    page.drawString(20 * mm, height - 63 * mm,
                    f"Issued: {document.issued_at:%d %b %Y}" if document.issued_at else "Issued: —")
    page.drawString(20 * mm, height - 69 * mm, f"Booking: {document.booking.reference}")
    page.drawString(20 * mm, height - 75 * mm, f"Status: {document.get_status_display()}")

    page.drawString(120 * mm, height - 50 * mm, "Billed to")
    page.setFont("Helvetica", 9)
    page.drawString(120 * mm, height - 56 * mm, document.issued_to_name or "—")
    page.drawString(120 * mm, height - 61 * mm, document.issued_to_email or "")

    rows = [
        ("Subtotal", document.subtotal_amount),
        ("Tax", document.tax_amount),
        ("Total", document.total_amount),
    ]
    y = height - 100 * mm
    page.setFont("Helvetica-Bold", 10)
    page.drawString(20 * mm, y, "Description")
    page.drawRightString(width - 20 * mm, y, f"Amount ({document.currency})")
    page.line(20 * mm, y - 2 * mm, width - 20 * mm, y - 2 * mm)
    page.setFont("Helvetica", 10)
    y -= 10 * mm
    for label, amount in rows:
        page.drawString(20 * mm, y, label)
        page.drawRightString(width - 20 * mm, y, f"{amount:,.2f}")
        y -= 8 * mm

    if document.metadata.get("sandbox"):
        page.setFont("Helvetica-Oblique", 9)
        page.drawString(20 * mm, 30 * mm,
                        "Sandbox transaction — no real payment was processed.")
    page.setFont("Helvetica", 8)
    page.drawString(20 * mm, 20 * mm,
                    "This document was generated by Atlas. Fiscal year "
                    f"{document.fiscal_year or '—'}.")
    page.showPage()
    page.save()
    return buffer.getvalue()


def _render_voucher_pdf(document: FinancialDocument) -> bytes:
    """Render a travel voucher PDF with booking reference, product, dates and lead traveller."""
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4, pageCompression=0)
    width, height = A4

    meta = document.metadata or {}
    page.setFont("Helvetica-Bold", 18)
    page.drawString(20 * mm, height - 25 * mm, "Atlas Travel Marketplace")
    page.setFont("Helvetica", 9)
    page.drawString(20 * mm, height - 31 * mm, "Travel voucher — present at check-in")

    page.setFont("Helvetica-Bold", 14)
    page.drawString(20 * mm, height - 50 * mm, "VOUCHER")
    page.setFont("Helvetica", 10)
    page.drawString(20 * mm, height - 57 * mm, f"Number: {document.number or 'DRAFT'}")
    page.drawString(20 * mm, height - 63 * mm,
                    f"Issued: {document.issued_at:%d %b %Y}" if document.issued_at else "Issued: —")
    page.drawString(20 * mm, height - 69 * mm, f"Booking: {document.booking.reference}")
    page.drawString(20 * mm, height - 75 * mm, f"Status: {document.get_status_display()}")

    page.drawString(120 * mm, height - 50 * mm, "Traveller")
    page.setFont("Helvetica", 9)
    page.drawString(120 * mm, height - 56 * mm, meta.get("lead_traveller") or document.issued_to_name or "—")
    page.drawString(120 * mm, height - 61 * mm, document.issued_to_email or "")

    rows = [
        ("Product", meta.get("product_name") or "—"),
        ("Type", meta.get("product_type") or document.booking.get_product_type_display()),
        ("Stay", meta.get("stay") or "—"),
        ("Adults", str(meta.get("adults", document.booking.adults))),
        ("Children", str(meta.get("children", document.booking.children))),
        ("Total", f"{document.total_amount} {document.currency}"),
    ]
    y = height - 100 * mm
    page.setFont("Helvetica-Bold", 10)
    page.drawString(20 * mm, y, "Booking details")
    page.line(20 * mm, y - 2 * mm, width - 20 * mm, y - 2 * mm)
    page.setFont("Helvetica", 10)
    y -= 10 * mm
    for label, value in rows:
        page.drawString(20 * mm, y, label)
        page.drawString(70 * mm, y, str(value))
        y -= 8 * mm

    page.setFont("Helvetica", 8)
    page.drawString(20 * mm, 20 * mm,
                    "This voucher is valid for the named booking only. "
                    "Fiscal year " + (document.fiscal_year or "—") + ".")
    page.showPage()
    page.save()
    return buffer.getvalue()
