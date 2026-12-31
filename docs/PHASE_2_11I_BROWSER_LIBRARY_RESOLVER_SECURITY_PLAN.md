# Phase 2.11I — Browser Library Resolver Security Remediation Plan

## Scope
Read-only planning. No resolver execution, no downloads, no script changes, no installation. No application code, tests, `.env`, database, or migrations were modified.

## 1. Current risks

1. **Plain HTTP transport.** The resolver defaults to `http://deb.debian.org/debian`. A man-in-the-middle could tamper with the package index or `.deb` files. HTTPS is available at the same host but is not the default.
2. **No checksum verification.** The resolver downloads `.deb` files and extracts them without checking `Size`, `MD5sum`, `SHA1`, or `SHA256` from the package metadata. Transport integrity alone (even over HTTPS) does not verify the file against repository metadata.
3. **No trust-chain verification.** The resolver does not verify the Debian `Release`/`InRelease` file or its GPG signature against the Debian archive keyring. The `Packages.xz` index is trusted only as received.
4. **Incomplete resolution not treated as failure.** `resolve()` collects missing package names and prints them, but `main()` returns `0` whenever any library files exist. A partial run can report success.
5. **No post-extraction verification.** The resolver counts files in one directory but does not confirm that the specific libraries Chromium needs are present or that Chromium can launch.
6. **No rollback.** Partial failures leave mixed state. Re-running is safe but may still report success on partial output.
7. **No download retry or timeout handling.** A single network failure aborts index loading or that package; no retry.

## 2. Recommended safeguards

1. **Use HTTPS.** Set `DEBIAN_MIRROR=https://deb.debian.org/debian` when running. This requires no script change; the env var is already supported. HTTPS protects the transport.
2. **Verify each `.deb` against repository metadata.** Debian `Packages` files include `Size` and `SHA256` fields for every package. Before extraction, compute `sha256` and compare size of the downloaded file to the metadata values; reject on mismatch. This requires a script change (add checks in `extract()`).
3. **Verify the index itself (optional, stronger).** Verify `Packages.xz` size/checksum against the signed `Release`/`InRelease` file using the Debian archive keyring. This is a larger change and is not required for the current scope; note it as a future hardening option.
4. **Detect incomplete resolution.** Track missing packages in `resolve()` and make `main()` return non-zero if any are missing, or if `failed > 0`. Requires a script change.
5. **Post-extraction library check.** After extraction, verify that the libraries Chromium's host validator requires are present (libnss3, libatk-1.0, libgbm, libdbus-1, libxcomposite, libxdamage, libxext, libxfixes, libxrandr, libxcb1, libxi, libglib2.0). Then run a Playwright launch test as the final verification. The launch test can be run without script changes.
6. **Keep writes restricted.** The resolver already writes only under `$ATLAS_INFRA` (`debs`, `browserlibs`, `browserlibs.path`). No change needed; confirm in review.

## 3. How to use HTTPS without changing scripts

Set the environment variable before running:

```
DEBIAN_MIRROR=https://deb.debian.org/debian .venv/bin/python scripts/browser_libs_resolve.py
```

This uses the existing `os.environ.get("DEBIAN_MIRROR", ...)` support. No source change needed.

## 4. Debian metadata and SHA256 verification

- Debian `Packages` (and `Packages.xz`) stanzas contain, among others: `Package`, `Version`, `Filename`, `Size`, `MD5sum`, `SHA1`, `SHA256`.
- The resolver's `load_index()` already stores the entire stanza as a dict (`fields`), so `SHA256`, `Size`, `MD5sum`, and `SHA1` are already available in `index[name]` without changing the parser.
- Verification steps (would require script changes in `extract()`):
  1. After download, read `expected_size = int(index[name].get("Size", "0"))` and `expected_sha256 = index[name].get("SHA256")`.
  2. Compute `actual_size = target.stat().st_size` and `actual_sha256 = hashlib.sha256(target.read_bytes()).hexdigest()`.
  3. If either mismatches, delete the file, print a failure, increment `failed`, and skip extraction.
  4. Only call `dpkg-deb -x` when both match.

## 5. Incomplete dependency resolution detection

- Current behaviour: `resolve()` returns `wanted` and prints missing names; `main()` ignores the missing set.
- Required change: have `resolve()` also return (or store) the `missing` set; make `main()` return `1` (failure) if `missing` is non-empty or if `failed > 0` during extraction.
- Alternatively, keep the script as-is and detect incompleteness externally by checking that all required libraries exist after the run (see section 6). This needs no script change but is less precise.

## 6. Post-extraction verification (no script change needed)

After extraction, verify:

1. Each required package's library is present in `$ATLAS_INFRA/browserlibs/usr/lib/x86_64-linux-gnu` or `.../lib/x86_64-linux-gnu`. Required set (from Playwright's host validator): libnss3, libatk1.0-0, libatk-bridge2.0-0, libatspi2.0-0, libgbm1, libxkbcommon0, libxcomposite1, libxdamage1, libxrandr2, libxfixes3, libxi6, libxtst6, libasound2, libcups2, libdrm2, libpango-1.0-0, libpangocairo-1.0-0, libcairo2, libexpat1, libdbus-1-3, libfontconfig1, libfreetype6, libharfbuzz0b, libxcb1, libx11-6, libxext6, libglib2.0-0, and their transitive dependencies.
2. `browserlibs.path` exists and lists both library directories.
3. Fontconfig file exists at `$ATLAS_INFRA/fontconfig/fonts.conf` (already present from Phase 2.11G).
4. Playwright can launch Chromium (run a small launch test with `LD_LIBRARY_PATH` set). This is the definitive check.

## 7. Write scope confirmation

The resolver writes only to:

- `$ATLAS_INFRA/debs` (downloaded `.deb` cache; deleted after success).
- `$ATLAS_INFRA/browserlibs` (extracted libraries).
- `$ATLAS_INFRA/browserlibs.path` (library directory list).

It does not write to system directories, the Python environment, project source, tests, configuration, `.env`, or the database. It does not use `sudo`, `apt`, `apt-get`, or `dpkg` (package database). It uses only `dpkg-deb -x` (user-space extraction).

## 8. Expected network and filesystem activity

- Network: one HTTPS (if env set) request for `Packages.xz` (~ a few MB compressed); one request per package in the dependency closure (estimated 60–90 packages, ~50–150 MB total). All from `deb.debian.org`.
- Filesystem: creates `$ATLAS_INFRA/debs` and `$ATLAS_INFRA/browserlibs` if missing; downloads `.deb` files; extracts them; deletes `.deb` on success; writes `browserlibs.path`. Estimated additional disk use 200–400 MB. Currently 5.9 GB free; within the 4 GiB checkpoint limit.

## 9. Verification and failure criteria

Success:
- Resolver exits `0`.
- No missing packages reported.
- No failed downloads or extractions.
- All required libraries present (section 6).
- Playwright Chromium launches successfully with `LD_LIBRARY_PATH` set.
- `pytest tests/test_browser_b2c.py` runs (tests execute, not skipped).
- `manage.py check` passes (only pre-existing `caches.W003`).
- `git diff --check` passes.

Failure (stop and report, do not work around):
- Resolver exits non-zero.
- Any missing package or failed download/extraction.
- Checksum/size mismatch (if verification is added).
- Any required library missing after extraction.
- Playwright still cannot launch Chromium.
- Tests still skipped.
- New Django check issue or `git diff --check` failure.

## 10. Whether safe execution is possible without changing project scripts

- **Yes for transport safety and basic execution:** use `DEBIAN_MIRROR=https://deb.debian.org/debian` (no script change) and run as-is. The resolver's existing `DENY` set and restricted write scope already provide basic safety.
- **No for checksum verification and incomplete-resolution detection:** these require script changes (add SHA256/Size checks in `extract()` and non-zero return on missing/failed packages).
- **Recommendation:** If the owner wants checksum verification before extraction, approve a small script change first. Otherwise, approve execution as-is with HTTPS via env var, and rely on the post-extraction Playwright launch test as the definitive safety check. No other installation or remediation is proposed.

## 11. Working-tree status

No changes were made during this phase. Only `docs/PHASE_2_11I_BROWSER_LIBRARY_RESOLVER_SECURITY_PLAN.md` was created. `git diff --check` is expected to pass. Phase 2.12 was not started.
