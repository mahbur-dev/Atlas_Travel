"""CMS forms: enforce safe public image handling on the admin upload path."""
from __future__ import annotations

from django import forms

from apps.core.files import reencode_image
from apps.core.validators import detect_public_image_kind

from .models import BlogPost


class BlogPostAdminForm(forms.ModelForm):
    class Meta:
        model = BlogPost
        fields = "__all__"

    def clean_hero_image(self):
        image = self.cleaned_data.get("hero_image")
        if not image or not hasattr(image, "content_type"):
            # An existing stored image is not re-encoded on every edit.
            return image
        # The model validator has already checked size, filename, MIME, magic
        # bytes and a full decode. Re-encoding discards the uploaded bytes so
        # EXIF and embedded payloads never reach public media storage.
        kind = detect_public_image_kind(image)
        return reencode_image(image, kind)
