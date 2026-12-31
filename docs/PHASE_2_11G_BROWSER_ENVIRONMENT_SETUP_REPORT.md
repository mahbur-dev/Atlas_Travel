# Phase 2.11G — Browser Environment Setup Report

## Scope
Approved installation phase. Only the two approved commands were run, in order, without `sudo`, without `--with-deps`, and without alternative installation commands. No application code, templates, CSS, JavaScript, tests, migrations, configuration, `.env`, or database was modified. No commit, push, or deployment occurred.

## 1. Installation commands and execution status

### Step 1 — `.venv/bin/python -m playwright install chromium`
- Status: **Succeeded (exit code 0)**.
- Downloaded and installed:
  - Chromium 141.0.7390.37 (playwright build v1194) → `$HOME/.cache/ms-playwright/chromium-1194`
  - Chromium Headless Shell 141.0.7390.37 (playwright build v1194) → `$HOME/.cache/ms-playwright/chromium_headless_shell-1194`
  - FFMPEG playwright build v1011 → `$HOME/.cache/ms-playwright/ffmpeg-1011`
- Playwright printed a host-dependency warning (missing system shared libraries). This is expected in this rootless environment and is addressed by Step 2.

### Step 2 — `bash scripts/browser_libs_setup.sh`
- Status: **Completed with exit code 0, but incomplete.**
- The script extracted 87 libraries into `$HOME/atlas-infra/browserlibs/usr/lib/x86_64-linux-gnu` and wrote `$HOME/atlas-infra/browserlibs.path`. Fontconfig was configured at `$HOME/atlas-infra/fontconfig/fonts.conf`.
- However, the script's hand-maintained Debian package list uses stale version strings. Many packages were reported as `unavailable` and were **not** downloaded or extracted. Missing (not extracted) include, but are not limited to:
  - `libnss3`, `libatk1.0-0`, `libatk-bridge2.0-0`, `libatspi2.0-0`
  - `libgbm1`, `libglib2.0-0`, `libdbus-1-3`
  - `libxcomposite1`, `libxdamage1`, `libxrandr2`, `libxfixes3`, `libxi6`, `libxtst6`
  - `libxcb1`, `libx11-6`, `libxext6`, `libxau6`, `libxdmcp6`
  - `libgcrypt20`, `liblzma5`, `libudev1`
  - `libglib2.0-data`, `libsubid1`
- Extracted (present) include: `libnspr4`, `libfontconfig`, `libfreetype`, `libpango*`, `libxkbcommon*`, and others.

## 2. Browser version and installed executable verification

- Chromium executable present: `$HOME/.cache/ms-playwright/chromium-1194/chrome-linux/chrome` (installed).
- Headless shell present: `$HOME/.cache/ms-playwright/chromium_headless_shell-1194/chrome-linux/headless_shell` (installed, ~306 MB).
- Playwright can locate the installed executable path, but **cannot launch it**: host validation fails because required shared libraries (libnss3, libatk, libgbm, libdbus-1, libxcomposite, libxdamage, libxext, libxfixes, libxrandr, libxcb1, libxi, libglib2.0) are missing.
- Direct launch test reproduced the same `BrowserType.launch` host-dependency error.

## 3. Shared library setup result

- `$HOME/atlas-infra/browserlibs` exists with 87 library files.
- `$HOME/atlas-infra/browserlibs.path` contains both library directories.
- Fontconfig file exists at `$HOME/atlas-infra/fontconfig/fonts.conf`.
- **Incomplete**: key Chromium runtime libraries are missing because `scripts/browser_libs_setup.sh` could not download stale package versions.

## 4. Disk space status after installation

- Filesystem `/workspace`: 12 GB total, 5.2 GB used, 5.9 GB available (48% used).
- `$HOME/.cache/ms-playwright`: 924 MB.
- `$HOME/atlas-infra`: 887 MB (includes pre-existing mysql/redis infra plus browserlibs/fonts).
- Within the 4 GiB checkpoint limit; no overflow risk.

## 5. Browser test results

Command run: `.venv/bin/python manage.py test tests.test_browser_b2c`
- Result: `Ran 0 tests in 0.000s` — `NO TESTS RAN` / `Found 0 test(s).`
- Reason: this project's browser tests are pytest-based (`tests/test_browser_b2c.py` with pytest fixtures), not Django `TestCase` classes, so Django's test runner does not collect them. This command is not the correct runner for these tests.

Command run: `.venv/bin/python -m pytest tests/test_browser_b2c.py`
- Result: **18 skipped, 0 passed, 0 failed.**
- Skip reason (all 18): `Chromium cannot start in this environment: BrowserType.launch: ... Host system is missing dependencies ...` (libnss3, libatk-1.0, libgbm, libxcomposite, libxdamage, libxext, libxfixes, libxrandr, libxcb1, libxi, libglib2.0, libdbus-1).
- Browser tests did **not** execute; they remain skipped. Not reported as passed.

## 6. Django system check result

- `manage.py check`: pass, with only the pre-existing `caches.W003` warning (`Your 'default' cache LOCATION path is relative`). No new issues.

## 7. Git diff check result

- `git diff --check`: pass (no whitespace errors).

## 8. Remaining limitations and failures

- The 18 B2C browser tests remain skipped because the shared-library set from `scripts/browser_libs_setup.sh` is incomplete (stale Debian package versions).
- The project ships a more robust resolver, `scripts/browser_libs_resolve.py`, which resolves the full current dependency closure from the Debian package index and extracts the missing libraries. Running it is **not** within the approved scope of this phase (only the two approved commands were permitted).
- Owner approval is required before running `scripts/browser_libs_resolve.py` (or any other installation command) to complete the shared-library setup.
- No other failures: Django check and git diff --check pass; Chromium binary and headless shell are installed.

## 9. Scope and safety confirmation

- No application source code, templates, CSS, JavaScript, tests, migrations, or configuration were modified.
- No `.env` or environment secrets were read, modified, created, staged, or exposed.
- No production database access or modification.
- All unrelated tracked and untracked working-tree changes are preserved.
- No commit, push, or deployment occurred.
- Only new/changed file in this phase: `docs/PHASE_2_11G_BROWSER_ENVIRONMENT_SETUP_REPORT.md`.

## Next step (requires owner approval)

To un-skip the 18 browser tests, approval is needed to run:

- `.venv/bin/python scripts/browser_libs_resolve.py`

This resolves current Debian package versions and extracts the missing shared libraries into `$HOME/atlas-infra/browserlibs`. After it succeeds, re-run `pytest tests/test_browser_b2c.py`, `manage.py check`, and `git diff --check`.

Phase 2.12 was not started. No additional remediation was performed.
