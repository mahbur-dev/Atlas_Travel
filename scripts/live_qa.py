"""Round 3 live HTTP audit: SEO head tags, Bengali catalogue rendering and fallback.

Every check requests the running development server over real HTTP (no test client)
so the assertions cover what a browser actually receives: canonical links,
hreflang alternates, Open Graph, JSON-LD, robots rules, the sitemap, Bengali
catalogue strings on rendered pages, English fallback when a Bengali value is
missing, and the language-switch POST.

Run with MySQL/Redis and the dev server up:

    MYSQL_DATABASE=atlas_r3 .venv/bin/python scripts/live_qa.py
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from http.cookiejar import CookieJar
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "atlas.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402

from apps.destinations.models import Attraction, Destination  # noqa: E402
from apps.hotels.models import Hotel, RoomType  # noqa: E402
from apps.packages.models import Package, PackageDay, PackageVersion, VersionStatus  # noqa: E402
from scripts.bn_ui import UI  # noqa: E402

BASE = os.environ.get("QA_BASE_URL", "http://127.0.0.1:8000")
OUT = ROOT / "artifacts" / "qa" / "live"
OUT.mkdir(parents=True, exist_ok=True)
XHTML = "{http://www.w3.org/1999/xhtml}link"
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
SITE = settings.ATLAS_SITE_URL.rstrip("/")

checks: list[dict] = []


class Jar(urllib.request.HTTPCookieProcessor):
    pass


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))


def fetch(url: str, opener: urllib.request.OpenerDirector | None = None,
          data: bytes | None = None, headers: dict | None = None):
    opener = opener or _opener()
    request = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with opener.open(request, timeout=30) as response:
            return response.status, response.read().decode("utf-8", "replace"), response.geturl()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace"), url


def check(name: str, url: str, fn) -> bool:
    status, html, final = fetch(url)
    try:
        ok, detail = fn(status, html)
    except AssertionError as exc:  # noqa: BLE001 - a failed expectation is data
        ok, detail = False, str(exc)
    checks.append({"check": name, "url": url, "status": status,
                   "ok": bool(ok), "detail": detail or ""})
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f" — {detail}"), flush=True)
    return bool(ok)


def jsonld(html: str) -> list[dict]:
    blocks: list[dict] = []
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S):
        parsed = json.loads(raw)
        blocks.extend(parsed if isinstance(parsed, list) else [parsed])
    return blocks


def head(html: str) -> dict:
    def one(pattern: str) -> str:
        found = re.search(pattern, html)
        return found.group(1) if found else ""

    return {
        "canonical": one(r'<link rel="canonical" href="([^"]+)">'),
        "lang": one(r'<html lang="([a-zA-Z-]+)"'),
        "robots": one(r'<meta name="robots" content="([^"]+)">'),
        "og_url": one(r'<meta property="og:url" content="([^"]+)">'),
        "og_image": one(r'<meta property="og:image" content="([^"]+)">'),
        "og_locale": one(r'<meta property="og:locale" content="([^"]+)">'),
        "description": one(r'<meta name="description" content="([^"]*)"'),
        "hreflang": dict(re.findall(
            r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', html)),
    }


def page(*parts: str) -> str:
    return BASE + "".join(parts)


def expect(html: str, needle: str, label: str) -> None:
    assert needle, f"{label}: expected string is empty — data missing in the fixture"
    assert needle in html, f"{label}: {needle!r} not rendered"


def main() -> int:
    published = PackageVersion.objects.filter(status=VersionStatus.PUBLISHED)
    package_version = (
        published.exclude(package__name_bn="").order_by("-created_at").first()
        or published.select_related("package").order_by("-created_at").first()
        or PackageVersion.objects.select_related("package").first()
    )
    package = package_version.package
    day = PackageDay.objects.filter(version=package_version).order_by("day_number").first()
    destination = Destination.objects.filter(is_active=True).exclude(
        short_description_bn="").order_by("id").first() or Destination.objects.first()
    hotel = (Hotel.objects.exclude(name_bn="").order_by("id").first()
             or Hotel.objects.first())
    room = RoomType.objects.filter(hotel=hotel).exclude(name_bn="").first() or RoomType.objects.filter(hotel=hotel).first()
    attraction = Attraction.objects.exclude(name_bn="").first()

    package_uri = f"/packages/{package.slug}/"
    destination_uri = f"/destinations/{destination.slug}/"
    hotel_uri = f"/hotels/{hotel.slug}/"

    # ---------------------------------------------------------------- SEO
    def home_en(status, html):
        assert status == 200, f"status {status}"
        h = head(html)
        assert h["lang"] == "en", f"lang {h['lang']}"
        assert h["canonical"] == f"{SITE}/en/", f"canonical {h['canonical']}"
        assert h["hreflang"].get("en") == f"{SITE}/en/", "hreflang en"
        assert h["hreflang"].get("bn") == f"{SITE}/bn/", "hreflang bn"
        assert h["hreflang"].get("x-default") == f"{SITE}/en/", "hreflang x-default"
        assert h["og_url"] == f"{SITE}/en/", "og:url"
        assert h["og_image"].startswith(("http://", "https://")), "og:image"
        assert h["description"], "meta description"
        types = {b.get("@type") for b in jsonld(html)}
        assert types & {"Organization", "TravelAgency"}, \
            f"jsonld types {sorted(t for t in types if t)}"
        return True, "canonical, hreflang, OG and TravelAgency/Organization JSON-LD"

    def home_bn(status, html):
        assert status == 200, f"status {status}"
        h = head(html)
        assert h["lang"] == "bn", f"lang {h['lang']}"
        assert h["canonical"] == f"{SITE}/bn/", f"canonical {h['canonical']}"
        assert h["og_locale"] == "bn_BD", f"og:locale {h['og_locale']}"
        assert UI["Packages"] in html, "Bengali nav for Packages not rendered"
        assert UI["Hotels"] in html, "Bengali nav for Hotels not rendered"
        return True, "Bengali page is self-canonical and renders Bengali navigation"

    def package_en(status, html):
        assert status == 200, f"status {status}"
        h = head(html)
        assert h["canonical"] == f"{SITE}/en{package_uri}", f"canonical {h['canonical']}"
        assert h["hreflang"].get("bn") == f"{SITE}/bn{package_uri}", "hreflang bn"
        blocks = jsonld(html)
        types = {b.get("@type") for b in blocks}
        assert {"Product", "BreadcrumbList"} <= types, f"jsonld {sorted(t for t in types if t)}"
        product = next(b for b in blocks if b.get("@type") == "Product")
        assert product["offers"]["priceCurrency"] == "BDT", "currency"
        assert str(product["offers"]["price"]), "price"
        assert "aggregateRating" not in json.dumps(blocks), "invented ratings"
        assert h["og_url"] == f"{SITE}/en{package_uri}", "og:url"
        return True, f"Product JSON-LD price {product['offers']['price']} BDT"

    def package_bn(status, html):
        assert status == 200, f"status {status}"
        h = head(html)
        assert h["lang"] == "bn", f"lang {h['lang']}"
        assert h["canonical"] == f"{SITE}/bn{package_uri}", f"canonical {h['canonical']}"
        expect(html, package.name_bn, "Bengali package name")
        if day is not None and day.title_bn:
            expect(html, day.title_bn, f"Bengali itinerary day {day.day_number}")
        return True, f"package «{package.name_bn}» and day {getattr(day, 'day_number', '—')} in Bengali"

    def destination_bn(status, html):
        assert status == 200, f"status {status}"
        expect(html, destination.name_bn, "Bengali destination name")
        if destination.short_description_bn:
            expect(html, destination.short_description_bn, "Bengali destination summary")
        return True, f"destination «{destination.name_bn}» in Bengali"

    def hotel_bn(status, html):
        assert status == 200, f"status {status}"
        expect(html, hotel.name_bn, "Bengali hotel name")
        if hotel.short_description_bn:
            expect(html, hotel.short_description_bn, "Bengali hotel summary")
        if room is not None and room.name_bn:
            expect(html, room.name_bn, "Bengali room type")
        return True, f"hotel «{hotel.name_bn}» and room «{getattr(room, 'name_bn', '—')}» in Bengali"

    def sitemap(status, body):
        assert status == 200, f"status {status}"
        root = ET.fromstring(body)
        urls = list(root.iter(f"{SITEMAP_NS}url"))
        assert urls, "no <url> entries"
        alternates = [link for url in urls for link in url.iter(XHTML)]
        assert alternates, f"no xhtml:link alternates in {len(urls)} URLs"
        codes = {alt.get("hreflang") for alt in alternates}
        assert {"en", "bn", "x-default"} <= codes, f"hreflang codes {sorted(c or '?' for c in codes)}"
        assert all((alt.get("href") or "").startswith(SITE) for alt in alternates), \
            "alternate href not on the canonical host"
        assert all(set("en bn x-default".split()) <= {a.get("hreflang") for a in url.iter(XHTML)}
                   for url in urls), "a URL lacks the reciprocal alternate set"
        locs = [(loc.text or "") for loc in root.findall(f".//{SITEMAP_NS}loc")]
        assert any(loc.startswith(f"{SITE}/bn/") for loc in locs), "no Bengali URL in sitemap"
        private = [loc for loc in locs if re.search(r"/(accounts|dashboard|admin|bookings/my|payments)/", loc)]
        assert not private, f"private URLs in sitemap: {private[:3]}"
        return True, f"{len(locs)} URLs, {len(alternates)} xhtml alternates"

    def robots(status, body):
        assert status == 200, f"status {status}"
        assert re.search(r"(?m)^Sitemap:\s*\S+/sitemap\.xml$", body), "no Sitemap line"
        assert "Allow: /quotes/request/" in body, "public quote request not allowed"
        for path in ("/admin/", "/accounts/", "/dashboard/", "/portal/",
                     "/booking/", "/payments/", "/agency/", "/quotes/", "/api/"):
            assert f"Disallow: {path}" in body, f"no Disallow for {path}"
        return True, "sitemap reference, public quote allow and private Disallow rules"

    def noindex(status, html):
        assert status == 200, f"status {status}"
        assert head(html)["robots"].startswith("noindex"), f"robots {head(html)['robots']}"
        return True, "robots noindex on a private page"

    check("SEO home /en/", page("/en/"), home_en)
    check("SEO home /bn/", page("/bn/"), home_bn)
    check("SEO package /en/", page("/en", package_uri), package_en)
    check("SEO sitemap.xml", page("/sitemap.xml"), sitemap)
    check("SEO robots.txt", page("/robots.txt"), robots)
    check("SEO private login noindex", page("/en/accounts/login/"), noindex)

    # ------------------------------------------------------------ Bengali
    check("BN package detail", page("/bn", package_uri), package_bn)
    check("BN destination detail", page("/bn", destination_uri), destination_bn)
    check("BN hotel detail", page("/bn", hotel_uri), hotel_bn)

    # ------------------------------------------------- English fallback
    original = destination.name_bn
    destination.name_bn = ""
    destination.save(update_fields=["name_bn"])
    try:
        fallback_ok = check("BN fallback to English", page("/bn", destination_uri),
                            lambda status, html: (
                                _assert(status == 200, f"status {status}") or
                                _assert(destination.name in html,
                                        "English name not shown when Bengali is blank") or
                                _assert(not destination.name_bn, "blank fixture") or
                                (True, f"blank Bengali name falls back to «{destination.name}»")))
    finally:
        destination.name_bn = original
        destination.save(update_fields=["name_bn"])
    assert fallback_ok, "fallback check failed"

    # ------------------------------------------------- language switch
    opener = _opener()
    _, form_html, _ = fetch(page("/en/packages/"), opener)
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', form_html)
    assert token, "the language form does not carry a CSRF token"
    form = urllib.parse.urlencode({
        "csrfmiddlewaretoken": token.group(1),
        "language": "bn",
        "next": "/bn/packages/",
    }).encode()
    status, _, final = fetch(
        page("/i18n/setlang/"), opener, data=form,
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "Referer": page("/en/packages/")})
    switch_ok = status in (200, 302) and final.rstrip("/").endswith("/bn/packages")
    checks.append({"check": "Language switch POST /i18n/setlang/", "url": page("/i18n/setlang/"),
                   "status": status, "ok": switch_ok,
                   "detail": f"redirected to {final}"})
    print(("PASS " if switch_ok else "FAIL ") + f"Language switch -> {final}", flush=True)
    status, html, _ = fetch(page("/bn/packages/"), opener)
    switched_render = status == 200 and head(html)["lang"] == "bn" and UI["Packages"] in html
    checks.append({"check": "Bengali session renders Bengali after switch",
                   "url": page("/bn/packages/"), "status": status, "ok": switched_render,
                   "detail": "lang=bn with Bengali navigation" if switched_render else "not Bengali"})
    print(("PASS " if switched_render else "FAIL ") + "Bengali session after switch", flush=True)

    # --------------------------------------------------- catalogue coverage
    coverage = {
        "destinations": (Destination.objects.exclude(name_bn="").count(), Destination.objects.count()),
        "hotels": (Hotel.objects.exclude(name_bn="").count(), Hotel.objects.count()),
        "room_types": (RoomType.objects.exclude(name_bn="").count(), RoomType.objects.count()),
        "packages": (Package.objects.exclude(name_bn="").count(), Package.objects.count()),
    }
    coverage_rows = []
    for label, (translated, total) in coverage.items():
        pct = round(100 * translated / total, 1) if total else 0.0
        coverage_rows.append({"kind": label, "translated": translated, "total": total,
                              "percent": pct})
        print(f"COVERAGE {label}: {translated}/{total} ({pct}%)", flush=True)

    failed = [c for c in checks if not c["ok"]]
    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "base_url": BASE,
        "site_url": SITE,
        "database": os.environ.get("MYSQL_DATABASE", ""),
        "checks": checks,
        "summary": {"checks": len(checks), "passed": len(checks) - len(failed),
                    "failed": len(failed)},
        "bengali_coverage": coverage_rows,
        "fixtures": {
            "package": package.slug, "package_status": package_version.status,
            "destination": destination.slug, "hotel": hotel.slug,
            "room_type": room.id, "attraction": getattr(attraction, "slug", None),
        },
    }
    (OUT / "live-qa.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    (OUT / "live-qa.md").write_text(_markdown(report), encoding="utf-8")
    print(json.dumps(report["summary"]), flush=True)
    return 0 if not failed else 1


def _assert(condition, message: str):
    if not condition:
        raise AssertionError(message)
    return None


def _markdown(report: dict) -> str:
    lines = [
        "# Round 3 live HTTP audit",
        "",
        f"Generated {report['generated_at']} against `{report['base_url']}` "
        f"(site URL `{report['site_url']}`, database `{report['database']}`).",
        "",
        "## Checks",
        "",
        "| # | Check | HTTP | Result | Detail |",
        "|---|-------|------|--------|--------|",
    ]
    for index, row in enumerate(report["checks"], start=1):
        status = "PASS" if row["ok"] else "FAIL"
        detail = row["detail"].replace("|", "\\|")
        lines.append(f"| {index} | {row['check']} | {row['status']} | {status} | {detail} |")
    lines += ["", "## Bengali catalogue coverage", "",
              "| Kind | Bengali | Total | Coverage |", "|------|---------|-------|----------|"]
    for row in report["bengali_coverage"]:
        lines.append(f"| {row['kind']} | {row['translated']} | {row['total']} | {row['percent']}% |")
    summary = report["summary"]
    lines += ["", f"**Result:** {summary['passed']}/{summary['checks']} checks passed, "
                  f"{summary['failed']} failed.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
