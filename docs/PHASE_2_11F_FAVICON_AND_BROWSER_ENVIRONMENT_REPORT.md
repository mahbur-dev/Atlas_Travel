# Phase 2.11F — Favicon Remediation & Browser Test Environment Investigation

## Scope
Limited implementation plus read-only investigation. No database, migration, .env, commit, push, or deployment changes. Hero SVG and footer gradient were not modified.

## Part A — Favicon

### Inspected files
- `templates/base.html` — favicon link is `<link rel="icon" href="{% static 'img/favicon.svg' %}" type="image/svg+xml">`; no `/favicon.ico` reference.
- `static/img/favicon.svg` — previously used rejected teal `#0f6f6c`, warm paper `#f7f4ee`, and gold `#e09e36`.
- `atlas/urls.py` — root URL configuration; no favicon route existed.
- `atlas/settings.py` — `STATIC_URL = "/static/"`, `STATICFILES_DIRS = [BASE_DIR / "static"]`; static files are served under `/static/`, so `/favicon.ico` had no handler.

### Changes made
1. `static/img/favicon.svg` — replaced rejected colours with approved Atlas Blue `#1C5CDD` (background) and White `#FFFFFF` (glyph and accent bar, with the accent bar at 70% opacity). The "A" mark shape and viewBox are unchanged, so the identity stays recognizable.
2. `atlas/urls.py` — added a top-level route `path("favicon.ico", RedirectView.as_view(url="/static/img/favicon.svg", permanent=False), name="favicon")`. This sits outside `i18n_patterns`, so `/favicon.ico` resolves for both English and Bengali pages. It is a safe minimal redirect rather than a 404.

The existing SVG favicon is preserved. No other icons or images were changed.

### Verification
- `GET /favicon.ico` returns `302 Found` with `Location: /static/img/favicon.svg` (valid redirect, not 404).
- `GET /static/img/favicon.svg` returns `200 image/svg+xml`.
- English page (`/en/`) and Bengali page (`/bn/`) both render `<link rel="icon" href="/static/img/favicon.svg" type="image/svg+xml">`.
- `manage.py check` passes with only the pre-existing `caches.W003` warning.
- `git diff --check` passes.

## Part B — Browser Test Environment

### Existing configuration
- `requirements.txt` pins `playwright==1.56.0`.
- `tests/test_browser_b2c.py` uses `playwright.sync_api`, launches Chromium with `--no-sandbox --disable-dev-shm-usage --disable-gpu`, and skips with a clear message when Chromium cannot start.
- The test module prepends shared libraries from `$ATLAS_INFRA/browserlibs` to `LD_LIBRARY_PATH` and points `FONTCONFIG_FILE` at `$ATLAS_INFRA/fontconfig/fonts.conf`.

### Exact missing executable
- Playwright 1.56.0 expects Chromium revision 1194.
- Expected headless-shell path: `/workspace/homes/bdc2441bbbe2116719f56778/.cache/ms-playwright/chromium_headless_shell-1194/chrome-linux/headless_shell`
- Expected browser path: `/workspace/homes/bdc2441bbbe2116719f56778/.cache/ms-playwright/chromium-1194/chrome-linux/chrome`
- Neither path exists; the `ms-playwright` cache directory is absent.
- The skip message recorded in Phase 2.11D matches: `BrowserType.launch: Executable doesn't exist at .../chromium_headless_shell-1194/chrome-linux/headless_shell`.

### Environment capability
- No system Chromium or Firefox binary is installed (`which chromium chromium-browser google-chrome firefox` returns nothing).
- The shared-library directory `$ATLAS_INFRA/browserlibs` is absent, so even after installing the browser binary the runtime libraries would still be missing.
- Network access to the Playwright download CDN is available (HTTP 307 redirect observed), so the browser binary can be downloaded.
- The project already provides `scripts/browser_libs_resolve.py` and `scripts/browser_libs_setup.sh` to fetch and extract the Debian shared libraries and fonts without root.

### Required change (not applied in this phase)
To un-skip the 18 browser tests, run these steps in order:
1. `.venv/bin/python -m playwright install chromium` (downloads Chromium, headless shell, and ffmpeg into the ms-playwright cache).
2. `bash scripts/browser_libs_setup.sh` (downloads and extracts the Debian shared libraries and Liberation fonts into `$ATLAS_INFRA/browserlibs` and `$ATLAS_INFRA/fontconfig`).

No packages or dependencies were installed during this phase, as required. Test assertions were not modified.

### Test results
- `tests/test_browser_b2c.py`: 18 skipped (Chromium unavailable). Not reported as passed.
- `tests/test_seo.py` and `tests/test_static_asset_versioning.py`: 21 passed.
- `manage.py check`: pass (only pre-existing `caches.W003`).
- `git diff --check`: pass.

## Remaining limitations
- The favicon is still an SVG served through a redirect for `/favicon.ico`; browsers that strictly require an ICO container may fetch the SVG. A native ICO file can be added later if a raster export is produced.
- The 18 browser tests remain skipped until the Chromium binary and shared libraries are installed using the steps above.
- Responsive breakpoints (1440/1024/768/390/360 px) and authenticated/data-dependent flows remain untested for the same reason.
- The hero SVG illustration palette was not changed in this phase (out of scope).

## Changed files
- `static/img/favicon.svg`
- `atlas/urls.py`

Report file: `docs/PHASE_2_11F_FAVICON_AND_BROWSER_ENVIRONMENT_REPORT.md`
