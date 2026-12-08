"""Bengali translation source of truth.

The catalogue is assembled from three reviewable dictionaries so the copy can be
reviewed by domain rather than as one 400-line blob:

* ``bn_ui``     — navigation, forms, account and common interface strings,
* ``bn_travel`` — catalogue, marketing, booking, payment and quote surfaces,
* ``bn_system`` — validation messages, model vocabulary and single-word labels.

``scripts/extract_i18n.py`` compares these keys against the strings actually
extracted from templates and Python sources; anything missing is reported by
``--check --strict`` and covered by ``tests/test_bengali.py``.
"""
from __future__ import annotations

from scripts.bn_system import SYSTEM
from scripts.bn_travel import TRAVEL
from scripts.bn_ui import UI

TRANSLATIONS: dict[str, str] = {**UI, **TRAVEL, **SYSTEM}
