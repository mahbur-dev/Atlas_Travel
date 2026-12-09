"""Package admin forms: safe public image handling on the upload path."""
from __future__ import annotations

from django import forms

from apps.core.files import reencode_image
from apps.core.validators import detect_public_image_kind

from .models import Package


class PackageAdminForm(forms.ModelForm):
    class Meta:
        model = Package
        fields = "__all__"

    def clean_hero_image(self):
        image = self.cleaned_data.get("hero_image")
        if not image or not hasattr(image, "content_type"):
            return image
        kind = detect_public_image_kind(image)
        return reencode_image(image, kind)
