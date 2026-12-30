# Phase 0.5 — Final Consolidated Review

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30

## 1. Scope and method

This is a read-only consolidated review. No source, model, migration, test or settings file was changed. No production database was accessed. No database server was installed.

Evidence sources: Frozen Contract Revision 4, Revision 4 Final Technical Review, Phase 0.5 Implementation Preparation, Phase 0.5 Implementation Acceptance Audit, F-01/F-03 remediation report, F-02 dependency remediation report, F-04 legacy-data audit report, F-05 database runtime verification report, F-06 production migration readiness audit, plus direct inspection of source and migration files.

## 2. Consolidated F-01 to F-08 status

| Finding | Status | Severity | Evidence |
|---|---|---|---|
| F-01 Legacy quantity clean rule | PASS (remediated) | Resolved | `apps/bookings/models.py:271-279`; tests `tests/test_phase05_models.py:299-336` |
| F-02 pricing.0002 dependency | PASS (remediated) | Resolved | `apps/pricing/migrations/0002_pricebook_rule_product_refs.py:9-13`; F-02 report |
| F-03 CapacityReservation immutability | PASS (application/SQLite); MySQL trigger runtime unverified | Resolved at app level | `apps/inventory/models.py:176-195, 285-315, 373-386`; trigger migration `apps/inventory/migrations/0004_capacity_reservation_triggers.py:33-74` |
| F-04 Legacy product-reference strictness | BLOCKED | Blocker | `apps/bookings/models.py:133-163`; F-04 report; no business dataset |
| F-05 MySQL/MariaDB runtime verification | BLOCKED | Blocker | F-05 report; no MySQL/MariaDB server |
| F-06 Production migration readiness | BLOCKED | Blocker | F-06 report; no production access |
| F-07 A-2 GuideAvailability default | WARNING (Phase 2/3 gate) | Phase gate | `apps/experiences/models.py:55-58` |
| F-08 A-1 canonical lock order | PASS | Info | `apps/inventory/services.py:227-290, 316-338` |

No blocked finding was marked PASS without new evidence.

## 3. Evidence-based implementation acceptance assessment

Verified:
- Migration graph resolves with no cycle.
- Forward, reverse and reapply passed on disposable SQLite.
- `manage.py check` reports 0 issues.
- `makemigrations --check --dry-run` reports no changes.
- Application-level CapacityReservation guards tested on SQLite.
- F-01 and F-02 remediations verified.

Partially verified:
- F-03: application and SQLite guards pass; MySQL trigger runtime not verified.

Unverified:
- Production database engine and version.
- Production migration state.
- Backup availability and restore drill.

Blocked:
- F-04: no business dataset.
- F-05: no MySQL/MariaDB server.
- F-06: no production evidence.

Future implementation required:
- Dual-engine (MySQL 8.0.16+ and MariaDB 10.6+) runtime verification.
- Strict legacy constraint decision (F-04).
- Production migration execution (separate approved task).

## 4. MySQL compatibility gaps

| Area | Location | MySQL risk | Code change required? | Test needed |
|---|---|---|---|---|
| Engine switch | `atlas/settings.py:198-220` | Only `mysql` engine supported; MariaDB uses same backend but collation differs | Yes (MariaDB collation handling) | Settings test |
| Trigger SQL | `apps/packages/migrations/0004-0005`, `apps/inventory/migrations/0004` | Uses backticks and SIGNAL; MySQL 8.0 supports | No (already guarded) | Trigger runtime test |
| Generated columns | `apps/agencies/kyc.py:103, 294`; migrations | `db_persist=True` creates STORED generated columns; MySQL 8.0 supports | No | Migration test |
| Collation | `atlas/settings.py:216` (`utf8mb4_0900_ai_ci`) | MySQL 8.0-only collation; not valid on MariaDB | Yes for MariaDB | Test DB creation |
| `skip_locked` | `apps/inventory/services.py:321, 497` | MySQL 8.0.1 supports SKIP LOCKED | No | Concurrency test |
| Unique constraints with NULL | `apps/inventory/migrations/0003` (`active_marker` nullable) | MySQL allows multiple NULLs in unique index; relies on this for multiple RELEASED rows | No (by design) | Constraint test |
| sql_mode | `atlas/settings.py:208` | `NO_ENGINE_SUBSTITUTION` is MySQL-specific; MariaDB may ignore or error | Possibly | Smoke test |
| Non-transactional DDL | All migrations | Failed middle migration leaves partial schema | Operational (backup) | Restore drill |

## 5. MariaDB compatibility gaps

| Area | Location | MariaDB risk | Code change required? | Test needed |
|---|---|---|---|---|
| Engine/collation | `atlas/settings.py:198-220` | `utf8mb4_0900_ai_ci` does not exist on MariaDB; must use `utf8mb4_unicode_ci` or `utf8mb4_general_ci` | Yes | Test DB creation |
| Django version support | `requirements` / Django 5.2.19 | Django 5.2 supports MariaDB 10.5+ (verify exact minimum) | Verify | Environment check |
| Trigger syntax | Trigger migrations | MariaDB supports SIGNAL and `<=>`; trigger body syntax compatible | Verify | Trigger runtime test |
| `skip_locked` | `apps/inventory/services.py:321, 497` | MariaDB added SKIP LOCKED in 10.6.0 (verify) | Possibly guard | Concurrency test |
| Generated columns | `apps/agencies/kyc.py` | MariaDB 10.2+ supports STORED generated columns | Verify | Migration test |
| sql_mode | `atlas/settings.py:208` | MariaDB sql_mode values differ; `NO_ENGINE_SUBSTITUTION` may be unsupported | Yes (conditional) | Smoke test |
| JSON field | Many models | MariaDB stores JSON as LONGTEXT with CHECK; Django backend handles | Verify | Migration test |
| Isolation level | `atlas/settings.py:210` | `read committed` is valid on MariaDB InnoDB | No | Smoke test |

## 6. Shared compatibility requirements

- All application queries go through the Django ORM; no SQLite-specific raw SQL in business logic.
- Raw SQL found is portable: `SELECT 1` (`apps/core/views.py:255`), encrypt migrations use `%s` placeholders (`apps/accounts/migrations/0005`, `apps/bookings/migrations/0003`), trigger verification script.
- `JSONField` used as document storage; no JSON lookups (`contains`, `has_key`) found.
- `USE_TZ = True` with UTC; both engines store timezone-aware datetimes.
- Decimal fields use explicit `max_digits`/`decimal_places`; no precision loss expected.
- UUID fields use Django `UUIDField` (char(32) on MySQL/MariaDB).
- `select_for_update()` is the portable locking form.
- Character set must be `utf8mb4` for Bengali/Unicode support on both engines.

## 7. Infrastructure needed for actual dual-engine verification

- Isolated disposable MySQL 8.0.16+ server (not production).
- Isolated disposable MariaDB 10.6+ server (not production).
- Test databases with `CREATE`, `DROP`, `CREATE TRIGGER`, `DROP TRIGGER` privileges.
- `DJANGO_DB_ENGINE=mysql` with separate env vars for each engine.
- Separate collation handling for MariaDB (env or settings override).
- Ability to run `manage.py migrate`, `makemigrations --check`, pytest, `trigger_verify.py`.
- No production credentials; no `.env` modification (use environment variables in the test shell).
- No elevated permissions needed beyond test DB grants.

## 8. SQLite-to-MySQL/MariaDB migration strategy

See `docs/MYSQL_MARIADB_DUAL_DATABASE_MIGRATION_ROADMAP.md` for the full staged plan. Summary:

- Stage A: Keep SQLite functional; verify MySQL and MariaDB support.
- Stage B: Disposable test environments for both engines.
- Stage C: Schema mapping, data export/import, integrity checks, rollback.
- Stage D: Production cutover with owner approval gates.

## 9. Production cutover and rollback requirements

- Confirmed production engine/version.
- Verified current migration state.
- Fresh verified backup.
- Successful restore drill.
- Read-only legacy-data audit.
- MySQL/MariaDB runtime verification.
- Forward and reverse migration evidence.
- Trigger and constraint verification.
- Rollback procedure and recovery plan.
- Explicit owner approval.

## 10. Exact blockers and owner decisions

1. F-04: owner decision on strict legacy reference exclusivity; requires approved production copy.
2. F-05: requires isolated MySQL 8.0.16+ and MariaDB 10.6+ servers.
3. F-06: requires production engine/version, migration state, backup and restore drill.
4. MariaDB collation strategy: owner decision on default collation (`utf8mb4_unicode_ci` vs `utf8mb4_general_ci`).
5. Whether MariaDB is a first-class target or MySQL-only with MariaDB best-effort.

## 11. Recommended implementation sequence

1. Provision isolated MySQL 8.0.16+ and MariaDB 10.6+ test servers (owner approval).
2. Add MariaDB collation handling to settings (owner-approved change, separate task).
3. Run full migration forward/reverse/reapply on both engines.
4. Run trigger and constraint tests on both engines.
5. Run concurrency tests on both engines.
6. Run read-only legacy-data audit on approved production copy.
7. Obtain fresh backup and complete restore drill.
8. Obtain explicit owner approval for production migration.

## 12. Files and code areas that may require future changes

- `atlas/settings.py` — database engine switch, collation, sql_mode.
- `apps/inventory/services.py` — `skip_locked` usage may need MariaDB guard.
- `apps/agencies/kyc.py` — generated columns verification.
- Trigger migrations — MariaDB syntax verification.
- `tests/conftest.py` — MySQL-only test gating may need MariaDB handling.
- `scripts/trigger_verify.py` — MariaDB trigger verification.

## 13. Verification performed

- Read all required reports and source files.
- `git diff --check` passed.
- No source or migration file modified.
- No production database accessed.

Branch: freebuff/phase-0-5
HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30
Production system accessed: NO
