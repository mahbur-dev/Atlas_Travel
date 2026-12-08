"""WP-05.1 — private document upload validation and signed access links."""
from __future__ import annotations

import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.core import files

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"


def _image_bytes(fmt: str = "PNG", size: tuple[int, int] = (24, 24)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "white").save(buffer, format=fmt)
    return buffer.getvalue()


def _upload(name: str, content: bytes, content_type: str = "application/octet-stream"):
    return SimpleUploadedFile(name, content, content_type=content_type)


def test_valid_pdf_and_png_are_accepted():
    assert files.validate_document_upload(_upload("passport.pdf", PDF_BYTES)) == "pdf"
    assert files.validate_document_upload(_upload("proof.png", _image_bytes())) == "png"
    assert files.validate_document_upload(_upload("photo.jpeg", _image_bytes("JPEG"))) == "jpeg"


@pytest.mark.parametrize("name,content", [
    ("passport.exe", PDF_BYTES),
    ("passport.pdf.exe", PDF_BYTES),
    ("passport.tar.gz", PDF_BYTES),
    ("passport.pdf", _image_bytes()),          # magic bytes say PNG
    ("passport.pdf", b"plain text, not a document"),
    ("scan.png", b"%PDF-1.4"),
])
def test_bad_uploads_are_rejected(name, content):
    with pytest.raises(files.UploadValidationError):
        files.validate_document_upload(_upload(name, content))


def test_empty_upload_is_rejected():
    with pytest.raises(files.UploadValidationError):
        files.validate_document_upload(_upload("passport.pdf", b""))


def test_oversize_upload_is_rejected(settings):
    settings.ATLAS_MAX_DOCUMENT_BYTES = 128
    with pytest.raises(files.UploadValidationError):
        files.validate_document_upload(_upload("passport.pdf", PDF_BYTES * 20))


def test_private_storage_refuses_to_publish_a_url(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path
    storage = files.private_storage()
    with pytest.raises(ValueError):
        storage.url("kyc/2026/12/x.pdf")


def test_store_document_writes_outside_the_web_root_and_reencodes_images(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private"
    original = _image_bytes()
    stored = files.store_document(_upload("proof.png", original, "image/png"))
    assert stored.startswith("kyc/")
    assert "/media/" not in stored

    path = (settings.PRIVATE_MEDIA_ROOT / stored)
    assert path.exists()
    assert path.parent.is_relative_to(settings.PRIVATE_MEDIA_ROOT)
    assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_store_document_keeps_pdf_bytes(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private"
    stored = files.store_document(_upload("passport.pdf", PDF_BYTES, "application/pdf"))
    assert stored.endswith(".pdf")
    assert (settings.PRIVATE_MEDIA_ROOT / stored).read_bytes() == PDF_BYTES


# ---------------------------------------------------------------------------
# AC-05.1-07 — short-lived signed access for one document
# ---------------------------------------------------------------------------
def test_signed_link_round_trips_and_expires():
    token = files.issue_access_token("kyc/2026/12/x.pdf", seconds=60)
    assert files.verify_access_token(token, max_age=300) == "kyc/2026/12/x.pdf"
    with pytest.raises(files.DocumentAccessError):
        files.verify_access_token(token, max_age=0)


def test_tampered_link_is_rejected():
    token = files.issue_access_token("kyc/2026/12/x.pdf")
    with pytest.raises(files.DocumentAccessError):
        files.verify_access_token(token + "x", max_age=300)
    with pytest.raises(files.DocumentAccessError):
        files.verify_access_token("not-a-token", max_age=300)


def test_link_lifetime_is_bounded():
    with pytest.raises(ValueError):
        files.issue_access_token("kyc/x.pdf", seconds=10)
    with pytest.raises(ValueError):
        files.issue_access_token("kyc/x.pdf", seconds=86_400)
