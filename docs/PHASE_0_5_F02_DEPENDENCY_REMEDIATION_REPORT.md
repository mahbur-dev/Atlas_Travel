# Phase 0.5 — F-02 Dependency Remediation Report

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30

## 1. Scope

This report records the approved F-02 minimal migration dependency correction only.
No other finding, source file, model, migration, test, setting or frozen document was changed.

## 2. Exact file changed

- apps/pricing/migrations/0002_pricebook_rule_product_refs.py
  - Changed only the `dependencies` list.
  - Removed only `('packages', '0008_package_is_sample')`.
  - No operation, field, constraint or SQL changed.

## 3. Before dependency list

pricing.0002_pricebook_rule_product_refs depended on:
- ('experiences', '0002_activity_kind_mode_tax_and_capacity')
- ('packages', '0008_package_is_sample')
- ('pricing', '0001_initial')
- ('transport', '0002_tax_and_capacity_slots')

Related graph nodes recorded before the change:
- pricing.0001_initial depended on accounts.__first__, agencies.0001_initial, packages.0001_initial.
- packages.0001_initial depended on destinations.0001_initial, experiences.0001_initial.
- packages.0008_package_is_sample depended on packages.0007_package_hero_image_alt_package_hero_image_alt_bn.
- bookings.0005_product_refs_quantity_and_constraints depended on bookings.0004, experiences.0002, packages.0008, quotes.0002, transport.0002.
- inventory.0003_capacity_reservation depended on bookings.0004, experiences.0002, inventory.0002, transport.0002.
- inventory.0004_capacity_reservation_triggers depended on inventory.0003.

## 4. After dependency list

pricing.0002_pricebook_rule_product_refs now depends on:
- ('experiences', '0002_activity_kind_mode_tax_and_capacity')
- ('pricing', '0001_initial')
- ('transport', '0002_tax_and_capacity_slots')

All other node dependencies are unchanged, including bookings.0005's dependency on packages.0008.

## 5. Why the removal is safe

- pricing.0002 operations reference only experiences.Activity, experiences.Guide, transport.TransportService, the existing package_version column, and pricing_pricebookrule.
- pricing.0001_initial already depends on packages.0001_initial, where PackageVersion is created.
- packages.0008_package_is_sample only adds Package.is_sample. It is not used by pricing.0002 operations.
- Removing the dependency leaves all referenced tables available through the remaining dependencies.
- No new dependency edge was added. The minimal correction avoids extra cross-app coupling.

## 6. Migration graph verification

Commands used:
- Django MigrationLoader loaded through atlas.settings with DJANGO_ENV=test, ATLAS_SKIP_DOTENV=1.
- graph.ensure_not_cyclic() on the full migration graph.
- Full migration plan captured with manage.py migrate --plan before and after.

Results:
- Before: ensure_not_cyclic = OK (no cycle).
- After: ensure_not_cyclic = OK (no cycle).
- Diff of the two graph dumps shows only the removal of ('packages', '0008_package_is_sample') from pricing.0002.
- Diff of the two full migration plans is empty. The computed migration order is byte-identical before and after.

Observed ordering remains:
transport.0002 -> experiences.0002 -> bookings.0005 -> inventory.0003 -> inventory.0004 -> pricing.0002

This ordering is accepted. It does not force the exact Revision 4 section F.2 order, and no cycle or unnecessary coupling was added.

## 7. Verification commands and results

1. python manage.py check
   - Environment: DJANGO_ENV=test, ATLAS_SKIP_DOTENV=1, DJANGO_DB_PATH=/tmp/atlas-f02-check.sqlite3
   - Result: System check identified no issues (0 silenced).

2. python manage.py makemigrations --check --dry-run
   - Same environment as above.
   - Result: No changes detected (exit 0).

3. python manage.py migrate --plan
   - Before and after plans are byte-identical (exit 0).

4. Disposable SQLite forward/reverse round-trip
   - Command: /tmp/atlas-verify-venv/bin/python -m pytest tests/test_phase05_migrations.py -q
   - Environment: DJANGO_ENV=test, ATLAS_SKIP_DOTENV=1, DJANGO_DB_PATH=/tmp/atlas-f02-migtest.sqlite3
   - Result: 2 passed in 40.17s.
   - Checks included: forward migrate, table presence, old constraint removal, reverse to pre-Phase 0.5 targets, table absence, old constraint restoration, forward again, table presence, old constraint removal.

5. git diff --check
   - Result: exit 0, no whitespace errors.

## 8. Exact files changed by this task

Changed:
- apps/pricing/migrations/0002_pricebook_rule_product_refs.py (dependency list only)

Updated:
- docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md (F-02 status and conclusion only)

Created:
- docs/PHASE_0_5_F02_DEPENDENCY_REMEDIATION_REPORT.md (this file)

No other file was changed by this task.

## 9. Branch and git status

- Branch: freebuff/phase-0-5
- HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30
- The migration file is untracked because it was already untracked before this task.
- No commit, push, deploy, branch change, stash, reset or clean was performed.
- git diff --check: exit 0.

## 10. Remaining finding status

- F-01: PASS (SQLite).
- F-02: PASS for dependency correction. Planner order among independent migrations is accepted. Exact Revision 4 section F.2 forward order is not forced by dependency edges.
- F-03: PASS for application and SQLite. MySQL/MariaDB trigger runtime remains unverified under F-05.
- F-04: WARNING. Compatibility evidence and audit queries are prepared. Owner decision and target-data audit remain open.
- F-05: BLOCKED. No MySQL or MariaDB runtime verification was run.
- F-06: BLOCKED. No production database access or readiness evidence was collected.
- F-07: WARNING. Phase 2/3 gate. A-2 remains applicable.
- F-08: PASS.

## 11. Limitations

- No MySQL or MariaDB server was available, so no MySQL-specific migration or trigger test ran.
- No production database was accessed.
- The correction changes migration metadata only. It does not change schema, data or application behavior.
- The exact Revision 4 section F.2 forward order is still not enforced by dependency edges. This is accepted under the approved minimal correction.

## 12. Next step

Stop after F-02. Wait for separate owner approval before any further remediation or verification work.