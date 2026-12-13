"""Agency onboarding, KYC review and agency credit ledger services (WP-05.3).

Every money-moving or state-changing function is one transaction that takes
the agency row lock (``SELECT ... FOR UPDATE``) before reading or writing
anything belonging to that agency, so concurrent bookings cannot both pass
a credit check. Ledger entries are append-only: a correction is a reversal
entry, never an update.

Cross-agency isolation is enforced at the boundary of every public entry
point: services take the agency resolved from the caller's membership and
refuse any other agency id. Views and admins go through the same services.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Case, F, Sum, Value, When
from django.db.models import DecimalField
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.exceptions import AtlasError
from apps.core.files import store_document, validate_document_upload
from apps.core.services import record_audit

from .kyc import (
    CLOSED_STATES,
    INVITABLE_ROLES,
    CreditLedgerEntry,
    CreditLedgerEntryKind,
    CreditLimitChange,
    KycDocument,
    KycReviewAction,
    KycSubmission,
    KycSubmissionStatus,
    RetentionPolicy,
)
from .models import Agency, AgencyMembership

ZERO = Decimal("0.00")
MONEY_PLACES = "0.01"


def _lock_agency(agency_id) -> None:
    """Take the agency row lock. Every credit writer takes this first, so
    concurrent writers for one agency serialize here.

    ``select_for_update()`` is the portable form: MySQL issues
    ``SELECT ... FOR UPDATE``; SQLite ignores the clause, where the enclosing
    ``transaction.atomic()`` already serialises writers.
    """
    list(
        Agency.objects.select_for_update()
        .filter(pk=agency_id)
        .values_list("pk", flat=True)
    )

OPEN_KYC_STATUSES = (
    KycSubmissionStatus.SUBMITTED,
    KycSubmissionStatus.UNDER_REVIEW,
    KycSubmissionStatus.RESUBMITTED,
)


class AtlasServiceError(AtlasError):
    """Base for agency onboarding and credit domain errors."""

    status_code = 400


class AccessDenied(AtlasServiceError):
    status_code = 403

    def __init__(self, message: str = "Not permitted for this agency.") -> None:
        super().__init__("ACCESS_DENIED", message)


class NotFound(AtlasServiceError):
    status_code = 404

    def __init__(self, message: str = "Not found.") -> None:
        super().__init__("NOT_FOUND", message)


class StateConflict(AtlasServiceError):
    status_code = 409

    def __init__(self, code: str = "STATE_CONFLICT",
                 message: str = "The request conflicts with the current state.") -> None:
        super().__init__(code, message)


class AgencyNotApproved(AtlasServiceError):
    status_code = 409

    def __init__(self, message: str = "The agency is not approved.") -> None:
        super().__init__("AGENCY_NOT_APPROVED", message)


class CreditLimitExceeded(AtlasServiceError):
    status_code = 409

    def __init__(self, message: str = "The agency credit limit would be exceeded.") -> None:
        super().__init__("CREDIT_LIMIT_EXCEEDED", message)


class CreditOnHold(AtlasServiceError):
    status_code = 409

    def __init__(self, message: str = "The agency credit is on hold.") -> None:
        super().__init__("CREDIT_ON_HOLD", message)


class CreditOverRelease(AtlasServiceError):
    status_code = 409

    def __init__(self, message: str = "Credit exceeds the outstanding balance.") -> None:
        super().__init__("CREDIT_EXCEEDS_OUTSTANDING", message)


class InvitationError(AtlasServiceError):
    status_code = 400

    def __init__(self, message: str = "The invitation is not usable.") -> None:
        super().__init__("INVITATION_INVALID", message)


# ---------------------------------------------------------------------------
# Agency resolution and permission helpers
# ---------------------------------------------------------------------------
def agency_for_member(user, membership: AgencyMembership | None = None) -> Agency:
    """Return the agency the caller acts for, resolved from the membership.

    An explicit agency id is never accepted from the caller: scoping comes
    from the authenticated membership. This is the single entry point every
    service uses, so a view or admin cannot pass an arbitrary agency.
    """
    membership = membership or (
        user.agency_memberships.filter(is_active=True).select_related("agency").first()
    )
    if membership is None:
        raise AccessDenied(_("Your account is not linked to an agency."))
    if not membership.is_active:
        raise AccessDenied(_("Your membership is inactive."))
    return membership.agency


def require_financial_access(user, membership: AgencyMembership) -> None:
    """OWNER, MANAGER and FINANCE roles may see and change credit."""
    if membership.role in {"AGENCY_OWNER", "AGENCY_MANAGER", "AGENCY_FINANCE"}:
        return
    if user.has_perm("agencies.view_agency"):
        return
    raise AccessDenied(_("You do not have permission to view agency finances."))


CREDIT_APPROVE_PERMISSION = "agencies.approve_credit_limit"
CREDIT_ADJUST_PERMISSION = "agencies.adjust_agency_credit"


def is_credit_approver(user) -> bool:
    """A platform finance/security administrator approves limit changes.

    Staff act by authorisation and an explicit permission covers a
    designated non-staff administrator. An agency membership never grants
    this: the approved policy is platform-admin-controlled (A-5), so an
    owner requests a change and an administrator approves it.
    """
    return bool(
        user is not None
        and getattr(user, "is_authenticated", False)
        and (user.is_staff or user.has_perm(CREDIT_APPROVE_PERMISSION))
    )


def require_credit_approver(user) -> None:
    if not is_credit_approver(user):
        raise AccessDenied(
            _("Only a platform credit administrator may approve a credit limit change."))


def require_credit_adjuster(user) -> None:
    """Manual entries, holds and reversals are platform finance operations."""
    if user is None or not getattr(user, "is_authenticated", False):
        raise AccessDenied(
            _("An authenticated platform finance administrator is required."))
    if user.is_staff or user.has_perm(CREDIT_ADJUST_PERMISSION):
        return
    raise AccessDenied(_("Only a platform finance administrator may move agency credit."))


def require_kyc_reviewer(user) -> None:
    """Only an authorised KYC reviewer or a platform admin may decide.

    Reviewers are specifically authorised (``agencies.review_kyc``) and
    designated administrators; an agency member cannot review a submission,
    not even its own.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        raise AccessDenied(_("A reviewer must be authenticated."))
    if user.is_staff or user.has_perm("agencies.review_kyc"):
        return
    raise AccessDenied(_("Only an authorised KYC reviewer may decide a submission."))


def _membership_for(user, agency: Agency) -> AgencyMembership:
    membership = (user.agency_memberships.filter(agency=agency, is_active=True)
                  .select_related("agency").first())
    if membership is None:
        raise AccessDenied(_("Your account is not linked to this agency."))
    return membership


def _money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal(MONEY_PLACES))


def ledger_balance(agency: Agency) -> Decimal:
    """Outstanding credit the agency owes = sum of signed ledger entries.

    The ledger records debt, not headroom: a DEBIT (booking authorisation,
    manual charge) raises the outstanding balance and a CREDIT (release,
    refund, repayment, credit adjustment) lowers it. ``available_credit``
    subtracts this balance from the approved limit, so the two always
    agree. ``signed_amount`` is a Python property, so the sign is
    expressed in SQL.
    """
    total = CreditLedgerEntry.objects.filter(agency=agency).aggregate(
        total=Coalesce(
            Sum(
                Case(
                    When(direction="DEBIT", then=F("amount")),
                    default=Value(0),
                    output_field=DecimalField(max_digits=14, decimal_places=2),
                )
            )
            - Sum(
                Case(
                    When(direction="CREDIT", then=F("amount")),
                    default=Value(0),
                    output_field=DecimalField(max_digits=14, decimal_places=2),
                )
            ),
            ZERO,
        ),
    )["total"]
    return _money(total)


def available_credit(agency: Agency) -> Decimal:
    """Available credit = approved limit - outstanding, never below zero."""
    return max(_money(agency.credit_limit) - ledger_balance(agency), ZERO)


def is_prepaid(agency: Agency) -> bool:
    """A zero limit with no ledger history never draws on agency credit.

    This is the same rule ``Agency.can_book`` already applies: such an
    agency pays per booking and no credit entry is written for it.
    """
    return (
        _money(agency.credit_limit) == ZERO
        and _money(agency.credit_used) == ZERO
        and not CreditLedgerEntry.objects.filter(agency=agency).exists()
    )


def has_active_hold(agency: Agency) -> bool:
    from .kyc import CreditOverdueHold

    return CreditOverdueHold.objects.filter(agency=agency, is_active=True).exists()


def _validate_credit(agency: Agency, amount: Decimal) -> None:
    """Raise before any hold or booking when credit is insufficient.

    The caller must already hold the agency row lock, so the numbers it
    reads cannot change before its own entry is posted.
    """
    if has_active_hold(agency):
        raise CreditOnHold(_("This agency's credit is on hold."))
    available = available_credit(agency)
    if available < amount:
        raise CreditLimitExceeded(
            _("Credit limit exceeded: approved %(limit)s, outstanding "
              "%(outstanding)s, requested %(requested)s, available %(available)s.")
            % {"limit": _money(agency.credit_limit),
               "outstanding": ledger_balance(agency),
               "requested": _money(amount),
               "available": available})


def _assert_same_transaction(existing: CreditLedgerEntry, *, agency, entry_kind,
                             direction, amount, reference, booking, reverses) -> None:
    """A retried idempotency key must describe the same transaction.

    Returning the first entry for a *different* transaction would silently
    drop money, so a mismatched reuse is refused instead.
    """
    same = (
        existing.agency_id == getattr(agency, "id", None)
        and existing.entry_kind == entry_kind
        and existing.direction == direction
        and _money(existing.amount) == _money(amount)
        and existing.reference == reference
        and existing.booking_id == (booking.pk if booking is not None else None)
        and existing.reverses_id == (reverses.pk if reverses is not None else None)
    )
    if not same:
        raise StateConflict(
            "IDEMPOTENCY_KEY_REUSED",
            _("This idempotency key was already used for a different ledger entry."))


def post_entry(*, agency: Agency, entry_kind: str, direction: str, amount,
               reference: str, reason: str = "", booking=None, actor=None,
               idempotency_key: str | None = None, reference_note: str = "",
               reverses=None) -> CreditLedgerEntry:
    """Append one immutable ledger entry, enforcing the approved policy.

    Accounting semantics (A-5 option B): the ledger records what the agency
    owes. A DEBIT raises the outstanding balance (booking authorisation,
    manual charge); a CREDIT lowers it (release, refund, repayment, credit
    adjustment). Available credit is the approved limit minus outstanding,
    and it is never negative.

    The policy is checked at this boundary, inside the same transaction as
    the insert and after taking the agency row lock:

    * a booking authorisation or a manual charge (a new DEBIT) is refused
      while an overdue hold is active, and refuses to take outstanding
      past the approved limit;
    * a release, refund or repayment (a CREDIT) is refused when it would
      make outstanding negative — an agency cannot be credited more than
      it owes;
    * a compensating entry (``reverses``) is allowed even while a hold is
      active, because it only undoes an earlier entry and cannot create
      new exposure; one entry is compensated at most once and a reversal
      of a reversal is refused.

    Idempotent on ``idempotency_key``: the same key returns the original
    entry; the same key with different data is refused, never silently
    accepted.
    """
    amount = _money(amount)
    if amount <= 0:
        raise ValidationError(_("A ledger entry amount must be positive."))
    if direction not in {"CREDIT", "DEBIT"}:
        raise ValidationError(_("Unknown ledger direction."))
    if entry_kind not in CreditLedgerEntryKind.values:
        raise ValidationError(_("Unknown ledger entry kind."))
    # Each kind has one meaning: a booking draw is a debit and a release
    # is a credit, so a mixed-up call is refused instead of posting a
    # number with the wrong sign.
    if entry_kind == "BOOKING_AUTHORISED" and direction != "DEBIT":
        raise ValidationError(_("A booking authorisation must be a DEBIT entry."))
    if entry_kind == "BOOKING_RELEASED" and direction != "CREDIT":
        raise ValidationError(_("A booking release must be a CREDIT entry."))
    if entry_kind == "REVERSAL" and reverses is None:
        raise ValidationError(_("A reversal entry must name the entry it reverses."))
    if reverses is not None and reverses.agency_id != agency.id:
        raise AccessDenied(_("A reversal cannot cross agency boundaries."))
    if reverses is not None and reverses.direction == direction:
        raise ValidationError(_("A compensating entry must have the opposite direction."))

    with transaction.atomic():
        _lock_agency(agency.id)
        # Reload the agency inside this transaction: the policy check, the
        # running balance and the posted row must use committed values,
        # never an instance the caller loaded before taking the lock.
        agency = Agency.objects.select_for_update().get(pk=agency.pk)
        # The compensation check comes before the idempotency return: an
        # entry is compensated at most once, including when two calls race
        # with the same reversal key. Both callers hold this agency lock,
        # so the second one sees the committed reversal and is refused.
        if reverses is not None:
            if reverses.entry_kind == "REVERSAL":
                raise ValidationError(
                    _("A reversal of a reversal is not accepted; reverse the "
                      "original entry instead."))
            if CreditLedgerEntry.objects.filter(reverses=reverses).exists():
                raise StateConflict(
                    "LEDGER_ALREADY_COMPENSATED",
                    _("This ledger entry already has a compensating entry."))
        if idempotency_key:
            existing = CreditLedgerEntry.objects.filter(
                idempotency_key=idempotency_key).first()
            if existing is not None:
                _assert_same_transaction(
                    existing, agency=agency, entry_kind=entry_kind,
                    direction=direction, amount=amount, reference=reference,
                    booking=booking, reverses=reverses,
                )
                return existing
        if CreditLedgerEntry.objects.filter(reference=reference).exists():
            raise StateConflict(
                "LEDGER_REFERENCE_REUSED",
                _("This ledger reference was already used for another entry."))

        outstanding = ledger_balance(agency)
        signed = amount if direction == "DEBIT" else -amount
        balance_after = _money(outstanding + signed)
        if balance_after < ZERO:
            raise CreditOverRelease(
                _("This credit exceeds the outstanding balance: outstanding "
                  "%(outstanding)s, credit %(amount)s.")
                % {"outstanding": outstanding, "amount": amount})
        if direction == "DEBIT" and entry_kind != "REVERSAL":
            # New exposure: an active overdue hold blocks it and the
            # approved limit cannot be breached. A reversal only restores
            # credit that an earlier CREDIT entry removed, so it is exempt.
            if has_active_hold(agency):
                raise CreditOnHold(_("This agency's credit is on hold."))
            limit = _money(agency.credit_limit)
            if balance_after > limit:
                raise CreditLimitExceeded(
                    _("Credit limit exceeded: approved %(limit)s, outstanding "
                      "%(outstanding)s, requested %(requested)s, available "
                      "%(available)s.")
                    % {"limit": limit, "outstanding": outstanding,
                       "requested": amount,
                       "available": _money(limit - outstanding)})
        return CreditLedgerEntry.objects.create(
            agency=agency, entry_kind=entry_kind, direction=direction, amount=amount,
            currency=agency.currency or "BDT", booking=booking, reference=reference,
            idempotency_key=idempotency_key,
            balance_after=balance_after, actor=actor, reason=reason,
            reference_note=reference_note, reverses=reverses, created_by=actor,
        )


def lock_agency_credit(agency: Agency) -> None:
    """Take the agency row lock before a booking row is inserted.

    Inserting the booking takes a shared lock on its agency (the foreign
    key); upgrading that to the credit lock afterwards deadlocks two
    concurrent bookings. This takes the exclusive lock first, in the same
    transaction, so the later insert does not upgrade anything.
    """
    _lock_agency(agency.id)


def authorise_booking_credit(booking, *, actor=None) -> CreditLedgerEntry | None:
    """Debit the ledger for a booking, refusing when credit is insufficient.

    Called while creating an agency booking, under the agency row lock and
    before the inventory hold is taken/consumed, so a concurrency race
    cannot spend an agency's credit twice. Returns ``None`` for a
    customer-paid booking (no agency) or a prepaid agency, which never
    draws on an approved limit.
    """
    if booking.agency_id is None:
        return None
    amount = _money(booking.total_amount)
    reference = f"BOOKING-{booking.reference}"
    with transaction.atomic():
        _lock_agency(booking.agency_id)
        # Reload after the lock: the prepaid decision and the limit check
        # use the committed row, so a stale in-memory Agency cannot bypass
        # a newly approved (lower) limit or skip the credit authorisation.
        agency = Agency.objects.select_for_update().get(pk=booking.agency_id)
        if amount <= 0 or is_prepaid(agency):
            return None
        existing = CreditLedgerEntry.objects.filter(reference=reference).first()
        if existing is not None:
            if _money(existing.amount) != amount:
                raise StateConflict(
                    "BOOKING_CREDIT_AMOUNT_CHANGED",
                    _("The booking amount changed after its credit was authorised."))
            return existing
        _validate_credit(agency, amount)
        return post_entry(
            agency=agency, entry_kind="BOOKING_AUTHORISED", direction="DEBIT",
            amount=amount, reference=reference,
            reason=f"Credit authorised for booking {booking.reference}",
            booking=booking, actor=actor,
            idempotency_key=f"credit:booking:{booking.pk}:authorised",
        )


def release_booking_credit(booking, *, actor=None,
                           reason: str = "Booking cancelled") -> CreditLedgerEntry | None:
    """Compensating CREDIT when a booking no longer consumes credit.

    One release per booking, for exactly the amount that was authorised:
    a second call returns ``None`` instead of posting again. A booking that
    never drew agency credit (customer-paid or prepaid) has nothing to
    release and also returns ``None``.
    """
    if booking.agency_id is None:
        return None
    with transaction.atomic():
        _lock_agency(booking.agency_id)
        entry = CreditLedgerEntry.objects.filter(
            reference=f"BOOKING-{booking.reference}").first()
        if entry is None:
            return None
        if CreditLedgerEntry.objects.filter(reverses=entry).exists():
            return None
        return post_entry(
            agency=booking.agency, entry_kind="BOOKING_RELEASED", direction="CREDIT",
            amount=entry.amount, reference=f"RELEASE-{booking.reference}",
            reason=reason, booking=booking, actor=actor,
            idempotency_key=f"credit:booking:{booking.pk}:released",
            reverses=entry,
        )


def reverse_entry(entry: CreditLedgerEntry, *, actor, reason: str) -> CreditLedgerEntry:
    """Reverse a ledger entry by posting a new, opposite entry.

    The original row is never edited or deleted. The reversal carries the
    opposite sign, the same amount and the original as its ``reverses``
    anchor, with its own idempotency key. One entry is compensated once,
    and a reversal is not itself reversible (reverse the original).
    """
    require_credit_adjuster(actor)
    if not reason or not reason.strip():
        raise ValidationError(_("A reversal requires a reason."))
    if entry.entry_kind == "REVERSAL":
        raise ValidationError(_("A reversal of a reversal is not accepted by this helper; "
                               "reverse the original instead."))
    if CreditLedgerEntry.objects.filter(reverses=entry).exists():
        raise StateConflict("LEDGER_ALREADY_COMPENSATED",
                            _("This ledger entry already has a compensating entry."))
    opposite = "CREDIT" if entry.direction == "DEBIT" else "DEBIT"
    return post_entry(
        agency=entry.agency, entry_kind="REVERSAL", direction=opposite,
        amount=entry.amount, reference=f"REVERSAL-{entry.reference}",
        reason=reason, booking=entry.booking, actor=actor,
        idempotency_key=f"credit:reversal:{entry.pk}",
        reverses=entry,
    )


def manual_adjustment(agency: Agency, *, actor, direction: str, amount,
                      reason: str, reference: str) -> CreditLedgerEntry:
    """Platform finance adjustment, audited with actor, time and reason.

    The permission is enforced here, at the service boundary, not only in a
    view or the admin: a direct caller cannot post a manual DEBIT/CREDIT.
    The entry is still subject to every ``post_entry`` rule (limit, hold,
    over-release, idempotency and ledger immutability).
    """
    require_credit_adjuster(actor)
    if not reason or not reason.strip():
        raise ValidationError(_("A credit adjustment requires a reason."))
    if direction not in {"CREDIT", "DEBIT"}:
        raise ValidationError(_("Unknown adjustment direction."))
    return post_entry(
        agency=agency, entry_kind="MANUAL_ADJUSTMENT", direction=direction,
        amount=amount, reference=reference, reason=reason, actor=actor,
        idempotency_key=f"credit:manual:{reference}",
    )


def credit_limit_change(agency: Agency, *, actor, new_limit, reason: str,
                       approved_by=None) -> "CreditLimitChange":
    """Change an agency's approved credit limit (platform approval only).

    The approved policy is platform-admin-controlled: only an authorised
    finance/security administrator approves and changes a limit. An agency
    owner may request a change but cannot approve it, including their own
    request, so approval must come from an independent administrator.

    ``approved_by`` is never trusted as an object: it is reloaded from the
    database by primary key and independently checked for the approval
    permission. The agency row is locked and then reloaded, so
    ``from_limit``, the limit check and the recorded before/after values
    are the committed ones and a stale concurrent update cannot write a
    wrong audit row.

    A limit may not be reduced below the agency's outstanding credit:
    that would silently leave outstanding above the approved limit, so it
    is refused until the debt is settled.
    """
    from django.contrib.auth import get_user_model

    from .kyc import CreditLimitChange

    User = get_user_model()
    if not actor or not getattr(actor, "is_authenticated", False):
        raise AccessDenied(_("A credit limit change requires an authorised actor."))
    if not reason or not reason.strip():
        raise ValidationError(_("A credit limit change requires a reason."))
    new_limit = _money(new_limit)
    if new_limit < 0:
        raise ValidationError(_("A credit limit cannot be negative."))

    # An owner may request, but never approve: the approval must come from
    # an independent platform administrator.
    is_owner = actor.agency_memberships.filter(
        agency=agency, role="AGENCY_OWNER", is_active=True).exists()
    if approved_by is not None:
        approver = User.objects.filter(pk=getattr(approved_by, "pk", None)).first()
        if approver is None:
            raise AccessDenied(_("The approving administrator does not exist."))
        require_credit_approver(approver)
        if is_owner and approver.pk == actor.pk:
            raise AccessDenied(
                _("An agency owner cannot approve their own credit limit change."))
    else:
        if is_owner:
            raise AccessDenied(
                _("An agency owner must name an independent platform "
                  "administrator to approve a credit limit change."))
        require_credit_approver(actor)
        approver = actor

    with transaction.atomic():
        _lock_agency(agency.id)
        agency = Agency.objects.select_for_update().get(pk=agency.pk)
        before = _money(agency.credit_limit)
        if before == new_limit:
            raise ValidationError(_("The credit limit is already this value."))
        outstanding = ledger_balance(agency)
        if new_limit < outstanding:
            raise StateConflict(
                "CREDIT_LIMIT_BELOW_OUTSTANDING",
                _("The approved limit cannot be reduced below the outstanding "
                  "credit: outstanding %(outstanding)s, requested %(limit)s.")
                % {"outstanding": outstanding, "limit": new_limit})
        record = CreditLimitChange.objects.create(
            agency=agency, from_limit=before, to_limit=new_limit, reason=reason,
            requested_by=actor, approved_by=approver,
            approved_at=timezone.now(),
        )
        agency.credit_limit = new_limit
        agency.save(update_fields=["credit_limit", "updated_at"])
        record_audit(actor=actor, action="CREDIT_LIMIT_CHANGED", entity=agency,
                     summary=(f"Credit limit for {agency.code} changed from "
                              f"{before} to {new_limit} (approved by {approver.email})"),
                     before={"credit_limit": str(before)},
                     after={"credit_limit": str(new_limit), "reason": reason[:255],
                            "requested_by": actor.email,
                            "approved_by": approver.email})
    return record


def hold_credit(agency: Agency, *, actor, reason: str) -> None:
    from .kyc import CreditOverdueHold

    require_credit_adjuster(actor)
    if not reason or not reason.strip():
        raise ValidationError(_("A credit hold requires a reason."))
    with transaction.atomic():
        _lock_agency(agency.id)
        if CreditOverdueHold.objects.filter(agency=agency, is_active=True).exists():
            raise StateConflict("CREDIT_HOLD_EXISTS",
                                _("This agency already has an active credit hold."))
        CreditOverdueHold.objects.create(agency=agency, reason=reason[:255], created_by=actor)


def release_credit_hold(agency: Agency, *, actor, reason: str) -> None:
    from .kyc import CreditOverdueHold

    require_credit_adjuster(actor)
    if not reason or not reason.strip():
        raise ValidationError(_("Releasing a credit hold requires a reason."))
    with transaction.atomic():
        _lock_agency(agency.id)
        hold = CreditOverdueHold.objects.filter(agency=agency, is_active=True).first()
        if hold is None:
            raise StateConflict("NO_CREDIT_HOLD", _("This agency has no active credit hold."))
        hold.is_active = False
        hold.released_at = timezone.now()
        hold.released_by = actor
        hold.save(update_fields=["is_active", "released_at", "released_by", "updated_at"])
        record_audit(actor=actor, action="CREDIT_HOLD_RELEASED", entity=hold,
                     summary=f"Credit hold for {agency.code} released",
                     after={"reason": reason[:255]})


# ---------------------------------------------------------------------------
# Reconciliation
# ---------------------------------------------------------------------------
def reconcile(agency: Agency) -> dict:
    """Verify cached balances against the true running sum (real query).

    Recomputes the running sum from the entries in order and compares it
    with the last cached ``balance_after``. A mismatch means an entry was
    edited or deleted and the ledger must not be trusted.
    """
    entries = list(
        CreditLedgerEntry.objects.filter(agency=agency)
        .order_by("created_at", "id")
        .values_list("id", "direction", "amount", "balance_after")
    )
    running = ZERO
    cached = ZERO
    for _entry_id, direction, amount, balance_after in entries:
        # Outstanding credit: DEBIT raises it, CREDIT lowers it.
        running += amount if direction == "DEBIT" else -amount
        cached = balance_after
    if entries and cached != running:
        return {"agency": agency.code, "ok": False, "reason": "balance_after_mismatch",
                "computed": str(running), "cached": str(cached), "entries": len(entries)}
    return {"agency": agency.code, "ok": True, "computed": str(running),
            "entries": len(entries)}


def ledger_statement(agency: Agency) -> dict:
    """Statement: limit, derived outstanding, headroom and reconciliation.

    ``outstanding`` and ``total`` are the same balance (the ledger sums to
    what the agency owes); they are kept as separate keys because the
    portal statement labels them differently.
    """
    balance = ledger_balance(agency)
    return {
        "agency": agency.code,
        "limit": _money(agency.credit_limit),
        "outstanding": balance,
        "available": available_credit(agency),
        "entries": CreditLedgerEntry.objects.filter(agency=agency).count(),
        "total": balance,
        "reconciled": reconcile(agency)["ok"],
    }


# ---------------------------------------------------------------------------
# Onboarding: agency self-registration
# ---------------------------------------------------------------------------
def slugify_safe(value: str) -> str:
    import re

    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return (slug or "agency")[:160]


def _new_agency_code() -> str:
    for _ in range(10):
        code = "AGY-" + secrets.token_hex(2).upper()
        if not Agency.objects.filter(code=code).exists():
            return code
    raise ValidationError(_("Could not allocate an agency code."))


def apply_agency(name: str, *, contact_email: str, contact_name: str,
                 contact_phone: str, owner, billing_mode: str = "RESELLER",
                 country=None, website: str = "", legal_name: str = "",
                 address: str = "", city: str = "", tax_id: str = "",
                 trade_licence: str = "") -> Agency:
    """Create a PENDING agency and its OWNER membership in one transaction.

    Self-registration never creates an ACTIVE agency: the agency cannot book,
    be paid or be reviewed until an admin approves it.
    """
    if not owner or not getattr(owner, "is_authenticated", False):
        raise AccessDenied(_("An authenticated owner is required to apply."))
    slug = slugify_safe(name)
    if Agency.objects.filter(slug=slug).exists():
        raise ValidationError(_("An agency with that name already exists."))
    with transaction.atomic():
        # Portable row lock: real on MySQL, a no-op inside the transaction on
        # SQLite. The uniqueness check and the insert must see one writer.
        list(
            Agency.objects.select_for_update()
            .filter(slug=slug)
            .values_list("pk", flat=True)
        )
        agency = Agency.objects.create(
            name=name, slug=slug, code=_new_agency_code(),
            legal_name=legal_name, status="PENDING", billing_mode=billing_mode,
            contact_name=contact_name, contact_email=contact_email,
            contact_phone=contact_phone, address=address, city=city,
            country=country, website=website, tax_id=tax_id,
            trade_licence=trade_licence, owner=owner,
        )
        AgencyMembership.objects.create(
            agency=agency, user=owner, role="AGENCY_OWNER",
            can_view_financials=True,
        )
        record_audit(actor=owner, action="AGENCY_APPLIED", entity=agency,
                     summary=f"Agency application {agency.code} submitted by {owner.email}",
                     after={"status": agency.status, "code": agency.code})
    return agency


# ---------------------------------------------------------------------------
# KYC submission (agency side)
# ---------------------------------------------------------------------------
def submit_kyc(agency: Agency, *, actor, kind: str = "",
               description: str = "", documents: list[dict] | None = None) -> KycSubmission:
    """Submit (or resubmit) the agency's KYC bundle.

    ``documents`` is a list of ``{"kind", "uploaded_file"}`` dicts. Files are
    validated and stored outside the web root; the original name and a
    SHA-256 of the bytes are recorded so a reviewer can tell what was
    reviewed from what is on disk.

    An open submission blocks a second one. After a rejection or withdrawal
    the agency may submit again, which is how a correction enters review;
    the earlier row and its documents stay for audit.
    """
    # An agency applies (PENDING) and uploads its KYC without waiting for
    # an admin edit; an already active agency submits again only when it
    # is asked for more information. A suspended/closed agency cannot.
    if agency.status not in {"PENDING", "ACTIVE"}:
        raise AgencyNotApproved(_("This agency cannot submit KYC documents."))
    _membership_for(actor, agency)
    if not documents:
        raise ValidationError(_("A KYC submission must include at least one document."))
    if not any(item.get("uploaded_file") for item in documents):
        raise ValidationError(_("A KYC submission must include at least one document."))

    # ``deletion_enabled`` is a Python property, not a column: the same
    # condition is expressed with the two columns it reads. Deletion itself
    # stays disabled until the owner approves a period (A-4).
    policy = RetentionPolicy.objects.filter(
        is_active=True, retention_days__gt=0).order_by("-created_at").first()

    with transaction.atomic():
        if KycSubmission.objects.filter(agency=agency,
                                        status__in=[s.value for s in OPEN_KYC_STATUSES]
                                        ).exists():
            raise StateConflict("KYC_ALREADY_OPEN",
                                _("This agency already has a KYC submission under review."))
        previous = (KycSubmission.objects.filter(agency=agency, status__in=CLOSED_STATES)
                    .order_by("-created_at").first())
        submission = KycSubmission.objects.create(
            agency=agency, submitted_by=actor, applicant_name=actor.get_full_name(),
            applicant_email=actor.email, previous=previous,
            retention_policy=policy, retention_applies_to=bool(policy),
        )
        for item in documents:
            uploaded = item.get("uploaded_file")
            if uploaded is None:
                continue
            _attach_document(submission, uploaded, actor=actor, kind=item.get("kind", ""))
        submission.status = KycSubmissionStatus.SUBMITTED
        submission.save(update_fields=["status", "updated_at"])
        record_audit(actor=actor, action="KYC_SUBMITTED", entity=submission,
                     summary=f"KYC {submission.request_reference} submitted for {agency.code}",
                     after={"documents": submission.documents.count(),
                            "retention_policy": policy.name if policy else None})
    return submission


def _attach_document(submission: KycSubmission, uploaded, *, actor, kind: str) -> KycDocument:
    """Validate and store one document outside the web root (WP-05.1)."""
    detected = validate_document_upload(uploaded)
    digest = _sha256_file(uploaded)
    if KycDocument.objects.filter(sha256=digest).exclude(
            submission_id=submission.pk).exists():
        raise ValidationError(_("These exact bytes were already submitted for KYC."))
    storage_name = store_document(uploaded, prefix="kyc")
    document = KycDocument.objects.create(
        submission=submission, kind=kind or "DOCUMENT",
        original_filename=(getattr(uploaded, "name", "") or "")[:255],
        storage_name=storage_name, detected_kind=detected,
        byte_size=getattr(uploaded, "size", 0) or 0, sha256=digest,
        uploaded_by=actor,
    )
    record_audit(actor=actor, action="KYC_DOCUMENT_ATTACHED", entity=document,
                 summary=f"Document {document.pk} attached to {submission.request_reference}",
                 after={"storage_name": storage_name, "kind": detected,
                        "sha256": digest[:16] + "..."})
    return document


def require_document_access(document: KycDocument, user) -> None:
    """Only the owning agency's members and KYC reviewers may open a file.

    A member of another agency gets the same 404 as a missing document, so
    this path never reveals that a foreign submission exists.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        raise AccessDenied(_("Sign in to open a KYC document."))
    if user.is_staff or user.has_perm("agencies.view_kyc_documents"):
        return
    membership = (user.agency_memberships
                  .filter(agency_id=document.submission.agency_id, is_active=True)
                  .first())
    if membership is None:
        raise NotFound(_("Document not found."))


def document_access_link(document: KycDocument, *, actor, seconds: int = 300) -> str:
    """Signed, short-lived link to one private KYC document (no public URL)."""
    from apps.core.files import issue_access_token

    require_document_access(document, actor)
    return issue_access_token(str(document.pk), seconds=seconds)


def resolve_document_token(token: str, *, actor, max_age: int = 300) -> KycDocument:
    """Resolve a signed document link and enforce the same access check."""
    from apps.core.files import DocumentAccessError, verify_access_token

    try:
        key = verify_access_token(token, max_age=max_age)
    except DocumentAccessError as exc:
        raise NotFound(str(exc)) from exc
    document = (KycDocument.objects.select_related("submission")
                .filter(pk=key).first())
    if document is None:
        raise NotFound(_("Document not found."))
    require_document_access(document, actor)
    return document


def _sha256_file(uploaded) -> str:
    uploaded.seek(0)
    digest = hashlib.sha256()
    while True:
        chunk = uploaded.read(1024 * 1024)
        if not chunk:
            break
        digest.update(chunk)
    uploaded.seek(0)
    return digest.hexdigest()


def withdraw_submission(submission: KycSubmission, *, actor, reason: str) -> KycSubmission:
    """Withdraw an open submission; the row and its documents stay for audit."""
    _membership_for(actor, submission.agency)
    if not reason or not reason.strip():
        raise ValidationError(_("A withdrawal needs a reason (audit record)."),
                              code="reason_required")
    with transaction.atomic():
        submission = _lock_submission(submission.pk)
        if submission.status not in (KycSubmissionStatus.SUBMITTED,
                                    KycSubmissionStatus.UNDER_REVIEW,
                                    KycSubmissionStatus.RESUBMITTED):
            raise StateConflict("KYC_NOT_ACTIONABLE",
                                _("Only a submission under review can be withdrawn."))
        previous_status = submission.status
        submission.status = KycSubmissionStatus.WITHDRAWN
        submission.decision_reason = reason
        submission.decided_at = timezone.now()
        submission.save(update_fields=["status", "decision_reason", "decided_at",
                                       "updated_at"])
        record_audit(actor=actor, action="KYC_WITHDRAWN", entity=submission,
                     summary=f"KYC {submission.request_reference} withdrawn",
                     before={"status": str(previous_status)},
                     after={"status": str(KycSubmissionStatus.WITHDRAWN), "reason": reason})


def _lock_submission(pk) -> KycSubmission:
    return KycSubmission.objects.select_for_update().get(pk=pk)


# ---------------------------------------------------------------------------
# Review (staff / authorised reviewer)
# ---------------------------------------------------------------------------
def set_submission_under_review(submission: KycSubmission, *, actor) -> KycSubmission:
    """Move a submitted submission into the review queue."""
    with transaction.atomic():
        submission = _lock_submission(submission.pk)
        if submission.status != KycSubmissionStatus.SUBMITTED:
            raise StateConflict("KYC_NOT_ACTIONABLE",
                                _("Only a submitted submission can move to review."))
        submission.status = KycSubmissionStatus.UNDER_REVIEW
        submission.save(update_fields=["status", "updated_at"])
        record_audit(actor=actor, action="KYC_UNDER_REVIEW", entity=submission,
                     summary=f"KYC {submission.request_reference} moved to review",
                     after={"status": str(KycSubmissionStatus.UNDER_REVIEW)})
    return submission


def review_kyc(submission: KycSubmission, *, actor, decision: str, reason: str,
               notes: str = "") -> KycSubmission:
    """Approve, reject or ask for more information.

    The decision is an append-only review action carrying the submission's
    version as the optimistic lock, so a second reviewer cannot decide the
    same version. Nothing is deleted: a rejected submission and its
    documents stay, and the agency must submit a new one.
    """
    if decision not in {KycReviewAction.APPROVE, KycReviewAction.REJECT,
                        KycReviewAction.REQUEST_MORE_INFO}:
        raise ValidationError(_("Unknown KYC decision."))
    if not reason or not reason.strip():
        raise ValidationError(_("A KYC decision requires a written reason."))
    require_kyc_reviewer(actor)
    with transaction.atomic():
        submission = _lock_submission(submission.pk)
        if submission.status not in (KycSubmissionStatus.SUBMITTED,
                                    KycSubmissionStatus.UNDER_REVIEW,
                                    KycSubmissionStatus.RESUBMITTED):
            raise StateConflict("KYC_NOT_ACTIONABLE",
                                _("Only a submission under review can be decided."))
        previous_status = submission.status
        version = submission.version + 1
        new_status = {
            KycReviewAction.APPROVE: KycSubmissionStatus.APPROVED,
            KycReviewAction.REJECT: KycSubmissionStatus.REJECTED,
            KycReviewAction.REQUEST_MORE_INFO: KycSubmissionStatus.RESUBMITTED,
        }[decision]
        KycReviewAction.objects.create(
            submission=submission, actor=actor, action=decision,
            reason=reason, notes=notes, before_version=submission.version,
            after_version=version,
        )
        submission.status = new_status
        submission.version = version
        submission.decision_reason = reason
        submission.reviewed_by = actor
        submission.reviewed_at = timezone.now()
        submission.decided_at = timezone.now()
        submission.save(update_fields=["status", "version", "decision_reason",
                                       "reviewed_by", "reviewed_at", "decided_at",
                                       "updated_at"])
        if decision == KycReviewAction.APPROVE:
            # Approval is what activates a pending agency; a rejection or a
            # request for more information never does.
            from .models import Agency as AgencyModel

            agency = AgencyModel.objects.select_for_update().get(
                pk=submission.agency_id)
            if agency.status == "PENDING":
                agency.status = "ACTIVE"
                agency.approved_at = timezone.now()
                agency.save(update_fields=["status", "approved_at", "updated_at"])
                record_audit(actor=actor, action="AGENCY_APPROVED", entity=agency,
                             summary=f"Agency {agency.code} activated by KYC approval",
                             after={"status": agency.status,
                                    "submission": submission.request_reference})
        record_audit(actor=actor, action=f"KYC_{decision}", entity=submission,
                     summary=f"KYC {submission.request_reference} {decision.lower()}",
                     before={"status": str(previous_status),
                             "version": version - 1},
                     after={"status": str(new_status), "version": version,
                            "reason": reason[:255]})
    return submission


def review_agency_submission(agency: Agency, *, actor, decision: str, reason: str,
                            submission_id=None, notes: str = "") -> KycSubmission:
    """Review the submission of ``agency``. Used by views/admin: the agency is
    resolved from the membership, never from a query parameter."""
    if submission_id is None:
        raise ValidationError(_("A submission must be named."))
    submission = KycSubmission.objects.get(pk=submission_id)
    if submission.agency_id != agency.id:
        # Deliberate 404: a reviewer must not learn that another agency's
        # submission exists through this path.
        raise NotFound(_("Submission not found."))
    return review_kyc(submission, actor=actor, decision=decision, reason=reason, notes=notes)


# ---------------------------------------------------------------------------
# Invitations
# ---------------------------------------------------------------------------
def create_invitation(agency: Agency, *, actor, email: str, role: str,
                      ttl_seconds: int = 86400 * 7) -> tuple[object, str]:
    """Create a single-use, expiring, hashed invitation.

    Returns the row and the raw token (shown once, never stored). The role
    must be one an inviter may grant; AGENCY_OWNER is not self-inviteable.
    """
    from .kyc import AgencyInvitation, InvitationStatus

    if role not in INVITABLE_ROLES:
        raise InvitationError(_("That role cannot be invited."))
    if ttl_seconds <= 0:
        raise InvitationError(_("An invitation needs a positive lifetime."))
    token = secrets.token_urlsafe(32)
    with transaction.atomic():
        _lock_agency(agency.id)
        if AgencyInvitation.objects.filter(
                agency=agency, email__iexact=email, status=InvitationStatus.PENDING
        ).exists():
            raise InvitationError(_("This email already has a pending invitation."))
        invitation = AgencyInvitation.objects.create(
            agency=agency, email=email, role=role,
            token_hash=AgencyInvitation.hash_token(token),
            token_expires_at=timezone.now() + timedelta(seconds=ttl_seconds),
            invited_by=actor,
        )
        record_audit(actor=actor, action="INVITATION_CREATED", entity=invitation,
                     summary=f"Invite {email} -> {agency.code} ({role})",
                     after={"role": role,
                            "expires_at": invitation.token_expires_at.isoformat()})
    return invitation, token


def accept_invitation(agency: Agency, *, token: str, user,
                     role: str | None = None) -> AgencyMembership:
    """Accept an invitation: single use, hashed, expiring, agency- and role-bound."""
    from .kyc import AgencyInvitation, InvitationStatus

    if not user or not user.is_authenticated:
        raise AccessDenied(_("Sign in to accept an invitation."))
    expired = False
    with transaction.atomic():
        _lock_agency(agency.id)
        invitation = (AgencyInvitation.objects.select_for_update()
                      .filter(agency=agency, token_hash=AgencyInvitation.hash_token(token),
                              status=InvitationStatus.PENDING).first())
        if invitation is None:
            raise InvitationError(_("This invitation is invalid, expired or already used."))
        if timezone.now() > invitation.token_expires_at:
            # The expiry is recorded and committed: the refusal is raised
            # after the transaction, so the status change is not rolled
            # back with it.
            invitation.status = InvitationStatus.EXPIRED
            invitation.save(update_fields=["status", "updated_at"])
            expired = True
        else:
            if user.email.lower() != invitation.email.lower():
                # The email is the binding: an invitation is for its address.
                raise AccessDenied(
                    _("This invitation belongs to another email address."))
            role = role or invitation.role
            if role != invitation.role:
                # The invitation is bound to one role: accepting it must
                # not grant a different (for example financial) role.
                raise InvitationError(_("This invitation is bound to another role."))
            if role not in INVITABLE_ROLES:
                raise InvitationError(_("That role cannot be invited."))
            membership, created = AgencyMembership.objects.get_or_create(
                agency=agency, user=user,
                defaults={"role": role,
                          "can_view_financials": role in {"AGENCY_OWNER",
                                                          "AGENCY_MANAGER",
                                                          "AGENCY_FINANCE"},
                          "invited_by": invitation.invited_by},
            )
            if not created:
                membership.role = role
                membership.is_active = True
                membership.save(update_fields=["role", "is_active", "updated_at"])
            invitation.status = InvitationStatus.ACCEPTED
            invitation.accepted_by = user
            invitation.accepted_at = timezone.now()
            invitation.save(update_fields=["status", "accepted_by", "accepted_at",
                                           "updated_at"])
            record_audit(actor=user, action="INVITATION_ACCEPTED", entity=invitation,
                         summary=f"Invite {invitation.email} accepted in {agency.code}",
                         after={"role": role, "membership_id": str(membership.pk)})
    if expired:
        raise InvitationError(_("This invitation has expired."))
    return membership


def revoke_invitation(agency: Agency, *, invitation_id, actor, reason: str) -> None:
    from .kyc import AgencyInvitation, InvitationStatus

    if not reason or not reason.strip():
        raise InvitationError(_("A revocation needs a reason."))
    with transaction.atomic():
        _lock_agency(agency.id)
        invitation = AgencyInvitation.objects.select_for_update().get(pk=invitation_id)
        if invitation.agency_id != agency.id:
            raise NotFound(_("Invitation not found."))
        if invitation.status != InvitationStatus.PENDING:
            raise InvitationError(_("Only a pending invitation can be revoked."))
        invitation.status = InvitationStatus.REVOKED
        invitation.revoked_at = timezone.now()
        invitation.revoked_by = actor
        invitation.save(update_fields=["status", "revoked_at", "revoked_by", "updated_at"])
        record_audit(actor=actor, action="INVITATION_REVOKED", entity=invitation,
                     summary=f"Invite {invitation.email} revoked",
                     after={"reason": reason[:255]})
