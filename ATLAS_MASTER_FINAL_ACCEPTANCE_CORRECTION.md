# ATLAS MASTER — FINAL ACCEPTANCE CORRECTION

**Date:** 2026-12-06
**Scope:** Documentation-only correction of the Atlas Travel Marketplace master delivery.
**Status:** **WP06.2a NOT READY — G2 NOT AUTHORIZED.**

This document corrects specific claims in the prior cleanup/audit delivery. It does not modify application source, migrations, tests, dependencies, business decisions, or any archive. It records independently inspected evidence, archive-contained historical evidence, agent-reported claims, and unresolved defects separately.

---

## 1. Correction: ON_REQUEST is NOT currently protected from instant booking

### 1.1 Prior (incorrect) claim

`ATLAS_MASTER_CLEANUP_AND_DELIVERY_REPORT.md` §5 ("Business Logic preservation result") states:

> "ON_REQUEST requires enquiry and Admin confirmation; not instant-bookable."

This statement is **not supported by the current source code** and must not be treated as a verified preservation result. It records the *approved business rule* (A-06-10), not the *implemented behaviour*.

### 1.2 Independently inspected source evidence

The following paths were read directly from the working tree:

| Location | Evidence |
|---|---|
| `apps/packages/models.py` (`PackageDeparture.is_bookable`) | `return self.status in {DepartureStatus.SCHEDULED, DepartureStatus.ON_REQUEST} and self.seats_available > 0` — ON_REQUEST is treated as bookable. |
| `apps/bookings/services.py` (`create_package_booking`) | Rejects `CANCELLED` and `SOLD_OUT` only. No rejection of `ON_REQUEST`. |
| `apps/bookings/api_views.py` (package booking API) | `status__in=(DepartureStatus.SCHEDULED, DepartureStatus.ON_REQUEST)` — ON_REQUEST passes the departure filter. |
| `apps/agencies/api_views.py` (agency package booking API) | `status__in=(DepartureStatus.SCHEDULED, DepartureStatus.ON_REQUEST)` — same. |
| `apps/packages/api_views.py` (package price API) | `status__in=("SCHEDULED", "ON_REQUEST")` — ON_REQUEST priced as instant. |
| `apps/packages/views.py` (`book_package`, `book_package` view) | Rejects only `{"CANCELLED", "SOLD_OUT", "COMPLETED"}`; `is_bookable` includes ON_REQUEST. |

### 1.3 Corrected classification

- **Approved business rule (unchanged):** ON_REQUEST must require enquiry and Admin confirmation; it must never be instant-bookable (A-06-10, BR-AVL-06, PACKAGE_ENGINE §9.4).
- **Implemented behaviour (defect):** ON_REQUEST is currently instant-bookable through the model, service, booking APIs, price API, and the web booking view. This is an **existing critical business-rule defect** and a prerequisite blocker (PRE-2A-01).
- **WP06.2a impact:** WP06.2a must continue to present ON_REQUEST only with an enquiry CTA and must not claim the booking path is compliant. Discovery/CTA work does not make the instant-booking path truthful.

### 1.4 Required prerequisite (not implemented here)

PRE-2A-01 (`ON_REQUEST` instant-booking rejection) remains a separate prerequisite work package. It is not implemented by this correction and is not authorized by this document. No source change was made.

---

## 2. Correction: Git packaging statement

### 2.1 Prior claim to correct

`ATLAS_MASTER_CLEANUP_AND_DELIVERY_REPORT.md` §10 states the source zip "excludes … `.git`". This is inaccurate.

### 2.2 Independently inspected evidence

Direct inspection of `ATLAS_TRAVEL_MASTER_PROJECT.zip`:

- The archive **contains** a file named `.git` of size **63 bytes**.
- Its content is: `gitdir: /workspace/repo.git/worktrees/896e1c0ba7768433881cbbf3`
- This is a **Git worktree pointer file**, not a repository. It contains no commits, no objects, no refs, and no history.

### 2.3 Corrected statement

The source ZIP contains a 63-byte `.git` worktree pointer file. It does **not** contain the complete Git repository or any Git history. The pointer references a sandbox-local path (`/workspace/repo.git/worktrees/896e1c0ba7768433881cbbf3`) that will not exist for a recipient. A recipient cannot run `git log`, `git checkout`, or any Git operation against the archive. The archive is a source snapshot, not a Git clone.

This is recorded as a packaging defect. Per the task constraints, no replacement archive was created; the defect is documented here and in `ATLAS_MASTER_FINAL_ACCEPTANCE_REPORT.md`. If the owner authorizes a rebuild, the `.git` pointer (and any sandbox-local metadata) must be excluded so the archive is a clean source snapshot, or a proper repository export must be produced.

---

## 3. Reconciliation of commit references

### 3.1 Independently established (from `git log` in this worktree)

| Reference | Value | Source |
|---|---|---|
| Audit baseline (source-version map) | `3f4561eb04a318375cd1544da888d268874a159f` | `ATLAS_MASTER_AUDIT/ATLAS_MASTER_SOURCE_VERSION_MAP.md` §1; verified against `git log` (present in history). |
| Before-cleanup commit (cleanup report) | `a59190dce64dd0ebae5e2ac517b2b5721c6f47a7` | `ATLAS_MASTER_CLEANUP_AND_DELIVERY_REPORT.md` §1/§11; verified present in `git log`. |
| After-cleanup commits | `e9a3548`, `552ad60`, `7097869` | `git log` (this worktree). Final HEAD: `709786928d217f322b56edee32fd1e44a3b73ab2`. |

### 3.2 Not independently establishable

- **Which commit the source ZIP represents.** The `.git` pointer encodes no commit. The archive's file content (includes `drf-spectacular==0.30.0` in `requirements.txt` and the cleanup report) is consistent with a post-`a59190d` state, but the exact commit cannot be derived from the archive alone. Marked: **not independently established.**
- **The "38 deltas / 15 modified, 23 deleted" claim** in the source-version map (§2) for historical zips: these were computed against worktree state at audit time and are not re-verified here. Marked: **agent-reported, not re-verified.**
- **The historical source archives** (`atlas-phase05-*`, `atlas-wp061-*`) are in `BACKUP_PRE_CLEANUP_2026-12-06/` and were not re-extracted or re-verified in this correction. Their commit mappings remain as documented in the source-version map, unverified by this correction.

### 3.3 No invented relationship

No commit relationship was invented. The source ZIP is treated as an unversioned snapshot whose commit anchor is unknown.

---

## 4. Reconciliation of MySQL test evidence

### 4.1 Independently inspected evidence (archive-contained)

| Evidence | Location | Content |
|---|---|---|
| WP06.1 final full suite | `BACKUP_PRE_CLEANUP_2026-12-06/artifacts/qa/wp061_final/full_suite_final2.log` | `535 passed, 3 skipped in 110.38s` |
| Round-2 verification | `BACKUP_PRE_CLEANUP_2026-12-06/artifacts/verification_round2.log` | `manage.py check`: 0 issues; `makemigrations --check --dry-run`: No changes detected; fresh MySQL DB migrate OK; pytest section empty (no result recorded). |
| Round-1 verification | `BACKUP_PRE_CLEANUP_2026-12-06/artifacts/verification.log` | Same check/migration results; pytest section empty. |

### 4.2 Agent-reported claims (not independently re-run here)

- Cleanup report §8: "Test suite: 535 passed, 3 skipped (pytest, DJANGO_ENV=test, MySQL available via local infra). Matches reported baseline." — This is the **agent's report of a cleanup-phase rerun**. No log from the cleanup phase records the 535/3 result in the backup (the verification logs' pytest sections are empty). The only archive-contained evidence for 535/3 is `full_suite_final2.log`, which is **WP06.1 acceptance evidence**, not cleanup-phase evidence. **Do not claim the full suite was rerun during cleanup unless that run is evidenced; treat 535/3 as the historical WP06.1 baseline.**
- Cleanup report §8: "MySQL/Redis: provisioned locally via scripts/dev_infra_setup.sh; tests executed against MySQL." — Supported for the historical WP06.1 run (MySQL 8.0.40, 91 atlas tables recorded). Not re-verified in this correction (no DB available in this pass; no source/test execution performed).

### 4.3 Migration consistency check (distinct from tests)

- `makemigrations --check --dry-run` reported "No changes detected" in both verification rounds. This check does **not** require a live database for the model-state comparison; the "DB connection warning (MySQL unavailable for consistency check)" note in the cleanup report refers to environments where the check was run without MySQL. It must not be conflated with the test suite, which did execute against MySQL (historical evidence).
- The cleanup report's phrasing conflates the two. Corrected: tests (535/3) ran against MySQL per historical evidence; the migration-consistency check reported no changes and is a separate, DB-independent (for model-state) check.

### 4.4 What was NOT done in this correction

No test was rerun. No database was started. No source was executed. Evidence above is documentary only.

---

## 5. ZIP hash and integrity re-verification (independently executed)

| Archive | SHA256 (this pass) | Matches reported | `unzip -t` |
|---|---|---|---|
| `ATLAS_TRAVEL_MASTER_PROJECT.zip` | `76c711cee2b924d93fa8b1794008fecc6975e07dd069a28f2994789b60e57243` | Yes | OK |
| `ATLAS_TRAVEL_MASTER_QA_EVIDENCE.zip` | `6f17036c7858c35215a1132b5ea2c0365bc62b34fd6ab918fb3b86c7d9ad84bf` | Yes | OK |

No archive was replaced or modified. The `.git` pointer defect (§2) is documented but the archive is left unchanged.

---

## 6. Evidence classification summary

| Claim | Classification |
|---|---|
| ON_REQUEST currently instant-bookable (defect) | Independently inspected (source code) |
| Approved rule: ON_REQUEST = enquiry/Admin confirmation | Approved decision (unchanged) |
| Source ZIP has 63-byte `.git` worktree pointer | Independently inspected (zip listing + content) |
| Source ZIP lacks full Git history | Independently inspected |
| Commit hashes (3f4561e, a59190d, 7097869) | Independently established (`git log`) |
| Source ZIP's exact commit anchor | Not independently established (marked) |
| Historical zip delta counts | Agent-reported, not re-verified |
| 535 passed / 3 skipped | Archive-contained historical evidence (WP06.1); cleanup-phase rerun not evidenced |
| Tests executed against MySQL | Archive-contained historical evidence (MySQL 8.0.40, 91 tables) |
| Migration consistency: no changes | Archive-contained historical evidence |
| DB connection warning on migration check | Agent-reported (cleanup report) |
| ZIP hashes & integrity | Independently re-verified (this pass) |

---

## 7. Final status

- ON_REQUEST instant-booking defect: **recorded as existing critical business-rule defect and prerequisite blocker (PRE-2A-01). Not fixed here.**
- WP06.2a: **NOT READY.**
- G2: **NOT AUTHORIZED.**
- No source, migration, test, dependency, or archive was modified. Only this documentation correction and the paired final acceptance report were created.
