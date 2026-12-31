# Phase 2.11G — Browser Environment Setup Pre-Check

## Scope
Read-only investigation only. No application code, tests, `.env`, database, migration, package, or dependency changes were made. No setup, install, commit, push, or deployment command was executed. All unrelated working-tree changes are preserved.

## 1. Playwright version and required Chromium revision

- Playwright Python package: `1.56.0` (pinned in `requirements.txt`).
- Playwright driver: `1.56.0`.
- Required browsers from `playwright/driver/package/browsers.json`:
  - `chromium` revision `1194`, browser version `141.0.7390.37`
  - `chromium-headless-shell` revision `1194`, browser version `141.0.7390.37`
- `chromium-tip-of-tree` (revision `1371`) is **not** installed by default and is not needed.

## 2. Exact missing executable

- Expected headless shell: `/workspace/homes/bdc2441bbbe2116719f56778/.cache/ms-playwright/chromium_headless_shell-1194/chrome-linux/headless_shell`
- Expected browser binary: `/workspace/homes/bdc2441bbbe2116719f56778/.cache/ms-playwright/chromium-1194/chrome-linux/chrome`
- Expected ffmpeg: `/workspace/homes/bdc2441bbbe2116719f56778/.cache/ms-playwright/ffmpeg-1011`
- None of these paths exist. The `ms-playwright` cache directory is absent.
- `tests/test_browser_b2c.py` collects 18 tests, all of which skip at fixture setup with `BrowserType.launch: Executable doesn't exist at .../chromium_headless_shell-1194/chrome-linux/headless_shell`.
- No system Chromium/Firefox binary is installed (`chromium`, `chromium-browser`, `google-chrome`, `firefox` not found).

## 3. Environment capability (before any install)

- User: `fbbdc2441bbbe2116719f56778` (uid 199076577), group `freebuff`. Not root.
- `sudo` exists but cannot elevate: "no new privileges" flag is set, so `sudo` fails. **`playwright install --with-deps` (which calls `sudo apt-get`) will not work.**
- Home directory `$HOME` = `/workspace/homes/bdc2441bbbe2116719f56778` is writable (verified by creating and removing a test file).
- `$HOME/.cache` is writable; `ms-playwright` directory can be created there.
- Disk: filesystem `/workspace` is 12 GB total, 4.3 GB used, 6.8 GB available (39% used). The home directory is currently ~954 MB.
- Required shared libraries are **not** present system-wide (`libnss3`, `libnspr4`, `libatk-1.0`, `libgbm`, `libxkbcommon`, `libdbus-1`, `libfontconfig`, `libfreetype` all missing; no `/etc/fonts/fonts.conf`). The project's `scripts/browser_libs_setup.sh` / `browser_libs_resolve.py` path is therefore required.
- Network access confirmed:
  - Playwright CDN returns HTTP 307 redirect to `playwright.download.prss.microsoft.com`, which returns HTTP 200 with content lengths (see section 4).
  - Debian mirror `deb.debian.org` returns HTTP 200 for a sample `.deb`.

## 4. `playwright install chromium` (dry run, not executed)

Command as documented by the project: `.venv/bin/python -m playwright install chromium` (equivalent to `.venv/bin/playwright install chromium`).

Dry-run result (`.venv/bin/playwright install chromium --dry-run`):

| Browser | Revision | Install location | Download URL | Size (Content-Length) |
|---|---|---|---|---|
| `chromium` | 1194 | `$HOME/.cache/ms-playwright/chromium-1194` | `.../chromium/1194/chromium-linux.zip` | 182,333,649 bytes (~174 MB) |
| `chromium-headless-shell` | 1194 | `$HOME/.cache/ms-playwright/chromium_headless_shell-1194` | `.../chromium/1194/chromium-headless-shell-linux.zip` | 109,380,198 bytes (~104 MB) |
| `ffmpeg` | 1011 | `$HOME/.cache/ms-playwright/ffmpeg-1011` | `.../ffmpeg/1011/ffmpeg-linux.zip` | 2,376,500 bytes (~2.3 MB) |

Total download: ~288 MB (zipped). Extracted size is larger (the Chromium archive expands to several hundred MB). Estimated total added to `$HOME/.cache/ms-playwright`: ~400–600 MB.

Packages/files that will be downloaded/installed:
- Three zip archives from the Playwright CDN (chromium, chromium-headless-shell, ffmpeg).
- Extracted into `$HOME/.cache/ms-playwright/` only. No system packages, no Python packages, no changes to `.venv` or `requirements.txt`.

System-level permissions required:
- **None** for the browser download itself. It writes only under `$HOME/.cache`.
- Do **not** use `--with-deps`: that path requires `sudo apt-get` and `sudo` is unavailable in this environment. Use the project's `scripts/browser_libs_setup.sh` for shared libraries instead.

Existing dependencies modified:
- None. The Playwright Python package stays at 1.56.0. No `pip install`, no lockfile change.

Risks to the working tree:
- Low. Downloads land in `$HOME/.cache/ms-playwright`, outside the Git working tree (the project root is `/workspace/chats/...`). No source, test, template, CSS, SVG, database, migration, or `.env` file is touched.
- The ms-playwright cache is under `/workspace`, so it counts toward the 4 GiB checkpoint limit; ~0.5 GB is well within it.

## 5. `bash scripts/browser_libs_setup.sh` (inspected, not executed)

The script is a bash wrapper that performs the following. It does **not** use `sudo` or `apt-get`.

1. Sets `INFRA="${ATLAS_INFRA:-$HOME/atlas-infra}"` (default `/workspace/homes/.../atlas-infra`) and `PREFIX="$INFRA/browserlibs"`.
2. Creates `$INFRA/browserlibs`, `$INFRA/debs`, `$INFRA/logs`.
3. Downloads ~60 Debian `.deb` archives from `http://deb.debian.org/debian/pool/main/...` (nss, nspr, atk, at-spi, mesa/gbm, xkbcommon, xcomposite, xdamage, xrandr, xfixes, xi, xtst, asound, cups, drm, pango, cairo, expat, dbus, fontconfig, freetype, harfbuzz, fribidi, libthai, libdatrie, graphite2, pixman, libpng, xcb/x11 family, brotli, bsd/md, gcrypt/gpg-error, lz4/lzma/zstd, udev, wayland, glib, pcre2, ffi, uuid, and related). Each entry is skipped if already present in `$INFRA/debs`.
4. Extracts each `.deb` into `$PREFIX` with `dpkg-deb -x`, then deletes the `.deb`.
5. Writes the library directory list to `$INFRA/browserlibs.path` (`$PREFIX/usr/lib/x86_64-linux-gnu` and `$PREFIX/lib/x86_64-linux-gnu`, colon-joined) for `LD_LIBRARY_PATH`.
6. Downloads the latest `fonts-liberation2_*_all.deb` from the Debian mirror, extracts it into `$ATLAS_FONTS` (default `$INFRA/fonts`), and writes `$INFRA/fontconfig/fonts.conf` pointing at `$INFRA/fonts/usr/share/fonts` with a cache directory.
7. Prints any unavailable packages.

A second, more thorough script exists: `scripts/browser_libs_resolve.py`. It resolves the **full dependency closure** from the Debian `Packages.xz` index starting from a root list of ~50 packages, downloads and extracts them, and writes the same `browserlibs.path`. It is the more robust option; the shell script uses a hand-maintained list.

Packages/files that will be downloaded/installed (browser_libs_setup.sh):
- ~60 `.deb` archives (shared libraries + transitive runtime deps), each a few hundred KB to a few MB.
- One `fonts-liberation2` `.deb` (fonts).
- All extracted under `$HOME/atlas-infra/browserlibs` and `$HOME/atlas-infra/fonts`. No system-wide install, no `dpkg` database update.

System-level permissions required:
- None. `dpkg-deb -x` extracts without root. No `apt-get`, no `sudo`.

Expected disk usage (browser_libs):
- Downloads: ~30–60 MB total (transient, deleted after extraction).
- Extracted libraries + fonts: ~100–200 MB under `$HOME/atlas-infra`.

Existing dependencies modified:
- None. No Python packages, no `requirements.txt`, no `.venv` changes.

Risks to the working tree:
- Low. Everything lands under `$HOME/atlas-infra`, outside the Git working tree. The `.deb` cache is removed after extraction. No source/test/template/CSS/SVG/DB/migration/`.env` file is touched.

## 6. Combined expected impact (both steps)

- New disk usage: ~0.5–0.8 GB under `$HOME` (ms-playwright ~0.5 GB + browserlibs ~0.15 GB).
- Available space after: ~6 GB (well above the 4 GiB checkpoint limit, but the cache is large; consider whether to keep it across checkpoints).
- No Git working-tree changes. `git diff --check` should remain clean.

## 7. Recommended approval request

Owner approval is required before running either command, because:
- The browser download (~288 MB) and library extraction (~60 packages) are network-heavy and modify the environment outside the repository.
- They are not reversible by `git checkout` (they live under `$HOME/.cache` and `$HOME/atlas-infra`).

Proposed order (per project documentation):
1. `.venv/bin/python -m playwright install chromium`
2. `bash scripts/browser_libs_setup.sh`

After both succeed, re-run `tests/test_browser_b2c.py` to confirm the 18 tests no longer skip, then run `manage.py check` and `git diff --check`.

## 8. Verification performed in this phase (read-only)

- `manage.py check`: pass, only pre-existing `caches.W003` warning.
- `git diff --check`: pass (no whitespace errors).
- `tests/test_browser_b2c.py` collects 18 tests (unchanged; not executed).
- No files were created except this report.

## Changed files
- `docs/PHASE_2_11G_BROWSER_ENVIRONMENT_SETUP_PRECHECK.md` (new)
