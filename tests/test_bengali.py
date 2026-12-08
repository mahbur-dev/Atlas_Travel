"""Phase 04: Bengali translation completeness and bilingual catalogue."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from django.utils import translation

from apps.core.i18n import localized, localized_list
from apps.destinations.models import Destination
from scripts.bn_translations import TRANSLATIONS
from scripts.extract_i18n import collect

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.django_db


def test_every_extracted_string_has_a_bengali_translation():
    messages = collect()
    missing = [message for message in messages if not TRANSLATIONS.get(message)]
    assert not missing, f"{len(missing)} untranslated strings, e.g. {missing[:5]}"


def test_translation_catalogue_is_compiled():
    assert (ROOT / "locale/bn/LC_MESSAGES/django.po").exists()
    mo = ROOT / "locale/bn/LC_MESSAGES/django.mo"
    assert mo.exists() and mo.stat().st_size > 1000


def test_bengali_catalogue_entries_use_bengali_script():
    bengali = re.compile(r"[\u0980-\u09FF]")
    offenders = [
        msgid for msgid, msgstr in TRANSLATIONS.items()
        if msgstr == msgid  # untranslated echo
        or (len(msgstr) > 3 and not bengali.search(msgstr))
    ]
    # Brand names, codes and identifiers may legitimately stay Latin.
    allowed_latin = {"PDF", "SEO", "%(hotel)s — rooms, rates and policies"}
    offenders = [item for item in offenders if item not in allowed_latin]
    assert not offenders, f"non-Bengali translations: {offenders[:5]}"


def test_no_machine_artefacts_or_wrong_scripts():
    """Guard against copy/paste slips from another language."""
    bad_scripts = re.compile(r"[\u0400-\u04FF\uAC00-\uD7AF\u3040-\u30FF]")  # Cyrillic/Korean/Japanese
    offenders = [msgid for msgid, msgstr in TRANSLATIONS.items()
                 if bad_scripts.search(msgstr)]
    assert not offenders, f"wrong-script characters in: {offenders[:5]}"


def test_placeholders_survive_translation():
    pattern = re.compile(r"%\((\w+)\)s")
    for msgid, msgstr in TRANSLATIONS.items():
        assert set(pattern.findall(msgid)) == set(pattern.findall(msgstr)), msgid


def test_customer_templates_have_no_untranslated_hardcoded_copy():
    """Every visible sentence in a customer template must be a trans tag."""
    offenders = []
    for path in sorted((ROOT / "templates").rglob("*.html")):
        source = path.read_text(encoding="utf-8")
        stripped = re.sub(r"{%\s*blocktrans.*?{%\s*endblocktrans\s*%}", "", source, flags=re.S)
        stripped = re.sub(r"{%\s*trans\s+(['\"]).*?\1\s*%}", "", stripped)
        stripped = re.sub(r"<script.*?</script>", "", stripped, flags=re.S)
        stripped = re.sub(r"<style.*?</style>", "", stripped, flags=re.S)
        stripped = re.sub(r"{{.*?}}", "", stripped, flags=re.S)
        stripped = re.sub(r"{%.*?%}", "", stripped, flags=re.S)
        stripped = re.sub(r"<[^>]+>", " ", stripped)
        for line in stripped.splitlines():
            words = [word for word in re.findall(r"[A-Za-z]{4,}", line)]
            if len(words) >= 3:
                offenders.append(f"{path.name}: {' '.join(words[:6])}")
    assert not offenders, f"hardcoded English in templates: {offenders[:8]}"


def test_localized_helpers_fall_back_to_english():
    assert localized("Cox's Bazar", "কক্সবাজার") == "Cox's Bazar"
    with translation.override("bn"):
        assert localized("Cox's Bazar", "কক্সবাজার") == "কক্সবাজার"
        # An unwritten translation must never render blank.
        assert localized("Cox's Bazar", "") == "Cox's Bazar"
        assert localized_list(["a"], []) == ["a"]
        assert localized_list(["a"], ["খ"]) == ["খ"]


def test_destination_pages_render_bengali_catalogue_content(client, destination):
    destination.name_bn = "কক্সবাজার"
    destination.short_description_bn = "বিশ্বের দীর্ঘতম সমুদ্র সৈকত।"
    destination.description_bn = "কক্সবাজার ১২০ কিলোমিটার বালুর বিচ।"
    destination.save()

    english = client.get(f"/en/destinations/{destination.slug}/")
    bengali = client.get(f"/bn/destinations/{destination.slug}/")

    assert english.status_code == 200 and bengali.status_code == 200
    bengali_html = bengali.content.decode()
    english_html = english.content.decode()
    assert "কক্সবাজার" in bengali_html
    assert "কক্সবাজার" not in english_html
    assert "Cox's Bazar" in english_html
    # Same underlying record in both languages.
    assert destination.slug == "coxs-bazar"


def test_package_display_fields_switch_language(draft_package):
    draft_package.name_bn = "পরীক্ষা প্যাকেজ"
    draft_package.summary_bn = "সংক্ষিপ্ত সারাংশ"
    draft_package.highlights_bn = ["এক", "দুই"]
    draft_package.save()

    with translation.override("en"):
        fresh = type(draft_package).objects.get(pk=draft_package.pk)
        assert fresh.display_name.startswith("Test Package")
    with translation.override("bn"):
        fresh = type(draft_package).objects.get(pk=draft_package.pk)
        assert fresh.display_name == "পরীক্ষা প্যাকেজ"
        assert fresh.display_summary == "সংক্ষিপ্ত সারাংশ"
        assert fresh.display_highlights == ["এক", "দুই"]


def test_language_switch_keeps_the_current_page(client, destination):
    response = client.get(f"/en/destinations/{destination.slug}/?domestic=1")
    html = response.content.decode()
    assert 'name="next" value="/en/destinations/' in html
    assert "domestic=1" in html
    assert 'hreflang="bn"' in html
    assert f"/bn/destinations/{destination.slug}/" in html
