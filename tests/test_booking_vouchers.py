"""WP-05.5 booking vouchers: issuance, idempotency, access and content."""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.bookings.services import confirm_booking, create_hotel_booking
from apps.core.enums import BookingStatus, DocumentType
from apps.finance.models import FinancialDocument
from apps.finance.services import issue_voucher, render_document_pdf


pytestmark = pytest.mark.django_db


@pytest.fixture
def booking(customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    return create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test Traveller",
        contact_email="traveller@test.local",
    )


def _confirm(booking):
    booking.amount_paid = booking.total_amount
    booking.save(update_fields=["amount_paid"])
    return confirm_booking(booking)


def test_voucher_issued_on_confirmation(booking):
    confirmed = _confirm(booking)
    vouchers = confirmed.documents.filter(document_type=DocumentType.VOUCHER)
    assert vouchers.count() == 1
    voucher = vouchers.first()
    assert voucher.status == "ISSUED"
    assert voucher.number.startswith("ATL-VCH-")
    assert voucher.pdf_file


def test_voucher_issued_once_on_repeated_confirmation(booking):
    _confirm(booking)
    booking.refresh_from_db()
    confirm_booking(booking)
    assert booking.documents.filter(document_type=DocumentType.VOUCHER).count() == 1


def test_unconfirmed_booking_has_no_voucher(booking):
    assert booking.documents.filter(document_type=DocumentType.VOUCHER).count() == 0
    assert booking.status == BookingStatus.PENDING_PAYMENT


def test_voucher_refused_for_unconfirmed_booking(booking):
    with pytest.raises(ValueError):
        issue_voucher(booking)


def test_voucher_idempotent(booking):
    confirmed = _confirm(booking)
    first = confirmed.documents.filter(document_type=DocumentType.VOUCHER).first()
    second = issue_voucher(confirmed)
    assert first.pk == second.pk
    assert confirmed.documents.filter(document_type=DocumentType.VOUCHER).count() == 1


def test_voucher_pdf_content(booking):
    confirmed = _confirm(booking)
    voucher = confirmed.documents.filter(document_type=DocumentType.VOUCHER).first()
    raw = render_document_pdf(voucher)
    assert raw.startswith(b"%PDF-")
    text = raw.decode("latin-1", errors="ignore")
    assert confirmed.reference in text
    assert "Test Traveller" in text or "Voucher" in text


def test_cancelled_booking_does_not_issue_new_voucher(customer, inventory, stay_dates):
    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=stay_dates[0],
        check_out=stay_dates[1], rooms=1, adults=2, contact_name="T",
        contact_email="t@test.local",
    )
    _confirm(booking)
    from apps.bookings.services import cancel_booking

    booking.refresh_from_db()
    cancel_booking(booking, actor=customer, reason="Plans changed")
    booking.refresh_from_db()
    # Voucher issued at confirmation remains one; cancellation does not add another.
    assert booking.documents.filter(document_type=DocumentType.VOUCHER).count() == 1
    assert booking.status == BookingStatus.CANCELLED


def test_download_document_access(client, customer, inventory, stay_dates, django_user_model):
    from django.test import Client

    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=stay_dates[0],
        check_out=stay_dates[1], rooms=1, adults=2, contact_name="T",
        contact_email="t@test.local",
    )
    _confirm(booking)
    voucher = booking.documents.filter(document_type=DocumentType.VOUCHER).first()

    # Owner can download
    owner_client = Client()
    owner_client.force_login(customer)
    from django.urls import reverse

    url = reverse("bookings:document", kwargs={
        "reference": booking.reference, "document_id": str(voucher.public_id),
    })
    resp = owner_client.get(url)
    assert resp.status_code == 200
    assert resp["Content-Type"] == "application/pdf"

    # Another customer is refused
    other = django_user_model.objects.create_user(
        email="other@test.local", password="TestPass!2026", email_verified_at=__import__("django.utils.timezone", fromlist=["now"]).now()
    )
    other_client = Client()
    other_client.force_login(other)
    resp2 = other_client.get(url)
    assert resp2.status_code == 404


@pytest.mark.mysql_only
@pytest.mark.django_db(transaction=True)
def test_concurrent_voucher_issuance(customer, inventory, stay_dates):
    import threading

    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=stay_dates[0],
        check_out=stay_dates[1], rooms=1, adults=2, contact_name="T",
        contact_email="t@test.local",
    )
    booking.amount_paid = booking.total_amount
    booking.save(update_fields=["amount_paid"])

    errors = []

    def worker():
        try:
            from django.db import transaction

            with transaction.atomic():
                confirm_booking(booking)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    booking.refresh_from_db()
    assert not errors or all("already" in str(e).lower() or "confirmed" in str(e).lower() for e in errors), errors
    assert booking.documents.filter(document_type=DocumentType.VOUCHER).count() == 1
    assert booking.status == BookingStatus.CONFIRMED
    assert booking.status == BookingStatus.CONFIRMED


def test_confirmation_email_contains_voucher_url(customer, inventory, stay_dates, mailoutbox):
    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=stay_dates[0],
        check_out=stay_dates[1], rooms=1, adults=2, contact_name="T",
        contact_email="t@test.local",
    )
    booking.amount_paid = booking.total_amount
    booking.save(update_fields=["amount_paid"])
    confirmed = confirm_booking(booking)

    from apps.core.models import OutboxEvent
    from apps.notifications.tasks import dispatch_outbox

    OutboxEvent.objects.create(
        event_type="booking.confirmed", payload={"booking": confirmed.reference}
    )
    dispatch_outbox()

    assert len(mailoutbox) >= 1
    body = mailoutbox[-1].body
    voucher = confirmed.documents.filter(document_type=DocumentType.VOUCHER).first()
    from django.urls import reverse

    path = reverse("bookings:document", kwargs={
        "reference": confirmed.reference, "document_id": str(voucher.public_id),
    })
    assert path in body
