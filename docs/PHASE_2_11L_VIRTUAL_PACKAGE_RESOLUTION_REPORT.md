# Phase 2.11L — Virtual Package Resolution Correction

## Scope
Corrected Debian virtual-package handling (Option A) in the resolver. No resolver execution, no downloads, no installation. No `.env`, database, migration, or unrelated application changes. No commit, push, or deployment. Phase 2.12 was not started.

## 1. Changed files

- `scripts/browser_libs_resolve.py` — virtual package resolution added.
- `tests/test_browser_libs_resolve.py` — 6 new regression tests (22 total).

## 2. Implementation details

1. **Provides parsing.** Added `build_provides(index)` which reads the Debian `Provides` field and maps each virtual package name to its real provider package(s), preserving field order.
2. **Virtual vs real distinction.** In `resolve()`, a name absent from the index is checked against the provides map:
   - If providers exist and at least one is not in `DENY`, the first allowed provider is enqueued and resolved. The virtual name is not added to `wanted` or `missing`.
   - If all providers are in `DENY`, the virtual is recorded in `excluded` (intentional exclusion) and is not a failure.
   - If no providers exist, the name is added to `missing` (genuine unresolved).
3. **DENY preserved.** The `DENY` set is unchanged. Denied providers are never downloaded or extracted. A virtual whose only providers are denied is excluded, not resolved.
4. **debconf-2.0 confirmation.** `debconf-2.0` is a virtual provided by `debconf` (in `DENY`). It is not in `REQUIRED_PACKAGES` and is not a shared library (no `.so`). It is recorded via `INTENTIONALLY_EXCLUDED_VIRTUALS = frozenset({"debconf-2.0"})`. Unexpected virtual exclusions produce a warning.
5. **Strictness preserved.** Genuine missing dependencies, failed downloads/extractions, missing required libraries, and unresolved required packages still cause a non-zero exit. `resolve()` now returns `(wanted, missing, excluded)`.

## 3. Tests and results

Command: `.venv/bin/python -m pytest tests/test_browser_libs_resolve.py -q`
Result: **22 passed, 0 failed** (0.15s).

New regression tests:
- `test_virtual_package_allowed_provider` — virtual with an allowed provider resolves to that provider.
- `test_virtual_package_denied_provider` — virtual with a denied provider is excluded, not missing.
- `test_virtual_package_unknown` — unknown virtual is treated as genuinely missing.
- `test_virtual_package_multiple_providers` — first non-denied provider is chosen; denied ones skipped.
- `test_genuine_unresolved_dependency_still_fails` — real missing dependency still reported.
- `test_deny_list_preserved` — denied package never appears in `wanted`.

## 4. Verification

- `manage.py check`: pass, only pre-existing `caches.W003`.
- `git diff --check`: pass.

## 5. Resolver execution

The resolver was **not executed** in this phase. No packages were downloaded or installed. The existing documented result (18/18 browser tests pass) remains valid.

## 6. Remaining limitations

- No GPG verification of Debian `Release`/`InRelease` (HTTPS transport only).
- No download retry beyond the 120-second timeout.
- Virtual-package exclusion is based on the `Provides` field and the `DENY` set; a virtual with no providers in the index is treated as genuinely missing.

## 7. Confirmation

- Resolver execution: did not occur.
- No `.env`, database, migration, or unrelated application changes.
- All unrelated working-tree changes preserved.
- No commit, push, or deployment.
- Phase 2.12 not started.
PYEOF
echo done