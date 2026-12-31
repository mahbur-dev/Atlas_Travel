# Phase 0.5 — Completion Action Plan (F-04 and F-06)

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: eca93141aeb9b7862a3cb8c3565e2d02159c2b97
Change control: READ-ONLY planning. No source, model, migration, test, database or production change is made by this document.

## 1. Purpose

This plan states exactly what remains to close Phase 0.5 findings F-04 and F-06. It does not repeat the completed F-04 investigation or the F-06 audit. It lists the evidence and decisions still required, who must provide them, and what can be done safely now.

## 2. Current Phase 0.5 status

- F-01: PASS
- F-02: PASS
- F-03: PASS
- F-05: PASS (database runtime verification on MySQL 8.0.46, MariaDB 10.6.28, SQLite; run 52754623232)
- F-08: PASS
- F-04: BLOCKED — legacy data and owner decision pending
- F-06: BLOCKED — production readiness pending

F-04 and F-06 are the only open blockers for Phase 0.5 completion.

## 3. F-04 — Legacy constraint compatibility

### 3.1 What is already known

- The current `ck_booking_product_reference` (apps/bookings/models.py:133-163; migration 0005:79) is deliberately legacy-compatible and matches Preparation §5.2.
- Four combinations are permitted that strict Revision 4 §B.2 would reject:
  - Gap 1: HOTEL row with `hotel` null.
  - Gap 2: HOTEL row with `quote` set.
  - Gap 3: HOTEL row with `is_custom=True`.
  - Gap 4: PACKAGE row with `hotel` set.
- The read-only audit SQL and ORM queries are already prepared (docs/PHASE_0_5_REMAINING_FINDINGS_DECISION_REPORT.md §3.3 and §3.4).
- A prior read-only audit ran only on a disposable, empty SQLite database (0 Booking rows). It proved the query path works but provided no legacy-data evidence.
- The F-04 investigation report (docs/PHASE_0_5_F04_LEGACY_DATA_CONSTRAINT_INVESTIGATION.md) documents all four gaps, risks, compatibility, missing tests and classifications.

### 3.2 What is required to resolve F-04

A. Production legacy-data evidence (separately approved read-only access):
   - A read-only copy, read replica or staging clone of the target/production database, accessed with a read-only account.
   - Execution of the four read-only audit queries from docs/PHASE_0_5_REMAINING_FINDINGS_DECISION_REPORT.md §3.3:
     1. Grouped counts by product_type, package_version_id, hotel_id, quote_id, is_custom.
     2. Compact null/flag summary grouped by product_type and flags.
     3. Strict Revision 4 §B.2 violation counts (hotel_missing_hotel, hotel_with_quote, hotel_custom_true, hotel_with_package_version, package_with_hotel, and the PACKAGE consistency checks).
     4. Row detail for any violating rows.
   - The total Booking row count and product-type distribution.
   - The counts of rows violating each of the four gaps.

B. Owner decisions (no production access needed):
   - Decision D-1: Keep the legacy-compatible constraint indefinitely, or tighten it to strict Revision 4 §B.2.
   - Decision D-2: If tightening is chosen, whether to enforce at application level (Booking.clean()) first, database level first, or both together, and in which phase.
   - Decision D-3: If violating rows exist, whether to approve data cleanup/backfill with a verified backup, or record an explicit waiver.
   - Decision D-4: Whether the four gaps may be tightened independently or only as a group.

C. Software work (only after decisions A and B are recorded):
   - Update Booking.clean() to reject the four combinations (if D-1/D-2 approve).
   - Add a new migration that tightens ck_booking_product_reference (do not modify the existing 0005 migration).
   - Add the missing tests from docs/PHASE_0_5_F04_LEGACY_DATA_CONSTRAINT_INVESTIGATION.md §7.
   - Run the full Phase 0.5 test suite on disposable SQLite and MySQL 8.0.16+.
   - Run a reverse-migration test on a disposable database before any new-product data exists.

### 3.3 What can be resolved safely now (no approval needed)

- Nothing that changes F-04 status. The investigation and audit SQL are already complete.
- The only safe action now is to prepare the read-only access request and the owner decision record for D-1 to D-4.

### 3.4 What requires owner input

- Decisions D-1, D-2, D-3 and D-4 in §3.2.B.
- Approval to request read-only production access (see §3.5).

### 3.5 What requires separately approved production access

- The read-only audit in §3.2.A. This requires a separate owner approval that names the database copy, the read-only account, the queries to run and the person responsible. No production access is performed by this plan.

## 4. F-06 — Production migration readiness

### 4.1 What is already known

- The Phase 0.5 migration set is internally consistent on SQLite and has a documented forward/reverse path.
- F-05 passed on disposable MySQL 8.0.46, MariaDB 10.6.28 and SQLite (run 52754623232).
- The F-06 audit (docs/PHASE_0_5_F06_PRODUCTION_MIGRATION_READINESS_AUDIT.md) confirms no production database was accessed and lists the unverified items.

### 4.2 What is required to close F-06

A. Production evidence (separately approved read-only access):
   - Production database engine and version.
   - Production migration state (which migrations are applied).
   - Row counts for bookings_booking, bookings_pricesnapshot and pricing_pricebookrule.
   - Product-type distribution and the F-04 strict violation counts on the production copy.
   - Backup availability and a completed restore drill.
   - Confirmation of the deployment engine (SQLite default vs MySQL target) and its version.

B. Owner decisions:
   - Decision E-1: Approve or reject the production migration window and maintenance plan.
   - Decision E-2: Approve the backup and restore-drill procedure and who performs it.
   - Decision E-3: Approve the rollback owner and rollback steps.
   - Decision E-4: Confirm whether production stays on SQLite or migrates to MySQL 8.0, and on what schedule.

C. Software and operational work (only after A and B):
   - Run the forward migration on a disposable database that matches the production engine and version.
   - Run the reverse migration on a disposable database before any new-product data exists.
   - Complete the MySQL trigger verification on the matching engine version.
   - Update the acceptance audit and F-06 status only after evidence exists.

### 4.3 What can be resolved safely now

- Prepare the production evidence checklist in §4.2.A as a request template for owner approval.
- Confirm the migration graph and trigger counts on disposable databases (already done in Phase 0.5).

### 4.4 What requires owner input

- Decisions E-1 to E-4 in §4.2.B.

### 4.5 What requires separately approved production access

- All items in §4.2.A. No production access is performed by this plan.

## 5. Distinguishing blockers

### Software blockers (can be fixed in code, no owner decision needed)

- None identified for F-04 or F-06. The software and migration set are complete; the blockers are evidence and decisions, not code.

### Owner decisions required

- F-04: D-1 to D-4 (§3.2.B).
- F-06: E-1 to E-4 (§4.2.B).

### Production-only evidence required

- F-04: read-only audit counts and violating rows (§3.2.A).
- F-06: engine/version, migration state, row counts, violation counts, backup/restore readiness (§4.2.A).

## 6. Blockers that can be resolved safely now

- None that change F-04 or F-06 status. The investigation, audit SQL and F-06 audit are already complete.
- Safe actions available now: prepare the read-only access request and the owner decision record. No code or data change.

## 7. Exact owner input required

1. Approve or reject read-only production access for the F-04 audit (§3.2.A) and the F-06 evidence collection (§4.2.A), naming the database copy, account, queries and responsible person.
2. Record decisions D-1 to D-4 for F-04.
3. Record decisions E-1 to E-4 for F-06.
4. Approve the backup and restore-drill procedure for F-06.

## 8. Separately approved production access required

- F-04 read-only audit on a production copy (§3.2.A).
- F-06 production evidence collection (§4.2.A).
- No production writes, migrations, imports or publishing are authorised by this plan.

## 9. Recommended next implementation task

Phase 1 — Package Booking System Completion, as already started. F-04 and F-06 remain BLOCKED and do not block Phase 1 software work, because Phase 1 does not touch Booking constraints, migrations or production. Phase 0.5 completion resumes only after the owner provides the decisions and approved read-only access listed above.

Phase 0.5 status remains BLOCKED until F-04 and F-06 are resolved with evidence.

## 10. Branch, HEAD and Git status

- Branch: freebuff/phase-0-5
- HEAD: eca93141aeb9b7862a3cb8c3565e2d02159c2b97
- origin/main: eca93141aeb9b7862a3cb8c3565e2d02159c2b97
- Working tree: modified files (apps/packages/readiness.py, tests/conftest.py) plus untracked files (apps/packages/management/commands/package_readiness.py, tests/test_phase1_package_booking.py, docs/PHASE_0_5_F04_LEGACY_DATA_CONSTRAINT_INVESTIGATION.md, docs/PHASE_1_PACKAGE_BOOKING_IMPLEMENTATION_REPORT.md, docs/PHASE_0_5_COMPLETION_ACTION_PLAN.md). No staged changes. No commit or push performed. No .env touched.