"""Structural checks for the researched 20-country / 80-package catalogue."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from django.conf import settings

CONTENT_DIR = Path(settings.BASE_DIR) / "content" / "catalogue"

EXPECTED_COUNTRIES = {
    "TH", "MY", "SG", "ID", "VN", "KH", "NP", "BT", "IN", "LK",
    "MV", "AE", "TR", "SA", "EG", "KE", "TZ", "ZA", "FR", "IT",
}


def _files():
    metadata = {"images_manifest.json", "wiki_titles.json"}
    return sorted(
        path for path in CONTENT_DIR.glob("*.json")
        if path.name not in metadata
    )


def _load():
    return [(path.name, json.loads(path.read_text(encoding="utf-8"))) for path in _files()]


def test_twenty_countries_and_four_packages_each():
    data = _load()
    assert {entry["country"]["iso2"] for _, entry in data} == EXPECTED_COUNTRIES
    assert len(data) == 20
    for name, entry in data:
        assert len(entry["packages"]) == 4, name
        assert len({p["slug"] for p in entry["packages"]}) == 4, name
        assert len({p["code"] for p in entry["packages"]}) == 4, name
        assert len({p["name"] for p in entry["packages"]}) == 4, name
        assert len({p["image_query"] for p in entry["packages"]}) == 4, name


def test_all_eighty_packages_have_unique_global_identity_and_complete_content():
    data = _load()
    packages = [p for _, entry in data for p in entry["packages"]]
    assert len(packages) == 80
    assert len({p["slug"] for p in packages}) == 80
    assert len({p["code"] for p in packages}) == 80
    assert len({p["name"] for p in packages}) == 80
    for pkg in packages:
        sl = pkg["slug"]
        assert pkg["summary"] and len(pkg["summary"]) <= 280, sl
        assert pkg["description"] and len(pkg["description"]) >= 80, sl
        assert len(pkg["highlights"]) >= 4, sl
        assert len(pkg["inclusions"]) >= 4, sl
        assert len(pkg["exclusions"]) >= 4, sl
        assert pkg["best_season"] and pkg["traveller_types"], sl
        assert pkg["accommodation"] and pkg["important_information"], sl
        assert pkg["meta_title"] and len(pkg["meta_title"]) <= 160, sl
        assert pkg["meta_description"] and len(pkg["meta_description"]) <= 320, sl
        assert pkg["hero_image_alt"] and pkg["image_query"], sl
        assert pkg["sources"] and all(s.get("url") for s in pkg["sources"]), sl
        days = pkg["days"]
        assert len(days) >= 3, sl
        assert [d["day_number"] if "day_number" in d else i + 1
                for i, d in enumerate(days)] == list(range(1, len(days) + 1))
        for day in days:
            assert day["title"] and day["description"], sl
        assert set(pkg["destinations"]) <= {
            d["slug"] for d in next(e for _, e in data if pkg in e["packages"])["destinations"]
        }, sl


def test_country_destination_relationships_are_consistent():
    data = _load()
    for name, entry in data:
        country_slugs = {d["slug"] for d in entry["destinations"]}
        for pkg in entry["packages"]:
            assert set(pkg["destinations"]) <= country_slugs, f"{name}: {pkg['slug']}"
        for dest in entry["destinations"]:
            assert dest["short_description"] and dest["description"], dest["slug"]
            assert dest["best_season"] and dest["hero_image_alt"], dest["slug"]
            assert dest["image_query"], dest["slug"]


def test_package_themes_differ_within_each_country():
    data = _load()
    for name, entry in data:
        categories = Counter(p["category"] for p in entry["packages"])
        assert len(categories) >= 3, f"{name}: themes too similar: {categories}"
        durations = {len(p["days"]) for p in entry["packages"]}
        assert durations, name
