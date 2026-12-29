"""Fetch genuine Wikimedia Commons images for the researched catalogue.

Each destination and package has a mapped Wikipedia article in
``content/catalogue/wiki_titles.json``. The script reads that article's lead
image through the Wikipedia pageimages API, checks the file's licence and
attribution through the Wikimedia Commons API, downloads a 1280px rendition to
the normal Atlas media folder, and records everything in
``content/catalogue/images_manifest.json``.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT_DIR = ROOT / "content" / "catalogue"
MEDIA_DIR = ROOT / "media"
MANIFEST_PATH = CONTENT_DIR / "images_manifest.json"
WIKI_MAP_PATH = CONTENT_DIR / "wiki_titles.json"
USER_AGENT = "AtlasTravelCatalogueFetcher/1.0 (https://atlastravel.mahburrahman.online/)"
ALLOWED_LICENSES = (
    "cc0", "public domain", "cc by", "cc-by", "cc by-sa", "cc by sa", "pd",
)
TAG_RE = re.compile(r"<[^>]+>")


def clean(value: str) -> str:
    return html.unescape(TAG_RE.sub("", value or "")).strip()


def api_get(base: str, params: dict) -> dict:
    url = base + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                data = json.loads(response.read().decode("utf-8"))
            if "error" in data:
                raise RuntimeError(data["error"].get("info", "API error"))
            return data
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 + attempt * 2)
    return {}


def meta(extmetadata: dict, key: str) -> str:
    return clean((extmetadata.get(key) or {}).get("value", ""))


def resolve_map(query: dict) -> dict:
    """Apply API title normalisation and redirects to requested titles."""
    alias = {}
    for row in query.get("normalized", []) or []:
        alias[row["from"]] = row["to"]
    for row in query.get("redirects", []) or []:
        alias[row["from"]] = row["to"]
    return alias


def resolve_title(title: str, alias: dict) -> str:
    seen = set()
    current = title
    while current in alias and current not in seen:
        seen.add(current)
        current = alias[current]
    return current


def collect_items(include_destinations: bool, include_packages: bool) -> list[dict]:
    mapping = json.loads(WIKI_MAP_PATH.read_text(encoding="utf-8"))
    items = []
    for path in sorted(CONTENT_DIR.glob("*.json")):
        if path.name in ("images_manifest.json", "wiki_titles.json"):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if include_destinations:
            for dest in data["destinations"]:
                key = f"destination:{dest['slug']}"
                items.append({
                    "kind": "destination", "slug": dest["slug"], "key": key,
                    "wiki_title": mapping[key], "target": MEDIA_DIR / "destinations" / f"{dest['slug']}.jpg",
                    "country": data["country"]["iso2"],
                })
        if include_packages:
            for pkg in data["packages"]:
                key = f"package:{pkg['slug']}"
                items.append({
                    "kind": "package", "slug": pkg["slug"], "key": key,
                    "wiki_title": mapping[key], "target": MEDIA_DIR / "packages" / f"{pkg['slug']}.jpg",
                    "country": data["country"]["iso2"],
                })
    return items


def batch(rows: list, size: int = 20):
    for index in range(0, len(rows), size):
        yield rows[index:index + size]


def resolve_wiki_images(items: list[dict]) -> dict:
    """Return {key: {pageimage, wiki_title_resolved, thumbnail}} for items."""
    results = {}
    for chunk in batch(items, 20):
        titles = "|".join(item["wiki_title"] for item in chunk)
        data = api_get("https://en.wikipedia.org/w/api.php", {
            "action": "query", "format": "json", "formatversion": "2",
            "redirects": "1", "titles": titles, "prop": "pageimages",
            "pithumbsize": "1280", "pilicense": "free",
        })
        query = data.get("query", {})
        alias = resolve_map(query)
        pages = {page["title"]: page for page in query.get("pages", [])}
        for item in chunk:
            resolved = resolve_title(item["wiki_title"], alias)
            page = pages.get(resolved)
            if not page or page.get("missing") or not page.get("pageimage"):
                continue
            source = (page.get("thumbnail") or {}).get("source", "")
            file_name = page["pageimage"]
            low = file_name.lower()
            if not low.endswith((".jpg", ".jpeg")) or not source.startswith("http"):
                continue
            results[item["key"]] = {
                "pageimage": file_name,
                "wiki_title_resolved": page["title"],
                "thumbnail": source.split("?")[0],
            }
        time.sleep(0.3)
    return results


def resolve_licenses(items: list[dict], wiki: dict) -> dict:
    """Return {key: attribution dict} from the Commons API."""
    results = {}
    for chunk in batch([i for i in items if i["key"] in wiki], 20):
        titles = "|".join("File:" + wiki[item["key"]]["pageimage"] for item in chunk)
        data = api_get("https://commons.wikimedia.org/w/api.php", {
            "action": "query", "format": "json", "formatversion": "2",
            "titles": titles, "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "1280",
        })
        query = data.get("query", {})
        alias = resolve_map(query)
        pages = {page["title"]: page for page in query.get("pages", [])}
        for item in chunk:
            info_meta = wiki[item["key"]]
            requested = "File:" + info_meta["pageimage"]
            resolved = resolve_title(requested, alias)
            page = pages.get(resolved)
            if not page or page.get("missing"):
                continue
            info = (page.get("imageinfo") or [{}])[0]
            if info.get("mime") != "image/jpeg":
                continue
            width, height = info.get("width", 0), info.get("height", 0)
            if width < 800 or height < 500:
                continue
            ext = info.get("extmetadata") or {}
            license_name = meta(ext, "LicenseShortName")
            if not any(allowed in license_name.lower() for allowed in ALLOWED_LICENSES):
                continue
            download_url = info.get("thumburl") or info.get("url")
            if not download_url:
                continue
            results[item["key"]] = {
                "title": page["title"],
                "width": width, "height": height,
                "license": license_name,
                "license_url": meta(ext, "LicenseUrl"),
                "author": meta(ext, "Artist") or "Wikimedia Commons contributor",
                "credit": meta(ext, "Credit"),
                "description": meta(ext, "ImageDescription")[:300],
                "page_url": info.get("descriptionurl") or "",
                "original_url": info.get("url") or "",
                "download_url": download_url,
            }
        time.sleep(0.3)
    return results


def download(url: str, target: Path) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response:
        content = response.read()
    if not content.startswith(b"\xff\xd8\xff"):
        raise ValueError("Downloaded file is not a JPEG")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return content


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--kinds", choices=["all", "packages", "destinations"], default="all")
    args = parser.parse_args()

    manifest: dict[str, dict] = {}
    if MANIFEST_PATH.exists() and not args.refresh:
        for row in json.loads(MANIFEST_PATH.read_text(encoding="utf-8")):
            if row.get("status") == "downloaded":
                manifest[f"{row['kind']}:{row['slug']}"] = row

    items = collect_items(args.kinds in ("all", "destinations"), args.kinds in ("all", "packages"))
    pending = [
        item for item in items
        if not (item["key"] in manifest and item["target"].is_file()
                and manifest[item["key"]].get("status") == "downloaded")
    ]
    print(f"Items: {len(items)}, pending: {len(pending)}", flush=True)

    wiki = resolve_wiki_images(pending)
    licenses = resolve_licenses(pending, wiki)

    used_titles = {
        row["title"].lower() for row in manifest.values()
        if row.get("status") == "downloaded"
    }
    downloaded, failed = 0, []
    for item in pending:
        key = item["key"]
        info = licenses.get(key)
        if info is None:
            failed.append((key, "no free JPEG lead image found or licence not allowed"))
            continue
        if info["title"].lower() in used_titles:
            failed.append((key, f"duplicate image title {info['title']}"))
            continue
        try:
            content = download(info["download_url"], item["target"])
        except Exception as exc:  # noqa: BLE001
            failed.append((key, f"download failed: {exc}"))
            continue
        used_titles.add(info["title"].lower())
        manifest[key] = {
            "kind": item["kind"], "slug": item["slug"], "country": item["country"],
            "wiki_title": wiki[key]["wiki_title_resolved"],
            "status": "downloaded",
            "local_path": str(item["target"].relative_to(ROOT)),
            "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
            **info,
        }
        downloaded += 1
        print(f"[{downloaded}] {key}: {info['title']} ({info['license']})", flush=True)

    rows = sorted(manifest.values(), key=lambda r: (r["kind"], r["country"], r["slug"]))
    MANIFEST_PATH.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Done. downloaded_this_run={downloaded}, manifest={len(rows)}, failed={len(failed)}")
    for key, reason in failed:
        print(f"FAILED {key}: {reason}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
