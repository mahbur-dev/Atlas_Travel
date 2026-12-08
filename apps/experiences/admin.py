"""Guide and experience master data admin."""
from __future__ import annotations

from django.contrib import admin

import apps.experiences.models as xm

for _name, _obj in vars(xm).items():
    if isinstance(_obj, type) and hasattr(_obj, "_meta") and not _obj._meta.abstract:
        try:
            admin.site.register(_obj)
        except admin.sites.AlreadyRegistered:  # pragma: no cover - defensive
            pass
