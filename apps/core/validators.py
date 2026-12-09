"""Validation for public editorial images (CMS guide hero images).

Private KYC documents have their own stricter pipeline in ``apps/core/files.py``.
This module covers only public marketing media: it rejects oversized files,
misleading extensions, a MIME type outside the configured allow-list and content
that Pillow cannot actually decode.
"""
from __future__ import annotations

import warnings

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

#: Reject decompression-bomb candidates before a large allocation is accepted.
MAX_PUBLIC_IMAGE_PIXELS = 30_000_000

PUBLIC_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
_EXTENSION_KIND = {
    ".jpg": "jpeg",
    ".jpeg": "jpeg",
    ".png": "png",
    ".webp": "webp",
}
_KIND_MIME = {
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}


def _sniff(header: bytes) -> str | None:
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if header.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp"
    return None


def _reject(message: str) -> None:
    raise ValidationError(message)


def detect_public_image_kind(uploaded_file) -> str:
    """Validate a public image and return ``jpeg``/``png``/``webp``.

    The check covers the filename, declared MIME type, file size, magic bytes
    and a full Pillow decode. It does not trust the browser's ``Content-Type``
    or the extension on its own.
    """
    name = (getattr(uploaded_file, "name", "") or "").lower()
    extension = "." + name.rsplit(".", 1)[-1] if "." in name else ""
    if extension not in PUBLIC_IMAGE_EXTENSIONS:
        _reject("Only JPEG, PNG and WebP images are accepted.")
    stem = name[: -len(extension)]
    if "." in stem:
        _reject("Double file extensions are not accepted.")
    expected = _EXTENSION_KIND[extension]

    size = getattr(uploaded_file, "size", None)
    if not size:
        _reject("The uploaded image is empty.")
    if size > settings.ATLAS_MAX_IMAGE_BYTES:
        _reject("The uploaded image is too large.")

    declared_mime = (getattr(uploaded_file, "content_type", "") or "").lower()
    if declared_mime and declared_mime not in settings.ATLAS_ALLOWED_IMAGE_TYPES:
        _reject("The uploaded image type is not accepted.")

    header = uploaded_file.read(16)
    uploaded_file.seek(0)
    detected = _sniff(header)
    if detected is None:
        _reject("The uploaded image content is not a recognised image type.")
    if detected != expected:
        _reject("The uploaded image content does not match its file type.")
    if declared_mime and declared_mime != _KIND_MIME[detected]:
        _reject("The uploaded image MIME type does not match its content.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(uploaded_file)
            image.verify()
            uploaded_file.seek(0)
            image = Image.open(uploaded_file)
            image.load()
        if image.width * image.height > MAX_PUBLIC_IMAGE_PIXELS:
            _reject("The uploaded image dimensions are too large.")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise ValidationError("The uploaded image could not be read.") from exc
    except Image.DecompressionBombWarning as exc:
        raise ValidationError("The uploaded image dimensions are too large.") from exc
    finally:
        uploaded_file.seek(0)
    return detected


def validate_public_image(uploaded_file) -> None:
    """Django validator wrapper; raises ``ValidationError`` on unsafe uploads."""
    detect_public_image_kind(uploaded_file)
