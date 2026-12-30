# Atlas Travel — Phase 0.5 Final Decision Preparation (READ-ONLY)

**Controlling documents:**
- `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md`
- `docs/REVISION_4_FINAL_TECHNICAL_REVIEW.md`
- `docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md`
- `docs/PHASE_0_5_PRE_IMPLEMENTATION_CLARIFICATIONS.md`

**Purpose:** final decision-preparation addendum for Phase 0.5 baseline, ruling A-1, ruling A-2 and the implementation boundary.
**Restrictions applied:** read-only. No source code, model, migration or settings change was made. No `.env` was read or modified. No database query was executed. No production operation ran. No commit, push or deployment ran. Revision 4 and the Addendum were not edited. Only this report was created.

**Labels:**
- **[VERIFIED]** — observed directly from Git metadata or file content in this session.
- **[SOURCE]** — read from source code.
- **[CONTRACT]** — quoted or derived from Revision 4 or the Addendum.
- **[PROPOSAL]** — decision text for owner approval; not approved.
- **[OWNER APPROVAL REQUIRED]** — decision is not final until the owner approves it.
- **[READY]** — verification or definition is complete; this is not implementation approval.

---

## 1. Baseline

### 1.1 Intended source baseline verification [VERIFIED]

| Check | Result |
|---|---|
| Repository | `/workspace/repo.git` (shared bare repository) |
| Commit checked | `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` |
| Commit subject and date | "Add customer-facing sample package catalogue", 2026-12-29 15:04:40 +0000 |
| `main` ref | Points to `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` |
| Tracked files in commit tree | 907 |
| Files compared by SHA-1 blob hash | 905 |
| Files skipped | 2 (`.env.example`, `.env.cpanel.example`; `.env*` pattern excluded) |
| Missing files in `/tmp/atlas` | 0 |
| Content mismatches | 0 |
| Extra non-runtime file in `/tmp/atlas` | `db.sqlite3` |
| Extra runtime/generated directories | `.venv`, `logs`, `media` |
| Comparison method | `git ls-tree -r ac3e043` tree hashes compared with `git hash-object` on `/tmp/atlas` files. No file was modified. No database was opened. |

**Result:** `/tmp/atlas` matches the tracked content of `ac3e043` for all 905 compared files. No missing or changed source file was found. The two skipped files are example environment files; they were skipped because their names match the `.env*` restriction.

### 1.2 Commit used as baseline and commit not used

- **Intended source baseline:** `ac3e04331ff4fa3df83c1e02b94bdd34751ada30`. [VERIFIED]
- **Not a source baseline:** `39bc59abb909e648c1b7dbd7985e10059b0fadda` ("Initial cloud project"). Its tree is the empty Git tree (`4b825dc...`, 0 entries). The chat worktree on branch `freebuff/bdc2441bbbe2116719f56778` points to it and contains only untracked `docs/`.
- `/tmp/atlas` has no `.git` directory. It is a source copy, not a Git worktree. Verification was done against `/workspace/repo.git`; `/tmp/atlas` cannot carry a branch, commit or status.

### 1.3 Baseline decision

**Proposed decision D1:** adopt `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` as the Phase 0.5 source baseline and create the implementation branch/worktree from that commit, not from `39bc59a`. Keep the frozen documents and reports from `docs/` with the implementation worktree.

- Verification of file content: **READY** (complete).
- Adoption of this baseline and branch/worktree location: **OWNER APPROVAL REQUIRED**.

---

## 2. A-1 final ruling proposal

### 2.1 Contract conflict summary

- Addendum §4.3 lines 100-101 places `promote_checkout_hold` in step 8, before capacity reservation in step 9. [CONTRACT]
- Addendum §6.3 lines 195-201 sets the lock order: `GuideAvailability` rows → capacity target rows → `InventoryHold` row, and states that locking a hold before a guide row is a defect. [CONTRACT]
- Revision 4 §C.3 item 7 line 492 says slot row first, then hold row. [CONTRACT]
- `promote_checkout_hold` (`apps/inventory/services.py` lines 206-213) calls `hold.save(...)`. This is an `UPDATE` on the hold row and takes a write lock on MySQL. [SOURCE]

The conflict is real. A standalone promotion at step 8 takes the hold lock before step 9 takes guide and target locks.

### 2.2 Proposed final ruling D1-R (A-1) [PROPOSAL]

**One consistent lock order applies to every new-product booking path:**

1. `GuideAvailability` rows involved, sorted by `(guide_id, date)` ascending.
2. Capacity target rows (`ActivityAvailabilitySlot`, `ExperienceSession`, `TransportCapacitySlot`), sorted by `(table_name, pk)`.
3. `InventoryHold` row.

Agency credit locking, when present, stays before this sequence, matching the existing package, hotel and cancellation paths.

**Hold promotion is not a separate pre-reservation step.** It happens inside the capacity reservation step, after all guide and target locks and after the hold row lock, immediately before the first `CapacityReservation` insert.

### 2.3 Same-transaction flow [PROPOSAL]

Inside one `@transaction.atomic` block:

1. Validate availability and idempotency.
2. Price the product.
3. Lock agency credit, if an agency is present.
4. Create or fetch the checkout hold with `create_checkout_hold()`.
   - A newly inserted hold row is uncommitted and not visible to other transactions. It is not a contention lock.
   - If an existing active hold is returned for a cart token, the factory does not write it here.
5. Insert the `Booking` row with `_insert_booking(...)`. On duplicate idempotency key `IntegrityError`, release the new hold and return the existing booking.
6. Apply the coupon, if supplied.
7. Authorise agency credit on the final total.
8. Reserve capacity in the same transaction:
   1. Lock all `GuideAvailability` rows involved, sorted by `(guide_id, date)`.
   2. Lock all capacity target rows, sorted by `(table_name, pk)`.
   3. Lock the `InventoryHold` row with `select_for_update()`.
   4. Re-check the locked hold: `status == ACTIVE` and `expires_at > now`.
   5. Call `promote_checkout_hold(hold, booking)` and assert `hold.booking_id == booking.pk`.
   6. Insert `CapacityReservation` rows with both `hold` and `booking` set.
9. Create the `PriceSnapshot` with the matching product FK.
10. Attach travelers.
11. Record the audit entry.
12. Emit the outbox event.

Any failure rolls back the whole block: booking, hold, promotion, reservation, snapshot, coupon use and credit authorisation.

### 2.4 Why this preserves the lock order

- Guide rows are locked before target rows and before hold rows.
- Target rows are locked before hold rows.
- The first write to the hold row after its creation is the promotion at step 8.5, and it happens only after the hold lock is taken in position 3.
- `CapacityReservation` is inserted at step 8.6, after promotion. The invariant `reservation.booking_id == reservation.hold.booking_id` holds at insert time, and the MySQL trigger will see a promoted hold.
- `Booking` already exists from step 5, so promotion's `booking` FK is valid.
- The lock order is identical for guide bookings (guide row is the target), guided sessions (guide row then session target), and non-guide capacity products (target rows only).
- On SQLite, writes are serialised by the database write lock. On MySQL, row locks apply in the stated order.

### 2.5 Existing PACKAGE and HOTEL behaviour

- `create_package_booking`, `create_hotel_booking` and `create_quote_booking` remain unchanged.
- Their room reservation path does not use `CapacityReservation` and does not create guide or capacity target locks.
- Their current late `promote_checkout_hold` call remains valid for room reservations.
- `release_hold`, `consume_hold`, `expire_holds` and `cancel_booking` release/consume reservation rows under hold or booking locks and must not lock capacity target rows. This keeps room-only behaviour and lock use unchanged.

### 2.6 Contract amendment needed if accepted

- Addendum §4.3 lines 100-101: merge promotion into the capacity reservation step, after target and hold locks and before the reservation insert.
- Addendum §4.3 line 107: clarify that "before the first capacity reservation" means after target and hold locks.
- Addendum §6.3 lines 195-201: keep the lock order and add one sentence that `promote_checkout_hold` is a hold-row write and runs only after the hold lock is taken.
- Addendum §10 item 3 line 375: update the summary.
- Revision 4 §C.3.1 and §C.3.7 remain consistent; no change needed.
- No Revision 5 is created. No frozen document is edited in this task.

**Status for D1-R (A-1): OWNER APPROVAL REQUIRED.**

---

## 3. A-2 final ruling proposal

### 3.1 Problem confirmed [SOURCE + CONTRACT]

- Revision 4 §E.1 line 634: a missing `GuideAvailability` row means not available. [CONTRACT]
- Addendum §6.3 lines 185-187: call `get_or_create` before locking, then reject if `is_available=False` or the row is missing. [CONTRACT]
- `apps/experiences/models.py` line 56: `is_available = models.BooleanField(default=True)`. [SOURCE]
- A bare `get_or_create` creates a new row as available. After `get_or_create`, a missing row cannot exist. The Addendum's "missing row" branch is unreachable.
- No existing service reads or writes `GuideAvailability`; `apps/experiences/services.py` is empty. There is no legacy guide booking or session scheduling flow to preserve. [SOURCE]

### 3.2 Proposed final ruling D2-R (A-2) [PROPOSAL]

1. **New rows are unavailable by default.** A newly created `GuideAvailability` row has `is_available=False`. Availability is granted only when the owner or an explicit data operation sets `is_available=True`.
2. **A missing record is not available.** Neither a guide booking nor a guided `ExperienceSession` may treat a missing row as available.
3. **Existing explicitly available rows keep their behaviour.** Rows already stored with `is_available=True` stay available and can be booked under the normal lock and overlap checks. Existing `False` rows stay unavailable. No existing row value is changed.
4. **One rule for both flows.** Guide booking creation and `ExperienceSession` scheduling with a guide use the same protocol:
   - In the transaction, for each date in ascending order, call:
     `row, created = GuideAvailability.objects.get_or_create(guide=guide, date=date, defaults={"is_available": False})`
   - Lock rows with `select_for_update()` sorted by `(guide_id, date)`.
   - Reject when `created` is `True` or `row.is_available is False`.
   - Reject defensively if the row cannot be fetched; after `get_or_create`, this should not occur.
   - Continue only when a pre-existing row has `is_available=True` and no overlap exists.
   - A session with `guide=None` creates no guide row and takes no guide lock.
5. **Transaction side effect.** A rejected call inside `transaction.atomic` rolls back the newly created `False` row. No failed booking or session may leave an available row behind.
6. **Model default.** To make "new row default is unavailable" true for all creation paths, including admin and direct model creation, change the model field default from `True` to `False` in the approved implementation phase. Keep `defaults={"is_available": False}` in the service as defence in depth.
   - This needs an `AlterField` migration for `GuideAvailability.is_available` and a contract amendment because Revision 4 §E.1 currently says `GuideAvailability` is unchanged.
   - Existing row values are not changed; only the default for new rows changes.
   - This change is not part of Phase 0.5 core schema; it is a Phase 2/3 dependency listed in §4.3.

### 3.3 Compatibility

| Area | Effect |
|---|---|
| Existing `GuideAvailability=True` rows | Unchanged; remain bookable |
| Existing `GuideAvailability=False` rows | Unchanged; remain unavailable |
| Existing package and hotel bookings | Unchanged; do not read `GuideAvailability` |
| Existing guide bookings and session scheduling | None exist in source; new rule applies from first implementation |
| Admin-created availability | After the model default change, new admin rows start unavailable and the owner must tick availability explicitly |
| Stored row values | No data migration; no row is rewritten |

### 3.4 Contract amendment needed if accepted

- Revision 4 §E.1 line 634: replace "missing means not available" plus bare `get_or_create` with the unavailable-default rule.
- Addendum §6.3 step 1 line 185: add `defaults={"is_available": False}`.
- Addendum §6.3 step 3 line 187: reject when `is_available=False` or `created=True`; a missing row is impossible after `get_or_create` and is rejected defensively.
- Addendum §6.3 step 3 / §E.5: state the same rule applies to guided session scheduling.
- Addendum §10 item 5 line 377: update summary.
- Revision 4 §E.1 sentence "`GuideAvailability` is unchanged": amend to allow the `is_available` default change. No other field or constraint changes.
- No frozen document is edited in this task.

**Status for D2-R (A-2): OWNER APPROVAL REQUIRED.**

---

## 4. Phase 0.5 implementation boundary

### 4.1 Schema and model preparation allowed before A-1 and A-2 rulings

These items do not depend on the factory lock order or on guide availability creation:

| Item | Files |
|---|---|
| Five new `ProductType` and `ReservationSource` choices | `apps/core/enums.py` |
| `Activity.product_kind`, `selling_mode`, `tax_pct`; `Guide.tax_pct`; new `ActivityAvailabilitySlot` and `ExperienceSession` models and constraints (models only, no scheduling service) | `apps/experiences/models.py`, `experiences.0002` |
| `TransportService.tax_pct`; new `TransportCapacitySlot` model | `apps/transport/models.py`, `transport.0002` |
| `PriceBookRule` product FKs and `ck_pricebookrule_single_product_fk` | `apps/pricing/models.py`, `pricing.0002` |
| `CapacityReservation` model, constraints, indexes, query-set/manager guards, `clean()`/`save()` booking-hold equality guard, MySQL trigger migration | `apps/inventory/models.py`, `inventory.0003`, `inventory.0004` |
| `Booking` new FKs, `quantity`, product properties, `clean()` additions, `ck_booking_product_reference`, quantity constraints, `PriceSnapshot` FKs; transition completion guard | `apps/bookings/models.py`, `apps/bookings/transitions.py`, `bookings.0005` |
| Extend `release_hold`, `consume_hold`, `expire_holds`; add `release_booking_capacity`; call it from `cancel_booking` | `apps/inventory/services.py`, `apps/bookings/services.py` |
| Model, constraint, release/consume/expire tests; migration forward/reverse tests on disposable databases | Phase 0.5 tests (not created here) |

Notes:
- `GuideAvailability` is not changed in Phase 0.5 core.
- Applying `bookings.0005` to a real target still needs the legacy audit result from the clarification report and owner approval.
- The release/consume hooks are included because they do not use the guide/target/hold lock order and do not create capacity reservations.

### 4.2 Service and factory work that requires ruling approval first

**After A-1 approval (D1-R):**
- New factories: `create_activity_booking`, `create_experience_booking`, `create_transfer_booking`, `create_guide_booking`, `create_excursion_booking`.
- Capacity reserve services: `reserve_activity_capacity`, `reserve_experience_capacity`, `reserve_transfer_capacity`, `reserve_guide_capacity`, including the placement of `promote_checkout_hold`.
- Any code or MySQL concurrency test for the factory step 8/9 lock sequence.

**After A-2 approval (D2-R):**
- Guide-booking availability lookup, locking and rejection flow.
- `ExperienceSession` scheduling service with a guide.
- Guide/session overlap checks that depend on guide availability.
- `GuideAvailability.is_available` default change to `False` and its `AlterField` migration, if accepted.
- Tests for missing guide row, newly created row, existing `True` row and `False` row; tests for both guide booking and guided session scheduling.

### 4.3 Deferred to Phase 2/3

- All new-product factories and reserve services in §4.2, even after rulings, because the Preparation Report classes them as Phase 2/3 dependencies.
- `GuideAvailability` default change and migration in §4.2, kept with the Phase 2/3 guide/session services unless the owner explicitly widens Phase 0.5.
- `resolve_price` extension for product-specific rules (Addendum §7.3).
- Voucher and display fixes for "non-package means hotel" assumptions in `apps/finance/services.py` and booking views/API.
- Service-fee currency guard and `SERVICE_FEE_CURRENCY` handling (J.17).
- Admin/API display for new product types.
- New-product business data, pricing, slots, sessions, guide availability data, imports, publishing and bookings.
- Phase 1B and the 80 sample packages. The requirement is unchanged: all 80 must ultimately become genuine, complete, Published and Bookable, subject to verified business data.

### 4.4 Boundary decision status

**D3-B (implementation boundary): READY** as a defined boundary. Starting implementation under this boundary still needs explicit owner approval (D4 below).

---

## 5. Decision register and final status

| Decision | Content | Status |
|---|---|---|
| D1-V | Baseline content verification: `ac3e043` tracked content compared with `/tmp/atlas`; 905 checked, 0 missing, 0 mismatch, only extra non-runtime file `db.sqlite3` | **READY** |
| D1-B | Adopt `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` as the implementation baseline and create the implementation branch/worktree from it; never use `39bc59a` as source baseline | **OWNER APPROVAL REQUIRED** |
| D1-R (A-1) | Consistent lock order: `GuideAvailability` rows → capacity target rows → `InventoryHold` rows. Promotion happens inside the same transaction after target and hold locks and before `CapacityReservation` insert. Existing package/hotel paths unchanged | **OWNER APPROVAL REQUIRED** |
| D2-R (A-2) | New `GuideAvailability` rows are `is_available=False`; missing row is not available; existing explicitly available rows unchanged; same protocol for guide booking and guided `ExperienceSession`; model default change plus service `defaults` | **OWNER APPROVAL REQUIRED** |
| D3-B | Phase 0.5 implementation boundary: schema/model preparation allowed before rulings; factory/reserve/guide/session service work waits for rulings; remaining work deferred to Phase 2/3 | **READY** |
| D4 | Start Phase 0.5 implementation under this boundary | **OWNER APPROVAL REQUIRED** |

**Additional prerequisite before real migration execution:** the legacy audit from `docs/PHASE_0_5_PRE_IMPLEMENTATION_CLARIFICATIONS.md` §4 must run on the target database or a restorable copy and return zero invalid legacy rows (or the owner must approve cleanup or a waiver). No database query was executed in this task. [OWNER APPROVAL REQUIRED for target audit/cleanup decision]

**Confirmed:** no source code, model, migration or settings file was changed. No `.env` was read or modified. No database query was executed. No production operation ran. No commit, push or deployment ran. Revision 4 and the Addendum were not modified. Only `docs/PHASE_0_5_FINAL_DECISION_PREPARATION.md` was created. Stopping here; implementation does not start without owner approval.
