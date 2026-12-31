# Phase 0.5 — Production Read-Only Evidence Report

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: eca93141aeb9b7862a3cb8c3565e2d02159c2b97
Authorization: Owner explicitly approved read-only production inspection only.

## 1. Audit scope and authorization

Scope: collect read-only evidence for F-04 (legacy Booking data) and F-06 (production migration readiness) on the production system at https://atlastravel.mahburrahman.online/ (cPanel repository /home/mahburra/repositories/Atlas_Travel).

Authorization was limited to read-only inspection. No write, migration, import, deployment, commit or push was authorized or performed.

## 2. Production access method

- HTTP reachability: VERIFIED. The production URL responded with HTTP 302 during this task. This is an HTTP-level observation only; it is not database evidence.
- SSH / shell access to the production server: NOT AVAILABLE. No SSH key or credential was present in this environment. The production filesystem and database are not mounted here.
- cPanel database access: NOT AVAILABLE. No cPanel API token or database credential was available without reading .env, which is prohibited.
- Django admin / API access: NOT AVAILABLE. No admin credentials were available, and no authentication was attempted.
- .env: NOT READ. No .env file was read, modified, created or displayed. No secrets were printed.
- Database target rule: production evidence must inspect only the database configured as Django `DATABASES["default"]`. No separate connection or hardcoded database path may be used. The engine must be determined from that configured default database, not assumed from local settings.

Conclusion: safe read-only access to the production database could not be established from this environment. Per the task instructions, production database evidence collection stopped at this point. No production data was invented or assumed.

## 3. Database engine and version

- Status: OWNER-CONFIRMED. Production uses SQLite3 as Django `DATABASES["default"]`. This is not a configuration guess; it is the owner's confirmation of the actual production database.
- Future MySQL/MariaDB targets are not the current production database and are not a current production requirement.
- Exact SQLite version: NOT VERIFIED. Run `SELECT sqlite_version();` against the configured default database to obtain it.
- No separate connection or hardcoded database path may be used.

## 4. F-04 — Four-gap findings with counts

All counts below are NOT VERIFIED because production database access was unavailable.

- Gap 1 (HOTEL requires `hotel` non-null): NOT VERIFIED. Total HOTEL rows and violating row count could not be collected.
- Gap 2 (HOTEL requires `quote` null): NOT VERIFIED. Violation count could not be collected.
- Gap 3 (HOTEL requires `is_custom=False`): NOT VERIFIED. Violation count could not be collected.
- Gap 4 (PACKAGE requires `hotel` null): NOT VERIFIED. Violation count could not be collected.
- Total Booking rows: NOT VERIFIED.
- Product-type distribution: NOT VERIFIED.
- Unexpected product_type values: NOT VERIFIED.
- NULL values in relevant columns: NOT VERIFIED.

No production rows were read, modified or exposed. No personal data was collected.

## 5. Booking data distribution

- Status: NOT VERIFIED. All booking data distribution counts are inaccessible from this environment.

## 6. Migration state

- Status: NOT VERIFIED. Installed migration records, unapplied migrations and migration inconsistencies could not be inspected because no database access was available.
- No `migrate`, `makemigrations` or database-changing command was run against production.

## 7. Backup evidence

- Status: NOT VERIFIED. No backup file, size, timestamp, permission or integrity could be inspected because the production filesystem is not accessible from this environment.
- No backup was created, moved, overwritten or deleted.

## 8. Restore and rollback readiness

- Production engine is SQLite3 (owner-confirmed). Reverse-migration and restore evidence must be judged against SQLite, not MySQL.
- Documented restore procedure: NOT VERIFIED in production.
- Tested disposable-database restore: VERIFIED on disposable SQLite and MySQL 8.0.46 during Phase 0.5 (run 52754623232). The SQLite drill is relevant to production; the MySQL drill is future-target evidence only.
- Reverse migrations tested against a database matching production schema: NOT VERIFIED against the production SQLite schema.
- Rollback ownership documented: NOT VERIFIED in production.

## 9. F-04 recommendation based on actual data

No actual production data was available. Therefore no data-based recommendation can be made. F-04 remains BLOCKED pending a successfully executed read-only audit on a production copy.

## 10. F-06 readiness assessment

F-06 remains BLOCKED. None of the F-06 acceptance requirements (production engine/version, migration state, row counts, violation counts, backup availability, restore drill) could be verified because production database and filesystem access were unavailable.

## 11. Evidence gaps and required owner decisions

Inaccessible evidence:
- Production SQLite version (run `SELECT sqlite_version();`).
- Production migration state and row counts.
- F-04 strict violation counts on production data.
- Production migration state and row counts.
- F-04 strict violation counts on production data.
- Production backup file metadata and restore drill result.
- Production filesystem and deployment configuration.

Required owner actions to unblock:
1. Provide a read-only database copy or read-only database account reachable from an environment with database client access, or run the prepared read-only queries (docs/PHASE_0_5_REMAINING_FINDINGS_DECISION_REPORT.md §3.3) and return aggregate results.
2. Provide backup file metadata and restore-drill evidence from a separate disposable environment.
3. Record decisions D-1 to D-4 (F-04) and E-1 to E-4 (F-06) from docs/PHASE_0_5_COMPLETION_ACTION_PLAN.md.

## 12. Confirmation of no production change

- No production database write, migration, import, export or deletion occurred.
- No production file was created, modified, moved or deleted.
- No deployment, restart or cPanel Deploy HEAD Commit occurred.
- No commit, push or branch change occurred.
- No .env file was read, modified, created or displayed.
- No secrets or personal data were collected or printed.
- The production site was observed via a single HTTP GET (read-only) returning 302; no application state was changed.

## 13. Status outcome

- F-04: BLOCKED — production legacy-data evidence unavailable.
- F-06: BLOCKED — production readiness evidence unavailable.
- No status was changed to PASS. The acceptance audit F-04 and F-06 sections remain as previously recorded (BLOCKED).

STOP. Awaiting owner-provided read-only evidence and decisions before any remediation.