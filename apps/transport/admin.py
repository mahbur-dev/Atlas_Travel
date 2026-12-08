"""Transport master data admin."""
from __future__ import annotations

from django.contrib import admin

import apps.transport.models as tm

for _name, _obj in vars(tm).items():
    if isinstance(_obj, type) and hasattr(_obj, "_meta") and not _obj._meta.abstract:
        try:
            admin.site.register(_obj)
        except admin.sites.AlreadyRegistered:  # pragma: no cover - defensive
            pass
