"""SW-15 — the agency portal can submit and track its KYC bundle.

The services (``submit_kyc``, private storage, review, audit) already existed.
These tests cover the portal route that was missing: the page, its access
control, the upload path and the status it shows afterwards.
"""
from __future__ import annotations

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

import pytest

from apps.accounts.models import User
from apps.agencies.kyc import KycSubmission
from apps.agencies.services import apply_agency

pytestmark = pytest.mark.django_db

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def _user(email: str) -> User:
    return User.objects.create_user(
        email=email, password="TestPass!2026", role="CUSTOMER",
        email_verified_at=timezone.now(),
    )


@pytest.fixture
def agency_owner():
    owner = _user("kyc-owner@test.local")
    agency = apply_agency(
        "Kyc Portal Travel", contact_email=owner.email, contact_name="Owner",
        contact_phone="+8801700000000", owner=owner,
    )
    return owner, agency


def _pdf(name: str = "licence.pdf") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, PDF_BYTES, content_type="application/pdf")


def test_portal_shows_the_submission_form(client, agency_owner):
    owner, _agency = agency_owner
    client.force_login(owner)

    response = client.get(reverse("agencies:kyc"))

    assert response.status_code == 200
    body = response.content.decode()
    assert 'enctype="multipart/form-data"' in body
    assert 'type="file"' in body


def test_post_uploads_a_private_document_and_starts_review(client, agency_owner):
    owner, agency = agency_owner
    client.force_login(owner)

    response = client.post(
        reverse("agencies:kyc"),
        {"trade_licence": _pdf()},
        follow=True,
    )

    assert response.status_code == 200
    submission = KycSubmission.objects.get(agency=agency)
    assert submission.status == "SUBMITTED"
    assert submission.documents.count() == 1
    document = submission.documents.first()
    # Stored outside the web root, and the bytes are recorded by digest.
    assert document.storage_name.startswith("kyc/")
    assert len(document.sha256) == 64
    assert "submitted for review" in response.content.decode().lower()


def test_post_without_a_document_is_refused(client, agency_owner):
    owner, agency = agency_owner
    client.force_login(owner)

    response = client.post(reverse("agencies:kyc"), {}, follow=False)

    assert response.status_code == 200
    assert KycSubmission.objects.filter(agency=agency).count() == 0
    assert "at least one document" in response.content.decode().lower()


def test_an_open_submission_hides_the_form(client, agency_owner):
    owner, agency = agency_owner
    client.force_login(owner)
    client.post(reverse("agencies:kyc"), {"trade_licence": _pdf()})

    response = client.get(reverse("agencies:kyc"))

    assert response.status_code == 200
    assert 'type="file"' not in response.content.decode()
    assert "already under review" in response.content.decode().lower()
    assert KycSubmission.objects.filter(agency=agency).count() == 1


def test_a_non_member_cannot_reach_the_kyc_page(client):
    outsider = _user("kyc-outsider@test.local")
    client.force_login(outsider)

    response = client.get(reverse("agencies:kyc"))

    assert response.status_code == 302
    assert response["Location"] == reverse("core:dashboard")


def test_a_disallowed_file_type_is_refused(client, agency_owner):
    owner, agency = agency_owner
    client.force_login(owner)
    bad = SimpleUploadedFile("notes.txt", b"plain text", content_type="text/plain")

    response = client.post(reverse("agencies:kyc"), {"trade_licence": bad},
                           follow=True)

    assert response.status_code == 200
    assert KycSubmission.objects.filter(agency=agency).count() == 0
