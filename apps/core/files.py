"""Private document storage, upload validation and short-lived access (WP-05.1).

KYC and proof-of-identity documents must never live under ``MEDIA_ROOT`` (which
is served by the web server) and must never be addressable by a guessable path.
This module provides the primitive WP-05.3's ``AgencyDocument`` model builds on:

* :func:`validate_document_upload` — extension allow-list, double-extension
  rejection, size cap and magic-byte sniffing.
* :func:`reencode_image` — decode and re-encode images so embedded payloads and
  misleading headers do not survive.
* :func:`store_document` — validate, re-encode and save outside the web root.
* :func:`issue_access_token` / :func:`verify_access_token` — short-lived,
  signed links; the caller still checks ownership or staff permission.
"""
from __future__ import annotations

import io
import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.core import signing
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".webp"}

#: extension → (detected kind, expected magic-byte prefix)
_IMAGE_KINDS = {"png", "jpeg", "webp"}
_EXTENSION_KIND = {".pdf": "pdf", ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg",
                   ".webp": "webp"}

_ACCESS_SALT = "atlas.private-document"
_MIN_LINK_SECONDS = 60
_MAX_LINK_SECONDS = 900


class UploadValidationError(ValidationError):
    """The uploaded document failed validation; nothing was stored."""


class DocumentAccessError(Exception):
    """A signed document link is invalid or has expired."""


class PrivateDocumentStorage(FileSystemStorage):
    """File storage outside the web root that refuses to publish a URL."""

    def url(self, name):
        raise ValueError("Private documents are served only through signed links.")


def private_storage() -> PrivateDocumentStorage:
    return PrivateDocumentStorage(location=settings.PRIVATE_MEDIA_ROOT, base_url=None)


def _sniff(header: bytes) -> str | None:
    if header.startswith(b"%PDF-"):
        return "pdf"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if header.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp"
    return None


def _reject(message: str) -> None:
    raise UploadValidationError(message)


def validate_document_upload(uploaded_file) -> str:
    """Validate an upload and return its detected kind (``pdf``/``png``/...).

    Rejects an empty file, a disallowed extension, a double extension
    (``passport.pdf.exe``), an oversize file and content whose magic bytes do
    not match its extension.
    """
    name = getattr(uploaded_file, "name", "") or ""
    lowered = name.lower()
    extension = "." + lowered.rsplit(".", 1)[-1] if "." in lowered else ""
    if extension not in ALLOWED_EXTENSIONS:
        _reject("Only PDF, JPEG, PNG and WebP documents are accepted.")
    stem = lowered[: -len(extension)]
    if "." in stem:
        _reject("Double file extensions are not accepted.")
    expected = _EXTENSION_KIND[extension]

    size = getattr(uploaded_file, "size", None)
    if not size:
        _reject("The uploaded document is empty.")
    if size > settings.ATLAS_MAX_DOCUMENT_BYTES:
        _reject("The uploaded document is too large.")

    header = uploaded_file.read(16)
    uploaded_file.seek(0)
    detected = _sniff(header)
    if detected is None:
        _reject("The uploaded document content is not a recognised file type.")
    if detected != expected:
        _reject("The uploaded document content does not match its file type.")
    return detected


def reencode_image(uploaded_file, kind: str) -> ContentFile:
    """Decode and re-encode an image, dropping its original bytes entirely."""
    uploaded_file.seek(0)
    try:
        image = Image.open(uploaded_file)
        image.verify()
        uploaded_file.seek(0)
        image = Image.open(uploaded_file)
        image.load()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise UploadValidationError("The uploaded image could not be read.") from exc

    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGB" if kind in {"jpeg", "webp"} else "RGBA")

    buffer = io.BytesIO()
    if kind == "png":
        image.save(buffer, format="PNG")
        suffix = ".png"
    elif kind == "webp":
        image.save(buffer, format="WEBP", quality=90)
        suffix = ".webp"
    else:
        image = image.convert("RGB")
        image.save(buffer, format="JPEG", quality=90)
        suffix = ".jpg"
    return ContentFile(buffer.getvalue(), name=f"image{suffix}")


def store_document(uploaded_file, *, prefix: str = "kyc") -> str:
    """Validate, re-encode and store a document; returns the storage name."""
    kind = validate_document_upload(uploaded_file)
    if kind in _IMAGE_KINDS:
        content = reencode_image(uploaded_file, kind)
        extension = content.name.rsplit(".", 1)[-1]
    else:
        uploaded_file.seek(0)
        content = ContentFile(uploaded_file.read(), name="document.pdf")
        extension = "pdf"

    day = timezone.now().strftime("%Y/%m")
    name = f"{prefix}/{day}/{uuid.uuid4().hex}.{extension}"
    return private_storage().save(name, content)


def issue_access_token(document_key: str, *, seconds: int = 300) -> str:
    """Sign a short-lived link token for exactly one stored document."""
    if not _MIN_LINK_SECONDS <= seconds <= _MAX_LINK_SECONDS:
        raise ValueError("Signed document links last between 1 and 15 minutes.")
    return signing.TimestampSigner(salt=_ACCESS_SALT).sign(document_key)


def verify_access_token(token: str, *, max_age: int = 300) -> str:
    """Return the document key of a valid token, or raise ``DocumentAccessError``."""
    try:
        return signing.TimestampSigner(salt=_ACCESS_SALT).unsign(token, max_age=max_age)
    except signing.SignatureExpired as exc:
        raise DocumentAccessError("This document link has expired.") from exc
    except signing.BadSignature as exc:
        raise DocumentAccessError("This document link is not valid.") from exc
