"""Agency credit: limit boundary, concurrency, ledger invariants and isolation.

The ledger is the financial source of truth: a DEBIT raises what the agency
owes, a CREDIT lowers it, and available credit is the approved limit minus
that outstanding balance. Every posting is checked here against MySQL.
"""
from __future__ import annotations

import threading
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection
from django.utils import timezone

from apps.agencies.kyc import CreditLedgerEntry, CreditLimitChange, ImmutableLedgerError
from apps.agencies.models import Agency, AgencyMembership
from apps.agencies.services import (
    AccessDenied,
    CreditLimitExceeded,
    CreditOnHold,
    CreditOverRelease,
    StateConflict,
    authorise_booking_credit,
    available_credit,
    credit_limit_change,
    has_active_hold,
    hold_credit,
    is_prepaid,
    ledger_balance,
    ledger_statement,
    manual_adjustment,
    post_entry,
    reconcile,
    release_booking_credit,
    release_credit_hold,
    reverse_entry,
)
from apps.bookings.models import Booking
from apps.bookings.services import (
    cancel_booking,
    create_hotel_booking,
    create_package_booking,
)
from apps.bookings.tasks import expire_unpaid_bookings
from apps.core.models import AuditEvent
from apps.hotels.services import stay_price_breakdown
from apps.inventory.services import release_hold
from apps.packages.services import price_party
from apps.pricing.models import PriceBook, PriceSegment

User = get_user_model()
pytestmark = pytest.mark.django_db

ZERO = Decimal("0.00")


def _user(email: str, *, staff: bool = False):
    return User.objects.create_user(
        email=email, password="TestPass!2026", is_staff=staff,
        role="FINANCE_MANAGER" if staff else "CUSTOMER",
        email_verified_at=timezone.now(),
    )


@pytest.fixture
def owner():
    return _user("owner@credit.test")


@pytest.fixture
def finance():
    return _user("finance@credit.test", staff=True)


@pytest.fixture
def agent_member():
    return _user("agent@credit.test")


@pytest.fixture
def credit_agency(country, owner):
    agency = Agency.objects.create(
        name="Credit Partners", slug="credit-partners", code="CRP",
        status="ACTIVE", tier="GOLD", billing_mode="RESELLER", currency="BDT",
        contact_name="Credit", contact_email="credit@test.local", country=country,
    )
    AgencyMembership.objects.create(agency=agency, user=owner, role="AGENCY_OWNER",
                                     can_view_financials=True)
    return agency


@pytest.fixture
def membership(credit_agency):
    def make(user, role: str):
        return AgencyMembership.objects.create(
            agency=credit_agency, user=user, role=role,
            can_view_financials=role in {"AGENCY_OWNER", "AGENCY_MANAGER",
                                          "AGENCY_FINANCE"},
        )

    return make


@pytest.fixture
def second_agency(country):
    agency = Agency.objects.create(
        name="Other Partners", slug="other-partners", code="OTP",
        status="ACTIVE", tier="STANDARD", billing_mode="RESELLER",
        currency="BDT", contact_name="Other", contact_email="other@test.local",
        country=country,
    )
    return agency


def _set_limit(agency: Agency, value) -> Agency:
    Agency.objects.filter(pk=agency.pk).update(credit_limit=Decimal(str(value)))
    agency.refresh_from_db()
    return agency


def _total(room_type, check_in, check_out) -> Decimal:
    return stay_price_breakdown(room_type, check_in, check_out, rooms=1,
                                adults=2)["total_amount"]


def _book(agency, room_type, customer, check_in, check_out):
    return create_hotel_booking(
        customer=customer, room_type=room_type, check_in=check_in,
        check_out=check_out, rooms=1, adults=2, contact_name="Test",
        contact_email=customer.email, agency=agency, actor=customer,
    )


def _entries(agency) -> int:
    return CreditLedgerEntry.objects.filter(agency=agency).count()


# ---------------------------------------------------------------------------
# Limit boundary
# ---------------------------------------------------------------------------
def test_booking_at_the_limit_succeeds_and_one_unit_over_is_refused(
        credit_agency, customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    total = _total(inventory, check_in, check_out)
    _set_limit(credit_agency, total)

    booking = _book(credit_agency, inventory, customer, check_in, check_out)
    assert booking.total_amount == total
    assert ledger_balance(credit_agency) == total
    assert available_credit(credit_agency) == ZERO
    assert _entries(credit_agency) == 1

    with pytest.raises(CreditLimitExceeded):
        _book(credit_agency, inventory, customer,
              check_in + timedelta(days=20), check_out + timedelta(days=20))

    assert _entries(credit_agency) == 1
    assert Booking.objects.filter(agency=credit_agency).count() == 1


def test_one_unit_under_the_limit_is_still_refused(
        credit_agency, customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    total = _total(inventory, check_in, check_out)
    _set_limit(credit_agency, total - Decimal("0.01"))

    with pytest.raises(CreditLimitExceeded):
        _book(credit_agency, inventory, customer, check_in, check_out)
    assert ledger_balance(credit_agency) == ZERO
    assert Booking.objects.filter(agency=credit_agency).count() == 0


def test_a_released_booking_frees_the_credit_again(
        credit_agency, customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    total = _total(inventory, check_in, check_out)
    _set_limit(credit_agency, total)

    booking = _book(credit_agency, inventory, customer, check_in, check_out)
    cancel_booking(booking, actor=customer, reason="Change of plans")
    assert ledger_balance(credit_agency) == ZERO
    assert available_credit(credit_agency) == total

    again = _book(credit_agency, inventory, customer,
                  check_in + timedelta(days=10), check_out + timedelta(days=10))
    assert again.pk != booking.pk
    assert ledger_balance(credit_agency) == again.total_amount


def test_confirming_an_authorised_booking_posts_nothing_extra(
        credit_agency, customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    _set_limit(credit_agency, 50000)
    booking = _book(credit_agency, inventory, customer, check_in, check_out)

    from apps.bookings.services import confirm_booking

    confirmed = confirm_booking(booking, actor=customer)
    assert confirmed.status == "CONFIRMED"
    assert _entries(credit_agency) == 1


def test_a_prepaid_agency_never_draws_credit(credit_agency, customer, inventory,
                                              stay_dates):
    assert is_prepaid(credit_agency)
    booking = _book(credit_agency, inventory, customer, *stay_dates)
    assert booking.pk
    assert _entries(credit_agency) == 0
    assert authorise_booking_credit(booking) is None


# ---------------------------------------------------------------------------
# Concurrency
# ---------------------------------------------------------------------------
@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_two_concurrent_bookings_cannot_both_pass_the_limit(
        credit_agency, customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    total = _total(inventory, check_in, check_out)
    _set_limit(credit_agency, total)

    results: list[str] = []

    def attempt():
        close_old_connections()
        try:
            _book(credit_agency, inventory, customer, check_in, check_out)
            results.append("ok")
        except CreditLimitExceeded:
            results.append("refused")
        except Exception as exc:  # noqa: BLE001 - reported by the assertion
            results.append(f"error:{type(exc).__name__}:{exc}")
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(results) == ["ok", "refused"], results
    assert _entries(credit_agency) == 1
    assert ledger_balance(credit_agency) == total
    assert Booking.objects.filter(agency=credit_agency).count() == 1


# ---------------------------------------------------------------------------
# Idempotency
# ---------------------------------------------------------------------------
def test_authorising_the_same_booking_twice_posts_one_entry(
        credit_agency, customer, inventory, stay_dates):
    _set_limit(credit_agency, 50000)
    booking = _book(credit_agency, inventory, customer, *stay_dates)
    entry = authorise_booking_credit(booking)

    assert entry.reference == f"BOOKING-{booking.reference}"
    assert authorise_booking_credit(booking).pk == entry.pk
    assert _entries(credit_agency) == 1


def test_a_reused_idempotency_key_returns_the_first_entry(credit_agency, finance):
    _set_limit(credit_agency, 50000)
    first = post_entry(
        agency=credit_agency, entry_kind="MANUAL_ADJUSTMENT", direction="DEBIT",
        amount=Decimal("500.00"), reference="ADJ-1", reason="Charge",
        idempotency_key="adj:1", actor=finance,
    )
    second = post_entry(
        agency=credit_agency, entry_kind="MANUAL_ADJUSTMENT", direction="DEBIT",
        amount=Decimal("500.00"), reference="ADJ-1", reason="Charge",
        idempotency_key="adj:1", actor=finance,
    )
    assert second.pk == first.pk
    assert _entries(credit_agency) == 1


def test_a_reused_idempotency_key_with_different_data_is_refused(
        credit_agency, finance):
    _set_limit(credit_agency, 50000)
    post_entry(
        agency=credit_agency, entry_kind="MANUAL_ADJUSTMENT", direction="DEBIT",
        amount=Decimal("500.00"), reference="ADJ-2", reason="Charge",
        idempotency_key="adj:2", actor=finance,
    )
    with pytest.raises(StateConflict) as caught:
        post_entry(
            agency=credit_agency, entry_kind="MANUAL_ADJUSTMENT",
            direction="DEBIT", amount=Decimal("900.00"), reference="ADJ-2",
            reason="Charge", idempotency_key="adj:2", actor=finance,
        )
    assert caught.value.code == "IDEMPOTENCY_KEY_REUSED"
    assert _entries(credit_agency) == 1


# ---------------------------------------------------------------------------
# Overdue holds
# ---------------------------------------------------------------------------
def test_an_overdue_hold_blocks_new_exposure_but_not_compensation(
        credit_agency, customer, inventory, stay_dates, finance):
    _set_limit(credit_agency, 50000)
    booking = _book(credit_agency, inventory, customer, *stay_dates)
    authorised = CreditLedgerEntry.objects.get(
        reference=f"BOOKING-{booking.reference}")

    hold_credit(credit_agency, actor=finance, reason="Invoice overdue")
    assert has_active_hold(credit_agency)

    with pytest.raises(CreditOnHold):
        _book(credit_agency, inventory, customer,
              stay_dates[0] + timedelta(days=20), stay_dates[1] + timedelta(days=20))
    with pytest.raises(CreditOnHold):
        manual_adjustment(credit_agency, actor=finance, direction="DEBIT",
                          amount=Decimal("100.00"), reason="Late fee",
                          reference="ADJ-HOLD")

    # A release and a repayment only reduce what is owed, so they are
    # allowed while the hold is active.
    release_booking_credit(booking, actor=finance)
    assert ledger_balance(credit_agency) == ZERO

    # Reversing that release is a correction, not new exposure.
    released = CreditLedgerEntry.objects.get(
        reference=f"RELEASE-{booking.reference}")
    reverse_entry(released, actor=finance, reason="Release was wrong")
    assert ledger_balance(credit_agency) == authorised.amount


def test_a_hold_requires_a_reason_and_is_released_once(
        credit_agency, finance):
    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        hold_credit(credit_agency, actor=finance, reason=" ")
    hold_credit(credit_agency, actor=finance, reason="Overdue")
    with pytest.raises(StateConflict):
        hold_credit(credit_agency, actor=finance, reason="Overdue again")
    with pytest.raises(ValidationError):
        release_credit_hold(credit_agency, actor=finance, reason="")
    release_credit_hold(credit_agency, actor=finance, reason="Settled")
    assert not has_active_hold(credit_agency)
    with pytest.raises(StateConflict):
        release_credit_hold(credit_agency, actor=finance, reason="Nothing to do")


# ---------------------------------------------------------------------------
# Adjustments, repayments, releases, reversals
# ---------------------------------------------------------------------------
def test_manual_charges_and_repayments_move_the_balance_in_opposite_directions(
        credit_agency, finance):
    from django.core.exceptions import ValidationError

    _set_limit(credit_agency, 20000)
    charge = manual_adjustment(credit_agency, actor=finance, direction="DEBIT",
                                amount=Decimal("1500.00"), reason="Service fee",
                                reference="ADJ-FEE")
    assert ledger_balance(credit_agency) == Decimal("1500.00")
    assert available_credit(credit_agency) == Decimal("18500.00")

    with pytest.raises(ValidationError):
        manual_adjustment(credit_agency, actor=finance, direction="DEBIT",
                          amount=Decimal("10.00"), reason="", reference="ADJ-NOREASON")

    manual_adjustment(credit_agency, actor=finance, direction="CREDIT",
                       amount=Decimal("1000.00"), reason="Bank transfer",
                       reference="REPAY-1")
    assert ledger_balance(credit_agency) == Decimal("500.00")

    with pytest.raises(CreditOverRelease):
        manual_adjustment(credit_agency, actor=finance, direction="CREDIT",
                          amount=Decimal("600.00"), reason="Overpaid",
                          reference="REPAY-2")
    manual_adjustment(credit_agency, actor=finance, direction="CREDIT",
                       amount=Decimal("500.00"), reason="Settled",
                       reference="REPAY-3")
    assert ledger_balance(credit_agency) == ZERO
    assert charge.signed_amount == Decimal("1500.00")
    assert CreditLedgerEntry.objects.get(reference="REPAY-1").signed_amount == \
        Decimal("-1000.00")


def test_cancellation_posts_exactly_one_compensating_entry(
        credit_agency, customer, inventory, stay_dates):
    _set_limit(credit_agency, 50000)
    booking = _book(credit_agency, inventory, customer, *stay_dates)
    authorised = CreditLedgerEntry.objects.get(
        reference=f"BOOKING-{booking.reference}")

    cancel_booking(booking, actor=customer, reason="Cancelled by customer")
    assert _entries(credit_agency) == 2
    released = CreditLedgerEntry.objects.get(
        reference=f"RELEASE-{booking.reference}")
    assert released.reverses_id == authorised.pk
    assert released.direction == "CREDIT"
    assert released.amount == authorised.amount
    assert ledger_balance(credit_agency) == ZERO

    assert release_booking_credit(booking, actor=customer) is None
    assert _entries(credit_agency) == 2


def test_an_expired_unpaid_booking_releases_its_credit(
        credit_agency, customer, inventory, stay_dates):
    _set_limit(credit_agency, 50000)
    booking = _book(credit_agency, inventory, customer, *stay_dates)

    for hold in booking.holds.filter(status="ACTIVE"):
        release_hold(hold, reason="test")
    Booking.objects.filter(pk=booking.pk).update(
        expires_at=timezone.now() - timedelta(minutes=1))

    assert expire_unpaid_bookings() >= 1
    booking.refresh_from_db()
    assert booking.status == "EXPIRED"
    assert ledger_balance(credit_agency) == ZERO
    assert _entries(credit_agency) == 2


def test_reversal_is_a_new_opposite_entry_and_cannot_be_repeated(
        credit_agency, finance):
    _set_limit(credit_agency, 20000)
    charge = manual_adjustment(credit_agency, actor=finance, direction="DEBIT",
                                amount=Decimal("800.00"), reason="Fee",
                                reference="ADJ-REV")
    reversal = reverse_entry(charge, actor=finance, reason="Charged twice")
    assert reversal.direction == "CREDIT"
    assert reversal.reverses_id == charge.pk
    assert ledger_balance(credit_agency) == ZERO

    from django.core.exceptions import ValidationError

    with pytest.raises(StateConflict):
        reverse_entry(charge, actor=finance, reason="Again")
    with pytest.raises(ValidationError):
        reverse_entry(reversal, actor=finance, reason="Reversal of reversal")


# ---------------------------------------------------------------------------
# Immutability
# ---------------------------------------------------------------------------
def test_ledger_entries_cannot_be_edited_or_deleted(credit_agency, finance):
    _set_limit(credit_agency, 20000)
    entry = manual_adjustment(credit_agency, actor=finance, direction="DEBIT",
                               amount=Decimal("250.00"), reason="Fee",
                               reference="ADJ-IMM")

    entry.amount = Decimal("1.00")
    with pytest.raises(ImmutableLedgerError):
        entry.save()
    with pytest.raises(ImmutableLedgerError):
        CreditLedgerEntry.objects.filter(pk=entry.pk).update(amount=Decimal("1.00"))
    with pytest.raises(ImmutableLedgerError):
        CreditLedgerEntry.objects.filter(pk=entry.pk).delete()
    with pytest.raises(ImmutableLedgerError):
        entry.delete()

    entry.refresh_from_db()
    assert entry.amount == Decimal("250.00")
    assert _entries(credit_agency) == 1


# ---------------------------------------------------------------------------
# Reconciliation and statement
# ---------------------------------------------------------------------------
def test_reconciliation_detects_a_tampered_row(credit_agency, finance):
    _set_limit(credit_agency, 20000)
    post_entry(agency=credit_agency, entry_kind="MANUAL_ADJUSTMENT",
                direction="DEBIT", amount=Decimal("300.00"), reference="ADJ-R1",
                reason="Fee", actor=finance)
    post_entry(agency=credit_agency, entry_kind="MANUAL_ADJUSTMENT",
                direction="DEBIT", amount=Decimal("200.00"), reference="ADJ-R2",
                reason="Fee", actor=finance)

    report = reconcile(credit_agency)
    assert report["ok"] is True, report
    assert Decimal(report["computed"]) == Decimal("500.00")

    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE agencies_creditledgerentry SET amount = amount + 1 "
            "WHERE reference = %s", ["ADJ-R1"])
    tampered = reconcile(credit_agency)
    assert tampered["ok"] is False
    assert tampered["reason"] == "balance_after_mismatch"
    assert Decimal(tampered["computed"]) == Decimal("501.00")


def test_statement_equals_the_ledger(credit_agency, finance):
    _set_limit(credit_agency, 20000)
    manual_adjustment(credit_agency, actor=finance, direction="DEBIT",
                       amount=Decimal("700.00"), reason="Fee", reference="ADJ-S1")
    manual_adjustment(credit_agency, actor=finance, direction="CREDIT",
                       amount=Decimal("200.00"), reason="Payment",
                       reference="ADJ-S2")

    statement = ledger_statement(credit_agency)
    balance = ledger_balance(credit_agency)
    assert balance == Decimal("500.00")
    assert statement["outstanding"] == balance
    assert statement["total"] == balance
    assert statement["available"] == Decimal("19500.00")
    assert statement["entries"] == 2
    assert statement["reconciled"] is True


# ---------------------------------------------------------------------------
# Permissions and isolation
# ---------------------------------------------------------------------------
def test_credit_limit_changes_require_an_independent_platform_approver(
        credit_agency, owner, finance, agent_member, membership):
    # An agency owner may request a change but never approve it, not even
    # their own request, and never increase their own limit.
    with pytest.raises(AccessDenied):
        credit_limit_change(credit_agency, actor=owner,
                            new_limit=Decimal("25000.00"),
                            reason="Approved application")
    with pytest.raises(AccessDenied):
        credit_limit_change(credit_agency, actor=owner,
                            new_limit=Decimal("25000.00"),
                            reason="Self approval", approved_by=owner)
    credit_agency.refresh_from_db()
    assert credit_agency.credit_limit == ZERO

    # The supplied approver is reloaded and validated, never trusted.
    membership(agent_member, "AGENCY_AGENT")
    with pytest.raises(AccessDenied):
        credit_limit_change(credit_agency, actor=owner,
                            new_limit=Decimal("25000.00"),
                            reason="Not an approver", approved_by=agent_member)
    with pytest.raises(AccessDenied):
        credit_limit_change(credit_agency, actor=owner,
                            new_limit=Decimal("25000.00"),
                            reason="Unknown approver", approved_by=object())

    # The owner requests and an independent platform administrator approves.
    requested = credit_limit_change(
        credit_agency, actor=owner, new_limit=Decimal("25000.00"),
        reason="Approved application", approved_by=finance,
    )
    credit_agency.refresh_from_db()
    assert requested.from_limit == ZERO
    assert requested.to_limit == Decimal("25000.00")
    assert requested.requested_by_id == owner.pk
    assert requested.approved_by_id == finance.pk
    assert requested.approved_at is not None
    assert credit_agency.credit_limit == Decimal("25000.00")

    with pytest.raises(AccessDenied):
        credit_limit_change(credit_agency, actor=agent_member,
                            new_limit=Decimal("99000.00"), reason="Not allowed")

    # A platform admin approves directly, without an agency membership.
    assert credit_limit_change(credit_agency, actor=finance,
                               new_limit=Decimal("30000.00"), reason="Review").pk
    credit_agency.refresh_from_db()
    assert credit_agency.credit_limit == Decimal("30000.00")

    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        credit_limit_change(credit_agency, actor=finance,
                            new_limit=Decimal("31000.00"), reason="")
    with pytest.raises(ValidationError):
        credit_limit_change(credit_agency, actor=finance,
                            new_limit=Decimal("30000.00"), reason="No change")

    audits = AuditEvent.objects.filter(action="CREDIT_LIMIT_CHANGED")
    assert audits.count() == 2
    assert {row.after["credit_limit"] for row in audits} == {"25000.00", "30000.00"}
    recorded = list(CreditLimitChange.objects.order_by("created_at", "id"))
    assert [(row.from_limit, row.to_limit) for row in recorded] == [
        (ZERO, Decimal("25000.00")), (Decimal("25000.00"), Decimal("30000.00"))]


def test_one_agency_never_sees_another_agencys_balance(
        credit_agency, second_agency, finance):
    _set_limit(credit_agency, 20000)
    other_member = _user("other-owner@credit.test")
    AgencyMembership.objects.create(agency=second_agency, user=other_member,
                                     role="AGENCY_OWNER", can_view_financials=True)

    entry = manual_adjustment(credit_agency, actor=finance, direction="DEBIT",
                               amount=Decimal("900.00"), reason="Fee",
                               reference="ADJ-ISO")

    assert ledger_balance(credit_agency) == Decimal("900.00")
    assert ledger_balance(second_agency) == ZERO
    assert ledger_statement(second_agency)["entries"] == 0

    with pytest.raises(AccessDenied):
        post_entry(agency=second_agency, entry_kind="REVERSAL", direction="CREDIT",
                    amount=Decimal("900.00"), reference="REV-ISO",
                    reason="Cross agency", reverses=entry, actor=finance)


# ---------------------------------------------------------------------------
# Portal: the statement reads the ledger and exports the same total as CSV
# ---------------------------------------------------------------------------
def test_statement_page_and_csv_match_the_ledger(credit_agency, owner, finance,
                                                 client):
    from django.urls import reverse

    from apps.accounts.services import MFA_SESSION_KEY

    _set_limit(credit_agency, 20000)
    manual_adjustment(credit_agency, actor=finance, direction="DEBIT",
                       amount=Decimal("700.00"), reason="Service fee",
                       reference="ADJ-PS1")
    manual_adjustment(credit_agency, actor=finance, direction="CREDIT",
                       amount=Decimal("200.00"), reason="Bank transfer",
                       reference="ADJ-PS2")

    client.force_login(owner)
    session = client.session
    session[MFA_SESSION_KEY] = owner.pk
    session.save()

    url = reverse("agencies:statement")
    page = client.get(url)
    assert page.status_code == 200
    assert page.context["statement"]["outstanding"] == Decimal("500.00")
    assert page.context["statement"]["available"] == Decimal("19500.00")
    assert len(page.context["entries"]) == 2

    export = client.get(url, {"format": "csv"})
    assert export.status_code == 200
    assert export["Content-Type"].startswith("text/csv")
    body = export.content.decode().replace("\r\n", "\n")
    assert "outstanding,500.00,available,19500.00" in body

    import csv
    import io

    rows = {row[0]: row for row in csv.reader(io.StringIO(body)) if row}
    assert rows["ADJ-PS1"] == ["ADJ-PS1", rows["ADJ-PS1"][1], "MANUAL_ADJUSTMENT",
                                "DEBIT", "700.00", "700.00", "700.00", "",
                                "Service fee"]
    assert rows["ADJ-PS2"][4:] == ["200.00", "-200.00", "500.00", "",
                                    "Bank transfer"]


def test_a_member_without_financial_access_cannot_open_the_statement(
        credit_agency, agent_member, membership, client):
    from django.urls import reverse

    from apps.accounts.services import MFA_SESSION_KEY

    membership(agent_member, "AGENCY_AGENT")
    client.force_login(agent_member)
    session = client.session
    session[MFA_SESSION_KEY] = agent_member.pk
    session.save()

    response = client.get(reverse("agencies:statement"))
    assert response.status_code == 302


# ---------------------------------------------------------------------------
# Coupons: authorise and release the final, discounted total (audit P0-1)
# ---------------------------------------------------------------------------
def test_a_hotel_coupon_booking_authorises_the_discounted_total(
        credit_agency, customer, inventory, stay_dates, coupon):
    check_in, check_out = stay_dates
    quoted = _total(inventory, check_in, check_out)
    _set_limit(credit_agency, quoted)

    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in,
        check_out=check_out, rooms=1, adults=2, contact_name="Test",
        contact_email=customer.email, agency=credit_agency, actor=customer,
        coupon_code=coupon.code,
    )
    discount = booking.discount_amount
    assert discount > ZERO
    assert discount == coupon.discount_for(booking.subtotal_amount)
    assert booking.total_amount == quoted - discount

    entry = CreditLedgerEntry.objects.get(
        reference=f"BOOKING-{booking.reference}")
    assert entry.amount == booking.total_amount
    assert ledger_balance(credit_agency) == booking.total_amount
    assert available_credit(credit_agency) == quoted - booking.total_amount
    statement = ledger_statement(credit_agency)
    assert statement["outstanding"] == booking.total_amount
    assert statement["available"] == quoted - booking.total_amount
    assert reconcile(credit_agency)["ok"] is True

    cancel_booking(booking, actor=customer, reason="Change of plans")
    released = CreditLedgerEntry.objects.get(
        reference=f"RELEASE-{booking.reference}")
    assert released.amount == entry.amount
    assert released.reverses_id == entry.pk
    assert ledger_balance(credit_agency) == ZERO
    assert available_credit(credit_agency) == quoted
    assert reconcile(credit_agency)["ok"] is True


def _package_quote(credit_agency, package):
    today = timezone.localdate()
    PriceBook.objects.create(
        name=f"B2B credit test {credit_agency.code}", segment=PriceSegment.B2B,
        currency="BDT", valid_from=today - timedelta(days=365),
        valid_to=today + timedelta(days=730), priority=10,
    )
    version = package.versions.get()
    departure = version.departures.get()
    quoted = price_party(
        version, departure=departure, parties=1, adults=2, children=1,
        agency=credit_agency, segment=PriceSegment.B2B,
    )["total_amount"]
    return version, departure, quoted


def test_a_package_coupon_booking_authorises_the_discounted_total(
        credit_agency, customer, package, coupon):
    version, departure, quoted = _package_quote(credit_agency, package)
    _set_limit(credit_agency, quoted)

    booking = create_package_booking(
        customer=customer, version=version, departure=departure, parties=1,
        adults=2, children=1, contact_name="Test",
        contact_email=customer.email, agency=credit_agency, actor=customer,
        coupon_code=coupon.code,
    )
    discount = booking.discount_amount
    assert discount > ZERO
    assert discount == coupon.discount_for(booking.subtotal_amount)
    assert booking.total_amount == (
        booking.subtotal_amount - discount + booking.tax_amount
        + booking.service_fee_amount)

    entry = CreditLedgerEntry.objects.get(
        reference=f"BOOKING-{booking.reference}")
    assert entry.amount == booking.total_amount
    assert ledger_balance(credit_agency) == booking.total_amount
    assert available_credit(credit_agency) == quoted - booking.total_amount
    assert ledger_statement(credit_agency)["outstanding"] == booking.total_amount

    cancel_booking(booking, actor=customer, reason="Change of plans")
    released = CreditLedgerEntry.objects.get(
        reference=f"RELEASE-{booking.reference}")
    assert released.amount == entry.amount
    assert ledger_balance(credit_agency) == ZERO
    assert available_credit(credit_agency) == quoted


# ---------------------------------------------------------------------------
# Refreshed agency after the lock (audit P0-2)
# ---------------------------------------------------------------------------
def test_a_stale_agency_cannot_bypass_a_new_lower_limit(
        credit_agency, customer, inventory, stay_dates, finance):
    check_in, check_out = stay_dates
    _set_limit(credit_agency, Decimal("50000.00"))
    stale = Agency.objects.get(pk=credit_agency.pk)

    credit_limit_change(credit_agency, actor=finance,
                        new_limit=Decimal("1.00"), reason="Risk review")
    credit_agency.refresh_from_db()
    assert credit_agency.credit_limit == Decimal("1.00")
    assert stale.credit_limit == Decimal("50000.00")

    with pytest.raises(CreditLimitExceeded):
        create_hotel_booking(
            customer=customer, room_type=inventory, check_in=check_in,
            check_out=check_out, rooms=1, adults=2, contact_name="Test",
            contact_email=customer.email, agency=stale, actor=customer,
        )
    assert _entries(credit_agency) == 0
    assert ledger_balance(credit_agency) == ZERO
    assert Booking.objects.filter(agency=credit_agency).count() == 0


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_a_limit_change_cannot_race_a_booking_into_an_over_limit_state(
        credit_agency, customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    total = _total(inventory, check_in, check_out)
    _set_limit(credit_agency, Decimal("50000.00"))
    admin = _user("race-admin@credit.test", staff=True)
    outcomes = []
    barrier = threading.Barrier(2)

    def book():
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            _book(credit_agency, inventory, customer, check_in, check_out)
            outcomes.append("booked")
        except CreditLimitExceeded:
            outcomes.append("booking_refused")
        finally:
            connection.close()

    def change():
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            credit_limit_change(credit_agency, actor=admin,
                                 new_limit=total, reason="Risk review")
            outcomes.append("changed")
        except StateConflict:
            outcomes.append("change_refused")
        finally:
            connection.close()

    threads = [threading.Thread(target=book),
               threading.Thread(target=change)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    credit_agency.refresh_from_db()
    balance = ledger_balance(credit_agency)
    assert balance <= credit_agency.credit_limit
    assert reconcile(credit_agency)["ok"] is True
    assert sorted(outcomes) == ["booked", "changed"], outcomes
    assert balance == total
    assert credit_agency.credit_limit == total
    assert _entries(credit_agency) == 1
    assert Booking.objects.filter(agency=credit_agency).count() == 1


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_concurrent_limit_changes_serialise_and_chain_the_audit(credit_agency):
    admin = _user("chain-admin@credit.test", staff=True)
    _set_limit(credit_agency, Decimal("1000.00"))
    errors = []
    barrier = threading.Barrier(2)

    def change(value):
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            credit_limit_change(credit_agency, actor=admin,
                                 new_limit=Decimal(value),
                                 reason=f"Raise to {value}")
        except Exception as exc:  # noqa: BLE001 - reported by the assertion
            errors.append(f"{type(exc).__name__}:{exc}")
        finally:
            connection.close()

    threads = [threading.Thread(target=change, args=("2000.00",)),
               threading.Thread(target=change, args=("3000.00",))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    credit_agency.refresh_from_db()
    rows = list(CreditLimitChange.objects.order_by("created_at", "id"))
    assert len(rows) == 2
    assert rows[0].from_limit == Decimal("1000.00")
    assert rows[1].from_limit == rows[0].to_limit
    assert credit_agency.credit_limit == rows[1].to_limit
    assert {row.to_limit for row in rows} == {Decimal("2000.00"), Decimal("3000.00")}


def test_a_limit_cannot_be_reduced_below_outstanding_credit(
        credit_agency, customer, inventory, stay_dates, finance):
    check_in, check_out = stay_dates
    total = _total(inventory, check_in, check_out)
    _set_limit(credit_agency, total * 2)
    _book(credit_agency, inventory, customer, check_in, check_out)

    with pytest.raises(StateConflict) as caught:
        credit_limit_change(credit_agency, actor=finance,
                             new_limit=total - Decimal("100.00"),
                             reason="Reduce")
    assert caught.value.code == "CREDIT_LIMIT_BELOW_OUTSTANDING"
    credit_agency.refresh_from_db()
    assert credit_agency.credit_limit == total * 2
    assert ledger_balance(credit_agency) == total
    assert CreditLimitChange.objects.count() == 0


# ---------------------------------------------------------------------------
# Authorization of the direct service entry points (audit P0-4)
# ---------------------------------------------------------------------------
def test_manual_entries_hold_and_reversal_require_a_platform_administrator(
        credit_agency, owner, customer, agent_member, membership, finance):
    membership(agent_member, "AGENCY_AGENT")
    with pytest.raises(AccessDenied):
        manual_adjustment(credit_agency, actor=None, direction="DEBIT",
                           amount=Decimal("10.00"), reason="Fee", reference="AUTH-0")
    with pytest.raises(AccessDenied):
        manual_adjustment(credit_agency, actor=customer, direction="DEBIT",
                           amount=Decimal("10.00"), reason="Fee", reference="AUTH-1")
    with pytest.raises(AccessDenied):
        manual_adjustment(credit_agency, actor=owner, direction="DEBIT",
                           amount=Decimal("10.00"), reason="Fee", reference="AUTH-2")
    with pytest.raises(AccessDenied):
        manual_adjustment(credit_agency, actor=agent_member, direction="DEBIT",
                           amount=Decimal("10.00"), reason="Fee", reference="AUTH-3")
    with pytest.raises(AccessDenied):
        hold_credit(credit_agency, actor=customer, reason="Not allowed")
    with pytest.raises(AccessDenied):
        release_credit_hold(credit_agency, actor=customer, reason="Not allowed")
    assert _entries(credit_agency) == 0
    assert not has_active_hold(credit_agency)

    _set_limit(credit_agency, 50000)
    charge = manual_adjustment(credit_agency, actor=finance, direction="DEBIT",
                                amount=Decimal("100.00"), reason="Fee",
                                reference="AUTH-4")
    assert ledger_balance(credit_agency) == Decimal("100.00")
    with pytest.raises(AccessDenied):
        reverse_entry(charge, actor=customer, reason="Not allowed")
    with pytest.raises(AccessDenied):
        reverse_entry(charge, actor=owner, reason="Not allowed")
    assert CreditLedgerEntry.objects.filter(reverses=charge).count() == 0


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_only_one_concurrent_reversal_posts(credit_agency, finance):
    _set_limit(credit_agency, 20000)
    charge = post_entry(
        agency=credit_agency, entry_kind="MANUAL_ADJUSTMENT", direction="DEBIT",
        amount=Decimal("500.00"), reference="ADJ-RACE", reason="Fee",
        actor=finance,
    )
    outcomes = []
    barrier = threading.Barrier(2)

    def attempt():
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            reverse_entry(charge, actor=finance, reason="Duplicate work")
            outcomes.append("posted")
        except StateConflict:
            outcomes.append("refused")
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(outcomes) == ["posted", "refused"]
    assert CreditLedgerEntry.objects.filter(reverses=charge).count() == 1
    assert ledger_balance(credit_agency) == ZERO
    assert reconcile(credit_agency)["ok"] is True


def test_reconcile_holds_after_every_supported_operation(
        credit_agency, customer, inventory, stay_dates, finance):
    check_in, check_out = stay_dates
    total = _total(inventory, check_in, check_out)
    _set_limit(credit_agency, total * 2)

    manual_adjustment(credit_agency, actor=finance, direction="DEBIT",
                       amount=Decimal("300.00"), reason="Fee", reference="OPS-1")
    assert reconcile(credit_agency)["ok"] is True
    manual_adjustment(credit_agency, actor=finance, direction="CREDIT",
                       amount=Decimal("300.00"), reason="Repayment",
                       reference="OPS-2")
    assert reconcile(credit_agency)["ok"] is True

    booking = _book(credit_agency, inventory, customer, check_in, check_out)
    assert reconcile(credit_agency)["ok"] is True
    authorised = CreditLedgerEntry.objects.get(
        reference=f"BOOKING-{booking.reference}")
    reverse_entry(authorised, actor=finance, reason="Corrected")
    assert reconcile(credit_agency)["ok"] is True
    assert ledger_balance(credit_agency) == ZERO

    hold_credit(credit_agency, actor=finance, reason="Overdue")
    assert reconcile(credit_agency)["ok"] is True
    release_credit_hold(credit_agency, actor=finance, reason="Settled")
    assert reconcile(credit_agency)["ok"] is True
