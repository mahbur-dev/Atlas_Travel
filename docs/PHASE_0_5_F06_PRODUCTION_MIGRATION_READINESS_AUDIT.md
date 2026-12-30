# Phase 0.5 — F-06 Production Migration Readiness Audit

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30

## 1. Executive verdict

- F-06 status: BLOCKED.
- Production readiness cannot be established safely from the available evidence.
- No production database was accessed, no migration was run, no backup was created or restored, and no source or migration file was changed.
- The Phase 0.5 migration set is internally consistent on SQLite and has a documented forward/reverse path, but production engine, legacy-data compatibility, backup/restore readiness and MySQL/MariaDB runtime compatibility are all unverified.

## 2. Repository baseline and Git status

- Branch: freebuff/phase-0-5.
- HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30.
- Git status at start: 34 entries — 10 modified tracked files and 24 untracked files, no staged changes.
- No repository state was changed by this audit except the report file and the F-06 section of the acceptance audit.
- No commit, push, deployment, branch change, stash or clean operation occurred.

## 3. Source and migration files inspected

Migration graph and Phase 0.5 migrations:
- `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py`
- `apps/experiences/migrations/0002_activity_kind_mode_tax_and_capacity.py`
- `apps/inventory/migrations/0003_capacity_reservation.py`
- `apps/inventory/migrations/0004_capacity_reservation_triggers.py`
- `apps/pricing/migrations/0002_pricebook_rule_product_refs.py`
- `apps/transport/migrations/0002_tax_and_capacity_slots.py`

Supporting source inspected:
- `apps/bookings/models.py` (constraint `ck_booking_product_reference`, quantity constraints)
- `apps/inventory/models.py` (CapacityReservation lifecycle, immutability, guards)
- `apps/inventory/services.py` (hold create/promote/consume/release/expire, capacity release)
- `atlas/settings.py` (database backend switch, MySQL settings)

Reports and docs read:
- `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md`
- `docs/REVISION_4_FINAL_TECHNICAL_REVIEW.md`
- `docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md`
- `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md`
- `docs/PHASE_0_5_F01_F03_REMEDIATION_REPORT.md`
- `docs/PHASE_0_5_F02_DEPENDENCY_REMEDIATION_REPORT.md`
- `docs/PHASE_0_5_F04_LEGACY_DATA_AUDIT_REPORT.md`
- `docs/PHASE_0_5_F05_DATABASE_RUNTIME_VERIFICATION_REPORT.md`
- `docs/PHASE_0_5_IMPLEMENTATION_REPORT.md`
- `docs/OPERATIONS.md`
- `docs/SQLITE_TO_MYSQL_MIGRATION.md`
- `docs/CPANEL_DEPLOYMENT.md`

All required reports were present and readable.

## 4. Migration graph findings

- Dependencies resolve and no cycle is reported (`ensure_not_cyclic()` passed in prior F-02 verification).
- Phase 0.5 migrations and their dependencies (from the audit §3.1):
  - `experiences.0002` depends on `experiences.0001`.
  - `transport.0002` depends on `transport.0001`.
  - `pricing.0002` depends on `experiences.0002`, `pricing.0001`, `transport.0002` (after F-02 correction).
  - `inventory.0003` depends on `bookings.0004`, `experiences.0002`, `inventory.0002`, `transport.0002`.
  - `inventory.0004` depends on `inventory.0003`.
  - `bookings.0005` depends on `bookings.0004`, `experiences.0002`, `packages.0008`, `quotes.0002`, `transport.0002`.
- `showmigrations --plan` exits 0 and lists all migrations, including all six Phase 0.5 migrations.
- Forward migration path was exercised on a disposable SQLite database and passed (`tests/test_phase05_migrations.py`).
- Reverse migration path was exercised on disposable SQLite and passed.
- Reapply after reverse was exercised on disposable SQLite and passed.
- `makemigrations --check --dry-run` reports no changes.
- Triggers: `inventory.0004` creates two MySQL BEFORE triggers (`trg_inventory_capres_before_insert`, `trg_inventory_capres_before_update`) via `RunPython` with `atomic=False` and a vendor guard (`schema_editor.connection.vendor == "mysql"`). On non-MySQL backends the function returns without creating triggers. Removal uses `DROP TRIGGER IF EXISTS`.
- Packages immutability triggers (`packages.0004`, `packages.0005`) follow the same vendor-guarded pattern with 34 triggers on MySQL.
- Constraints and indexes use explicit names (`ck_booking_product_reference`, `ck_booking_quantity_positive`, `ck_capres_*`, `ck_pricebookrule_single_product_fk`).
- Database-specific operations are guarded by vendor checks.

Caveats:
- MySQL DDL is non-transactional. A failed middle migration can leave partial schema. No MySQL DDL test was run.
- The exact Revision 4 §F.2 forward order is not forced by dependency edges; the planner may order independent migrations differently. This was accepted as a harmless planner order in F-02.
- Reverse order on MySQL/MariaDB has not been tested.

## 5. Existing-data compatibility assessment

Risks identified from the migration operations and constraints (no production data was inspected):

- Booking product references: `ck_booking_product_reference` allows HOTEL rows without `hotel`, with `quote` set, or with `is_custom=True`, and allows PACKAGE rows with `hotel` set. Strict Revision 4 §B.2 exclusivity is not enforced. F-04 remains BLOCKED because no business dataset was available.
- Legacy PACKAGE/HOTEL rows: the constraint is legacy-compatible but may permit combinations that strict Revision 4 §B.2 would reject. Data cleanliness is unverified.
- Booking quantity: `quantity` defaults to 1 and `ck_booking_quantity_positive` requires >= 1. Existing rows receive the default. No evidence of invalid quantities in production.
- CapacityReservation: new table; no existing rows before migration. Reverse drops the table and all rows. CapacityReservation immutability guards and triggers are unverified on MySQL/MariaDB.
- Nullable product foreign keys: all new FKs are nullable with `PROTECT`. Existing rows receive null. No cascade delete path was found.
- Existing BookingStatus values and transitions: transition matrix change is additive (`CONFIRMED → COMPLETED` for new product types). Existing transitions remain valid.
- Existing inventory holds and room reservations: room reservation logic is unchanged; capacity rows are additional. `release_booking_capacity` locks and releases capacity rows.
- Existing PriceSnapshot rows: new nullable product FKs added; default null. `product_type` altered to include new choices.
- Unique constraints and generated identity fields: `active_marker` NULL-distinct unique index relies on MySQL behavior for multiple RELEASED rows. Untested on MySQL/MariaDB.
- Migration defaults: `quantity` default 1, `active_marker` default 1, `product_type` default PACKAGE. These populate existing rows.
- Trigger behaviour during existing-row updates: triggers fire on UPDATE; existing rows that violate trigger conditions would block updates. Not tested on production data.

Required read-only checks against an approved production backup or copy later:
1. Count rows in `bookings_booking` by `product_type`.
2. Verify all HOTEL rows have `hotel` set and all product FKs except `hotel` null.
3. Verify all PACKAGE rows follow non-custom or custom rules.
4. Verify no row has multiple product FKs set.
5. Verify `quantity >= 1` for all rows.
6. Verify all `PriceSnapshot` rows have a valid `product_type`.
7. Check for orphaned or null `hold`/`booking` on `inventory_capacityreservation` (none expected before migration).
8. Verify `RoomReservation` source values are valid after the choice expansion.
9. Check for any `BookingStatus` values outside the defined choices.
10. Verify trigger count and definition on MySQL/MariaDB after migration (34 package triggers + 2 capacity triggers).
11. Verify index and constraint names match the migration definitions.
12. Verify no pending migrations (`manage.py migrate --check`).

## 6. Production database evidence and limitations

- No production database was accessed.
- No production credentials were read or used.
- No `.env` file was read, created or modified.
- Documentation states the deployed production database is SQLite (`docs/OPERATIONS.md`, `docs/CPANEL_DEPLOYMENT.md`, `docs/SQLITE_TO_MYSQL_MIGRATION.md`). This is a documentation claim, not a verified production fact. Per task instructions, documentation and local defaults are not treated as proof of the production engine.
- No reliable evidence of the production database engine or version was obtained.
- J.15 production engine/version remains unverified.
- Migration state in production is unknown. No `showmigrations` output from production exists in this workspace.
- Conclusion: production engine, version and migration state are UNVERIFIED.

## 7. Backup and restore assessment

- No backup files exist in this workspace (`backups/` directory absent).
- No `*.sqlite3` backup files found other than the local `db.sqlite3` (4096 bytes, local development database, not a production backup).
- Backup tooling exists: `scripts/sqlite_backup.py` (online SQLite backup with integrity check) and `scripts/sqlite_restore.py`.
- MySQL backup procedure is documented in `OPERATIONS.md` (mysqldump with `--single-transaction --routines --triggers`).
- Restore drill procedure is documented in `OPERATIONS.md` (restore into scratch database, run `migrate --check`, `trigger_verify.py`, pytest).
- No evidence that a restore drill has been completed.
- The only local database file (`db.sqlite3`, 4096 bytes) predates no Phase 0.5 schema in a meaningful way and is not a production backup.
- Conclusion: backup availability and restore readiness are UNVERIFIED. No restore readiness is claimed.

## 8. MySQL/MariaDB compatibility status

- F-05 remains BLOCKED.
- No MySQL or MariaDB server was available in this environment.
- No MySQL/MariaDB migration, trigger, constraint, raw SQL, locking or concurrency test ran.
- F-05 report: `docs/PHASE_0_5_F05_DATABASE_RUNTIME_VERIFICATION_REPORT.md`.
- Production MySQL/MariaDB compatibility cannot be claimed.

## 9. Rollback and recovery assessment

Before any new product data exists:
- Reverse order tested on disposable SQLite:
  1. `bookings` to `0004_booking_state_constraints` (reverses `0005`).
  2. `inventory` to `0002_roomreservation_allotment_rooms_and_more` (reverses triggers `0004` and table `0003`).
  3. `pricing` to `0001_initial` (reverses `0002`).
  4. `transport` to `0001_initial` (reverses `0002`).
  5. `experiences` to `0001_initial` (reverses `0002`).
- Trigger removal order: `inventory.0004` reverse drops triggers; `packages.0004`/`packages.0005` reverse drops 34 triggers. All guarded by vendor check.
- Foreign-key dependency risks: all new FKs use `PROTECT`, so deletion of referenced rows is blocked. Reverse migrations may fail if dependent rows exist.
- After any new-product data exists, reverse is unsafe:
  - Reversing `bookings.0005` loses product FKs and `quantity`; restored `ck_booking_version_consistency` rejects new-type Bookings.
  - Reversing `inventory.0003` drops all capacity rows.
  - Reversing `pricing.0002` removes product targeting; existing rules become global.
  - Reversing `experiences.0002` or `transport.0002` drops slots/sessions and tax/kind fields.
- MySQL DDL is non-transactional; a failed middle migration can leave partial schema and requires backup and manual DDL recovery.
- Rollback is safe only before new product data exists and only with a verified backup.
- Conditions that make rollback unsafe: any CapacityReservation, new-product Booking, PriceSnapshot with new product FKs, or new price rules targeting new products.

## 10. Production preflight checklist

Evidence already available:
- Migration graph resolves with no cycle (F-02 verification).
- Forward/reverse/reapply passed on disposable SQLite (implementation and F-02 verification).
- `manage.py check` passes (0 issues).
- `makemigrations --check --dry-run` reports no changes.
- Application-level guards for CapacityReservation tested on SQLite.
- F-04 read-only audit and compatibility analysis documented (BLOCKED on data).
- F-05 infrastructure inspection documented (BLOCKED on servers).

Evidence missing:
- Confirmed production database engine and version (J.15).
- Verified current production migration state.
- Fresh verified production backup.
- Successful restore drill.
- Read-only legacy-data compatibility audit on a production copy.
- MySQL/MariaDB runtime verification (F-05).
- Migration forward and reverse evidence on MySQL/MariaDB.
- Trigger and constraint verification on MySQL/MariaDB.
- Row-lock and concurrency verification on MySQL/MariaDB.

Evidence requiring separate owner approval:
- Any production database access or query.
- Any backup creation, copy or restoration.
- Any migration execution against production.
- Any maintenance window scheduling.
- Any production data modification or cleanup.

Actions that must not be performed during this audit (and were not performed):
- No production database access.
- No `.env` access or modification.
- No migration execution.
- No backup creation or restoration.
- No source, model, migration, test or settings change.
- No commit, push or deployment.

## 11. Exact blockers and their evidence

1. Production engine/version unverified (J.15). Evidence: no production access; documentation claims SQLite but is not verified.
2. Production migration state unknown. Evidence: no `showmigrations` output from production.
3. No production backup available in workspace. Evidence: no `backups/` directory, no backup files.
4. No restore drill completed. Evidence: no restore evidence; only documented procedure.
5. Legacy data compatibility unverified. Evidence: F-04 BLOCKED; no business dataset.
6. MySQL/MariaDB runtime unverified. Evidence: F-05 BLOCKED; no servers available.
7. MySQL DDL non-transactional recovery untested. Evidence: no MySQL server.
8. Rollback safety after new-product data not validated on production engine.

## 12. Final F-06 verdict

- Verdict: BLOCKED.
- Production readiness cannot be established safely.
- No PASS is claimed.
- Production engine, legacy-data compatibility and backup/restore readiness remain unverified.
- No production system was accessed (expected: NO).
