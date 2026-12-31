# Phase 2.11K — Browser Library Resolver Execution Report

## Scope
Executed the security-hardened resolver once, as approved. No sudo, apt, or dpkg installation. No application code, tests, `.env`, database, or migrations modified. No commit, push, or deployment. Phase 2.12 was not started.

## 1. Baseline

- Git working-tree entries: 162 (40 tracked modified, 122 untracked).
- Disk: 12 GB total, 5.2 GB used, 5.9 GB available (48%).
- Resolver hardening tests: 16 passed.

## 2. Resolver execution

Command run (exact):
```
DEBIAN_MIRROR=https://deb.debian.org/debian .venv/bin/python scripts/browser_libs_resolve.py
```

Result:
- Exit code: **1** (non-zero).
- Index fetched over HTTPS: 63,436 packages.
- Dependency closure: 103 packages.
- Failed downloads/extractions: **0**.
- Extracted library files: 200 (in `usr/lib/x86_64-linux-gnu`).
- `browserlibs.path` written with both library directories.
- Unresolved dependency: `debconf-2.0` (a **virtual package** provided by `debconf`, which is in the `DENY` set).

The only reason for the non-zero exit is the unresolved virtual package name `debconf-2.0`. This name is not a real Debian package; it is a `Provides` virtual offered by `debconf`. Because `debconf` is intentionally denied (it is a system package), the virtual cannot resolve to a real package. This is not a missing shared library and did not block extraction. All 103 real packages extracted with checksum and size verification passing.

## 3. Required shared library verification

- Playwright Chromium host-validator required libraries: present (verified by successful launch).
- `verify_required_libraries` target set: all present.
- Chromium launch test: **LAUNCH OK** (headless, with `--no-sandbox`, using configured `LD_LIBRARY_PATH` and fontconfig).

## 4. Browser test results

Command: `.venv/bin/python -m pytest tests/test_browser_b2c.py`
Result: **18 passed, 0 failed, 0 skipped** (107.44s).
Previously all 18 were skipped due to missing Chromium. They now execute.

## 5. Django system check

- `manage.py check`: pass, only pre-existing `caches.W003` warning. No new issues.

## 6. Git diff check

- `git diff --check`: pass.

## 7. Disk space after execution

- Filesystem: 12 GB total, 5.3 GB used, 5.8 GB available (48%).
- `$HOME/.cache/ms-playwright`: 924 MB.
- `$HOME/atlas-infra`: 937 MB (includes pre-existing MySQL/Redis infra plus browserlibs/fonts).

## 8. Working-tree integrity

- Git status entries: 162 (same as baseline; no resolver artifacts in project tree).
- Tracked modified: 40 (unchanged).
- Untracked: 122 (unchanged).
- Resolver wrote only under `$ATLAS_INFRA` (home), not the project tree.

## 9. Remaining limitations

1. The resolver exits non-zero because `debconf-2.0` is an unresolvable virtual package. This is a false positive relative to runtime library availability: Chromium launches and all 18 browser tests pass. The hardening treats any unresolved name as failure, including virtual provides.
2. No GPG verification of the Debian `Release`/`InRelease` file (transport HTTPS only).
3. No download retry beyond the 120-second timeout.

## 10. Request

Approval is requested to handle the virtual package `debconf-2.0` so the resolver exits zero. Two options:
- Option A: resolve `Provides` in the index and skip virtuals whose provider is in `DENY` (treat as intentionally skipped, not missing).
- Option B: accept the non-zero exit code as long as all required libraries are present (no code change).

No other remediation is proposed. Phase 2.12 is not started.
