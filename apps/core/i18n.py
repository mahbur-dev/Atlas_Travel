"""Bilingual field helpers for the customer-facing catalogue.

The catalogue stores English and Bengali side by side (``name``/``name_bn``).
Display helpers pick the active language and fall back to English when a
Bengali translation has not been written yet, so a missing translation never
renders an empty card. Brand names, product codes and currency codes are never
translated.
"""
from __future__ import annotations

from django.utils import translation

BENGALI = "bn"


def current_language() -> str:
    return (translation.get_language() or "en").split("-")[0]


def is_bengali() -> bool:
    return current_language() == BENGALI


def localized(english: str, bengali: str | None) -> str:
    """Return the Bengali value on the ``bn`` locale when it is non-empty."""
    if is_bengali() and (bengali or "").strip():
        return bengali  # type: ignore[return-value]
    return english or ""


def localized_list(english, bengali) -> list:
    """Pick a Bengali JSON list, falling back per-list (not per-item)."""
    if is_bengali() and isinstance(bengali, list) and bengali:
        return bengali
    return english or []
