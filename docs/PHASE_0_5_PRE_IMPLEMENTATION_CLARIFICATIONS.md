# Atlas Travel — Phase 0.5 Pre-Implementation Clarifications (READ-ONLY)

**Controlling documents:**
- `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md` (Revision 4)
- `docs/REVISION_4_FINAL_TECHNICAL_REVIEW.md` (Addendum; controls where it amends Revision 4)
- `docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md` (Preparation report)

**Scope:** targeted clarification of five points before Phase 0.5 implementation.
**Restrictions applied:** read-only. No source code, model, migration, settings or database change was made. No `.env` was read or modified. No database or production environment was queried or touched. No import, publish, booking, commit, push or deployment ran. Revision 4 and the Addendum were not edited. No owner decision was approved or resolved. Only this report was created.

**Labels:**
- **[VERIFIED]** — observed directly in this session from files or Git metadata.
- **[SOURCE]** — read from source code.
- **[CONTRACT]** — quoted or derived from Revision 4 or the Addendum.
- **[RECOMMENDATION]** — proposed technical ruling; not approved.
- **[UNRESOLVED]** — needs owner or architect decision.

---

## 1. Git baseline verification

### 1.1 Facts verified [VERIFIED]

| Item | Verified value |
|---|---|
| Intended contract baseline | `main @ ac3e04331ff4fa3df83c1e02b94bdd34751ada30` ("Add customer-facing sample package catalogue", 2026-12-29) |
| Git repository | Shared bare repository at `/workspace/repo.git` |
| `main` ref | `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` |
| Real source worktree | `/workspace/chats/896e1c0ba7768433881cbbf3` on branch `main` at `ac3e043` (Git metadata readable; directory contents not readable from this chat) |
| Current chat worktree | `/workspace/chats/bdc2441bbbe2116719f56778` |
| Chat branch | `freebuff/bdc2441bbbe2116719f56778` |
| Chat HEAD | `39bc59abb909e648c1b7dbd7985e10059b0fadda` ("Initial cloud project", 2026-11-27) |
| Chat HEAD tree | `4b825dc642cb6eb9a060e54bf8d69288fbee4904` — the empty Git tree (0 entries) |
| Chat working tree | `?? docs/` only; no source files; no tracked file change |
| Source tree on disk | `/tmp/atlas` — no `.git` directory |
| Relationship of commits | `merge-base` is empty; neither commit is an ancestor of the other; `39bc59a` has 0 tree entries, `ac3e043` has 907 tree entries |

### 1.2 Source content comparison [VERIFIED]

`/tmp/atlas` was compared file by file with the Git tree of `ac3e043` using Git blob hashes, without reading `.env` files:

- 905 tracked files checked (source, migrations, tests, templates, static, docs and project files).
- 0 different files.
- 0 missing files.
- The only extra file found in `/tmp/atlas` outside generated/runtime paths is `db.sqlite3` (local development database).
- Excluded from comparison: `.env` / `.env.*`, `.venv`, `media`, `logs`, `__pycache__`, `db.sqlite3`.

Conclusion: the source tree inspected in `/tmp/atlas` matches the `ac3e043` tree for all checked files. It was not possible to verify `/tmp/atlas` through its own `.git`, because it has none; verification was done against `/workspace/repo.git`.

### 1.3 Exact cause of the baseline mismatch [VERIFIED]

1. The frozen contract names `main @ ac3e043` as the implementation baseline.
2. The source repository `main` is at `ac3e043`.
3. This chat worktree is on `freebuff/bdc2441bbbe2116719f56778` at `39bc59a`. That commit is an empty root commit with no parent and no files.
4. The chat worktree therefore contains only the untracked `docs/` folder. It has no source tree to change.
5. `/tmp/atlas` is a plain copy of the source; its files match `ac3e043`, but it has no Git metadata, so it cannot carry a branch, commit or status.

This is not a source diff. It is a worktree baseline mismatch: the implementation would start on an empty tree instead of `ac3e043`.

### 1.4 Solution [RECOMMENDATION]

1. Owner confirms in writing that `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` is the intended Phase 0.5 implementation baseline.
2. Phase 0.5 implementation runs on a branch/worktree created from `ac3e043` (for example, a new worktree from `main @ ac3e043`), not on the empty `freebuff/bdc2441bbbe2116719f56778` tree.
3. Keep the untracked frozen documents and reports from `docs/` together with that implementation branch. No commit, reset or worktree change was made in this task.
4. If the owner instead intends a different commit, the owner must name it and the contract baseline reference must be corrected before implementation.

**Status:** **BLOCKED — NEEDS OWNER DECISION** (mismatch verified; owner must confirm baseline and implementation branch/worktree location).

---

## 2. Architecture ruling A-1: Lock order

### 2.1 Exact conflicting rules

**Addendum §4.3, lines 100-101** (`docs/REVISION_4_FINAL_TECHNICAL_REVIEW.md`):

> `8. Call promote_checkout_hold(hold, booking) and assert hold.booking_id == booking.pk.`
> `9. Reserve capacity: lock the target row or rows first, then the hold row, then insert CapacityReservation rows with hold and booking both set.`

**Addendum §6.3, lines 195-201** (same document):

> `1. All GuideAvailability rows involved, sorted by (guide_id, date) ascending...`
> `2. Then any capacity target row (ActivityAvailabilitySlot, ExperienceSession, TransportCapacitySlot), sorted by (table_name, pk).`
> `3. Then the InventoryHold row.`
> `A code path that locks a hold before a guide row, or a guide row after a slot row, is a defect. Guide rows are always locked before hold rows.`

**Revision 4 §C.3 item 7, line 492**:

> `Hold and slot locks are never taken in opposite orders. Slot row first, then hold row, in every path.`

**Revision 4 §C.3 item 1, line 482** and **Revision 4 §0 item 4, line 15**:

> Factories call `promote_checkout_hold(hold, booking)` before the first capacity reservation so `reservation.booking_id == reservation.hold.booking_id`.

**Source evidence** [SOURCE]:
- `apps/inventory/services.py` `promote_checkout_hold` (lines 206-213) sets `hold.booking = booking` and calls `hold.save(update_fields=[...])`.
- That `save()` is an `UPDATE` on `inventory_inventoryhold`. On MySQL it takes an exclusive row lock on the hold row.
- Therefore Addendum step 8 takes the hold lock before step 9 takes the guide row or capacity target lock.
- For a guide booking this directly violates the Addendum §6.3 sentence: the code path locks the hold before the guide row.

### 2.2 Why this matters

- **Lock order conflict:** the same factory both locks the hold before the target (step 8) and requires target before hold (step 9). Step 9's target lock order cannot undo the write lock already held from step 8.
- **Deadlock risk:** any other transaction that locks target/guide rows before waiting on the hold can form a cycle with a transaction that already holds the hold and waits on a target/guide row. Expiry and cancellation also interact with hold rows.
- **Transaction safety:** promotion writes `kind`, `cart_token`, `expires_at` and `booking` to the hold row before capacity validation. A later capacity failure rolls the whole transaction back, so the write is atomic; the problem is lock order and repeated lock acquisition, not partial commit.
- **Invariant:** `CapacityReservation.booking` is non-null and must equal `hold.booking_id`. Promotion must happen **before the first `CapacityReservation` insert**, but it does not need to happen before target locks.

### 2.3 Evidence-based options

**Option A (recommended): move promotion into the capacity reservation step, after all guide and target locks and after the hold row lock, before the reservation insert.**

Why this is transaction-safe and deadlock-safe:
- Every path keeps one global order: guide rows sorted `(guide_id, date)` → capacity targets sorted `(table_name, pk)` → hold row.
- `promote_checkout_hold` writes the hold row only after its lock is acquired at position 3. No hold lock is taken at an earlier position.
- `CapacityReservation` is inserted after promotion, so `hold.booking_id == booking.pk` holds at insert time and the DB trigger check passes.
- The `Booking` row already exists from step 5, so promotion's `booking` FK is valid.
- The hold can be re-checked under its lock (`status == ACTIVE`, `expires_at > now`) before promotion and insert.
- Release/expiry paths must not lock capacity target rows; they update reservation rows under the hold or booking lock. This keeps their lock use compatible with the booking path.
- On SQLite, writes are serialised by the database write lock, so this order is harmless. On MySQL row locks apply in the stated order.

**Option B (rejected): amend the lock order to permit hold-before-target for checkout holds.**

Why not recommended:
- It contradicts Addendum §6.3, Revision 4 §C.3.7 and the explicit "defect" rule.
- It introduces two different lock orders for the same hold, target and guide resources in one system.
- It creates deadlock exposure with any path that follows target-then-hold.
- It does not remove the need to lock target rows before checking availability and inserting reservations.

### 2.4 Proposed final factory sequence [RECOMMENDATION]

Inside one `@transaction.atomic` block:

1. Validate availability and idempotency.
2. Price the product.
3. Lock agency credit, if an agency is present.
4. Create the checkout hold with `create_checkout_hold()`.
5. Insert the `Booking` row with `_insert_booking(...)`. On duplicate idempotency key `IntegrityError`, release the new hold and return the existing booking.
6. Apply the coupon, if supplied.
7. Authorise agency credit on the final total.
8. Reserve capacity:
   a. Lock all `GuideAvailability` rows involved, sorted by `(guide_id, date)`.
   b. Lock capacity target rows, sorted by `(table_name, pk)`.
   c. Lock the `InventoryHold` row with `select_for_update()`; re-check `status == ACTIVE` and `expires_at > now`.
   d. Call `promote_checkout_hold(hold, booking)` under that lock; assert `hold.booking_id == booking.pk`.
   e. Insert `CapacityReservation` rows with `hold` and `booking` both set.
9. Create the `PriceSnapshot` with the matching product FK.
10. Attach travelers.
11. Record the audit entry.
12. Emit the outbox event.

Existing `create_package_booking`, `create_hotel_booking` and `create_quote_booking` keep their current order and are not changed.

### 2.5 Amendments required

If the owner/architect accepts Option A, make a targeted amendment; do not create Revision 5 and do not edit the frozen files without approval:

- **Addendum §4.3, lines 100-101:** replace separate steps 8 and 9 with one capacity-reservation step in which promotion happens after target and hold locks and before the reservation insert.
- **Addendum §4.3, line 107:** clarify that "promote before the first capacity reservation" means after target and hold locks, not before target locks.
- **Addendum §6.3, lines 195-201:** keep the lock order unchanged; add one sentence that `promote_checkout_hold` is an `InventoryHold` write and must run only after the hold lock is taken in this order.
- **Addendum §10 item 3, line 375:** update the consolidated summary to match the corrected step order.
- **Revision 4 §C.3.1 (line 482) and §C.3.7 (line 492):** already consistent; no change needed.
- **Revision 4 §B.5 (line 373):** already replaced by Addendum §4.3; no separate change needed.

**Status:** analysis **PASS**; ruling **NEEDS OWNER/ARCHITECT DECISION**. Any new factory or reserve-capacity service is **BLOCKED** until Option A or another ruling is approved.

---

## 3. Architecture ruling A-2: `GuideAvailability`

### 3.1 Exact conflict

**Revision 4 §E.1, line 634** [CONTRACT]:

> `A guide booking requires an existing row with is_available=True for every date it covers. A missing row means not available. The service must get_or_create the row before locking it, exactly as get_or_create_inventory_day does for room nights...`

**Addendum §6.3, lines 185-187** [CONTRACT]:

> `1. GuideAvailability.objects.get_or_create(guide=guide, date=date) for every date involved, before any lock is taken...`
> `3. Reject if is_available=False or the row is missing.`

**Source evidence** [SOURCE]:
- `apps/experiences/models.py` line 56: `is_available = models.BooleanField(default=True)`.
- `apps/experiences/migrations/0001_initial.py` line 68 records the same default `True`.
- A bare `get_or_create(guide=..., date=...)` creates the row with `is_available=True`.
- After `get_or_create`, the row cannot be missing, so the Addendum's "or the row is missing" branch is unreachable.
- The combined effect is: a date with no row is created as **available**, which contradicts "a missing row means not available" and treats owner availability data as granted by a booking attempt.

### 3.2 Compatibility assessment

- **Existing `GuideAvailability` rows:** unchanged. Existing stored `is_available` values stay as they are. No migration is proposed.
- **Existing guide bookings:** none in source. `apps/experiences/services.py` is empty. A search finds no booking, view or package service that reads or writes `GuideAvailability`; references exist only in `apps/experiences/models.py`, its initial migration and the generic admin registration loop in `apps/experiences/admin.py`.
- **Existing package bookings:** no change. Package creation does not touch `GuideAvailability`.
- **`ExperienceSession` scheduling:** the model is new in Phase 0.5; no scheduling service exists today. There is no legacy behaviour to preserve.
- **Business-data rule:** availability is owner data; neither a booking attempt nor a session schedule may silently make a guide date available.
- **Contract constraint:** Revision 4 §E.1 states `GuideAvailability` is unchanged. Changing the field default would be a model/migration change outside Phase 0.5 scope and would alter admin behaviour.

### 3.3 Recommended final rule [RECOMMENDATION]

1. Do **not** change the `GuideAvailability.is_available` model default or the frozen model in Phase 0.5.
2. In both guide-booking creation and `ExperienceSession` scheduling with a guide, inside the same transaction:
   - For each date, sorted ascending, call:
     `row, created = GuideAvailability.objects.get_or_create(guide=guide, date=date, defaults={"is_available": False})`
   - Lock rows with `select_for_update()` ordered by `(guide_id, date)`.
   - Reject the booking or session when `created` is `True` or `row.is_available is False`. A newly created row is a mutex row only; it never grants availability.
   - Reject if the row cannot be fetched (defensive; after `get_or_create` this should not occur).
   - Proceed only when a row already existed with `is_available=True` and no overlap exists.
3. For a rejecting call inside `transaction.atomic`, the newly created `False` row rolls back with the failed transaction; this is acceptable. It leaves no side effect and does not grant availability. Do not commit a created row as part of a failed booking attempt.
4. `ExperienceSession` scheduling with `guide=None` creates no guide row and takes no guide lock, as the Addendum states.
5. Owner-created rows through Django admin: an explicit owner save uses the model default `True` unless the owner unchecks it. That is an explicit owner action, not an automatic creation by a booking attempt, so it is compatible with this rule. An optional later change of the model default to `False` needs separate owner approval and its own migration; it is not part of Phase 0.5.

**Proposed normative wording to amend Revision 4 §E.1 and Addendum §6.3:**

> A missing `GuideAvailability` row means not available. Before locking, the service calls `get_or_create(guide=guide, date=date, defaults={"is_available": False})` for every date. A newly created row has `is_available=False` and is rejected. A guide booking or a guided `ExperienceSession` succeeds only when a pre-existing row has `is_available=True`, the row is locked in `(guide_id, date)` order, and no overlap exists. `get_or_create` creates a mutex row; it does not grant availability.

**Amendments required if accepted:**
- Revision 4 §E.1, line 634: add `defaults={"is_available": False}` and "newly created means not available".
- Addendum §6.3 step 1 (line 185): add `defaults={"is_available": False}`.
- Addendum §6.3 step 3 (line 187): replace "or the row is missing" with "or the row was newly created (`created=True`); a missing row is impossible after `get_or_create` and is rejected defensively".
- Addendum §10 item 5, line 377: update summary.
- **No change** to `GuideAvailability` model, `unique_together`, or existing rows.

**Status:** analysis **PASS**; ruling **NEEDS OWNER/ARCHITECT DECISION**. Guide booking and guided session scheduling services are **BLOCKED** until accepted. Phase 0.5 schema and models are not blocked by A-2.

---

## 4. Legacy Booking compatibility and audit

### 4.1 Current constraint and its limits [SOURCE]

Current constraint `ck_booking_version_consistency` (`apps/bookings/models.py` lines 123-132):

```python
Q(product_type="PACKAGE", is_custom=False,
  package_version__isnull=False, quote__isnull=True)
| Q(product_type="PACKAGE", is_custom=True,
    package_version__isnull=True, quote__isnull=False)
| Q(product_type="HOTEL", package_version__isnull=True)
```

Limits of the current condition:
- Before migration, the new product FK columns (`activity`, `experience_session`, `transport_service`, `guide`) do not exist. After `AddField` they are nullable and filled with `NULL` for all existing rows.
- `HOTEL` rows are not required to have `hotel_id` set, are not forbidden from having `quote_id`, and are not required to have `is_custom=False`.
- `PACKAGE` rows are not forbidden from having `hotel_id` set.
- Existing rows with such values could satisfy the old constraint but fail the stricter Revision 4 §B.2 combination.

Revision 4 §B.2 (lines 276-288) says valid combinations require the listed FK and "all other product FKs null". §B.3 (line 304) says replace `ck_booking_version_consistency` with `ck_booking_product_reference` "(condition shown above)". The prep report §5.2 condition omitted `hotel_id NOT NULL` for `HOTEL`, `quote_id NULL` for `HOTEL`, `is_custom=False` for `HOTEL`, and `hotel_id NULL` for `PACKAGE`. This clarification closes that gap.

### 4.2 Valid FK combinations [CONTRACT + RECOMMENDATION]

Product-reference columns: `package_version_id`, `quote_id`, `hotel_id`, `activity_id`, `experience_session_id`, `transport_service_id`, `guide_id`. `departure_id` is a departure reference, not part of the product identity condition.

**Existing legacy rows (all four new FKs must be `NULL`):**

| `product_type` | `is_custom` | `package_version_id` | `quote_id` | `hotel_id` | `activity_id` | `experience_session_id` | `transport_service_id` | `guide_id` |
|---|---|---|---|---|---|---|---|---|
| `PACKAGE` non-custom | `False` | NOT NULL | NULL | NULL | NULL | NULL | NULL | NULL |
| `PACKAGE` custom | `True` | NULL | NOT NULL | NULL | NULL | NULL | NULL | NULL |
| `HOTEL` | `False` | NULL | NULL | NOT NULL | NULL | NULL | NULL | NULL |

**New product types (Phase 2/3, all other product FKs `NULL`, `is_custom=False`):**

| `product_type` | Required FK |
|---|---|
| `ACTIVITY` | `activity_id` NOT NULL (activity `product_kind=ACTIVITY` checked in `clean()`) |
| `EXCURSION` | `activity_id` NOT NULL (activity `product_kind=EXCURSION` checked in `clean()`) |
| `EXPERIENCE` | `experience_session_id` NOT NULL |
| `TRANSFER` | `transport_service_id` NOT NULL |
| `GUIDE` | `guide_id` NOT NULL |

For new types, the `product_kind` match is cross-table and remains application validation in `Booking.clean()`; it cannot be a portable DB check constraint.

**Proposed `ck_booking_product_reference` condition [RECOMMENDATION]:**

```python
Q(product_type="PACKAGE", is_custom=False,
  package_version__isnull=False, quote__isnull=True, hotel__isnull=True,
  activity__isnull=True, experience_session__isnull=True,
  transport_service__isnull=True, guide__isnull=True)
| Q(product_type="PACKAGE", is_custom=True,
    package_version__isnull=True, quote__isnull=False, hotel__isnull=True,
    activity__isnull=True, experience_session__isnull=True,
    transport_service__isnull=True, guide__isnull=True)
| Q(product_type="HOTEL", is_custom=False,
    package_version__isnull=True, quote__isnull=True, hotel__isnull=False,
    activity__isnull=True, experience_session__isnull=True,
    transport_service__isnull=True, guide__isnull=True)
| Q(product_type__in=["ACTIVITY", "EXCURSION"], is_custom=False,
    activity__isnull=False, package_version__isnull=True, quote__isnull=True,
    hotel__isnull=True, experience_session__isnull=True,
    transport_service__isnull=True, guide__isnull=True)
| Q(product_type="EXPERIENCE", is_custom=False,
    experience_session__isnull=False, package_version__isnull=True,
    quote__isnull=True, hotel__isnull=True, activity__isnull=True,
    transport_service__isnull=True, guide__isnull=True)
| Q(product_type="TRANSFER", is_custom=False,
    transport_service__isnull=False, package_version__isnull=True,
    quote__isnull=True, hotel__isnull=True, activity__isnull=True,
    experience_session__isnull=True, guide__isnull=True)
| Q(product_type="GUIDE", is_custom=False,
    guide__isnull=False, package_version__isnull=True, quote__isnull=True,
    hotel__isnull=True, activity__isnull=True,
    experience_session__isnull=True, transport_service__isnull=True)
```

This is stricter than the old constraint for `HOTEL` and `PACKAGE`. It must not be applied until the audit below returns zero violations, or until the owner approves a documented waiver/cleanup. Any waiver must be an explicit decision; this report does not grant one.

### 4.3 Read-only legacy audit — Django ORM

Run this **before** applying `bookings.0005` on the target database or a restorable copy/backup. It uses only columns that exist today. It performs only `SELECT` operations; no `save()`, `update()`, `delete()`, `create()` or raw write.

```python
# READ-ONLY AUDIT — run before bookings.0005. Does not write data.
from django.db.models import Q
from apps.bookings.models import Booking

LEGACY_VALID = (
    Q(product_type="PACKAGE", is_custom=False,
      package_version__isnull=False, quote__isnull=True, hotel__isnull=True)
    | Q(product_type="PACKAGE", is_custom=True,
        package_version__isnull=True, quote__isnull=False, hotel__isnull=True)
    | Q(product_type="HOTEL", is_custom=False,
        package_version__isnull=True, quote__isnull=True, hotel__isnull=False)
)

FIELDS = ("id", "reference", "product_type", "is_custom",
          "package_version_id", "quote_id", "hotel_id", "created_at")

print("total_bookings =", Booking.objects.count())
print("unexpected_product_type =", Booking.objects.exclude(
    product_type__in=["PACKAGE", "HOTEL"]).count())

categories = {
    "bad_package_noncustom": Booking.objects.filter(
        product_type="PACKAGE", is_custom=False
    ).exclude(
        package_version__isnull=False, quote__isnull=True, hotel__isnull=True
    ).count(),
    "bad_package_custom": Booking.objects.filter(
        product_type="PACKAGE", is_custom=True
    ).exclude(
        package_version__isnull=True, quote__isnull=False, hotel__isnull=True
    ).count(),
    "bad_hotel": Booking.objects.filter(
        product_type="HOTEL"
    ).exclude(
        is_custom=False, package_version__isnull=True,
        quote__isnull=True, hotel__isnull=False
    ).count(),
}
print("categories =", categories)

invalid = Booking.objects.exclude(LEGACY_VALID)
print("invalid_total =", invalid.count())
for row in invalid.values(*FIELDS).order_by("id")[:200]:
    print(row)
```

Expected result: `unexpected_product_type = 0`, all category counts `0`, `invalid_total = 0`. If `invalid_total > 0`, inspect all rows (remove or raise the `[:200]` limit if needed, depending on volume).

### 4.4 Read-only legacy audit — SQL (SQLite and MySQL)

Django stores `BooleanField` as 0/1 on both configured backends. Run in a read-only session; use `?mode=ro` for SQLite where supported and a read-only role for MySQL.

```sql
-- Count of legacy rows that fail the strict contract combinations.
SELECT COUNT(*) AS invalid_total
FROM bookings_booking
WHERE NOT (
    (product_type = 'PACKAGE' AND is_custom = 0
       AND package_version_id IS NOT NULL AND quote_id IS NULL AND hotel_id IS NULL)
    OR (product_type = 'PACKAGE' AND is_custom = 1
        AND package_version_id IS NULL AND quote_id IS NOT NULL AND hotel_id IS NULL)
    OR (product_type = 'HOTEL' AND is_custom = 0
        AND package_version_id IS NULL AND quote_id IS NULL AND hotel_id IS NOT NULL)
);

-- List the invalid rows (limit or export as needed).
SELECT id, reference, product_type, is_custom,
       package_version_id, quote_id, hotel_id, created_at
FROM bookings_booking
WHERE NOT (
    (product_type = 'PACKAGE' AND is_custom = 0
       AND package_version_id IS NOT NULL AND quote_id IS NULL AND hotel_id IS NULL)
    OR (product_type = 'PACKAGE' AND is_custom = 1
        AND package_version_id IS NULL AND quote_id IS NOT NULL AND hotel_id IS NULL)
    OR (product_type = 'HOTEL' AND is_custom = 0
        AND package_version_id IS NULL AND quote_id IS NULL AND hotel_id IS NOT NULL)
)
ORDER BY id;

-- Unexpected product types.
SELECT product_type, COUNT(*) AS n
FROM bookings_booking
GROUP BY product_type;
```

After migration `bookings.0005` (when the four new FK columns exist), an acceptance check can also verify that all legacy rows have all new FKs `NULL`; any non-null value on a `PACKAGE` or `HOTEL` row is a violation.

### 4.5 Where to run and how to interpret

- **Run before** `bookings.0005` on the target database, a restorable backup copy, or an equivalent staging clone. Use a read-only account. Do not run on production during this Phase 0.5 preparation.
- **Not executed in this task:** the local `/tmp/atlas/db.sqlite3` has 0 application tables, and no target database was provided or queried.
- **Interpretation:**
  - `invalid_total = 0` and `unexpected_product_type = 0`: **PASS**. No legacy cleanup is needed for this constraint; proceed only after the other owner approvals.
  - `invalid_total > 0`: **BLOCKED**. Stop before the migration. Record the rows. The owner/architect must choose between approved data cleanup (archive or correct the rows, with backup and explicit approval) or a documented constraint waiver. Do not change or delete any row from this report.
  - Any count cannot be fully trusted if the target engine, boolean storage or table name differs from the modeled schema; verify migration state first. This is why the Django ORM query is the primary check and the SQL is a cross-check.

**Status:** analysis and query specification **PASS**; audit execution **BLOCKED** (not run; target database not supplied); constraint application **BLOCKED** until the audit result and owner decision on any violations.

---

## 5. Phase 0.5 scope separation before A-1 and A-2

### 5.1 Safe to do before A-1 and A-2 rulings

These items do not depend on factory lock order or guide availability creation semantics:

| Area | Work | Files |
|---|---|---|
| Shared enums | Add five `ProductType` and five `ReservationSource` choices (code only) | `apps/core/enums.py` |
| Experiences models | `Activity.product_kind`, `selling_mode`, `tax_pct`; `Guide.tax_pct`; new `ActivityAvailabilitySlot` and `ExperienceSession` models and constraints | `apps/experiences/models.py`, migration `experiences.0002` |
| Transport models | `TransportService.tax_pct`; new `TransportCapacitySlot` | `apps/transport/models.py`, migration `transport.0002` |
| Pricing models | `PriceBookRule` product FKs and `ck_pricebookrule_single_product_fk` | `apps/pricing/models.py`, migration `pricing.0002` |
| Capacity ledger model | `CapacityReservation`, constraints, indexes, query-set/manager guards, `clean()`/`save()` booking-hold equality guard; MySQL trigger migration | `apps/inventory/models.py`, migrations `inventory.0003`, `inventory.0004` |
| Booking schema | New `Booking` FKs, `quantity`, product properties, `clean()` additions, `ck_booking_product_reference`, quantity constraints, `PriceSnapshot` FKs; transition completion guard (no new factory) | `apps/bookings/models.py`, `apps/bookings/transitions.py`, migration `bookings.0005` |
| Release/consume/expire hooks | Extend `release_hold`, `consume_hold`, `expire_holds`; add `release_booking_capacity`; call it from `cancel_booking` | `apps/inventory/services.py`, `apps/bookings/services.py` |
| Migration and model tests | Constraint, model guard, release/consume/expire tests on SQLite and disposable MySQL; forward/reverse migration tests before new-product data | New Phase 0.5 tests (not created in this task) |

Notes:
- `GuideAvailability` itself is unchanged; only the future guide/session services depend on ruling A-2.
- `CapacityReservation.clean()`/`save()` equality does not depend on lock order; it enforces the invariant regardless of order.
- Release/expire paths must update reservation rows under hold/booking locks and must not lock capacity target rows, to stay compatible with the recommended lock order in §2.4.

### 5.2 Deferred until ruling A-1 is accepted

- New factories `create_activity_booking`, `create_experience_booking`, `create_transfer_booking`, `create_guide_booking`, `create_excursion_booking`.
- New reserve services `reserve_activity_capacity`, `reserve_experience_capacity`, `reserve_transfer_capacity`, `reserve_guide_capacity`, including the placement of `promote_checkout_hold`.
- Any code or test that exercises the factory step 8/9 lock sequence.
- Factory-vs-expiry and factory-vs-factory MySQL concurrency tests.

### 5.3 Deferred until ruling A-2 is accepted

- Guide-booking availability lookup and rejection flow.
- `ExperienceSession` scheduling service with a guide.
- Guide/session overlap checks that depend on availability being present.
- Tests for missing guide row, newly created row and `is_available=False`.

### 5.4 Does either ruling block Phase 0.5 schema?

**No for the mandatory Phase 0.5 schema work in §5.1.** A-1 and A-2 block the Phase 2/3 factory, reserve and scheduling services. The Preparation Report already classes those services as later dependencies. If the owner chooses to widen Phase 0.5 to include reserve services or factories, then Phase 0.5 becomes blocked until A-1 and A-2 are ruled.

**Status:** scope separation **PASS**.

---

## 6. Decisions needed before Phase 0.5 implementation

### 6.1 Required before any Phase 0.5 implementation

1. **Explicit owner approval** to start Phase 0.5. Not granted by this report.
2. **Baseline confirmation:** owner confirms `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` is the implementation baseline and approves the branch/worktree based on it. Do not implement on the empty `39bc59a` tree.
3. **Pre-migration audit result:** run §4.3/§4.4 on the target database or a restorable copy; zero invalid legacy rows required. If any row is invalid, an owner decision on approved cleanup or documented waiver is required before applying `ck_booking_product_reference`.
4. **Constraint condition confirmation:** owner/architect confirms the strict `ck_booking_product_reference` in §4.2 (including `HOTEL.hotel_id NOT NULL`, `HOTEL.quote_id NULL`, `HOTEL.is_custom=False`, `PACKAGE.hotel_id NULL`) or approves a documented narrower condition. The Preparation Report condition omitted these clauses.

### 6.2 Required before the affected later work, not before Phase 0.5 schema

5. **A-1 lock-order ruling** before any new factory or reserve-capacity service. Recommended: Option A in §2.
6. **A-2 guide-availability ruling** before guide booking or guided `ExperienceSession` scheduling services. Recommended: `get_or_create(defaults={"is_available": False})` in §3.3.
7. **J.15 (production database engine and version)** before any production migration or production backend claim. Not needed for disposable local SQLite/MySQL migration tests, but needed before production.
8. **J.17 (service fee per currency)** before any non-BDT product pricing or booking. Not needed for Phase 0.5 schema.

No other J item is required before the Phase 0.5 schema/model/migration work, on the condition that Phase 0.5 creates no new-product booking, no business data and no pricing for new products. All 80 sample packages still must ultimately become genuine, complete, Published and Bookable, subject to verified business data.

---

## 7. Finding status and final verdict

| # | Finding | Status |
|---|---|---|
| 1 | Git baseline verification | **BLOCKED — NEEDS OWNER DECISION.** Intended baseline exists at `ac3e043`; current chat worktree is an empty root commit `39bc59a`; `/tmp/atlas` matches `ac3e043` file-for-file but has no Git metadata. Solution in §1.4. |
| 2 | Architecture ruling A-1: lock order | **NEEDS OWNER/ARCHITECT DECISION.** Conflict verified between Addendum §4.3 steps 8-9 and Addendum §6.3 / Revision 4 §C.3.7; Option A recommended; amendment list in §2.5. |
| 3 | Architecture ruling A-2: `GuideAvailability` | **NEEDS OWNER/ARCHITECT DECISION.** `default=True` conflict verified; final rule recommended in §3.3; amendment list in §3.3. |
| 4 | Legacy Booking compatibility | **PASS** for valid-combination analysis and read-only audit queries. **BLOCKED** for executing the audit and applying the constraint until a target database/copy is supplied and the audit returns zero violations (or an owner waiver/cleanup is approved). |
| 5 | Phase 0.5 scope separation | **PASS.** Schema/model/migration and release hooks can proceed after approvals; factories, reserve services, guide services and session scheduling stay deferred until A-1/A-2. |

### Final verdict

**BLOCKED.**

Phase 0.5 implementation is not started and must not start until the owner:
1. gives explicit approval;
2. confirms the baseline `ac3e043` and the implementation branch/worktree based on it; and
3. confirms the pre-migration audit result (zero invalid legacy rows) and the exact `ck_booking_product_reference` condition.

A-1 and A-2 do not block the mandatory Phase 0.5 schema/model/migration work described in §5.1, but they block the affected Phase 2/3 factory, reserve and guide/session services until ruled. No motion toward **READY FOR IMPLEMENTATION** is made by this report.

**Confirmed:** no source code, model, migration or settings file was changed. No `.env` was read or modified. No database or production environment was accessed. No migration was executed. No import, publish or booking was done. No commit, push or deployment ran. Revision 4 and the Addendum were not edited. No owner decision was resolved. Only `docs/PHASE_0_5_PRE_IMPLEMENTATION_CLARIFICATIONS.md` was created.
