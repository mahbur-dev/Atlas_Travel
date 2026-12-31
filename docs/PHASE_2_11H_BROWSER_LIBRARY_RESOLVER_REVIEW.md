# Phase 2.11H — Browser Shared-Library Resolver Read-Only Review

## Scope
Read-only investigation only. `scripts/browser_libs_resolve.py` was inspected but **not executed**. No installation, download, or modification occurred. No existing report was changed.

## 1. Reviewed files

- `scripts/browser_libs_resolve.py` (206 lines, Python 3).
- `scripts/browser_libs_setup.sh` (shell wrapper, for comparison).
- `tests/test_browser_b2c.py` lines 1–95 (consumer of `browserlibs.path` and fontconfig).
- No other project module imports the resolver; it is a standalone script. It imports only Python standard library modules: `io`, `lzma`, `os`, `subprocess`, `sys`, `urllib.request`, `pathlib.Path`. (Note: `io` is imported but not used.)

## 2. Current Chromium launch failure and missing libraries

Playwright 1.56.0 is installed and located Chromium at `$HOME/.cache/ms-playwright/chromium_headless_shell-1194/chrome-linux/headless_shell`. Launch fails host validation. The exact missing libraries reported are:

- `libglib2.0-0t64`, `libnss3`, `libatk1.0-0t64`, `libx11-6`, `libxcomposite1`, `libxdamage1`, `libxext6`, `libxfixes3`, `libxrandr2`, `libgbm1`, `libxcb1`, `libxi6`.

These were among the packages `scripts/browser_libs_setup.sh` could not download (stale version strings). The headless shell binary itself is present and executable.

## 3. Resolver execution flow

1. Resolve `INFRA` from env `ATLAS_INFRA`, default `$HOME/atlas-infra`.
   - `PREFIX = INFRA/browserlibs` (extract destination).
   - `DEB_CACHE = INFRA/debs` (download cache).
   - `MIRROR` from env `DEBIAN_MIRROR`, default `http://deb.debian.org/debian`.
   - `SUITE = bookworm`, `COMPONENTS = ("main",)`.
2. `load_index()`: for each component, fetch `MIRROR/dists/bookworm/main/binary-amd64/Packages.xz`, decompress with `lzma`, parse Debian control stanzas. Build a dict `name -> {version, filename, depends, arch, source}`. Keep the highest version per package. Print index size.
3. `resolve(index)`: breadth-first closure starting from `ROOTS` (46 top-level package names). For each package:
   - Skip if already seen or in `DENY` set.
   - If not in index, add to `missing` and skip.
   - Otherwise add to `wanted`.
   - Parse `Depends:` (split on comma, take first alternative on `|`), strip version constraints and architecture qualifiers, enqueue unseen non-denied dependencies.
   - Print any missing package names.
4. `extract(names, index)`: for each package:
   - `filename = index[name]["filename"]` (a pool-relative path).
   - `target = DEB_CACHE / basename(filename)`.
   - If not cached, download from `MIRROR/filename` and write bytes.
   - Run `dpkg-deb -x target PREFIX` (extract).
   - On success, delete the `.deb` (`target.unlink`); on failure keep it and print error.
   - Print `extracted N packages, M failed`.
5. Count files in `PREFIX/usr/lib/x86_64-linux-gnu`.
6. `write_library_path()`: write `PREFIX/browserlibs.path`? No — writes `INFRA/browserlibs.path` containing the two library directories that exist (`usr/lib/x86_64-linux-gnu` and `lib/x86_64-linux-gnu`), joined by `:`.
7. Print fontconfig hint and return `0` if any files present, else `1`.

## 4. Files and directories it may read

- Environment variables: `ATLAS_INFRA`, `DEBIAN_MIRROR` (optional; defaults used).
- Network: `http://deb.debian.org/debian/dists/bookworm/main/binary-amd64/Packages.xz` and individual `.deb` files under `http://deb.debian.org/debian/pool/...`.
- Existing extracted libraries under `$INFRA/browserlibs` (read for counting; `dpkg-deb -x` overlays on top, does not remove existing).
- `dpkg-deb` binary (system tool, user-space extraction).

## 5. Files and directories it may write

- `$INFRA/` (creates if missing via `mkdir(parents=True)`).
- `$INFRA/browserlibs/` (creates; extracts `.deb` contents here). Overlays onto existing files.
- `$INFRA/debs/` (creates; downloads `.deb` files here, deletes them after successful extraction).
- `$INFRA/browserlibs.path` (overwrites with library directory list).
- It does **not** write to any project source file, template, CSS, test, migration, configuration, `.env`, or database.

## 6. Network and download behaviour

- Uses `urllib.request.urlopen` with a 120-second timeout (default). No proxy handling beyond urllib defaults.
- Downloads the Debian package index (~ compressed, a few MB) once.
- Downloads each `.deb` once; caches in `$INFRA/debs`; deletes after successful extraction. Failed downloads leave the partial/absent file and are reported.
- Mirror is configurable via `DEBIAN_MIRROR` env var; default is plain HTTP `deb.debian.org`. No HTTPS by default.
- No checksum/signature verification is performed on downloaded `.deb` files or the index. Integrity relies on the mirror.

## 7. Privilege requirements

- Does **not** use `sudo`, `apt`, `apt-get`, or `dpkg` (package database).
- Uses only `dpkg-deb -x` (extract), which is a user-space operation and does not require root.
- Creates directories under `$HOME` (or `$ATLAS_INFRA`), which the current user owns.
- Can run safely without root privileges. Confirmed: user is `fbbdc2441bbbe2116719f56778`, home `/workspace/homes/bdc2441bbbe2116719f56778`, and `$ATLAS_INFRA` defaults there.

## 8. Overwrites and permissions

- `PREFIX.mkdir(parents=True, exist_ok=True)` and `DEB_CACHE.mkdir(parents=True, exist_ok=True)`: no overwrite of existing content.
- `dpkg-deb -x`: extracts into `PREFIX`, overwriting files with the same paths. This is additive/overlay; it does not delete unrelated files.
- `browserlibs.path`: overwritten each run.
- `.deb` files: written then deleted on success; on failure they remain in `debs/`.
- No `chmod`/permission changes are performed by the script.
- `DENY` set prevents extracting `libc6`, `libgcc-s1`, `libstdc++6`, `zlib1g`, `libcrypt1`, `debconf`, `dpkg`, `base-files`, `libselinux1`, `init-system-helpers`. This protects the dynamic loader and system packages.

## 9. Error handling, rollback, and partial-failure risks

- Network errors on index fetch: unhandled; script aborts with traceback.
- Download failure per package: caught, printed, counted as failed, continues.
- Extraction failure per package: caught (return code checked), printed, counted, continues; the `.deb` is kept.
- Missing packages (not in index): collected and printed; not counted in `ok`/`failed`.
- No rollback: a partial run leaves a mix of extracted and missing libraries. Re-running is safe and will skip already-cached `.deb` files (but re-extract all). `dpkg-deb -x` is idempotent enough for this use.
- Return code: `0` if `PREFIX/usr/lib/x86_64-linux-gnu` has any files, else `1`. A partially successful run may still return `0` even if some packages failed.
- The script does not verify that Chromium can actually launch after extraction; that requires a separate test run.
- It does not fetch fonts; fontconfig/fonts are handled separately by `browser_libs_setup.sh` (already present from Phase 2.11G Step 2).

## 10. Whether execution is safe within approved project boundaries

- Yes, with respect to code/database/config safety: it only writes under `$ATLAS_INFRA` (home directory), never touches project source, tests, configuration, `.env`, or the database.
- It does not commit, push, or deploy.
- It requires network access to `deb.debian.org` (available; used in Phase 2.11G).
- Disk impact: estimated additional 200–400 MB for the dependency closure (index + `.deb` cache + extracted libs), within the 5.9 GB currently free and the 4 GiB checkpoint limit.
- Risk: no checksum verification of downloaded packages; mitigation is that the mirror is the official Debian mirror and TLS is not used by default (HTTP). If a stricter source is desired, set `DEBIAN_MIRROR`.
- Risk: overlay extraction may leave stale files from a previous run; not harmful for this use case.

## 11. Exact proposed command (pending owner approval)

```
.venv/bin/python scripts/browser_libs_resolve.py
```

Run from the project root `/workspace/chats/bdc2441bbbe2116719f56778`. No arguments. Uses default `ATLAS_INFRA=$HOME/atlas-infra` and default `DEBIAN_MIRROR=http://deb.debian.org/debian`.

After it succeeds, verification commands (also pending approval as part of the same phase):

```
.venv/bin/python -m pytest tests/test_browser_b2c.py
.venv/bin/python manage.py check
git diff --check
```

## 12. Working-tree status at review time

- Tracked modifications: 157 files (pre-existing unrelated work, including footer CSS, favicon, atlas/urls.py, templates, locale, etc.).
- Untracked: many files including prior phase reports, migrations, management commands, SEO files.
- No changes were made during this review. `git diff --check` is expected to remain clean.

## 13. Request

Approval is requested to execute `.venv/bin/python scripts/browser_libs_resolve.py` as scoped above, followed by the three verification commands. No other installation or remediation is proposed. Phase 2.12 is not started.
