"""Accessibility audit: axe-core (WCAG 2.0/2.1 A + AA) plus manual spot checks.

The browser is Playwright's Chromium; axe-core is injected from the local npm
install so no network access is needed at run time.

    FONTCONFIG_FILE=$HOME/atlas-infra/fontconfig/fonts.conf \
    LD_LIBRARY_PATH=$HOME/atlas-infra/browserlibs/usr/lib/x86_64-linux-gnu \
    MYSQL_DATABASE=atlas_r3 \
    AXE_PATH=$HOME/atlas-infra/a11y/node_modules/axe-core/axe.min.js \
    .venv/bin/python scripts/a11y_audit.py

Writes ``artifacts/qa/a11y/axe.json`` and a Markdown summary. Exit code is 1
when a serious or critical violation is found, so the run is a real gate.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "atlas.settings")

import django  # noqa: E402

django.setup()

from playwright.sync_api import sync_playwright  # noqa: E402

BASE = os.environ.get("QA_BASE_URL", "http://127.0.0.1:8000")
OUT = ROOT / "artifacts" / "qa" / "a11y"
OUT.mkdir(parents=True, exist_ok=True)
AXE_PATH = Path(
    os.environ.get("AXE_PATH", Path.home() / "atlas-infra/a11y/node_modules/axe-core/axe.min.js")
)
TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]


def public_pages() -> list[tuple[str, str]]:
    """(label, path) pairs: the public surfaces a visitor or crawler can reach."""
    from apps.destinations.models import Destination
    from apps.hotels.models import Hotel, HotelStatus
    from apps.packages.models import Package, PackageStatus

    package = Package.objects.filter(status=PackageStatus.PUBLISHED).first()
    destination = Destination.objects.filter(is_active=True).first()
    hotel = Hotel.objects.filter(status=HotelStatus.ACTIVE).first()

    pages: list[tuple[str, str]] = []
    for lang in ("en", "bn"):
        pages.extend([
            (f"{lang} home", f"/{lang}/"),
            (f"{lang} destinations", f"/{lang}/destinations/"),
            (f"{lang} packages", f"/{lang}/packages/"),
            (f"{lang} hotels", f"/{lang}/hotels/"),
            (f"{lang} hotel search", f"/{lang}/hotels/?q=beach"),
            (f"{lang} destination search", f"/{lang}/destinations/?q=bangkok"),
            (f"{lang} login", f"/{lang}/accounts/login/"),
            (f"{lang} signup", f"/{lang}/accounts/signup/"),
            (f"{lang} quote request", f"/{lang}/quotes/request/"),
        ])
        if destination:
            pages.append((f"{lang} destination detail", f"/{lang}/destinations/{destination.slug}/"))
        if package:
            pages.append((f"{lang} package detail", f"/{lang}/packages/{package.slug}/"))
        if hotel:
            pages.append((f"{lang} hotel detail", f"/{lang}/hotels/{hotel.slug}/"))
    return pages


MANUAL_JS = r"""
() => {
  const q = (sel) => document.querySelector(sel);
  const skip = q('a[href^="#"]');
  const h1s = [...document.querySelectorAll('h1')];
  const forms = [...document.querySelectorAll('form')];
  const unlabelled = forms.flatMap((form) =>
    [...form.querySelectorAll('input:not([type=hidden]):not([type=submit]), select, textarea')]
      .filter((el) => {
        const id = el.getAttribute('id');
        if (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby')) return false;
        if (id && document.querySelector(`label[for="${CSS.escape(id)}"]`)) return false;
        if (el.closest('label')) return false;
        return true;
      })
      .map((el) => el.name || el.id || el.tagName)
  );
  const lang = document.documentElement.getAttribute('lang');
  const reducedMotion = [...document.styleSheets].some((sheet) => {
    try {
      return [...sheet.cssRules].some((r) => r.conditionText && r.conditionText.includes('prefers-reduced-motion'));
    } catch (e) { return false; }
  });
  return {
    lang,
    skip_link: Boolean(skip && skip.textContent.trim()),
    h1_count: h1s.length,
    h1_text: h1s.length ? h1s[0].textContent.trim().slice(0, 80) : '',
    unlabelled_fields: unlabelled,
    reduced_motion_css: reducedMotion,
  };
}
"""

FOCUS_JS = r"""
() => {
  const link = document.querySelector('nav a, main a, header a');
  if (!link) return null;
  link.focus();
  const s = getComputedStyle(link);
  return {
    outline_style: s.outlineStyle,
    outline_width: s.outlineWidth,
    box_shadow: s.boxShadow,
    text: link.textContent.trim().slice(0, 40),
  };
}
"""

TOUCH_JS = r"""
() => {
  const small = [];
  for (const el of document.querySelectorAll('a, button, input[type=submit], [role=button]')) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (r.height < 24 || r.width < 24) {
      small.push({ text: (el.textContent || el.value || '').trim().slice(0, 40),
                   w: Math.round(r.width), h: Math.round(r.height) });
    }
  }
  return small.slice(0, 20);
}
"""


def audit() -> dict:
    report: dict = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "base_url": BASE,
        "axe_version": None,
        "tags": TAGS,
        "pages": [],
    }
    axe_source = AXE_PATH.read_text(encoding="utf-8")

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        desktop = browser.new_context(viewport={"width": 1440, "height": 900})
        mobile = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)

        for label, path in public_pages():
            url = f"{BASE}{path}"
            page = desktop.new_page()
            response = page.goto(url, wait_until="networkidle")
            status = response.status if response else None
            page.add_script_tag(content=axe_source)
            version = page.evaluate("() => axe.version")
            report["axe_version"] = version
            result = page.evaluate(
                """(tags) => axe.run(document, {runOnly: {type: 'tag', values: tags},
                                            resultTypes: ['violations']})""",
                TAGS,
            )
            manual = page.evaluate(MANUAL_JS)
            focus = page.evaluate(FOCUS_JS)

            entry = {
                "label": label,
                "path": path,
                "status": status,
                "manual": manual,
                "focus": focus,
                "violations": [
                    {
                        "id": v["id"],
                        "impact": v["impact"],
                        "help": v["help"],
                        "nodes": [
                            {"target": n["target"], "summary": n["failureSummary"][:300]}
                            for n in v["nodes"][:8]
                        ],
                        "node_count": len(v["nodes"]),
                    }
                    for v in result["violations"]
                ],
            }
            page.close()

            if label.startswith("en home") or label.startswith("bn home"):
                mpage = mobile.new_page()
                mpage.goto(url, wait_until="networkidle")
                entry["small_touch_targets"] = mpage.evaluate(TOUCH_JS)
                mpage.close()

            report["pages"].append(entry)

        desktop.close()
        mobile.close()
        browser.close()
    return report


def summarise(report: dict) -> tuple[str, int]:
    serious = 0
    lines = ["# Accessibility audit (axe-core)", ""]
    lines.append(f"- Generated: {report['generated_at']}")
    lines.append(f"- axe-core: {report['axe_version']}")
    lines.append(f"- Rules: {', '.join(report['tags'])}")
    lines.append("")
    lines.append("| Page | HTTP | Violations | Serious/Critical |")
    lines.append("| --- | --- | --- | --- |")
    for page in report["pages"]:
        counts: dict[str, int] = {}
        for violation in page["violations"]:
            counts[violation["impact"]] = counts.get(violation["impact"], 0) + 1
            if violation["impact"] in {"serious", "critical"}:
                serious += 1
        flag = counts.get("serious", 0) + counts.get("critical", 0)
        lines.append(
            f"| {page['label']} | {page['status']} | {len(page['violations'])} | {flag} |"
        )
    lines.append("")
    for page in report["pages"]:
        if page["violations"]:
            lines.append(f"## {page['label']} ({page['path']})")
            for violation in page["violations"]:
                lines.append(
                    f"- **{violation['id']}** ({violation['impact']}, "
                    f"{violation['node_count']} node(s)): {violation['help']}"
                )
                for node in violation["nodes"][:3]:
                    lines.append(f"  - `{node['target']}` — {node['summary'].splitlines()[0][:160]}")
            lines.append("")
    manual_issues = []
    for page in report["pages"]:
        manual = page["manual"]
        if manual["unlabelled_fields"]:
            manual_issues.append(
                f"- {page['label']}: unlabelled fields {manual['unlabelled_fields'][:5]}"
            )
        if page["status"] == 200 and manual["h1_count"] != 1:
            manual_issues.append(f"- {page['label']}: {manual['h1_count']} h1 elements")
        if page["label"].startswith("bn ") and manual["lang"] != "bn":
            manual_issues.append(f"- {page['label']}: html lang is {manual['lang']!r}")
        if not manual["skip_link"]:
            manual_issues.append(f"- {page['label']}: no skip link")
    lines.append("## Manual checks")
    lines.append("")
    lines.extend(manual_issues or ["- All checks passed."])
    return "\n".join(lines) + "\n", serious


def main() -> int:
    report = audit()
    (OUT / "axe.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    markdown, serious = summarise(report)
    (OUT / "axe-summary.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    print(f"serious/critical violations: {serious}")
    return 1 if serious else 0


if __name__ == "__main__":
    raise SystemExit(main())
