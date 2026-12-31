# Phase 0.5 — Minimum Remediation Plan (F-04 and F-06)

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: eca93141aeb9b7862a3cb8c3565e2d02159c2b97
Change control: Planning only. No source, model, migration, test or database change is made by this document. No production access is performed.

## 1. Basis

- Production database: SQLite3, configured as Django `DATABASES["default"]` (owner-confirmed). MySQL/MariaDB are future targets only.
- F-04 and F-06 remain BLOCKED. No production evidence has been collected yet.
- This plan is conditional. It activates only after the owner returns the read-only aggregate evidence from docs/PHASE_0_5_OWNER_EXECUTABLE_READ_ONLY_SQL_PACK.md and records decisions D-1 to D-4 and E-1 to E-4.

## 2. F-04 minimum remediation (conditional)

Prerequisite: owner returns aggregate counts for all four gaps and records D-1 to D-4.

Path A — If all four gap counts are zero (no violating rows):
- Apply the strict Revision 4 §B.2 constraint in one migration (do not modify migration 0005).
- Add the missing tests from docs/PHASE_0_5_F04_LEGACY_DATA_CONSTRAINT_INVESTIGATION.md §7.
- Run the full Phase 0.5 test suite on disposable SQLite.
- Update F-04 status to PASS after verification.

Path B — If any gap count is greater than zero:
- Owner decides per D-3: approve cleanup/backfill with verified backup, or record a waiver.
- If cleanup approved: write a separate data-migration script under owner review; run it only on a backup copy first; verify counts return to zero; then apply the strict constraint.
- If waiver recorded: keep the legacy-compatible constraint and document the accepted incompatibility; close F-04 as WAIVED with owner sign-off.

Application-level step (D-2, path independent):
- Add the four missing checks to `Booking.clean()` for HOTEL (`hotel` required, `quote` null, `is_custom=False`) and PACKAGE (`hotel` null), gated by owner decision D-2.
- Add tests for `Booking.clean()` before touching the database constraint.

## 3. F-06 minimum remediation (conditional)

Prerequisite: owner returns SQLite engine version, migration state, row counts, backup metadata and restore-drill evidence, and records E-1 to E-4.

- Verify the production migration state against the expected Phase 0.5 migration list.
- If any expected migration is missing, do not run `migrate` on production. Prepare a reviewed migration plan for owner approval.
- Complete a restore drill on a separate disposable SQLite database that matches the production schema.
- Document rollback ownership and reverse-migration steps.
- Update F-06 status only after all acceptance requirements are satisfied.

Future MySQL/MariaDB work is separate and is not part of current production remediation.

## 4. What cannot be done now

- No production evidence has been collected.
- No owner decisions D-1 to D-4 or E-1 to E-4 have been recorded.
- No migration, cleanup, or constraint change may proceed without both evidence and decisions.

## 5. Next actionable step

1. Owner runs the read-only procedure in docs/PHASE_0_5_OWNER_EXECUTABLE_READ_ONLY_SQL_PACK.md (section 4 or 5) against the production SQLite database configured as Django `DATABASES["default"]`.
2. Owner returns aggregate counts, migration records and backup metadata.
3. Owner records decisions D-1 to D-4 and E-1 to E-4.
4. After that, execute the relevant path in section 2 and section 3, then update the acceptance audit.

No commit, push or deployment is performed by this plan.