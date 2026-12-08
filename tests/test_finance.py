"""Financial documents: numbering, multiple documents, PDFs, voiding."""
from __future__ import annotations

from decimal import Decimal

import pytest

from apps.bookings.services import create_hotel_booking
from apps.core.enums import DocumentStatus, DocumentType
from apps.finance.models import FinancialDocument
from apps.finance.services import (
    issue_credit_note,
    issue_invoice,
    issue_receipt,
    render_document_pdf,
    void_document,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def booking(customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    return create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test", contact_email="traveller@test.local",
    )


def test_invoice_numbering_is_sequential(booking, customer, inventory, stay_dates):
    first = issue_invoice(booking)
    assert first.number.startswith("ATL-INV-")
    assert first.status == DocumentStatus.ISSUED
    assert first.issued_at is not None
    assert first.fiscal_year

    other = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=stay_dates[0] + __import__("datetime").timedelta(days=20),
        check_out=stay_dates[1] + __import__("datetime").timedelta(days=20),
        rooms=1, adults=2, contact_name="Test", contact_email="traveller@test.local",
    )
    second = issue_invoice(other)
    assert second.number != first.number
    assert int(second.number.rsplit("-", 1)[1]) == int(first.number.rsplit("-", 1)[1]) + 1


def test_issue_invoice_is_idempotent(booking):
    first = issue_invoice(booking)
    second = issue_invoice(booking)
    assert first.pk == second.pk
    assert booking.documents.count() == 1


def test_a_booking_supports_many_documents(booking):
    invoice = issue_invoice(booking)
    credit = issue_credit_note(booking, Decimal("2000.00"), reason="Goodwill")
    assert credit.document_type == DocumentType.CREDIT_NOTE
    assert credit.total_amount == Decimal("2000.00")
    assert credit.metadata["invoice_id"] == invoice.pk

    types = set(booking.documents.values_list("document_type", flat=True))
    assert types == {DocumentType.INVOICE, DocumentType.CREDIT_NOTE}
    assert booking.documents.count() == 2


def test_receipt_is_generated_for_a_payment(booking):
    from apps.payments.gateways import get_gateway
    from apps.payments.services import handle_webhook, sandbox_payload, start_payment

    payment = start_payment(booking)
    payload = sandbox_payload(payment, success=True)
    handle_webhook(payload=payload, signature=get_gateway().sign(payload))

    receipt = issue_receipt(payment)
    assert receipt.document_type == DocumentType.RECEIPT
    assert receipt.metadata["sandbox"] is True
    assert receipt.total_amount == payment.amount


def test_pdf_is_a_real_pdf(booking):
    invoice = issue_invoice(booking)
    assert invoice.pdf_file
    with invoice.pdf_file.open("rb") as handle:
        head = handle.read(5)
    assert head == b"%PDF-"

    raw = render_document_pdf(invoice)
    assert raw.startswith(b"%PDF-")
    assert len(raw) > 800


def test_voiding_keeps_the_document(booking):
    invoice = issue_invoice(booking)
    void_document(invoice, actor=None, reason="Issued in error")
    invoice.refresh_from_db()
    assert invoice.status == DocumentStatus.VOID
    assert invoice.metadata["void_reason"] == "Issued in error"
    assert booking.documents.count() == 1


def test_numbering_table_has_one_row_per_document_type(booking):
    invoice = issue_invoice(booking)
    from apps.core.models import DocumentSequence

    sequence = DocumentSequence.objects.get(document_type=DocumentType.INVOICE,
                                            fiscal_year=invoice.fiscal_year)
    assert sequence.last_number >= 1
