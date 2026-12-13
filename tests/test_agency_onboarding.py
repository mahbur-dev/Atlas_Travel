"""Agency onboarding: application, KYC review, private documents, invitations.

The tests use the real services and the real MySQL schema; the database-level
assertions (generated columns, unique indexes) read ``information_schema`` so a
model-level claim is never mistaken for a constraint.
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.agencies.kyc import (
    AgencyInvitation,
    InvitationStatus,
    KycSubmission,
    RetentionPolicy,
)
from apps.agencies.services import (
    AccessDenied,
    AgencyNotApproved,
    InvitationError,
    NotFound,
    StateConflict,
    accept_invitation,
    apply_agency,
    create_invitation,
    document_access_link,
    resolve_document_token,
    review_agency_submission,
    review_kyc,
    revoke_invitation,
    submit_kyc,
    withdraw_submission,
)
from apps.core.models import AuditEvent

pytestmark = pytest.mark.django_db


def _pdf(body: bytes, name: str = "passport.pdf") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, body, content_type="application/pdf")


def _user(email: str, *, staff: bool = False) -> User:
    return User.objects.create_user(
        email=email, password="TestPass!2026", is_staff=staff,
        role="ADMIN" if staff else "CUSTOMER",
        email_verified_at=timezone.now(),
    )


@pytest.fixture
def applicant():
    return _user("applicant@test.local")


@pytest.fixture
def reviewer():
    return _user("reviewer@test.local", staff=True)


def _apply(name: str, owner: User):
    return apply_agency(
        name, contact_email=owner.email, contact_name="Owner",
        contact_phone="+8801700000000", owner=owner,
    )


def _generated_column(table: str, column: str):
    """MySQL metadata for a generated column (``None`` on other engines)."""
    if connection.vendor != "mysql":
        return None
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT EXTRA, GENERATION_EXPRESSION FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s "
            "AND COLUMN_NAME = %s",
            [table, column],
        )
        return cursor.fetchone()


def _assert_generated_column(table: str, column: str) -> None:
    """The unique index is checked on every engine; the metadata is MySQL-only."""
    if connection.vendor != "mysql":
        return
    extra = _generated_column(table, column)
    assert extra is not None and "STORED GENERATED" in extra[0]
    assert extra[1]


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------
def test_application_creates_a_pending_agency_and_owner_membership(applicant):
    agency = _apply("Sunrise Travels", applicant)

    assert agency.status == "PENDING"
    assert agency.owner_id == applicant.pk
    membership = agency.memberships.get(user=applicant)
    assert membership.role == "AGENCY_OWNER"
    assert membership.is_active and membership.can_view_financials
    assert AuditEvent.objects.filter(action="AGENCY_APPLIED",
                                     entity_id=str(agency.public_id)).exists()


def test_a_duplicate_agency_name_is_refused(applicant):
    from django.core.exceptions import ValidationError

    _apply("Sunrise Travels", applicant)
    with pytest.raises(ValidationError):
        _apply("Sunrise Travels", applicant)


# ---------------------------------------------------------------------------
# KYC submission
# ---------------------------------------------------------------------------
def test_owner_submits_kyc_while_the_agency_is_pending(applicant):
    agency = _apply("Sunrise Travels", applicant)
    upload = _pdf(b"%PDF-1.7\nkyc-one")

    submission = submit_kyc(agency, actor=applicant, kind="PASSPORT",
                            documents=[{"kind": "PASSPORT", "uploaded_file": upload}])

    assert submission.status == "SUBMITTED"
    document = submission.documents.get()
    assert document.original_filename == "passport.pdf"
    assert document.storage_name.startswith("kyc/")
    assert len(document.sha256) == 64
    stored = Path(settings.PRIVATE_MEDIA_ROOT) / document.storage_name
    assert stored.is_file()
    assert not str(stored).startswith(str(settings.MEDIA_ROOT))

    from apps.core.files import private_storage

    with pytest.raises(ValueError):
        private_storage().url(document.storage_name)
    assert AuditEvent.objects.filter(action="KYC_SUBMITTED").exists()


def test_a_non_member_cannot_submit_kyc(applicant):
    agency = _apply("Sunrise Travels", applicant)
    stranger = _user("stranger@test.local")
    with pytest.raises(AccessDenied):
        submit_kyc(agency, actor=stranger,
                   documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\nx")}])


def test_a_second_open_submission_is_refused(applicant):
    agency = _apply("Sunrise Travels", applicant)
    submit_kyc(agency, actor=applicant,
               documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\none")}])

    with pytest.raises(StateConflict) as caught:
        submit_kyc(agency, actor=applicant,
                   documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\ntwo")}])
    assert caught.value.code == "KYC_ALREADY_OPEN"
    assert KycSubmission.objects.filter(agency=agency).count() == 1


def test_one_open_submission_is_enforced_at_the_database_level(applicant):
    agency = _apply("Sunrise Travels", applicant)
    submit_kyc(agency, actor=applicant,
               documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\none")}])

    extra = KycSubmission(agency=agency, request_reference="KYC-BULK-DUP")
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            KycSubmission.objects.bulk_create([extra])
    assert KycSubmission.objects.filter(agency=agency).count() == 1

    _assert_generated_column("agencies_kycsubmission", "open_key")


# ---------------------------------------------------------------------------
# Review
# ---------------------------------------------------------------------------
def test_review_requires_an_authorised_reviewer(applicant):
    agency = _apply("Sunrise Travels", applicant)
    submission = submit_kyc(agency, actor=applicant,
                            documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\none")}])

    with pytest.raises(AccessDenied):
        review_kyc(submission, actor=applicant, decision="APPROVE", reason="Mine")


def test_review_requires_a_written_reason(applicant, reviewer):
    agency = _apply("Sunrise Travels", applicant)
    submission = submit_kyc(agency, actor=applicant,
                            documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\none")}])

    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        review_kyc(submission, actor=reviewer, decision="APPROVE", reason="  ")


def test_approval_activates_the_pending_agency(applicant, reviewer):
    agency = _apply("Sunrise Travels", applicant)
    submission = submit_kyc(agency, actor=applicant,
                            documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\none")}])

    decided = review_kyc(submission, actor=reviewer, decision="APPROVE",
                         reason="Documents verified")
    agency.refresh_from_db()

    assert decided.status == "APPROVED"
    assert decided.reviewed_by_id == reviewer.pk
    assert decided.version == 1
    assert agency.status == "ACTIVE"
    assert agency.approved_at is not None
    audit = AuditEvent.objects.get(action="KYC_APPROVE")
    assert audit.before["status"] == "SUBMITTED"
    assert audit.after["status"] == "APPROVED"


def test_rejection_does_not_activate_the_agency_and_allows_resubmission(applicant, reviewer):
    agency = _apply("Sunrise Travels", applicant)
    submission = submit_kyc(agency, actor=applicant,
                            documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\none")}])
    review_kyc(submission, actor=reviewer, decision="REJECT",
                reason="Document unreadable")
    agency.refresh_from_db()
    assert agency.status == "PENDING"

    again = submit_kyc(agency, actor=applicant,
                       documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\ntwo")}])
    assert again.pk != submission.pk
    assert again.previous_id == submission.pk
    assert KycSubmission.objects.filter(agency=agency).count() == 2
    closed = KycSubmission.objects.filter(pk=submission.pk).values_list("open_key", flat=True).get()
    assert closed is None


def test_a_closed_submission_allows_a_new_one_at_the_database_level(applicant, reviewer):
    agency = _apply("Sunrise Travels", applicant)
    submission = submit_kyc(agency, actor=applicant,
                            documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\none")}])
    review_kyc(submission, actor=reviewer, decision="APPROVE", reason="Verified")

    # A closed row keeps a NULL ``open_key``, so the unique index does
    # not stand in the way of the next submission.
    fresh = KycSubmission.objects.create(agency=agency,
                                         request_reference="KYC-BULK-OK")
    assert fresh.status == "SUBMITTED"
    assert KycSubmission.objects.filter(agency=agency).count() == 2
    assert KycSubmission.objects.filter(agency=agency).exclude(
        status__in=["APPROVED", "REJECTED", "WITHDRAWN"]).count() == 1


def test_a_staff_reviewer_cannot_review_through_a_foreign_agency(applicant, reviewer):
    agency = _apply("Sunrise Travels", applicant)
    other_owner = _user("other@test.local")
    other = _apply("Sunset Travels", other_owner)
    submission = submit_kyc(agency, actor=applicant,
                            documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\none")}])

    with pytest.raises(NotFound):
        review_agency_submission(other, actor=reviewer, decision="APPROVE",
                                  reason="Wrong agency", submission_id=submission.pk)


def test_withdrawal_requires_a_reason_and_cannot_be_decided_afterwards(applicant, reviewer):
    agency = _apply("Sunrise Travels", applicant)
    submission = submit_kyc(agency, actor=applicant,
                            documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\none")}])

    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        withdraw_submission(submission, actor=applicant, reason="")
    withdraw_submission(submission, actor=applicant, reason="Applied by mistake")
    submission.refresh_from_db()
    assert submission.status == "WITHDRAWN"
    with pytest.raises(StateConflict):
        review_kyc(submission, actor=reviewer, decision="APPROVE", reason="Late")


# ---------------------------------------------------------------------------
# Private document access
# ---------------------------------------------------------------------------
def test_document_access_is_scoped_to_the_agency(applicant, reviewer):
    agency = _apply("Sunrise Travels", applicant)
    submission = submit_kyc(agency, actor=applicant,
                            documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\none")}])
    document = submission.documents.get()

    token = document_access_link(document, actor=applicant)
    assert resolve_document_token(token, actor=applicant).pk == document.pk
    assert resolve_document_token(token, actor=reviewer).pk == document.pk

    foreign_owner = _user("foreign@test.local")
    _apply("Sunset Travels", foreign_owner)
    with pytest.raises(NotFound):
        resolve_document_token(token, actor=foreign_owner)
    with pytest.raises(NotFound):
        document_access_link(document, actor=foreign_owner)

    with pytest.raises(NotFound):
        resolve_document_token("not-a-signed-token", actor=applicant)


def test_an_expired_document_link_is_refused(applicant):
    from apps.core.files import issue_access_token

    agency = _apply("Sunrise Travels", applicant)
    submission = submit_kyc(agency, actor=applicant,
                            documents=[{"kind": "ID", "uploaded_file": _pdf(b"%PDF-1.7\none")}])
    document = submission.documents.get()

    token = issue_access_token(str(document.pk), seconds=60)
    with pytest.raises(NotFound):
        resolve_document_token(token, actor=applicant, max_age=0)


# ---------------------------------------------------------------------------
# Invitations
# ---------------------------------------------------------------------------
def test_invitation_is_hashed_single_use_and_bound_to_its_email(applicant):
    agency = _apply("Sunrise Travels", applicant)
    invitee = _user("invitee@test.local")
    wrong = _user("wrong@test.local")

    invitation, token = create_invitation(agency, actor=applicant,
                                           email=invitee.email, role="AGENCY_AGENT")
    assert invitation.token_hash != token
    assert token not in invitation.token_hash
    assert invitation.status == InvitationStatus.PENDING

    with pytest.raises(AccessDenied):
        accept_invitation(agency, token=token, user=wrong)

    membership = accept_invitation(agency, token=token, user=invitee)
    assert membership.role == "AGENCY_AGENT"
    assert membership.is_active
    invitation.refresh_from_db()
    assert invitation.status == InvitationStatus.ACCEPTED
    assert invitation.accepted_by_id == invitee.pk

    with pytest.raises(InvitationError):
        accept_invitation(agency, token=token, user=invitee)


def test_invitation_is_bound_to_one_role_and_never_grants_ownership(applicant):
    agency = _apply("Sunrise Travels", applicant)

    with pytest.raises(InvitationError):
        create_invitation(agency, actor=applicant, email="owner2@test.local",
                           role="AGENCY_OWNER")

    invitation, token = create_invitation(agency, actor=applicant,
                                           email="finance@test.local", role="AGENCY_AGENT")
    with pytest.raises(InvitationError):
        accept_invitation(agency, token=token, user=_user("finance@test.local"),
                           role="AGENCY_FINANCE")


def test_invitation_expires_and_cannot_be_accepted(applicant):
    agency = _apply("Sunrise Travels", applicant)
    invitee = _user("late@test.local")
    invitation, token = create_invitation(agency, actor=applicant,
                                           email=invitee.email, role="AGENCY_AGENT")
    AgencyInvitation.objects.filter(pk=invitation.pk).update(
        token_expires_at=timezone.now() - timedelta(minutes=1))

    with pytest.raises(InvitationError):
        accept_invitation(agency, token=token, user=invitee)
    invitation.refresh_from_db()
    assert invitation.status == InvitationStatus.EXPIRED


def test_invitation_revocation_requires_a_reason(applicant):
    agency = _apply("Sunrise Travels", applicant)
    invitation, token = create_invitation(agency, actor=applicant,
                                           email="revoke@test.local", role="AGENCY_AGENT")

    with pytest.raises(InvitationError):
        revoke_invitation(agency, invitation_id=invitation.pk, actor=applicant, reason="")
    revoke_invitation(agency, invitation_id=invitation.pk, actor=applicant,
                       reason="No longer needed")
    invitation.refresh_from_db()
    assert invitation.status == InvitationStatus.REVOKED
    with pytest.raises(InvitationError):
        accept_invitation(agency, token=token, user=_user("revoke@test.local"))


def test_one_pending_invitation_per_email_is_enforced_by_the_database(applicant):
    agency = _apply("Sunrise Travels", applicant)
    invitation, _token = create_invitation(agency, actor=applicant,
                                            email="dup@test.local", role="AGENCY_AGENT")

    duplicate = AgencyInvitation(
        agency=agency, email="dup@test.local", role="AGENCY_AGENT",
        token_hash="f" * 64,
        token_expires_at=timezone.now() + timedelta(days=1),
    )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            AgencyInvitation.objects.bulk_create([duplicate])
    assert AgencyInvitation.objects.filter(email="dup@test.local").count() == 1

    _assert_generated_column("agencies_agencyinvitation", "open_key")


# ---------------------------------------------------------------------------
# Retention: configurable, never automatic (A-4 not approved)
# ---------------------------------------------------------------------------
def test_deletion_stays_disabled_without_an_approved_period(applicant):
    policy = RetentionPolicy(name="Awaiting approval", created_by=applicant)
    policy.save()
    assert policy.is_active is False
    assert policy.deletion_enabled is False

    from django.core.exceptions import ValidationError

    policy.is_active = True
    with pytest.raises(ValidationError):
        policy.save()

    policy.is_active = False
    policy.retention_days = 365
    policy.save()
    assert policy.deletion_enabled is False
    policy.is_active = True
    policy.save()
    assert policy.deletion_enabled is True


# ---------------------------------------------------------------------------
# Portal: the agency sees its own KYC status and its documents are private
# ---------------------------------------------------------------------------
def _login(client, user):
    from apps.accounts.services import MFA_SESSION_KEY

    client.force_login(user)
    session = client.session
    session[MFA_SESSION_KEY] = user.pk
    session.save()


def test_kyc_status_is_visible_and_the_document_is_served_privately(
        applicant, client):
    from django.urls import reverse

    agency = _apply("Sunrise Travels", applicant)
    submission = submit_kyc(agency, actor=applicant,
                             documents=[{"kind": "ID",
                                         "uploaded_file": _pdf(b"%PDF-1.7\nportal")}])
    document = submission.documents.get()

    _login(client, applicant)
    dashboard = client.get(reverse("agencies:dashboard"))
    assert dashboard.status_code == 200
    assert dashboard.context["kyc_submission"].pk == submission.pk

    token = document_access_link(document, actor=applicant)
    response = client.get(reverse("agencies:kyc_document", args=[token]))
    assert response.status_code == 200
    assert response["Cache-Control"] == "private, no-store"
    assert b"%PDF-1.7" in b"".join(response.streaming_content)

    intruder = _user("intruder@test.local")
    _apply("Sunset Travels", intruder)
    _login(client, intruder)
    assert client.get(reverse("agencies:kyc_document", args=[token])).status_code == 404
    assert client.get(reverse("agencies:kyc_document",
                              args=["tampered"])).status_code == 404
