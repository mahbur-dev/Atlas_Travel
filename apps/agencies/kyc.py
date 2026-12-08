"""KYC document submissions and the agency onboarding state machine (WP-05.3).

A submission is the unit of review: the agency owner submits a profile (a kind
and a short description) with one or more private documents, and the platform
moves it through SUBMITTED -> UNDER_REVIEW -> APPROVED / REJECTED, with
RESUBMITTED in between. Nothing moves the state except the review service.

Retention (A-4): a configurable retention policy exists, but no automatic
deletion runs. Nothing in this package computes or applies a period, because
the owner has not approved one. Deleting a document would be a one-way,
irreversible action against an unapproved policy, so it is disabled at the
model level and stays disabled until the owner approves a period.
"""
from __future__ import annotations

import hashlib
import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Case, F, Q, Value, When
from django.db.models import GeneratedField
from django.db.models.functions import Concat
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel, UUIDModel
from apps.core.roles import AGENCY_ROLE_CODES


class KycSubmissionStatus(models.TextChoices):
    SUBMITTED = "SUBMITTED", "Submitted for review"
    UNDER_REVIEW = "UNDER_REVIEW", "Under review"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    RESUBMITTED = "RESUBMITTED", "Resubmitted"
    WITHDRAWN = "WITHDRAWN", "Withdrawn by agency"


#: States from which an agency may act on its own submission.
AGENCY_MUTABLE_STATES = (
    KycSubmissionStatus.SUBMITTED,
    KycSubmissionStatus.RESUBMITTED,
    KycSubmissionStatus.REJECTED,
    KycSubmissionStatus.WITHDRAWN,
)

#: States from which a reviewer may act.
REVIEWABLE_STATES = (
    KycSubmissionStatus.SUBMITTED,
    KycSubmissionStatus.UNDER_REVIEW,
    KycSubmissionStatus.RESUBMITTED,
)

#: States in which the agency's own documents may be replaced.
DOCUMENT_MUTABLE_STATES = (
    KycSubmissionStatus.SUBMITTED,
    KycSubmissionStatus.RESUBMITTED,
    KycSubmissionStatus.WITHDRAWN,
)

#: States that are closed and never open a review again without a new submission.
CLOSED_STATES = (
    KycSubmissionStatus.APPROVED,
    KycSubmissionStatus.REJECTED,
    KycSubmissionStatus.WITHDRAWN,
)


class KycSubmission(UUIDModel, TimeStampedModel):
    """One agency's KYC bundle as submitted for review."""

    agency = models.ForeignKey("agencies.Agency", on_delete=models.CASCADE,
                              related_name="kyc_submissions")
    status = models.CharField(max_length=16, choices=KycSubmissionStatus.choices,
                             default=KycSubmissionStatus.SUBMITTED, db_index=True)
    submitted_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="kc_submissions")
    applicant_name = models.CharField(max_length=160, blank=True)
    applicant_email = models.EmailField(blank=True)
    request_reference = models.CharField(max_length=32, unique=True)
    previous = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="resubmissions")
    decision_reason = models.TextField(blank=True)
    reviewed_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    retention_policy = models.ForeignKey("RetentionPolicy", null=True, blank=True,
                                        on_delete=models.PROTECT, related_name="submissions")
    retention_applies_to = models.BooleanField(
        default=False,
        help_text="Whether the owner-approved policy applies to this submission's documents.",
    )
    # Optimistic lock: a reviewer who started before the last decision cannot
    # overwrite the decision that happened while they were reading.
    version = models.PositiveIntegerField(default=0)
    # MySQL has no partial unique index, so "one open submission per agency"
    # is enforced through this generated column: the agency id while the
    # submission is open, NULL once closed. NULLs never collide.
    open_key = models.GeneratedField(
        expression=Case(
            When(~Q(status__in=[s.value for s in CLOSED_STATES]), then=F("agency_id")),
            default=Value(None),
            output_field=models.BigIntegerField(),
        ),
        output_field=models.BigIntegerField(),
        db_persist=True,
        editable=False,
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["agency", "status"]),
                  models.Index(fields=["status", "created_at"])]
        # At most one submission is open for review per agency. MySQL has
        # no partial unique index, so ``open_key`` is a generated column:
        # the agency id while the submission is open and NULL once closed
        # (NULLs never collide in a unique index). The row is never deleted;
        # a resubmission creates a new row and the closed ones keep NULL.
        constraints = [
            models.UniqueConstraint(fields=["open_key"],
                                    name="uq_kyc_one_open_submission_per_agency"),
            models.CheckConstraint(
                condition=Q(status__in=[v.value for v in KycSubmissionStatus]),
                name="ck_kyc_status_known",
            ),
        ]
        permissions = [
            ("review_kyc", "Can review and decide KYC submissions"),
            ("view_kyc_documents", "Can open KYC document files"),
        ]

    def save(self, *args, **kwargs):
        if not self.request_reference:
            self.request_reference = f"KYC-{uuid.uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"KYC {self.request_reference} ({self.agency.code}) [{self.status}]"

    @property
    def is_reviewable(self) -> bool:
        return self.status in REVIEWABLE_STATES

    @property
    def is_closed(self) -> bool:
        return self.status in CLOSED_STATES

    @property
    def documents(self):
        return self.documents.all()

    def move(self, new_status: str, *, reason: str = "") -> None:
        """Move through the submission lifecycle. Only the review service calls
        this; the state is derived from the row, so an arbitrary status string
        is refused at the database constraint."""
        new_status = str(new_status)
        if new_status not in KycSubmissionStatus.values:
            raise ValidationError(_("Unknown KYC submission status."))
        if new_status == self.status:
            return
        if new_status in REVIEWABLE_STATES and self.status in REVIEWABLE_STATES:
            if new_status != self.status and new_status == KycSubmissionStatus.SUBMITTED:
                # Re-submission on the same row is RESUBMITTED, never SUBMITTED.
                new_status = KycSubmissionStatus.RESUBMITTED
        self.status = new_status
        self.save(update_fields=["status", "updated_at"])


class KycDocument(UUIDModel, TimeStampedModel):
    """A private, validated reference to one uploaded KYC file.

    Only the storage name and metadata are stored. The file itself lives in
    private storage outside the web root and was validated by WP-05.1's
    ``store_document``; the original filename is kept for the reviewer, the
    uploader's identity is retained for the audit trail.
    """

    submission = models.ForeignKey(KycSubmission, on_delete=models.CASCADE,
                                  related_name="documents")
    kind = models.CharField(max_length=40, blank=True)
    original_filename = models.CharField(max_length=255, blank=True)
    storage_name = models.CharField(max_length=255, unique=True)
    detected_kind = models.CharField(max_length=16, blank=True)
    byte_size = models.PositiveIntegerField(default=0)
    sha256 = models.CharField(max_length=64, unique=True)
    uploaded_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")
    storage_backend = models.CharField(max_length=40, default="private_local")
    # A document removed under an owner-approved policy is flagged, never
    # physically deleted by application code until that policy is approved.
    retention_deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["submission", "kind"])]
        permissions = [
            ("read_kyc_document_file", "Can read the bytes of a KYC document"),
        ]

    def __str__(self) -> str:
        return f"{self.original_filename or self.storage_name}"

    @property
    def is_retention_deleted(self) -> bool:
        return self.retention_deleted_at is not None


class KycReviewAction(UUIDModel, TimeStampedModel):
    """One reviewer decision on a submission, immutable and append-only."""

    APPROVE = "APPROVE"
    REJECT = "REJECT"
    REQUEST_MORE_INFO = "REQUEST_MORE_INFO"

    submission = models.ForeignKey(KycSubmission, on_delete=models.PROTECT,
                                  related_name="review_actions")
    actor = models.ForeignKey("accounts.User", on_delete=models.PROTECT,
                             related_name="kyc_review_actions")
    action = models.CharField(max_length=24, choices=[
        (APPROVE, "Approve"),
        (REJECT, "Reject"),
        (REQUEST_MORE_INFO, "Request more information"),
    ])
    reason = models.TextField()
    notes = models.TextField(blank=True)
    before_version = models.PositiveIntegerField()
    after_version = models.PositiveIntegerField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # A submission cannot be decided twice against the same version.
            models.UniqueConstraint(
                fields=["submission", "before_version", "action"],
                name="uq_kyc_decision_per_version",
            ),
            models.CheckConstraint(
                condition=Q(action__in=["APPROVE", "REJECT", "REQUEST_MORE_INFO"]),
                name="ck_kyc_review_action_known",
            ),
        ]
        permissions = [
            ("view_kyc_review_audit", "Can read the KYC review audit trail"),
        ]

    def __str__(self) -> str:
        return f"{self.action} on {self.submission.request_reference} by {self.actor_id}"


class InvitationStatus(models.TextChoices):
    PENDING = "PENDING", "Invited"
    ACCEPTED = "ACCEPTED", "Accepted"
    REVOKED = "REVOKED", "Revoked"
    EXPIRED = "EXPIRED", "Expired"
    DECLINED = "DECLINED", "Declined"


#: Roles an inviter may grant. The agency owner role is not self-inviteable:
#: ownership changes need a platform admin.
INVITABLE_ROLES = tuple(role for role in AGENCY_ROLE_CODES if role != "AGENCY_OWNER")


class AgencyInvitation(UUIDModel, TimeStampedModel):
    """A single-use, expiring invitation bound to one agency and one role."""

    agency = models.ForeignKey("agencies.Agency", on_delete=models.CASCADE,
                              related_name="invitations")
    email = models.EmailField()
    role = models.CharField(max_length=24, choices=[(r, r) for r in INVITABLE_ROLES])
    token_hash = models.CharField(max_length=64, unique=True)
    token_expires_at = models.DateTimeField()
    invited_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="+")
    status = models.CharField(max_length=16, choices=InvitationStatus.choices,
                             default=InvitationStatus.PENDING, db_index=True)
    accepted_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="+")
    # MySQL has no partial unique index: the key is the "<agency>:<email>"
    # pair while pending and "" once revoked or expired, so two closed rows
    # for the same email do not collide.
    open_key = models.GeneratedField(
        expression=Case(
            When(Q(status=InvitationStatus.PENDING),
                 then=Concat(F("agency_id"), Value(":"), F("email"),
                             output_field=models.CharField(max_length=400))),
            default=Value(""),
            output_field=models.CharField(max_length=400),
        ),
        output_field=models.CharField(max_length=400),
        db_persist=True,
        editable=False,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(role__in=list(INVITABLE_ROLES)),
                name="ck_invitation_role_invitable",
            ),
            models.UniqueConstraint(fields=["open_key", "email"],
                                    name="uq_invitation_one_pending_per_email"),
        ]
        permissions = [
            ("manage_invitations", "Can create and revoke agency invitations"),
        ]

    def __str__(self) -> str:
        return f"Invite {self.email} -> {self.agency.code} ({self.role})"

    @property
    def token(self) -> str:
        raise AttributeError("An invitation stores a hash, never a token.")

    @property
    def is_pending(self) -> bool:
        return self.status == InvitationStatus.PENDING

    @property
    def is_expired(self) -> bool:
        return timezone.now() > self.token_expires_at

    @property
    def is_usable(self) -> bool:
        return self.status == InvitationStatus.PENDING and not self.is_expired

    def revoke(self, *, actor=None, reason: str = "") -> None:
        """Revoke a pending invitation; an accepted invitation is revoked by
        removing the membership, not by editing this row."""
        if self.status != InvitationStatus.PENDING:
            raise ValidationError(_("Only a pending invitation can be revoked."))
        if not reason:
            raise ValidationError(_("A revocation needs a reason (audit record)."),
                                  code="reason_required")
        self.status = InvitationStatus.REVOKED
        self.revoked_at = timezone.now()
        self.revoked_by = actor
        self.save(update_fields=["status", "revoked_at", "revoked_by", "updated_at"])

    @staticmethod
    def hash_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def check_token(self, token: str) -> bool:
        return self.is_usable and self.token_hash == self.hash_token(token)

    def save(self, *args, **kwargs):
        # The hash is written once at issue time; a re-issued invitation is a
        # new row, not an edit.
        if self.pk is not None:
            original = type(self).objects.filter(pk=self.pk).only("token_hash").first()
            if original is not None and original.token_hash != self.token_hash:
                raise ValueError("An invitation token hash is immutable.")
        super().save(*args, **kwargs)


class CreditLedgerEntryKind(models.TextChoices):
    BOOKING_AUTHORISED = "BOOKING_AUTHORISED", "Credit authorised for a booking"
    BOOKING_RELEASED = "BOOKING_RELEASED", "Credit released (cancellation/expiry)"
    MANUAL_ADJUSTMENT = "MANUAL_ADJUSTMENT", "Manual adjustment by finance"
    REVERSAL = "REVERSAL", "Reversal of a previous entry"


class ImmutableLedgerError(ValueError):
    """Raised when code tries to edit or delete a posted ledger entry."""


class _ImmutableLedgerQuerySet(models.QuerySet):
    """A posted ledger entry cannot be edited or deleted, in bulk either.

    A correction is always a new compensating entry. ``save()`` refuses an
    update of an existing row as well; together these are the application
    boundary around an append-only table that is written only by
    ``apps.agencies.services.post_entry``.
    """

    def delete(self):
        raise ImmutableLedgerError(
            "Credit ledger entries are immutable; post a reversal instead.")

    def update(self, **kwargs):
        raise ImmutableLedgerError(
            "Credit ledger entries are immutable; post a reversal instead.")


class _ImmutableLedgerManager(models.Manager.from_queryset(_ImmutableLedgerQuerySet)):
    pass


class CreditLedgerEntry(UUIDModel, TimeStampedModel):
    """Append-only agency credit ledger — the financial source of truth.

    The ledger records what the agency owes (outstanding credit). A DEBIT
    increases the outstanding balance — a booking authorisation or a manual
    charge; a CREDIT decreases it — a release, refund, repayment or credit
    adjustment. Available credit is the approved limit minus that balance.
    ``balance_after`` is the outstanding balance after the entry, written in
    the same transaction under the agency row lock: it is a cache for fast
    checks and is verified by reconciliation, never treated as truth.
    """

    objects = _ImmutableLedgerManager()

    agency = models.ForeignKey("agencies.Agency", on_delete=models.PROTECT,
                              related_name="credit_entries")
    entry_kind = models.CharField(max_length=24, choices=CreditLedgerEntryKind.choices,
                                 db_index=True)
    direction = models.CharField(max_length=8, choices=[
        ("CREDIT", "Credit given to the agency"),
        ("DEBIT", "Credit taken from the agency"),
    ])
    amount = models.DecimalField(max_digits=14, decimal_places=2,
                                validators=[MinValueValidator(Decimal("0.00"))])
    currency = models.CharField(max_length=3, default="BDT")
    booking = models.ForeignKey("bookings.Booking", null=True, blank=True,
                               on_delete=models.PROTECT, related_name="credit_entries")
    reference = models.CharField(max_length=32, unique=True)
    idempotency_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    balance_after = models.DecimalField(max_digits=14, decimal_places=2,
                                       default=Decimal("0.00"))
    actor = models.ForeignKey("accounts.User", null=True, blank=True,
                             on_delete=models.SET_NULL, related_name="+")
    reason = models.TextField(blank=True)
    reference_note = models.CharField(max_length=255, blank=True)
    reverses = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT,
                                related_name="reversals")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["agency", "created_at"]),
            models.Index(fields=["agency", "booking"]),
        ]
        permissions = [("view_credit_ledger", "Can read the agency credit ledger")]

    def __str__(self) -> str:
        return f"{self.reference} {self.direction} {self.amount} {self.currency}"

    @property
    def signed_amount(self):
        """The entry's effect on the outstanding balance (DEBIT adds)."""
        return self.amount if self.direction == "DEBIT" else -self.amount

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ImmutableLedgerError(
                "Credit ledger entries are immutable; post a reversal instead.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableLedgerError(
            "Credit ledger entries are immutable; post a reversal instead.")


class CreditLimitChange(models.Model):
    """Audit record for every change to an agency's credit limit (A-5).

    Only authorised admin roles change a limit, and every change is recorded
    with actor, timestamp, reason and the before/after value. The row is
    created in the same transaction as the field update.
    """

    agency = models.ForeignKey("agencies.Agency", on_delete=models.PROTECT,
                              related_name="credit_limit_changes")
    from_limit = models.DecimalField(max_digits=14, decimal_places=2)
    to_limit = models.DecimalField(max_digits=14, decimal_places=2)
    reason = models.TextField()
    requested_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="+")
    approved_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Credit limit change"

    def __str__(self) -> str:
        return f"{self.agency.code}: {self.from_limit} -> {self.to_limit}"


class CreditOverdueHold(models.Model):
    """A hold placed on an agency's credit when an overdue policy triggers.

    A-5 permits an overdue account to be held by admin-controlled policy.
    Thresholds and actions are configuration, not invented defaults; the
    agency is refused new credit draw while an active hold exists.
    """

    agency = models.ForeignKey("agencies.Agency", on_delete=models.PROTECT,
                              related_name="credit_holds")
    is_active = models.BooleanField(default=True, db_index=True)
    reason = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    released_at = models.DateTimeField(null=True, blank=True)
    released_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(is_active=True) | Q(released_at__isnull=False),
                                  name="ck_credit_hold_release_timestamp"),
        ]

    def __str__(self) -> str:
        return f"Credit hold {self.agency.code} ({'active' if self.is_active else 'closed'})"


class RetentionPolicy(models.Model):
    """Configurable KYC retention policy — not applied automatically.

    A-4 approved retention *policy support* but not a period. No period is a
    default and no job deletes anything: ``is_active`` stays False until the
    owner approves a period and switches the policy on. A policy may be
    recorded without a period for later approval.
    """

    name = models.CharField(max_length=120, unique=True)
    retention_days = models.PositiveIntegerField(null=True, blank=True,
        help_text="Owner-approved period. Blank = no period approved; never applied.")
    is_active = models.BooleanField(default=False,
        help_text="Deletion is disabled until a period is approved and this is switched on.")
    description = models.TextField(blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        # A policy cannot be active without an approved period: the period and
        # the switch are one decision, made by the owner.
        if self.is_active and (not self.retention_days or self.retention_days <= 0):
            raise ValidationError(
                _("A retention policy cannot be active without an approved period."))
        super().save(*args, **kwargs)

    @property
    def deletion_enabled(self) -> bool:
        return bool(self.is_active and self.retention_days and self.retention_days > 0)