# Phase 2.11J — Minimal Browser Resolver Security Hardening

## Scope
Minimal hardening of `scripts/browser_libs_resolve.py` and focused unit tests. The resolver was **not executed**. No packages were downloaded or installed. No `.env`, database, migration, or unrelated application code was modified. No commit, push, or deployment occurred. Phase 2.12 was not started.

## 1. Changed files

- `scripts/browser_libs_resolve.py` — hardened.
- `tests/test_browser_libs_resolve.py` — new focused test module (16 tests).

No other files were modified.

## 2. Implementation details

1. **HTTPS default mirror.** Default `MIRROR` changed from `http://deb.debian.org/debian` to `https://deb.debian.org/debian`. The `DEBIAN_MIRROR` env override remains supported.
2. **SHA256 and Size verification.** Added `_verify_deb(target, meta)` which compares the downloaded file's size and SHA256 against the `Size` and `SHA256` fields already parsed from the Debian Packages metadata. Packages missing either field are rejected as unverifiable.
3. **Reject mismatched/unverifiable.** In `extract()`, a failed verification deletes the file, increments `failed`, and skips extraction. No `dpkg-deb -x` runs on an unverified file.
4. **Unresolved dependency detection.** `resolve()` now returns `(wanted, missing)`. `main()` prints unresolved dependencies and returns `1` if `missing` is non-empty.
5. **Failed download/extraction detection.** `extract()` returns `(ok, failed)`. `main()` returns `1` if `failed > 0`.
6. **Required library verification.** Added `verify_required_libraries(prefix)` checking for the .so files Chromium's host validator requires. `main()` returns `1` if any are missing.
7. **Required package verification.** `main()` returns `1` if any package in `REQUIRED_PACKAGES` is not in the resolved set.
8. **Empty result detection.** `main()` returns `1` if no library files were extracted.
9. **Preserved architecture.** Still rootless: no sudo, no apt, no dpkg. Still uses `dpkg-deb -x`. Writes remain restricted to `$ATLAS_INFRA/debs`, `$ATLAS_INFRA/browserlibs`, and `browserlibs.path`. `DENY` set unchanged.

## 3. Tests and results

Command: `.venv/bin/python -m pytest tests/test_browser_libs_resolve.py -q`
Result: **16 passed, 0 failed** (0.16s).

Coverage:
- `test_verify_deb_accepts_valid` — correct SHA256 and size accepted.
- `test_verify_deb_rejects_bad_sha256` — invalid checksum rejected.
- `test_verify_deb_rejects_bad_size` — incorrect size rejected.
- `test_verify_deb_rejects_missing_metadata` — missing Size/SHA256 rejected.
- `test_resolve_detects_missing_package` — missing package detected.
- `test_resolve_detects_unresolved_dependency` — incomplete resolution detected.
- `test_extract_rejects_bad_checksum` — bad checksum blocks extraction.
- `test_extract_rejects_bad_size` — bad size blocks extraction.
- `test_extract_success` — valid package extracted (mocked dpkg-deb).
- `test_extract_failure_on_subprocess_error` — extraction failure counted.
- `test_verify_required_libraries_missing` — missing required library detected.
- `test_verify_required_libraries_present` — all required present passes.
- `test_main_returns_one_on_missing_deps` — non-zero exit on missing deps.
- `test_main_returns_one_on_failed_extraction` — non-zero exit on failed extraction.
- `test_main_returns_one_on_missing_required_lib` — non-zero exit on missing required lib.
- `test_https_default_mirror` — HTTPS default confirmed.

## 4. Verification of project health

- `manage.py check`: pass, only pre-existing `caches.W003`.
- `git diff --check`: pass.

## 5. Remaining risks

- No GPG verification of the Debian `Release`/`InRelease` file. Trust still rests on HTTPS transport plus the mirror. Full trust-chain verification is a future hardening option, not in this scope.
- No download retry or timeout handling beyond the existing 120-second timeout.
- No rollback of partial extractions; re-running is safe but may leave mixed state. Failure is now reported via non-zero exit.
- The resolver was not executed, so it is not yet confirmed that Chromium launches after extraction. That verification is pending owner approval to run the resolver.

## 6. Confirmation

- Resolver execution: **did not occur**.
- No packages downloaded or installed.
- No `.env`, database, migration, or unrelated application code modified.
- All unrelated working-tree changes preserved.
- No commit, push, or deployment.

## 7. Request

Owner review is requested. If approved, the next phase may execute:

```
DEBIAN_MIRROR=https://deb.debian.org/debian .venv/bin/python scripts/browser_libs_resolve.py
```

followed by `pytest tests/test_browser_b2c.py`, `manage.py check`, and `git diff --check`. Phase 2.12 is not started.
