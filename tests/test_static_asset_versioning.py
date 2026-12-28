"""Cache-busting static asset URLs.

The base template must reference CSS and JavaScript with a stable content
query parameter so a deployment that changes a file gives browsers a new URL.
The version is derived from the file content by ``versioned_static`` and must
be identical on the English and Bengali pages.
"""
from __future__ import annotations

import re
from hashlib import sha256
from pathlib import Path

import pytest
from django.test import override_settings
from django.utils import translation

from apps.core.templatetags import atlas_static
from apps.core.templatetags.atlas_static import versioned_static

ROOT = Path(__file__).resolve().parent.parent
ASSET_PATTERN = re.compile(r'(?:href|src)="(/static/[^"]+\.(?:css|js)(?:\?[^"]*)?)"')


@pytest.fixture(autouse=True)
def _restore_active_language():
    """Keep a ``/bn/`` request from changing later tests in the same process."""
    previous = translation.get_language()
    yield
    if previous:
        translation.activate(previous)
    else:
        translation.deactivate()


@pytest.fixture(autouse=True)
def _isolated_static_version_cache():
    """Each test starts and ends with an empty content-hash cache."""
    atlas_static._asset_version.cache_clear()
    yield
    atlas_static._asset_version.cache_clear()


def _file_version(relative_path: str) -> str:
    data = (ROOT / "static" / relative_path).read_bytes()
    return sha256(data).hexdigest()[:12]


def _asset_urls(html: str) -> list[str]:
    return ASSET_PATTERN.findall(html)


def _temp_asset(monkeypatch, tmp_path, content: str = "body{}"):
    asset = tmp_path / "asset.css"
    asset.write_text(content, encoding="utf-8")
    monkeypatch.setattr(atlas_static.finders, "find", lambda path: str(asset))
    monkeypatch.setattr(atlas_static, "django_static", lambda path: "/static/css/asset.css")
    return asset


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "bn"])
def test_base_template_versions_every_css_and_js_asset(client, language):
    response = client.get(f"/{language}/")
    assert response.status_code == 200
    html = response.content.decode()
    urls = _asset_urls(html)

    expected_paths = {
        "/static/vendor/bootstrap.min.css",
        "/static/css/atlas-fonts.css",
        "/static/css/atlas.css",
        "/static/css/atlas-ui.css",
        "/static/vendor/bootstrap.bundle.min.js",
        "/static/vendor/htmx.min.js",
        "/static/vendor/alpine.min.js",
        "/static/js/atlas.js",
    }
    paths = {url.split("?", 1)[0] for url in urls}
    assert expected_paths <= paths

    for url in urls:
        path, _, query = url.partition("?")
        assert query == f"v={_file_version(path.removeprefix('/static/'))}", url


@pytest.mark.django_db
def test_english_and_bengali_pages_use_the_same_asset_versions(client):
    en_html = client.get("/en/").content.decode()
    bn_html = client.get("/bn/").content.decode()

    en_assets = {url.split("?", 1)[0]: url for url in _asset_urls(en_html)}
    bn_assets = {url.split("?", 1)[0]: url for url in _asset_urls(bn_html)}

    for path in ("/static/css/atlas.css", "/static/js/atlas.js"):
        assert path in en_assets
        assert en_assets[path].endswith(f"?v={_file_version(path.removeprefix('/static/'))}")
        assert en_assets[path] == bn_assets[path]


@override_settings(DEBUG=False)
@pytest.mark.django_db
def test_asset_urls_still_render_with_debug_false(client, settings):
    assert settings.DEBUG is False
    for language in ("en", "bn"):
        response = client.get(f"/{language}/")
        assert response.status_code == 200
        urls = _asset_urls(response.content.decode())
        by_path = {url.split("?", 1)[0]: url for url in urls}

        assert by_path["/static/css/atlas.css"] == (
            f"/static/css/atlas.css?v={_file_version('css/atlas.css')}"
        )
        assert by_path["/static/js/atlas.js"] == (
            f"/static/js/atlas.js?v={_file_version('js/atlas.js')}"
        )


@pytest.mark.parametrize(
    "external_url",
    [
        "https://cdn.example.com/assets/site.js",
        "http://cdn.example.com/assets/site.css",
        "//cdn.example.com/assets/site.js",
    ],
)
def test_external_urls_are_returned_unchanged(external_url):
    assert versioned_static(external_url) == external_url


def test_versioned_static_matches_file_content():
    css_version = _file_version("css/atlas.css")
    js_version = _file_version("js/atlas.js")

    assert versioned_static("css/atlas.css") == f"/static/css/atlas.css?v={css_version}"
    assert versioned_static("js/atlas.js") == f"/static/js/atlas.js?v={js_version}"


def test_versioned_static_leaves_missing_assets_unchanged():
    assert versioned_static("css/not-a-real-asset.css") == "/static/css/not-a-real-asset.css"


def test_existing_query_parameter_uses_ampersand(monkeypatch, tmp_path):
    asset = _temp_asset(monkeypatch, tmp_path, "body{color:red}")
    monkeypatch.setattr(
        atlas_static, "django_static", lambda path: "/static/css/asset.css?theme=dark"
    )
    expected_version = sha256(asset.read_bytes()).hexdigest()[:12]

    assert versioned_static("css/asset.css") == (
        f"/static/css/asset.css?theme=dark&v={expected_version}"
    )


def test_asset_content_changes_produce_a_new_hash(monkeypatch, tmp_path):
    asset = _temp_asset(monkeypatch, tmp_path, "body{color:red}")
    first = versioned_static("css/asset.css")
    first_hash = sha256(asset.read_bytes()).hexdigest()[:12]
    assert first == f"/static/css/asset.css?v={first_hash}"

    asset.write_text("body{color:blue}", encoding="utf-8")
    atlas_static._asset_version.cache_clear()
    second = versioned_static("css/asset.css")
    second_hash = sha256(asset.read_bytes()).hexdigest()[:12]

    assert second_hash != first_hash
    assert second == f"/static/css/asset.css?v={second_hash}"


def test_repeated_calls_use_the_cache(monkeypatch, tmp_path):
    calls = []

    def fake_find(path):
        calls.append(path)
        return str(tmp_path / "asset.css")

    (tmp_path / "asset.css").write_text("body{}", encoding="utf-8")
    monkeypatch.setattr(atlas_static.finders, "find", fake_find)
    monkeypatch.setattr(atlas_static, "django_static", lambda path: "/static/css/asset.css")

    first = versioned_static("css/asset.css")
    for _ in range(5):
        assert versioned_static("css/asset.css") == first

    assert len(calls) == 1
    assert atlas_static._asset_version.cache_info().hits == 5
    assert atlas_static._asset_version.cache_info().misses == 1
