# Atlas Travel — Phase 0.5 Implementation Preparation (READ-ONLY)

**Controlling architecture:**
- `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md`
- `docs/REVISION_4_FINAL_TECHNICAL_REVIEW.md` (controls wherever it amends Revision 4)

**Scope:** implementation-ready plan for Phase 0.5 shared Booking architecture changes only.
**Restrictions applied:** read-only. No source code, model, migration, database, import, publish, booking, commit, push or deployment change was made. No `.env` was read or modified. No production database was accessed.
**Deliverable:** this one report, `docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md`.
**Result:** preparation report PASS. Phase 0.5 implementation is **BLOCKED** pending explicit owner approval (and production migration is separately BLOCKED pending J.15).

Labels used below:
- **[VERIFIED]** — observed directly in the repository or from a command run in this session.
- **[SOURCE]** — read from source code.
- **[ASSUMPTION]** — stated assumption, not verified.
- **[UNRESOLVED]** — owner or architecture decision still open.

---

## 1. Executive summary

Phase 0.5 is a shared-contract schema and guard change. It adds no Activity, Experience, Transfer, Guide or Excursion booking flow, API, template, admin page or business data.

The plan is ready to execute on owner approval. Seven points need attention before or during work:

1. The git baseline recorded in the frozen contract (`main @ ac3e043`) is not the baseline of the chat worktree. The chat worktree HEAD is `39bc59a` on `freebuff/bdc2441bbbe2116719f56778`, and the source tree at `/tmp/atlas` has no `.git` directory. [VERIFIED]
2. The local development database `db.sqlite3` is empty (0 tables). Existing-row compatibility is therefore assessed from schema rules and migration logic, not from real rows. [VERIFIED]
3. Two frozen-contract wording conflicts were found that affect Phase 2/3 services, not Phase 0.5 schema. They need an architecture ruling before those phases start. See §3.4 (G-3 factory promotion vs lock order; G-4 guide row "missing means not available" vs `get_or_create`).
4. Existing code branches that assume "not package means hotel" (voucher, API filters, cancellation fallback) will mis-handle the new product types once new-type bookings exist. They do not break Phase 0.5 because Phase 0.5 creates no new-type booking. They must be fixed before Phase 2/3 writes new-type bookings. [SOURCE]
5. The migration sequence in Revision 4 §F.2 matches the real migration graph. No circular dependency exists. One extra migration is required by the Addendum (`inventory.0004_capacity_reservation_triggers`). [VERIFIED]
6. All required column lengths already fit the new values: `"EXPERIENCE"` is 10 characters and every `product_type` column is `max_length=10`, so no `AlterField` is needed. [VERIFIED]
7. Implementation remains BLOCKED on explicit owner approval. Production migration is additionally BLOCKED on J.15 (production engine and version). No business value was invented for any J item.

---

## 2. Repository baseline and Git status

### 2.1 Git facts [VERIFIED]

| Item | Value |
|---|---|
| Chat worktree | `/workspace/chats/bdc2441bbbe2116719f56778` |
| Branch | `freebuff/bdc2441bbbe2116719f56778` |
| HEAD | `39bc59abb909e648c1b7dbd7985e10059b0fadda` ("Initial cloud project") |
| Working tree | `?? docs/` only (all five contract/report documents are untracked) |
| Tracked file changes | None in the chat worktree |
| Other worktrees | `/workspace/chats/896e1c0ba7768433881cbbf3` on `main` @ `ac3e043` (the contract baseline) |
| Source tree | `/tmp/atlas` — no `.git` directory; commit cannot be verified from there |

The frozen contract names `main @ ac3e04331ff4fa3df83c1e02b94bdd34751ada30` as baseline. The source files were inspected at `/tmp/atlas`. The chat worktree contains only `docs/`. All existing documents and this report are untracked and untouched. No commit or push was performed.

### 2.2 Environment facts [VERIFIED]

- Django 5.2.19, Python 3.12.3, SQLite 3.45.1 (development `.venv` in `/tmp/atlas`).
- `manage.py check`: "System check identified no issues (0 silenced)."
- `manage.py makemigrations --check --dry-run`: "No changes detected."
- Local `db.sqlite3`: 4,096 bytes, no tables (`sqlite_master` returned `[]`).
- Production engine, production SQLite/MySQL version, production data volume and migration state: not queried. [UNRESOLVED — J.15]

### 2.3 Source files inspected [VERIFIED]

- `apps/core/enums.py`
- `apps/core/models.py` (`TimeStampedModel`, `UUIDModel`)
- `apps/bookings/models.py` (453 lines)
- `apps/bookings/services.py` (776 lines)
- `apps/bookings/transitions.py` (151 lines)
- `apps/bookings/admin.py`, `apps/bookings/api_views.py`, `apps/bookings/views.py`, `apps/bookings/api_serializers.py` (product-type branches only)
- `apps/inventory/models.py` (273 lines)
- `apps/inventory/services.py` (494 lines)
- `apps/pricing/models.py` (206 lines)
- `apps/pricing/services.py` (211 lines)
- `apps/experiences/models.py` (158 lines), `apps/experiences/services.py` (empty, 0 lines)
- `apps/transport/models.py` (132 lines), `apps/transport/services.py` (empty, 0 lines)
- `apps/finance/services.py`
- `apps/packages/immutability.py`
- `apps/packages/migrations/0004_database_immutability_triggers.py`
- `apps/bookings/migrations/0001_initial.py`, `0002_alter_booking_quote.py`, `0003_encrypt_identity_fields.py`, `0004_booking_state_constraints.py`
- `apps/inventory/migrations/0001_initial.py`, `0002_roomreservation_allotment_rooms_and_more.py`
- `apps/pricing/migrations/0001_initial.py`
- `apps/experiences/migrations/0001_initial.py`
- `apps/transport/migrations/0001_initial.py`
- `apps/packages/migrations/0008_package_is_sample.py`
- `apps/quotes/migrations/0002_quoterequest_idempotency_key.py`
- `apps/agencies/migrations/0002_creditlimitchange_retentionpolicy_kycsubmission_and_more.py`
- `atlas/settings.py` (database settings lines 160-221; ATLAS settings lines 555-575)
- `tests/conftest.py`, `tests/test_inventory.py` (mysql marker and concurrency pattern), `pytest.ini`

`.env` files were not opened.

---

## 3. Frozen architecture compliance

### 3.1 Rules confirmed compliant in source

| # | Frozen rule | Source evidence | Status |
|---|---|---|---|
| 1 | `CapacityReservation.active_marker` canonical; no `active_key` | No `active_key` in source; `RoomReservation` uses `status` + nullable `is_active` as the precedent | Compliant by plan |
| 2 | Corrected factory order | Contract controls; existing `create_package_booking` order differs (promotion after room reserve) and is explicitly exempt in Addendum §4.3 | Compliant; see G-3 |
| 3 | Guide rows `get_or_create` before lock; deterministic lock order | `GuideAvailability.unique_together=("guide","date")`; `reserve_rooms` uses the same get-or-create then ascending lock pattern | Compliant; see G-4 |
| 4 | Product-specific `PriceBookRule` beats global | Current `resolve_price` has no product-first sort key; Addendum §7.3 supplies it | Compliant by contract |
| 5 | Service fee is currency-bound; no conversion or reuse | `settings.ATLAS["SERVICE_FEE"]=500.00` has no currency key today | Guard planned; see G-7 |
| 6 | `CapacityReservation` write boundary | `PackageVersionQuerySet` and MySQL trigger patterns exist to mirror | Compliant by plan |
| 7 | Existing PACKAGE/HOTEL/quote flows preserved | Three factories read; changes limited to additive schema and shared release/consume hooks | Compliant |
| 8 | No production DB assumption | Contract amended by Addendum §5.3 | Compliant; J.15 open |
| 9 | SQLite/MySQL/MariaDB compatibility | Settings support `sqlite` and `mysql` only; MySQL 8.0 target; MariaDB unverified | Compliant; record limits |
| 10 | One Booking aggregate | `apps/bookings/models.py` `Booking` is the only aggregate; no second booking table in plan | Compliant |

### 3.2 Concrete gaps and contradictions found

**G-1 — Git baseline mismatch [VERIFIED].**
Frozen contract baseline is `main @ ac3e043`; chat worktree HEAD is `39bc59a`; `/tmp/atlas` is not a git repository. The source tree cannot be proven identical to `ac3e043`. No difference in source content was observed against the contract's line references, but this was not commit-verified. Mitigation: before implementation, owner confirms the intended implementation baseline commit.

**G-2 — Local database has no application tables [VERIFIED].**
Local `db.sqlite3` has 0 tables. Existing-row counts for `Booking`, `PriceSnapshot`, `PriceBookRule`, `InventoryHold` and `RoomReservation` cannot be measured here. Existing-row analysis in §5.3 uses schema rules only. Mitigation: run read-only audit queries on the target database before applying migrations.

**G-3 — Factory promotion step conflicts with frozen lock order [SOURCE + contract].**
- Addendum §4.3 step 8 requires `promote_checkout_hold(hold, booking)` before capacity reservation (step 9).
- `promote_checkout_hold` (`apps/inventory/services.py` lines 206-213) executes `hold.save(...)`, which acquires a write lock on the `InventoryHold` row.
- Addendum §6.3 requires lock order: guide rows → capacity target rows → `InventoryHold` row, and states "A code path that locks a hold before a guide row ... is a defect." Revision 4 §C.3 item 7 says "Slot row first, then hold row".
- Therefore step 8 locks the hold before step 9 locks the target, which violates the frozen lock order.
- Impact: Phase 2/3 factory and reservation services, not Phase 0.5 schema. The `CapacityReservation` schema does not depend on which order is chosen.
- Required ruling: either (a) promotion writes `hold.booking_id` only after target rows are locked (inside the reserve service, after target lock and before the reservation insert), or (b) the lock order is amended to permit hold-before-target for the checkout hold. This report does not choose. Mark as **[UNRESOLVED — architecture ruling A-1]** before Phase 2/3 service implementation.

**G-4 — Guide row "missing means not available" vs `get_or_create` [SOURCE + contract].**
- Revision 4 §E.1 says a missing `GuideAvailability` row means not available, and in the same paragraph says the service must `get_or_create` the row before locking.
- `GuideAvailability.is_available` defaults to `True` (`apps/experiences/models.py` line 56). A bare `get_or_create(guide=..., date=...)` creates an available row where none existed, which contradicts "missing row means not available" and the business-data rule that availability is owner data.
- Addendum §6.3 step 1 requires `get_or_create` for every date, then step 3 rejects if the row is missing. After `get_or_create`, the row cannot be missing.
- Impact: Phase 2/3 guide booking and session scheduling service, not Phase 0.5 schema.
- Required ruling: whether `get_or_create` creates rows with `is_available=False` (owner must enable), or whether it only creates the mutex row and availability comes from another source. Mark as **[UNRESOLVED — architecture ruling A-2]** before Phase 2/3 service implementation.

**G-5 — `ck_booking_product_reference` condition is referenced but not written literally [SOURCE + contract].**
Revision 4 §B.3 says "condition shown above" but §B.2 gives bullets. The plan in §5.2 defines the exact condition. Also: the current `ck_booking_version_consistency` (`apps/bookings/models.py` lines 123-132) allows a `HOTEL` row with `quote` or `departure` populated (it only forbids `package_version`). If the new constraint also requires `quote`/`departure` null for `HOTEL`, existing rows could fail. Mitigation: pre-migration audit query and either keep those columns unrestricted for legacy types or clean rows with owner approval. [UNRESOLVED — data audit before migration]

**G-6 — Existing code assumes "non-package means hotel" [SOURCE].**
- `apps/finance/services.py` `issue_voucher` lines 74-95: `if booking.is_package: ... else: product_name = booking.hotel...` and `if booking.is_hotel: stay = ... else: ...`.
- `apps/finance/services.py` lines 43, 106, 308: metadata displays `product_type`.
- `apps/bookings/views.py` lines 106, 396; `apps/bookings/api_views.py` line 227 filter `product_type="HOTEL"`.
- `apps/bookings/services.py` `_cancellation_policy` lines 770-776: non-hotel falls back to `PACKAGE_CANCEL_TIERS`.
- Impact: no Phase 0.5 break because no new-type booking is created in Phase 0.5. It becomes a real defect as soon as Phase 2/3 creates a new-type booking. Must be in the Phase 2/3 entry criteria.

**G-7 — Service fee currency key does not exist in settings [SOURCE].**
Addendum §8.3 defines `settings.ATLAS.get("SERVICE_FEE_CURRENCY", "BDT")` and `ServiceFeeNotConfigured`. `atlas/settings.py` lines 569-570 contain only `SERVICE_FEE`. Phase 0.5 does not price new products, so this is a Phase 2/3 dependency. J.17 remains open.

**G-8 — `PriceSnapshot` FK delete behaviour differs from existing snapshot FKs [SOURCE].**
Existing `PriceSnapshot.package_version` and `hotel` use `on_delete=SET_NULL` (`apps/bookings/models.py` lines 335-337). Addendum/Revision 4 §B.1 sets the four new snapshot FKs to `on_delete=PROTECT`. This is consistent with frozen contract and does not conflict with existing rows. Note only: `Booking` product FKs are also `PROTECT`.

**G-9 — Migration dependency redundancy is harmless [VERIFIED].**
- `inventory.0003` is specified to depend on `bookings.0004`; `inventory.0001` already depends on `bookings.0001`, so the dependency is conservative but valid.
- `bookings.0005` is specified to depend on `packages.0008` and `quotes.0002`; `bookings.0001` already depends on `packages.0002` and `quotes.0001`. Harmless; no cycle.
- No migration depends on `inventory.0003` except `inventory.0004`. `bookings.0005` does not depend on inventory, so no cycle.

**G-10 — Column lengths fit [VERIFIED].**
`ProductType` and `ReservationSource` values added: `ACTIVITY` (8), `EXPERIENCE` (10), `TRANSFER` (8), `GUIDE` (5), `EXCURSION` (9). `Booking.product_type`, `PriceSnapshot.product_type`, `RoomReservation.source`, `CapacityReservation.product_type` are `max_length=10`. No length change or `AlterField` is required. Choices-only code change produces no migration.

**G-11 — `CapacityReservation` excludes PACKAGE and HOTEL [VERIFIED by contract].**
The `ck_capres_target_matches_product` constraint requires one of the four targets matching `ACTIVITY`/`EXCURSION`/`EXPERIENCE`/`TRANSFER`/`GUIDE`. A `PACKAGE` or `HOTEL` value satisfies no branch and is rejected. This is intended: room inventory stays on `RoomReservation`.

---

## 4. Exact file/model/service change register

Legend: **M** = mandatory for Phase 0.5; **L** = mandatory later (Phase 2/3 dependency, not required to finish Phase 0.5 schema); **O** = optional/display.

| # | Exact file | Current model / function | Proposed change | Reason | Depends on | M/L/O |
|---|---|---|---|---|---|---|
| 1 | `apps/core/enums.py` | `ProductType` (line 22): PACKAGE, HOTEL | Add `ACTIVITY`, `EXPERIENCE`, `TRANSFER`, `GUIDE`, `EXCURSION` choices as in Rev 4 §B.1 | Shared product vocabulary | None | M |
| 2 | `apps/core/enums.py` | `ReservationSource` (line 86): PACKAGE, HOTEL | Add the same five choices | Source value vocabulary for future room/capacity writes | Item 1 | M |
| 3 | `apps/experiences/models.py` | `Activity` (line 83) | Add `product_kind` (default ACTIVITY, db_index), `selling_mode` (default DIRECT, db_index), `tax_pct` (default 0.00) | Booking path/capacity owner; tax source | None | M |
| 4 | `apps/experiences/models.py` | `Guide` (line 18) | Add `tax_pct` (default 0.00) | Tax source; no cost field (J.10) | None | M |
| 5 | `apps/experiences/models.py` | — | Add `ActivityAvailabilitySlot` with unique `(activity, slot_date, start_time)`, check `end_time > start_time`, `capacity >= 0`, index `(activity, slot_date, is_active)` | Direct activity capacity target | Item 3 | M |
| 6 | `apps/experiences/models.py` | — | Add `ExperienceSession` with nullable `guide` (`SET_NULL`), unique `(activity, session_date, start_time)`, check time order and non-negative capacity, `price_override` nullable | Scheduled activity capacity target; carries guide when set | Item 3 | M |
| 7 | `apps/transport/models.py` | `TransportService` (line 100) | Add `tax_pct` (default 0.00) | Tax source | None | M |
| 8 | `apps/transport/models.py` | — | Add `TransportCapacitySlot` with unique `(transport_service, travel_date, departure_time)`, `capacity`, `is_active` | Transfer capacity target | Item 7 | M |
| 9 | `apps/pricing/models.py` | `PriceBookRule` (line 122) | Add nullable FKs `activity`, `transport_service`, `guide` (`CASCADE`) and `ck_pricebookrule_single_product_fk` | Product-specific pricing rules | Items 3, 7 | M |
| 10 | `apps/inventory/models.py` | — | Add `CapacityReservation` exactly as Rev 4 §C.1: `hold`/`booking` non-null `PROTECT`, `product_type`, `quantity`, `status`, `active_marker` nullable default 1, four target FKs, `start_time`, `end_time`; 4 check constraints; 4 unique tuples; 5 indexes | Shared capacity ledger | Items 5, 6, 8; `inventory.InventoryHold`; bookings Booking | M |
| 11 | `apps/inventory/models.py` | — | Add `CapacityReservationQuerySet` + manager: `bulk_create` validates every instance, `update()` rejects changes to `hold`, `booking`, `status`, `active_marker`; also block `bulk_update` and `delete()` (hardening; see §8.3) | Addendum §9.3(c) write boundary | Item 10 | M |
| 12 | `apps/inventory/models.py` | — | `CapacityReservation.clean()` and `save()` reject `booking_id != hold.booking_id` or `hold.booking_id is null`; status transition writes `status` and `active_marker` together | Addendum §9.3(b) | Item 10 | M |
| 13 | `apps/inventory/models.py` | `InventoryHold` (line 82), `RoomReservation` (line 122) | No schema change. Optionally add note that `capacity_reservations` is a separate related manager | Preserve room ledger | None | O |
| 14 | `apps/bookings/models.py` | `Booking` (line 33) | Add FKs `activity`, `experience_session`, `transport_service`, `guide` (nullable, `PROTECT`) and `quantity` (`PositiveSmallIntegerField(default=1)`) | Explicit product references; unit count | Items 3, 6, 7 | M |
| 15 | `apps/bookings/models.py` | `Booking` properties | Add `is_activity`, `is_experience`, `is_transfer`, `is_guide`, `is_excursion` | Readable product checks | Item 1 | M |
| 16 | `apps/bookings/models.py` | `Booking.clean()` (line 197) | Add per-product checks for five new types, FK exclusivity, date presence, `product_kind` match, `quantity` rules | Application validation | Items 14, 15 | M |
| 17 | `apps/bookings/models.py` | `Booking.Meta.constraints` (lines 118-160) | Remove `ck_booking_version_consistency`; add `ck_booking_product_reference` (exact condition in §5.2), `ck_booking_quantity_positive`, `ck_booking_quantity_one_for_legacy`; keep amounts, adults, stay-date, hotel-state, package-state constraints | DB reference integrity | Item 14 | M |
| 18 | `apps/bookings/models.py` | `PriceSnapshot` (line 327) | Add nullable FKs `activity`, `experience_session`, `transport_service`, `guide` (`PROTECT`); no new constraint | Snapshot product identity | Items 3, 6, 7 | M |
| 19 | `apps/bookings/transitions.py` | `MATRIX`, `GUARDS`, `validate_transition`, `allowed_next_statuses`, `product_allows` | Add `NEW_PRODUCT_COMPLETION_TYPES`; add `(CONFIRMED, COMPLETED): ("service_ended",)`; add `_service_ended`; restrict to new product types; add `COMPLETED` to `CONFIRMED` candidates | Permit guarded completion for new types only; legacy paths unchanged | Item 1 | M |
| 20 | `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py` | New migration | Operations in §5.2 | Persist model changes | §5.1 | M |
| 21 | `apps/experiences/migrations/0002_activity_kind_mode_tax_and_capacity.py` | New migration | Operations in §5.2 | Persist model changes | `experiences.0001` | M |
| 22 | `apps/transport/migrations/0002_tax_and_capacity_slots.py` | New migration | Operations in §5.2 | Persist model changes | `transport.0001` | M |
| 23 | `apps/pricing/migrations/0002_pricebook_rule_product_refs.py` | New migration | Operations in §5.2 | Persist model changes | `pricing.0001`, `experiences.0002`, `transport.0002` | M |
| 24 | `apps/inventory/migrations/0003_capacity_reservation.py` | New migration | Operations in §5.2 | Persist model changes | `inventory.0002`, `experiences.0002`, `transport.0002` (and contract-listed `bookings.0004`) | M |
| 25 | `apps/inventory/migrations/0004_capacity_reservation_triggers.py` | New migration | MySQL-only `RunPython` install/remove `BEFORE INSERT` and `BEFORE UPDATE` triggers; `atomic=False` | DB write boundary (Addendum §9.3(d)) | `inventory.0003` | M |
| 26 | `apps/inventory/services.py` | `release_hold` (line 227), `consume_hold` (line 244), `expire_holds` (line 288) | Iterate `capacity_reservations` as well as `reservations`; release sets `status=RELEASED, active_marker=None`; consume sets `status=CONSUMED`; `consume_hold` empty-hold check must consider both managers | One hold authority (Rev 4 §C.3.6) | Items 10, 12 | M |
| 27 | `apps/inventory/services.py` | New `release_booking_capacity(booking, *, reason="")` | Release every `ACTIVE`/`CONSUMED` capacity reservation for the booking, regardless of hold status; idempotent | Cancellation release (Addendum / Rev 4 §A.5) | Item 10 | M |
| 28 | `apps/bookings/services.py` | `cancel_booking` (line 640) | Call `release_booking_capacity(locked, reason=...)` next to `release_booking_rooms` | Cancellation frees capacity | Item 27 | M |
| 29 | `apps/bookings/services.py` | `create_package_booking`, `create_hotel_booking`, `create_quote_booking` | **No change** to existing sequence or behaviour | Preserve legacy flows | None | — (explicit no-change) |
| 30 | `apps/bookings/services.py` | New factories `create_activity_booking`, `create_experience_booking`, `create_transfer_booking`, `create_guide_booking`, `create_excursion_booking` | Follow Addendum §4.3 sequence; reuse `_insert_booking`, `_existing_owned_booking`, `_apply_coupon`, `_attach_travelers`, `_outbox`, `promote_checkout_hold`, `authorise_booking_credit`, `record_audit` | Later booking flows | Phase 2/3; resolves G-3 first | L |
| 31 | `apps/inventory/services.py` | New `reserve_activity_capacity`, `reserve_experience_capacity`, `reserve_transfer_capacity`, `reserve_guide_capacity` | Lock targets in agreed order, lock hold, validate, insert `CapacityReservation` | Capacity reservation | Phase 2/3; resolves G-3/A-2 | L |
| 32 | `apps/pricing/services.py` | `resolve_price` (line 152) | Add `activity`, `transport_service`, `guide` parameters; exact candidate filter; product-first sort key (Addendum §7.3) | Correct rule matching | Phase 2/3 (no Phase 0.5 caller) | L |
| 33 | `apps/finance/services.py` | `issue_voucher` (lines 74-95) | Add product-name and date branches for five new product types | Voucher correctness | Phase 2/3 | L |
| 34 | `atlas/settings.py` | ATLAS dict (lines 569-570) | Add `SERVICE_FEE_CURRENCY` handling and `ServiceFeeNotConfigured` in pricing | Currency-bound fee | Phase 2/3; J.17 | L |
| 35 | `apps/bookings/admin.py`, `apps/bookings/api_serializers.py` | Display fields/filters | Display new product types | Operator visibility | Phase 2/3 | O |

Notes:
- `apps/experiences/services.py` and `apps/transport/services.py` are empty today. No Phase 0.5 service code goes there; their guide/session/slot services belong to Phase 2/3.
- No change to `apps/packages/*` or `apps/quotes/*` models or services. They are unchanged by the contract.

---

## 5. Migration dependency and execution plan

### 5.1 Verified migration graph facts [VERIFIED]

- `experiences.0001` → `agencies.0001`, `destinations.0001`.
- `transport.0001` → `agencies.0001`, `destinations.0001`.
- `packages.0001` → `destinations.0001`, `experiences.0001`.
- `pricing.0001` → `agencies.0001`, `packages.0001`, user.
- `packages.0002` → `experiences.0001`, `hotels.0001`, `packages.0001`, `pricing.0001`, `transport.0001`, user.
- `bookings.0001` → `agencies.0001`, `hotels.0001`, `packages.0002`, `pricing.0001`, `quotes.0001`, user.
- `bookings.0002` → `bookings.0001`, `quotes.0001`.
- `bookings.0003` → `bookings.0002`.
- `bookings.0004` → `bookings.0003` (adds state check constraints).
- `inventory.0001` → `agencies.0001`, `bookings.0001`, `hotels.0001`, `packages.0002`, user.
- `inventory.0002` → `inventory.0001`.
- `agencies.0002` → `agencies.0001`, `bookings.0004`, user.
- `packages.0008` → `packages.0007` (chain from `packages.0001`).
- `quotes.0002` → `quotes.0001`.

Current latest leaf migrations relevant here: `experiences.0001`, `transport.0001`, `pricing.0001`, `inventory.0002`, `bookings.0004`.

### 5.2 Exact migration sequence

Step names `experiences.0002`, `transport.0002`, `pricing.0002`, `inventory.0003`, `inventory.0004`, `bookings.0005` match Revision 4 §F.2 and the Addendum. No data migration is required. Do not generate these files in this task.

**1. `experiences.0002_activity_kind_mode_tax_and_capacity`**
- Dependencies: `("experiences", "0001_initial")`.
- Operations:
  - `AddField` `Activity.product_kind` `CharField(max_length=12, choices=..., default="ACTIVITY", db_index=True)`.
  - `AddField` `Activity.selling_mode` `CharField(max_length=8, choices=..., default="DIRECT", db_index=True)`.
  - `AddField` `Activity.tax_pct` `DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))`.
  - `AddField` `Guide.tax_pct` same shape.
  - `CreateModel` `ActivityAvailabilitySlot` (`UUIDModel` + `TimeStampedModel`: `public_id`, `created_at`, `updated_at`; `activity` FK PROTECT; `slot_date` db_index; `start_time` default `00:00`; `end_time`; `capacity` default 0; `is_active` default True db_index) with `unique_together`, `ck_activity_slot_time_order`, `ck_activity_slot_capacity_nonneg`, index `(activity, slot_date, is_active)`.
  - `CreateModel` `ExperienceSession` (`UUIDModel` + `TimeStampedModel`; `activity` FK PROTECT; `guide` FK SET_NULL nullable; `session_date` db_index; `start_time`; `end_time`; `capacity`; `price_override` nullable; `is_private`; `is_active`) with `unique_together`, `ck_experience_session_time_order`, `ck_experience_session_capacity_nonneg`.
- Affected fields/constraints: 4 added fields, 2 new tables, 4 check constraints, 2 unique tuples, 1 index.
- Existing-row compatibility: defaults fill existing rows (`ACTIVITY`, `DIRECT`, `0.00`). No existing row is invalidated. Existing activities become `DIRECT` with no slots, so not bookable until slots exist.
- SQLite: `AddField` with default rewrites/alters table safely; check constraints and unique indexes supported.
- MySQL 8.0.16+: supports check constraints; DDL non-transactional.
- MariaDB: check constraints supported from 10.2.1; unverified, collation in settings is MySQL 8 only.
- Trigger requirement: none.
- Reversibility: reverse drops the two tables and four columns. Fails if `inventory_capacityreservation` still references slots/sessions (reverse inventory first). Data in the new tables is lost on reverse.

**2. `transport.0002_tax_and_capacity_slots`**
- Dependencies: `("transport", "0001_initial")`.
- Operations:
  - `AddField` `TransportService.tax_pct` default `0.00`.
  - `CreateModel` `TransportCapacitySlot` (`TimeStampedModel` only; auto BigAutoField pk; `transport_service` FK PROTECT; `travel_date` db_index; `departure_time` default `00:00`; `capacity` default 0; `is_active` default True db_index), `unique_together (transport_service, travel_date, departure_time)`.
- Existing rows: valid; `tax_pct` becomes `0.00`.
- Backends: same as step 1; no check constraint on capacity here in Rev 4 §B.1 (capacity is validated by `clean()`/services).
- Trigger: none.
- Reversibility: drops table and column; fails if capacity reservations still reference the table (reverse inventory first).

**3. `pricing.0002_pricebook_rule_product_refs`**
- Dependencies: `("pricing", "0001_initial")`, `("experiences", "0002_...")`, `("transport", "0002_...")`.
- Operations:
  - `AddField` `PriceBookRule.activity` nullable FK `experiences.Activity`, `CASCADE`, related_name `price_rules`.
  - `AddField` `PriceBookRule.transport_service` nullable FK `transport.TransportService`, `CASCADE`, related_name `price_rules`.
  - `AddField` `PriceBookRule.guide` nullable FK `experiences.Guide`, `CASCADE`, related_name `price_rules`.
  - `AddConstraint` `ck_pricebookrule_single_product_fk` (count of non-null among `package_version`, `activity`, `transport_service`, `guide` is 0 or 1).
- Existing rows: all new FKs null; existing package-specific rules remain valid (1 FK set); existing all-null rules become global (0 FKs set) and valid. No data migration.
- Backends: FK adds and check constraint supported on SQLite and MySQL 8.0.16+.
- Reversibility: drops the FKs and constraint. Rules targeting a new product lose targeting and become global, which changes pricing if any such rule exists. Reverse only before such rules exist.

**4. `inventory.0003_capacity_reservation`**
- Dependencies: `("inventory", "0002_roomreservation_allotment_rooms_and_more")`, `("experiences", "0002_...")`, `("transport", "0002_...")`, `("bookings", "0004_booking_state_constraints")` (contract-listed; technically satisfied transitively via `inventory.0001 → bookings.0001`, harmless).
- Operations: `CreateModel` `CapacityReservation` (`TimeStampedModel`; auto pk; `hold` FK `inventory.InventoryHold` `PROTECT` related_name `capacity_reservations`; `booking` FK `bookings.Booking` `PROTECT` related_name `capacity_reservations`; `product_type` max_length 10 choices; `quantity` default 1; `status` default ACTIVE db_index; `active_marker` nullable default 1; `activity_slot` FK `experiences.ActivityAvailabilitySlot` PROTECT; `experience_session` FK `experiences.ExperienceSession` PROTECT; `transport_slot` FK `transport.TransportCapacitySlot` PROTECT; `guide_availability` FK `experiences.GuideAvailability` PROTECT; `start_time`, `end_time` nullable) with:
  - `ck_capres_target_matches_product`
  - `ck_capres_quantity_positive`
  - `ck_capres_guide_time_range`
  - `ck_capres_marker_matches_status`
  - `unique_together` four tuples `(booking, <target>, active_marker)`
  - five indexes `(hold,status)`, `(<target>,status)`.
- Existing rows: new table starts empty; no existing data affected.
- Backends: SQLite supports check constraints and unique indexes with NULLs; MySQL 8 requires `utf8mb4` and supports both; MySQL treats NULL as distinct in unique indexes, so repeated `RELEASED` rows are allowed. MariaDB unverified.
- Reversibility: drops the table and all its rows. Must be reversed before steps 1, 2 or 3 are reversed.

**5. `inventory.0004_capacity_reservation_triggers`**
- Dependencies: `("inventory", "0003_capacity_reservation")`.
- Operations: `RunPython(install_triggers, remove_triggers)`, `atomic = False`.
- Triggers (MySQL only, exact pattern of `packages.0004_database_immutability_triggers` lines 260-283):
  - `trg_inventory_capres_before_insert` `BEFORE INSERT` on `inventory_capacityreservation`: reject when `NEW.hold_id IS NULL` or `NEW.booking_id IS NULL` or the referenced `inventory_inventoryhold.booking_id` is NULL or differs from `NEW.booking_id`; use `SIGNAL SQLSTATE '45000'`.
  - `trg_inventory_capres_before_update` `BEFORE UPDATE` on the same table with the same check.
  - Install uses `DROP TRIGGER IF EXISTS` then `CREATE TRIGGER` for deterministic retries.
- Vendor guard: `if schema_editor.connection.vendor != "mysql": return`. On SQLite the migration records as applied and does nothing; Python guards apply.
- Reversibility: `remove_triggers` drops both triggers; no table/data change.
- No dependency on `bookings.0005`: trigger reads only `inventory_inventoryhold.booking_id` and the new table.
- Placement: after `inventory.0003`, before `bookings.0005` (no ordering requirement against `bookings.0005`, but this sequence matches the Addendum §10.9 reverse order).

**6. `bookings.0005_product_refs_quantity_and_constraints`**
- Dependencies: `("bookings", "0004_booking_state_constraints")`, `("experiences", "0002_...")`, `("transport", "0002_...")`, `("packages", "0008_package_is_sample")`, `("quotes", "0002_quoterequest_idempotency_key")` (contract-listed; last two are conservative because `bookings.0001` already depends on earlier `packages`/`quotes` migrations).
- Operations:
  - `AddField` `Booking.activity`, `experience_session`, `transport_service`, `guide` (nullable, `PROTECT`).
  - `AddField` `Booking.quantity` (`PositiveSmallIntegerField(default=1)`).
  - `AddField` `PriceSnapshot.activity`, `experience_session`, `transport_service`, `guide` (nullable, `PROTECT`).
  - `RemoveConstraint` `ck_booking_version_consistency`.
  - `AddConstraint` `ck_booking_product_reference` with exact condition:
    - PACKAGE non-custom: `product_type="PACKAGE", is_custom=False, package_version not null, quote null, activity null, experience_session null, transport_service null, guide null`
    - PACKAGE custom: `product_type="PACKAGE", is_custom=True, package_version null, quote not null, activity null, experience_session null, transport_service null, guide null`
    - HOTEL: `product_type="HOTEL", package_version null, activity null, experience_session null, transport_service null, guide null`
    - ACTIVITY/EXCURSION: `product_type in ("ACTIVITY","EXCURSION"), activity not null, package_version null, quote null, experience_session null, transport_service null, guide null`
    - EXPERIENCE: `product_type="EXPERIENCE", experience_session not null, package_version null, quote null, activity null, transport_service null, guide null`
    - TRANSFER: `product_type="TRANSFER", transport_service not null, package_version null, quote null, activity null, experience_session null, guide null`
    - GUIDE: `product_type="GUIDE", guide not null, package_version null, quote null, activity null, experience_session null, transport_service null`
    - Note: `departure`, `hotel`, `is_custom`, date fields are not constrained here beyond existing constraints. `product_kind` consistency (`ACTIVITY` vs `EXCURSION`) is validated in `Booking.clean()` because it is a cross-table rule.
  - `AddConstraint` `ck_booking_quantity_positive` (`quantity >= 1`).
  - `AddConstraint` `ck_booking_quantity_one_for_legacy` (`product_type not in ("PACKAGE","HOTEL") OR quantity = 1`).
  - Keep `ck_booking_amounts_nonneg`, `ck_booking_adults`, `ck_booking_stay_dates`, `ck_booking_hotel_states`, `ck_booking_package_states` unchanged.
- Existing-row compatibility:
  - `quantity` default 1 populates every existing row; `ck_booking_quantity_one_for_legacy` passes for PACKAGE/HOTEL; `ck_booking_quantity_positive` passes.
  - New FKs null; every existing PACKAGE/HOTEL row passes the PACKAGE/HOTEL branches provided it satisfied the old `ck_booking_version_consistency`. The new condition is a superset of the old one for PACKAGE/HOTEL because it only adds "other product FK is null", which is true on all existing rows since those columns are new and null.
  - Risk G-5: `quote` is NOT constrained for HOTEL in the new condition (to preserve compatibility with the old constraint), matching the existing schema where a hotel row with `quote` set would have been accepted. `Booking.clean()` already rejects a hotel row with `package_version`; new `clean()` adds product FK exclusivity. No existing HOTEL row is invalidated.
- Schema defaults vs data migrations: every new field has a Django default or null; these are schema-level fills by the migration, not data migrations. No business data is written.
- Backends:
  - SQLite: table rebuild for AddField/constraints; possible in one migration; DDL rollback supported (`can_rollback_ddl=True`).
  - MySQL 8.0.16+: check constraints enforced; DDL not transactional. A failure between `RemoveConstraint` and `AddConstraint` leaves the table without the reference constraint and requires manual DDL recovery.
  - MariaDB: unverified; configured test collation `utf8mb4_0900_ai_ci` is not available on MariaDB.
- Reversibility: reverse restores `ck_booking_version_consistency`, drops the new FKs and `quantity`. If any new-product Booking row or any PriceSnapshot row with a new FK exists, the restored constraint rejects new-product Booking rows and reverse fails (or the dropped columns lose product identity). Reverse only before new-product data exists.

### 5.3 Migration execution order and constraints

Forward order: `experiences 0002` → `transport 0002` → `pricing 0002` → `inventory 0003` → `inventory 0004` → `bookings 0005`.

Execution rules:
- Pre-migration read-only audit on the target database (not production during this task): confirm current migration state, count rows in `bookings_booking`, `bookings_pricesnapshot`, `pricing_pricebookrule`; check `SELECT product_type, COUNT(*) FROM bookings_booking GROUP BY product_type` and `SELECT COUNT(*) FROM bookings_booking WHERE product_type='HOTEL' AND quote_id IS NOT NULL`.
- Never run migrations on production during Phase 0.5 preparation.
- Run forward on a disposable SQLite DB and a disposable MySQL 8.0.16+ DB.
- Run reverse only on disposable DBs before any new-product data exists.

---

## 6. Existing booking compatibility assessment

### 6.1 PACKAGE bookings

- Creation path: `apps/bookings/services.py` `create_package_booking` (line 278) and `create_quote_booking` (line 462).
- Under the new constraint, `product_type=PACKAGE` with `is_custom=False, package_version set, quote null` and all four new product FKs null is valid. `quantity=1` default satisfies legacy quantity rule.
- `create_quote_booking` sets `is_custom=True, quote set, package_version null`; valid.
- No factory sequence change; promotion remains after room reservation for PACKAGE. The Addendum exempts existing factories because `RoomReservation` has no `booking` FK invariant.
- `cancel_booking` adds `release_booking_capacity(locked)`; for PACKAGE it releases zero capacity rows and returns 0. No behaviour change.
- Risk: reverse migration fails if any new-product booking exists; package rows alone pass.

### 6.2 HOTEL bookings

- Creation path: `create_hotel_booking` (line 122). Sets `product_type=HOTEL`, `hotel` set, `check_in`, `check_out`, `package_version` null.
- New constraint accepts it. `quantity=1` default passes `ck_booking_quantity_one_for_legacy`.
- `ck_booking_stay_dates` and `ck_booking_hotel_states` unchanged.
- `_cancellation_policy` and voucher paths unchanged for HOTEL.
- No risk found for existing hotel rows.

### 6.3 Quote-based bookings

- `create_quote_booking` uses `Booking.quote` OneToOne and `CustomPackageSnapshot`. No new FK or constraint touches `quote` or `CustomPackageSnapshot`.
- New product FK columns are nullable; quote rows are valid.
- `PriceSnapshot` new FKs null; `save()` immutability unchanged.

### 6.4 Payment and refund references

- `apps/payments/models.py` and `apps/payments/services.py` were not changed and no payment field references `product_type` constraints. No migration touches payments.
- `cancel_booking` refund flow is unchanged except the added capacity release call.
- `Booking` deletion behaviour: new `CapacityReservation.booking` uses `PROTECT`; existing `Payment`/`FinancialDocument` FKs are untouched. No existing payment or refund row is affected.

### 6.5 PriceSnapshot records

- Existing rows have the four new FKs null; no constraint is added; `save()` immutability unchanged; `compute_hash` unchanged (Rev 4 §D.6).
- New snapshots use additive FKs. No data migration.
- Risk: none for existing rows. Future snapshots must set the matching FK and include product identity in `price_components`.

### 6.6 Inventory holds and room reservations

- `InventoryHold` schema is unchanged. `RoomReservation` schema is unchanged.
- `release_hold`, `consume_hold`, `expire_holds` are extended to also process `capacity_reservations`. The existing paths for holds with only room reservations keep the same behaviour:
  - `release_hold`: iterates active capacity reservations (none for existing holds), releases them, then sets hold RELEASED.
  - `consume_hold`: must keep the existing rule "empty hold allowed only if no reservations exist at all". Existing package with no hotel components holds no reservations in either manager; still allowed. A hold that has released room reservations and no capacity reservations still raises `InventoryHoldExpired`; a hold that has released capacity reservations and no room reservations must now also raise. This is the one behaviour extension to test carefully.
  - `expire_holds`: iterates active capacity reservations on expired holds (none for existing holds), then existing room release and booking expiry logic unchanged.
- No existing record is modified by the schema migrations except `Booking.quantity` set to 1 and new nullable columns set to NULL. Both are additive.

### 6.7 Compatibility risks summary

| Risk | Existing flow affected | Mitigation |
|---|---|---|
| New `Booking` constraint rejects a legacy row | PACKAGE/HOTEL | New condition is a superset; pre-migration audit query |
| Reverse migration fails after new data | Any | Reverse only before new-type data; manual cleanup with approval afterwards |
| `consume_hold` empty-hold logic misses capacity-only holds | Future new products | Extend existence checks to both managers; dedicated tests |
| Voucher assumes non-package = hotel | Future new products | Phase 2/3 change in `finance/services.py` |
| Cancellation tiers fall back to package tiers | Future new products | J.8 before Phase 2/3 customer cancellation |
| MySQL partial DDL on failed migration | Any | Backup, dry-run, manual recovery plan |

---

## 7. Service integration plan

### 7.1 Shared services that are reused unchanged

| Service | File / function | Reuse for new products |
|---|---|---|
| Booking row insert savepoint | `apps/bookings/services.py` `_insert_booking` (line 49) | Yes, unchanged |
| Idempotency lookup | `_existing_owned_booking` (line 60) | Yes, unchanged |
| Outbox | `_outbox` (line 79) | Yes |
| Traveler attach | `_attach_travelers` (line 85) | Yes |
| Coupon | `_apply_coupon` (line 99) | Yes; preserves order |
| Hold create/promote | `apps/inventory/services.py` `create_checkout_hold` (line 178), `promote_checkout_hold` (line 206) | Yes; see G-3 lock-order ruling |
| Credit lock/authorise/release | `apps/agencies/services.py` `lock_agency_credit`, `authorise_booking_credit`, `release_booking_credit` | Yes, unchanged |
| Pricing book selection | `apps/pricing/services.py` `select_price_book` (line 109) | Yes; product currency passed as `currency` |
| Price resolution | `resolve_price` (line 152) | Must be extended (item 32) before Phase 2/3 pricing |
| Confirmation | `confirm_booking` (line 559) / `_finalise_confirmation` (line 600) | Yes once `consume_hold` handles capacity reservations |
| Audit | `apps/core/services.py` `record_audit` | Yes |
| DB trigger pattern | `apps/packages/migrations/0004_database_immutability_triggers.py` lines 260-283 | Mirror for capacity triggers |
| Guarded queryset pattern | `apps/packages/immutability.py` `PackageVersionQuerySet` | Mirror for `CapacityReservationQuerySet` |

### 7.2 Shared services that genuinely change in Phase 0.5

1. `release_hold` — release active `capacity_reservations`; set `status=RELEASED` and `active_marker=None` together.
2. `consume_hold` — consume active `capacity_reservations`; include capacity reservations in the "hold no longer owns any reservation" check.
3. `expire_holds` — release active `capacity_reservations` for expired holds.
4. `release_booking_capacity(booking)` — new function; release ACTIVE and CONSUMED reservations regardless of hold status.
5. `cancel_booking` — call `release_booking_capacity` after releasing holds and before status change.

### 7.3 Factory integration points for Phase 2/3

Per Addendum §4.3, inside one `@transaction.atomic`:
1. Validate availability and idempotency (`_existing_owned_booking`).
2. Price the product.
3. Lock agency credit (`lock_agency_credit`) when an agency is present.
4. `create_checkout_hold()`.
5. `_insert_booking(...)`; on `IntegrityError` from duplicate idempotency key, `release_hold(new hold)` and return the existing booking.
6. Apply coupon (`_apply_coupon`).
7. Authorise agency credit on the final total.
8. `promote_checkout_hold(hold, booking)` and assert `hold.booking_id == booking.pk` — subject to G-3 ruling.
9. Reserve capacity: lock targets, then hold, then insert `CapacityReservation` with both `hold` and `booking` set.
10. Create `PriceSnapshot` with matching product FK.
11. Attach travelers.
12. Audit.
13. Outbox.

Existing `create_package_booking`, `create_hotel_booking`, `create_quote_booking` stay unchanged.

### 7.4 Service integration for lock ordering (Phase 2/3)

- Guide rows: `GuideAvailability.objects.get_or_create(guide=guide, date=date)` for all dates, then `select_for_update()` on rows sorted by `(guide_id, date)`. Subject to G-4 on the default `is_available` value.
- Capacity targets: lock sorted by `(table_name, pk)`.
- Hold row: lock last, then insert reservation.
- Guide rows are always locked before hold rows. Await ruling A-1 on how promotion fits this order.

---

## 8. Validation and concurrency assessment

### 8.1 Product-type and FK consistency

- DB-level: `ck_booking_product_reference` enforces the populated product FK against `product_type` for all seven product branches. `product_kind` (`ACTIVITY` vs `EXCURSION`) is cross-table and cannot be a DB check; enforced in `Booking.clean()` and services.
- Model-level: `Booking.clean()` validates the same combinations plus `product_kind`, date presence and `quantity`.
- `Booking.save()` currently does **not** call `full_clean()` (verified: `Booking` has no overridden `save`; only `set_status` writes status). Therefore model `clean()` alone does not protect direct `Booking.objects.create()` calls; the DB check constraint is the real guard for FK/type consistency, and `product_kind` remains application-only. This matches the contract and must be tested explicitly.
- `PriceBookRule.ck_pricebookrule_single_product_fk` enforces 0 or 1 product FK at DB level.
- `CapacityReservation` constraints enforce target/product match, guide time range, marker/status consistency and positive quantity at DB level.

### 8.2 Model-level validation

- `CapacityReservation.clean()` and `save()` raise `ValidationError` when `booking_id != hold.booking_id` or `hold.booking_id` is null. The check must read `hold.booking_id` from the database (not a cached relation) and also reject a null `hold` or `booking`.
- `Booking.clean()` additions cover five product types and quantity rules; `Booking` has no `save()` override, so this is not a DB bypass guard.
- `ActiveMarker` consistency is enforced by `ck_capres_marker_matches_status` at DB level.

### 8.3 QuerySet and bulk operation safeguards

- `CapacityReservationQuerySet.bulk_create` validates every instance (`booking_id`, `hold.booking_id`, status/marker pair, target/product pair) before calling `super().bulk_create`.
- `CapacityReservationQuerySet.update` rejects kwargs containing `hold`, `booking`, `status`, `active_marker`; no other field should be bulk-updatable on this model. Recommended: reject `update()` entirely to avoid any bypass of `clean()` invariants.
- Recommended hardening beyond the Addendum text: also override `bulk_update` (validate objects and forbidden fields) and `delete()` (raise `ValidationError`, because release is the only lifecycle removal and audit history must stay). Record as implementation hardening; does not change frozen invariants.
- `save(update_fields=...)` still reaches the model `save()` guard, so it is covered.
- Raw SQL: covered by the MySQL triggers; SQLite has no DB trigger and relies on Python guards only.
- Other bypass paths to guard in tests and code review:
  - `CapacityReservation.objects.create(...)` is allowed only inside the services; no view, serializer, admin or factory writes the model directly. Admin must not expose direct capacity edits.
  - `QuerySet.get_or_create`/`update_or_create` call `save()` and `create()`, which reach model guards; `update_or_create` with `defaults` uses `save()` and passes through the model save. Still list in tests.
  - Direct `Booking.objects.create` with `product_type=EXPERIENCE` and missing `experience_session` is blocked by DB constraint; with a wrong `product_kind` it is not, so services must validate before insert.
  - `RoomReservation` is not affected; do not apply the capacity guard to it.

### 8.4 MySQL trigger requirements

- Table `inventory_capacityreservation`, triggers on `BEFORE INSERT` and `BEFORE UPDATE`.
- Reject when the hold's `booking_id` is null or differs from `NEW.booking_id`.
- Return `SIGNAL SQLSTATE '45000'`.
- Trigger migration is `atomic = False` (MySQL DDL).
- Test on MySQL 8.0.16+ only; SQLite does not run triggers and must assert the Python guards instead.
- Note: MySQL does not fire triggers for FK cascade deletes; `on_delete=PROTECT` on both FKs closes direct cascade paths.

### 8.5 CapacityReservation lifecycle

- States: `ACTIVE` → `CONSUMED` (marker stays 1) on `consume_hold`; `ACTIVE`/`CONSUMED` → `RELEASED` (marker NULL) on release, cancel, expiry.
- `RELEASED` rows stay in the table as history; unique indexes permit repeated NULL markers.
- No transition from `RELEASED` back to `ACTIVE`; a new reservation row is created for a new booking. A service that reuses a released row would violate audit and unique assumptions; block it.
- A booking may have one committed row per target; guide multi-day has one row per date with different `guide_availability` targets.

### 8.6 Lock ordering

- Frozen order: guide availability rows sorted `(guide_id, date)` → capacity targets sorted `(table_name, pk)` → hold row.
- Existing `reserve_rooms` locks inventory days ascending stay date, then allotment rows; it never touches `CapacityReservation`. Cancellation takes agency lock before inventory lock (existing comment in `cancel_booking`), then holds, then rooms. Capacity release must keep the same outer order: agency → hold → capacity rows (and targets not locked for release).
- `expire_holds` uses `select_for_update(skip_locked=True)` on expired holds (MySQL 8.0, MariaDB 10.6+); SQLite serialises writes.
- Contradiction G-3 must be resolved before any service implements the factory order.
- Deadlock risk: `promote_checkout_hold` writing the hold before target locking versus another transaction locking target then hold. Test with two workers on MySQL.

### 8.7 Idempotency

- Existing `Booking.idempotency_key` unique index and `_insert_booking` savepoint are unchanged.
- New factories must follow the existing pattern: on duplicate key, release the newly created hold and return the existing booking owned by the same customer; refuse a token owned by another account.
- Idempotent replay must not create a second hold, reservation or snapshot.
- Idempotent hold release and expiry: repeated `release_hold`/`release_booking_capacity` returns 0 and changes nothing.

### 8.8 Transaction boundaries and failure handling

- Each factory runs in one `@transaction.atomic`. Any failure rolls back booking, hold, reservations, snapshot, coupon use and credit authorisation (existing pattern).
- `release_hold` and `consume_hold` are `@transaction.atomic`.
- On MySQL, a failed migration cannot roll back DDL; a failed service transaction rolls back DML.
- On SQLite, write lock serialises concurrent bookings; on MySQL row locks apply.
- After a failure the hold row created inside the transaction is rolled back; no orphan hold remains. On duplicate-key replay, the outer transaction survives because `_insert_booking` uses a savepoint.

---

## 9. Test matrix

Proposed new test files (to be created in Phase 0.5 implementation, not now): `tests/test_phase05_models.py`, `tests/test_phase05_migrations.py`, `tests/test_phase05_inventory.py`. Existing regression suites already include `tests/test_bookings.py`, `tests/test_inventory.py`, `tests/test_booking_transitions.py`, `tests/test_pricing.py`, `tests/test_pricing_precedence.py`, `tests/test_api_bookings.py`, `tests/test_api_contract.py`, `tests/test_db_immutability.py`. `pytest.ini` defines `mysql_only` and `slow` markers; `tests/test_inventory.py` lines 172-246 show the two-thread MySQL concurrency pattern.

### 9.1 Local (SQLite) tests

| Area | Test | Type |
|---|---|---|
| Legacy regression | Existing `tests/test_bookings.py`, `tests/test_booking_transitions.py`, `tests/test_inventory.py`, `tests/test_pricing*.py`, `tests/test_api_bookings.py`, `tests/test_db_immutability.py` still pass | Existing |
| Legacy create | PACKAGE instant, PACKAGE quote-converted, HOTEL bookings still create with `quantity=1`, new FKs null | New regression |
| Enum | `ProductType` and `ReservationSource` expose the five new values; properties `is_activity` etc. | Unit |
| Valid Booking creation | One valid Booking per new product type with matching FK | Model/DB |
| Invalid Booking creation | Wrong FK for `product_type`; two product FKs set; `quantity=0`; `quantity=2` on PACKAGE/HOTEL; missing required FK; DB constraint rejects each | Model/DB |
| `product_kind` | ACTIVITY Booking with EXCURSION activity rejected in `clean()`; EXCURSION with EXCURSION accepted | Model |
| Product models | `ActivityAvailabilitySlot` unique `(activity, slot_date, start_time)`, `end_time > start_time`, capacity check; `ExperienceSession` same; `TransportCapacitySlot` unique | Model/DB |
| PriceSnapshot | Existing rows unchanged; new snapshot with each FK exists; `save()` on existing pk still raises; `compute_hash` unchanged | Model |
| PriceBookRule | 0 FK valid; each single FK valid; 2 FKs rejected by `ck_pricebookrule_single_product_fk` | Model/DB |
| CapacityReservation constraints | `ck_capres_target_matches_product` rejects PACKAGE/HOTEL product_type and mismatched target; `ck_capres_guide_time_range`; `ck_capres_marker_matches_status`; `ck_capres_quantity_positive` | Model/DB |
| CapacityReservation guards | `clean()`/`save()` reject booking/hold mismatch and null hold booking; `bulk_create` rejects; `update()` of guarded fields rejects; `bulk_update`/`delete` reject (if added) | Model/guard |
| Uniqueness | Two `ACTIVE` rows for same booking+target rejected; one `RELEASED` plus one `ACTIVE` allowed; several `RELEASED` rows allowed | Model/DB |
| Release/consume/expire | `release_hold` releases capacity rows; `consume_hold` consumes them; capacity-only hold with released rows raises `InventoryHoldExpired`; empty hold still allowed; `expire_holds` releases capacity rows | Service |
| Cancellation | `cancel_booking` calls `release_booking_capacity`; ACTIVE and CONSUMED rows become RELEASED with marker NULL; idempotent second call | Service |
| Transitions | `CONFIRMED → COMPLETED` allowed for the five new types when `return_date <= today`; rejected for PACKAGE/HOTEL; existing transitions unchanged | Unit |
| Idempotency | Same idempotency key replay returns same booking and creates no extra hold/reservation; another customer's key refused | Service |
| Transaction rollback | Forced failure after hold creation leaves no Booking, hold, reservation or snapshot; coupon failure rolls back; credit failure rolls back | Service |
| SQLite serialisation | Two sequential/racing bookings for last unit: one succeeds, one fails `InsufficientInventory` (no true row-lock claim) | Service |
| Migration forward | Apply all migrations on fresh SQLite DB; check constraints present; trigger migration is a no-op | Migration |
| Migration reverse | Reverse in order before new-type data; forward again; old constraint restored | Migration |

### 9.2 Real MySQL 8.0.16+ environment tests (required)

| Area | Test |
|---|---|
| Migration forward | Fresh MySQL 8.0 DB; all six migrations apply; check constraints enforced; triggers exist |
| Migration reverse | Reverse before new-type data: triggers dropped, then table/fields/constraint restored |
| Trigger INSERT | Raw `INSERT` with mismatched booking/hold rejected by trigger |
| Trigger UPDATE | Raw `UPDATE` that changes `booking_id` or `hold_id` to mismatch rejected |
| Trigger allows legal writes | Valid INSERT/UPDATE (ACTIVE→CONSUMED, ACTIVE→RELEASED with marker NULL) succeeds |
| Row locks | Two threads for last activity slot: one ok, one `InsufficientInventory` |
| Row locks | Two threads for last transfer seats: one ok, one refused |
| Row locks | Two threads for same guide/date overlapping time: one ok, one refused |
| Hold vs booking | Create/expire hold sweep concurrent with booking creation does not deadlock (after G-3 ruling) |
| Idempotency | Concurrent double submit with same idempotency key returns one booking |
| Null unique behaviour | Repeated `RELEASED` rows accepted; two committed rows rejected |
| Check constraints | `supports_table_check_constraints` confirmed on target server version; mismatch inserts rejected by DB |

Note: MySQL 8.0.11-8.0.15 silently ignores check constraints. The server must be 8.0.16 or later for any constraint claim.

### 9.3 MariaDB tests (unverified environment, not runnable yet)

| Area | Test / condition |
|---|---|
| Server compatibility | Requires MariaDB 10.6+ for `skip_locked`; check constraints from 10.2.1 |
| Settings | Current test collation `utf8mb4_0900_ai_ci` fails on MariaDB; a MariaDB-specific collation and test DB name are needed first |
| Behaviour | Same constraint, trigger, null-unique and concurrency tests as MySQL |
| Status | Cannot be claimed supported until run on a real MariaDB instance |

### 9.4 Migration forward/backward matrix

| From | To | Data state | Expected |
|---|---|---|---|
| Current (SQLite) | Phase 0.5 (SQLite) | No new-type data | PASS |
| Current (MySQL 8.0.16+) | Phase 0.5 (MySQL) | No new-type data | PASS |
| Phase 0.5 | Current | No new-type data | PASS (reverse restores old constraint) |
| Phase 0.5 | Current | Any new-product Booking, PriceSnapshot with new FK, CapacityReservation, slot or session row | BLOCKED — manual cleanup required with owner approval |

---

## 10. Unresolved owner decisions

Revision 4 §J has 17 items; items 10 and 16 are RESOLVED. The rest (15 items) are BLOCKED. Addendum adds J.17. No value was invented.

| Ref | Decision | Status | Blocks Phase 0.5? | Safe to defer? | Why |
|---|---|---|---|---|---|
| J.1 | Activity selling mode assignment (DIRECT vs SESSION) | BLOCKED | No | Yes — to Phase 2 business data | Schema default `DIRECT`; existing rows become DIRECT with no slots and are not bookable |
| J.2 | Guide inclusion in experience price | BLOCKED | No | Yes — to Phase 2 pricing | No Phase 0.5 pricing or factory; contract default "not charged separately" holds until decided |
| J.3 | Tax rates for Activity, TransportService, Guide | BLOCKED | No | Yes — to Phase 2/3 data | Columns default 0.00; no fallback to HOTEL_TAX_PCT; products not sellable without data |
| J.4 | Capacity default for zero | BLOCKED | No | Yes — to Phase 2/3 data | Contract already treats `capacity=0` as closed; owner confirmation needed before slots go on sale |
| J.5 | Infants and capacity | BLOCKED | No | Yes — to Phase 2/3 service logic | Contract default: infants do not consume capacity; no schema effect |
| J.6 | Guide half-day definition and minimum duration | BLOCKED | No | Yes — to Phase 3 service validation | Phase 0.5 only stores time range columns |
| J.7 | Unsold session blocks guide bookings | BLOCKED | No | Yes — to Phase 3 services | Contract default: any active session blocks; no schema effect |
| J.8 | Cancellation and penalty tiers for new products | BLOCKED | No | Yes — to Phase 2/3 customer cancellation | Phase 0.5 does not add new-type cancellations; current fallback to package tiers is not used until new-type bookings exist |
| J.9 | Automatic completion policy | BLOCKED | No | Yes — to Phase 2/3 scheduler | Phase 0.5 adds only the guarded transition; no automatic trigger |
| J.10 | Guide cost field | RESOLVED (Rev 4) | No | n/a | Cost snapshot for guide stays 0.00; no new field |
| J.11 | Payment gateway, notification provider, worker config | BLOCKED | No | Yes — to Phase 6 launch hardening | No payment or notification change in Phase 0.5 |
| J.12 | DMC/operator entity | BLOCKED | No | Yes — later phase | No schema entity added in Phase 0.5 |
| J.13 | Holiday package classification of 80 sample packages | BLOCKED | No | Yes — Phase 1B/4 | Business data; all 80 packages still required to become Published and Bookable |
| J.14 | Multi-item cart | BLOCKED | No | Yes — later design | Phase 0.5 adds no line-item model; if cart is later chosen it will be a separate design |
| J.15 | Production database backend and SQLite version | BLOCKED | Yes, for production migration and production compatibility claim; No for local plan/code work | Cannot be deferred before production migration | Production engine and version were not verified; migration execution and backend claims need it |
| J.16 | Excursion classification | RESOLVED (Rev 4) | No | n/a | `Activity.product_kind` is sufficient |
| J.17 | Service fee per currency | BLOCKED | No | Yes — to Phase 2/3 pricing; must resolve before any non-BDT product goes on sale | Contract guard is normative (`SERVICE_FEE_CURRENCY`, `ServiceFeeNotConfigured`); no Phase 0.5 pricing code |

Architecture rulings also needed (not owner commercial decisions):
- **A-1 (from G-3):** reconciliation of factory promotion step 8 with the frozen target-then-hold lock order. Needed before Phase 2/3 services.
- **A-2 (from G-4):** `GuideAvailability.get_or_create` default availability semantics. Needed before Phase 2/3 guide services.

Neither A-1 nor A-2 blocks Phase 0.5 schema migrations.

---

## 11. Risks and mitigations

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Production DB engine/version unknown (J.15) | High | Migration failure or unsupported constraints | Confirm engine and version before any production migration; require MySQL 8.0.16+ if MySQL |
| R2 | MySQL DDL is not transactional | Medium | Partial migration state | Backup first; apply with dry-run on disposable DB; manual DDL recovery plan |
| R3 | Rollback after new data exists | Medium | Data loss or constraint failure | Restrict reverse migrations to before new-type data; manual cleanup needs owner approval |
| R4 | Trigger bypass on SQLite | Known | Raw SQL bypasses invariant | Python model/queryset guards; document SQLite limitation; verify triggers on MySQL |
| R5 | `CapacityReservation` direct writes bypass guards | Medium | Mismatched booking/hold | Service-only write boundary; model save/clean; queryset guards; MySQL triggers; admin read-only |
| R6 | G-3 lock-order conflict | High if unruled | Deadlocks between booking creation and expiry or another factory | Resolve A-1 before Phase 2/3; concurrency tests on MySQL |
| R7 | G-4 guide availability default | Medium | Unavailable guide date silently created as available | Resolve A-2 before Phase 2/3; tests for missing row and unavailable row |
| R8 | `consume_hold` regression on room-only holds | Medium | Existing confirmation/expiry breaks | Extend existence check carefully; run existing inventory and booking tests |
| R9 | Existing code assumes non-package is hotel | High at Phase 2/3 | Wrong voucher, cancellation policy, API filter for new types | Fix listed files before Phase 2/3 creates new-type bookings |
| R10 | MariaDB claim | High | Untested backend | Mark unverified; do not claim support; test only on real MariaDB 10.6+ with matching collation |
| R11 | Git baseline mismatch (G-1) | Known | Implementation against unintended tree | Owner confirms intended commit before Phase 0.5 implementation |
| R12 | New `Booking` constraint rejects a legacy row | Low | Migration failure | Pre-migration audit query; verify condition is a superset for PACKAGE/HOTEL |
| R13 | Non-BDT product pricing with BDT service fee (J.17) | High at Phase 2/3 | Wrong fee | Currency guard + `ServiceFeeNotConfigured`; no conversion; owner supplies fee per currency |
| R14 | `ProductType` / `ReservationSource` max_length too short | Verified none | — | No action; lengths fit (max 10) |
| R15 | Sample packages mistaken as bookable after schema work | Medium | Commercial/data integrity | Phase 0.5 changes no package data; readiness and `is_sample` rules unchanged; all 80 packages still must pass verified readiness |

---

## 12. Implementation sequence

All steps require explicit owner approval first. No step starts in this task.

1. Owner confirms baseline commit (G-1), approves Phase 0.5, and provides J.15 before any production migration.
2. Pre-implementation: run read-only audit of target database state and row counts; confirm migrations applied to date.
3. Implement model code (no migrations generated yet in this plan):
   a. `apps/core/enums.py` choices.
   b. `apps/experiences/models.py` fields and two new models.
   c. `apps/transport/models.py` field and new model.
   d. `apps/pricing/models.py` FKs and check constraint.
   e. `apps/inventory/models.py` `CapacityReservation` + queryset/manager + save/clean guards.
   f. `apps/bookings/models.py` Booking fields/properties/clean/constraints; PriceSnapshot FKs.
   g. `apps/bookings/transitions.py` completion guard.
   h. `apps/inventory/services.py` extend release/consume/expire and add `release_booking_capacity`.
   i. `apps/bookings/services.py` `cancel_booking` call.
4. Generate the six migration files in the fixed order; inspect each generated file for exact dependency and operation match; hand-edit only trigger migration (`RunPython`, `atomic=False`).
5. Write Phase 0.5 tests (§9.1).
6. Run local checks: `manage.py check`, `makemigrations --check --dry-run`, focused and regression SQLite tests.
7. On a disposable MySQL 8.0.16+ DB: forward, reverse before new data, trigger tests, concurrency tests.
8. Confirm no sample package data, no booking, no payment, no import/publish was created or changed.
9. Stop. Phase 2/3 work starts only after A-1, A-2 and the listed J decisions needed for those phases are resolved.

---

## 13. Rollback strategy

### 13.1 Before any new-product data exists

- SQLite: `manage.py migrate <app> <previous>` reverses cleanly because `can_rollback_ddl=True`.
- MySQL: reverse order is:
  1. `bookings 0004` (reverse `0005`)
  2. `inventory 0003` (reverse `0004` triggers first, then `0003`)
  3. `pricing 0001`
  4. `transport 0001`
  5. `experiences 0001`
- Exact reverse order from the Addendum: `bookings.0005`, `inventory.0004_capacity_reservation_triggers`, `inventory.0003_capacity_reservation`, `pricing.0002`, `transport.0002`, `experiences.0002`. (Dependency target for `inventory.0004` is `inventory.0003`, so trigger removal must run before or with reversing `0003`.)
- After reverse: no new constraints, fields, tables or triggers remain; old `ck_booking_version_consistency` is restored.

### 13.2 After any new-product data exists — BLOCKED

Rollback is unsafe once any of these exists:
- a `Booking` with `product_type` in ACTIVITY, EXPERIENCE, TRANSFER, GUIDE, EXCURSION;
- a `PriceSnapshot` with a new product FK;
- a `CapacityReservation` row;
- an `ActivityAvailabilitySlot`, `ExperienceSession` or `TransportCapacitySlot` row;
- a `PriceBookRule` targeting a new product (reversing makes it global and changes pricing).

In that case:
- Reversing `bookings.0005` fails because the restored `ck_booking_version_consistency` rejects new-product rows.
- Reversing `experiences.0002` or `transport.0002` fails while capacity rows reference their tables; reverse inventory first.
- Manual cleanup means archiving or deleting those rows, which is destructive and requires explicit owner approval plus a verified backup.
- MySQL partial DDL failure needs manual DDL inspection and repair; SQLite DDL can roll back within the migration transaction.

No rollback was executed in this task.

---

## 14. Final PASS / BLOCKED verdict

| Item | Verdict |
|---|---|
| This Phase 0.5 implementation preparation report | **PASS** — complete, based on read-only inspection |
| Frozen architecture compliance of the planned change set | **PASS** — matches Revision 4 as amended by the Final Technical Review Addendum |
| Phase 0.5 implementation start | **BLOCKED** — explicit owner approval is required before any source, migration or database change |
| Production migration | **BLOCKED** — J.15 (production database engine and version) is not verified |
| Phase 2/3 service implementation | **BLOCKED** on architecture rulings A-1 (G-3) and A-2 (G-4), plus J items noted in §10 |
| Phase 1B and 80 sample packages | **BLOCKED** on verified business data (J.13 and owner package data); requirement unchanged: all 80 must ultimately become genuine, complete, Published and Bookable |

**Confirmed:** no source code, model, enum, service, template, existing migration or new migration file was changed or created. No migration was executed. No database or production database was accessed or modified. No `.env` was read, created or modified. No package was imported, published or activated. No booking or payment was created. No settings or credentials were changed. No dependency was installed or upgraded. No commit, push or deployment was done. No existing report, backup, QA artifact or untracked file was deleted or overwritten. Only this report was created at `docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md`.

**STOP:** waiting for explicit owner approval before Phase 0.5 implementation.
