# Atlas Travel — Master Booking Architecture & Implementation Contract (READ-ONLY)

**Baseline:** `main` @ `ac3e04331ff4fa3df83c1e02b94bdd34751ada30`  
**Scope:** B2C Tour & DMC platform. Five product categories: Tour Packages, Holiday Packages, Activities, Experiences, Destination-based Services.  
**Change control:** READ-ONLY. No source code, database, migration, import, publish, booking, commit, push or deployment.  
**Style:** Modular monolith (Django). Reuse existing engines; no duplicate booking, pricing, payment or inventory engines.

---

## A. Final Architecture Diagram

```mermaid
graph TB
    subgraph Discovery
        DEST[Destinations]
        PKG[Packages]
        HOT[Hotels]
        ACT[Activities]
        EXP[Experiences]
        SVC[Destination Services]
    end
    subgraph Shared Commerce
        BOOK[Booking Aggregate<br/>product_type]
        TRAV[BookingTraveler]
        ROOM[BookingRoom]
        SNAP[PriceSnapshot]
        PAY[Payment / Refund]
        INV[Inventory Holds / Reservations]
        QUOTE[QuoteRequest / Quote]
        CANCEL[CancellationRequest]
    end
    subgraph Infra
        AUTH[Accounts / Auth]
        PRICE[Pricing / FX / PriceBook / Coupon]
        NOTIF[Notifications / Outbox]
        AUDIT[Audit / Idempotency]
        ADMIN[Admin]
    end

    DEST --> PKG
    DEST --> ACT
    DEST --> EXP
    DEST --> SVC
    PKG --> BOOK
    HOT --> BOOK
    ACT --> BOOK
    EXP --> BOOK
    SVC --> BOOK
    BOOK --> TRAV
    BOOK --> ROOM
    BOOK --> SNAP
    BOOK --> PAY
    BOOK --> INV
    BOOK --> CANCEL
    QUOTE --> BOOK
    PRICE --> PKG
    PRICE --> HOT
    PRICE --> ACT
    PRICE --> EXP
    PRICE --> SVC
    NOTIF --> BOOK
    AUDIT --> BOOK
    ADMIN --> BOOK
```

**Key rule:** One `Booking` aggregate. Product differences are handled by `product_type`, product-specific nullable foreign keys, and product-specific state guards. No second booking system.

---

## B. Shared Booking Architecture Contract

### B.1 One Booking aggregate can support all product types — with conditions

Evidence:
- `apps/bookings/models.py` `Booking` already carries `product_type` (PACKAGE/HOTEL), `booking_type`, `status`, `payment_status`, contact/party dates, money fields, coupon, idempotency.
- `apps/bookings/services.py` has separate factories `create_package_booking` and `create_hotel_booking` that share `_insert_booking`, `_attach_travelers`, `_apply_coupon`, holds, reservations, PriceSnapshot, audit, outbox.
- `apps/bookings/transitions.py` enforces product-specific states via `product_allows` and `validate_transition`.
- `apps/bookings/models.py` constraints: `ck_booking_version_consistency` allows PACKAGE (custom or not) and HOTEL only.

Conclusion: extending `ProductType` alone is NOT sufficient. Required changes:
1. Extend `ProductType` enum with `ACTIVITY`, `EXPERIENCE`, `TRANSFER`, `GUIDE`, `EXCURSION` (or a grouped `SERVICE`).
2. Add nullable product-specific foreign keys on `Booking` (activity, experience session, service, guide, vehicle) or a generic `product_ref` UUID + `product_type`.
3. Update `ck_booking_version_consistency` constraint to allow new product types.
4. Add product-specific state guards in `transitions.py` (which statuses apply to which products).
5. Add product-specific `clean()` validation.
6. Add product-specific booking factories reusing shared helpers.
7. Extend `PriceSnapshot` with nullable FKs for new products.
8. Extend finance voucher logic (`finance/services.py`) for product names/dates.
9. Extend admin/API/serializer/serializer fields for new product types.

### B.2 Shared commerce reuse (safe)

| Shared asset | Reuse | Notes |
|---|---|---|
| `Booking` aggregate | Yes | Extend product_type + FKs + constraints |
| `BookingTraveler` | Yes | No change |
| `BookingRoom` | Package/hotel only | New line-item models for activity/experience/service participants |
| `PriceSnapshot` (immutable) | Yes | Add nullable product FKs; keep immutability |
| `Payment`, `PaymentAllocation` | Yes | No change |
| `Refund` | Yes | No change |
| `CancellationRequest` | Yes | Penalty rules become product-specific |
| `InventoryHold` | Yes | New capacity models need hold integration |
| `Idempotency` (form token + API record) | Yes | No change |
| `OutboxEvent` notifications | Yes | No change |
| `AuditEvent` / `record_audit` | Yes | No change |
| `Customer My Trips` | Yes | Display product type |

### B.3 Required changes to constraints and immutable records

- `ck_booking_version_consistency`: add branches for new product types.
- `ck_booking_hotel_states` / `ck_booking_package_states`: add product-specific state constraints for new types (or keep generic).
- `PriceSnapshot.save()` immutability: no change; new FKs nullable.
- MySQL triggers for package version immutability: no change; new product tables may need their own triggers if immutable.
- `Booking.quote` OneToOne: no change.

### B.4 Product-specific state matrix (proposed)

| Status | PACKAGE | HOTEL | ACTIVITY | EXPERIENCE | TRANSFER/GUIDE/EXCURSION |
|---|---|---|---|---|---|
| DRAFT | yes | yes | yes | yes | yes |
| PENDING_PAYMENT | yes | yes | yes | yes | yes |
| PAYMENT_RECEIVED_UNFULFILLED | yes | yes | yes | yes | yes |
| CONFIRMED | yes | yes | yes | yes | yes |
| IN_PROGRESS | yes | no | optional | optional | optional |
| CHECKED_IN/OUT/NO_SHOW | no | yes | no | no | no |
| COMPLETED | yes | yes | yes | yes | yes |
| CANCELLED/EXPIRED/REFUNDED | yes | yes | yes | yes | yes |

Decision needed: whether activities/experiences/services use IN_PROGRESS or go straight to COMPLETED after service date.

---

## C. Product-specific Architecture Matrix

| Category | Models (existing) | Models (missing) | Services (existing) | Services (missing) | APIs (existing) | Templates (existing) | Admin (existing) |
|---|---|---|---|---|---|---|---|
| Tour Packages | Package, PackageVersion, components, departure, cost, pricing | None core | price_party, capacity, itinerary, create_package_booking | None | list/detail/avail/price | list/detail/book | Full |
| Holiday Packages | Same as Tour | PackageType or category | Same | Holiday-specific pricing/rules | Same | Same | Same |
| Activities | Activity (price_per_person, min/max pax) | Availability slot, booking line | None booking | create_activity_booking, slot capacity | None | activity_detail only | Activity admin (master) |
| Experiences | Guide, GuideAvailability, Activity, Restaurant | Session, booking line | None booking | create_experience_booking, session scheduling | None | activity_detail only | Guide/Activity/Restaurant admin |
| Destination Services | TransportService, Route, Vehicle, Attraction, Supplier | Service booking line, capacity | None booking | create_service_booking, capacity check | None | None | Transport/attraction admin |

---

## D. Database/Model Change Proposal

### D.1 Core enum changes (`apps/core/enums.py`)
- `ProductType`: add `ACTIVITY`, `EXPERIENCE`, `TRANSFER`, `GUIDE`, `EXCURSION` (or `SERVICE`).
- `ReservationSource`: add `ACTIVITY`, `EXPERIENCE`, `SERVICE`.

### D.2 Booking model (`apps/bookings/models.py`)
- Add nullable FKs: `activity`, `experience_session`, `service` (or generic `product_uuid` + `product_type`). Prefer explicit FKs for referential integrity, matching existing `hotel`, `package_version`, `departure`.
- Update `ck_booking_version_consistency` to allow new product types with their required FKs.
- Add product-specific state constraints or generalize.
- Add `is_activity`, `is_experience`, `is_service` properties.

### D.3 New models needed
- `ActivityAvailabilitySlot` (activity, date, start_time, end_time, capacity, booked_count, is_active).
- `ExperienceSession` (experience/activity, date, start_time, end_time, capacity, guide FK, is_private, price_override).
- `DestinationService` (type, supplier, route/vehicle/guide, capacity, price, currency, is_active) — or reuse TransportService/Attraction with a unified service layer. Decision needed.
- `ServiceAvailability` (service, date, capacity, booked_count).
- Booking line items: `BookingActivity`, `BookingExperience`, `BookingService` (mirroring `BookingRoom`) with quantity, date, time, unit price, line total, rate snapshot.

### D.4 PriceSnapshot
- Add nullable FKs: `activity`, `experience_session`, `service`.
- Keep immutability.

### D.5 Pricing
- `PriceBookRule.package_version` is package-specific. For non-package products, either:
  - Add nullable FKs `activity`, `experience`, `service` to `PriceBookRule`, OR
  - Create a generic `PricingTarget` (content-type + object) FK, OR
  - Keep direct price fields on product models (Activity.price_per_person) and apply PriceBook adjustments by product_type filter.
- Recommendation: add nullable FKs for each product type to `PriceBookRule` (consistent with existing package_version pattern) plus a `product_type` discriminator. Avoid generic content types for clarity.

### D.6 Inventory
- Reuse `InventoryHold` concept but capacity is not room-based. Add:
  - `SlotHold` or generic `CapacityHold` (product_type, slot_id, quantity, expires_at, status).
  - Or extend `InventoryHold` with nullable slot FKs.
- Recommendation: create a generic `CapacityHold` model in inventory app to avoid overloading room-specific holds.

### D.7 Migrations & triggers
- New migrations for new models and constraint changes.
- MySQL trigger parity: if new financial/immutable tables are added, add triggers matching `packages.0005`.
- Backward compatible: all new FKs nullable; existing rows unaffected.

---

## E. API and Service Contract

### E.1 Service contract (factories)
- `create_activity_booking(*, customer, activity, slot, participants, adults, children, ...)`
- `create_experience_booking(*, customer, session, participants, ...)`
- `create_service_booking(*, customer, service, date, quantity, ...)`
- Each reuses: `_insert_booking`, `_attach_travelers`, `_apply_coupon`, holds, reservations, PriceSnapshot, audit, outbox, idempotency.

### E.2 Pricing service contract
- `price_activity(activity, *, participants, adults, children, travel_date, segment, agency)` → dict with currency, unit_price, subtotal, tax, fee, total, price_book_id/name/rule_kind.
- `price_experience(session, ...)` similar.
- `price_service(service, *, quantity, travel_date, ...)` similar.
- Reuse `resolve_price` from `apps/pricing/services.py` for PriceBook adjustments.
- Direct price fields (Activity.price_per_person) serve as base_unit.

### E.3 Availability service contract
- `activity_slot_availability(activity, date_range)` → list of slots with remaining capacity.
- `experience_session_availability(experience, date_range)`.
- `service_availability(service, date_range)`.
- Reuse hold consumption pattern from inventory.

### E.4 API endpoints (proposed, under `/api/v1/`)
- Activities: `GET /activities/`, `GET /activities/<slug>/`, `GET /activities/<slug>/availability/`, `GET /activities/<slug>/price/`, `POST /activity-bookings/`.
- Experiences: `GET /experiences/`, `GET /experiences/<slug>/`, availability, price, booking.
- Services: `GET /services/` (or `/transfers/`, `/excursions/`), detail, availability, price, booking.
- Reuse existing booking endpoints: `GET /me/bookings/`, `GET /bookings/<ref>/`, pay, cancel, transitions.

### E.5 Existing API contracts must remain
- Package API: list/detail/availability/price/reviews.
- Hotel API: list/detail/availability/price/calendar.
- Booking API: list/detail/status/cancel/transitions.
- Quote API: request create/detail/messages/accept/decline.

---

## F. Admin and Customer UI Contract

### F.1 Admin
- Add ModelAdmin for new models: ActivityAvailabilitySlot, ExperienceSession, DestinationService, ServiceAvailability, CapacityHold, booking line items.
- Reuse existing booking admin (extend product_type display, product-specific inlines).
- Sample flag pattern from packages can be reused for new products if needed.
- Permissions: reuse `bookings.operate_stay` pattern; add product-specific permissions if needed.

### F.2 Customer templates
- Activity list/detail/booking (currently only activity_detail).
- Experience list/detail/booking.
- Service list/detail/booking.
- Destination page showing all product types.
- My Trips: display product type and product name.
- Checkout: reuse existing booking/payment flow.

### F.3 i18n
- Add Bengali strings for new UI; compile .mo.
- Reuse `localized()` helper.

---

## G. Test Strategy

### G.1 Unit tests
- Model constraints for new product types.
- Pricing functions for activity/experience/service.
- Availability slot capacity.
- State transitions per product type.

### G.2 Service tests
- Booking creation for each product type (success, idempotency, inventory conflict).
- Cancellation and refund.
- Coupon application.

### G.3 API tests
- List/detail/availability/price/booking endpoints.
- Auth/permission.
- Idempotency.

### G.4 Integration tests
- Full booking flow: discover → price → book → pay → confirm → cancel → refund.
- Concurrency: double submit, slot overbooking.

### G.5 Regression tests
- Existing package and hotel booking tests must still pass.
- Existing API contract tests must still pass.
- MySQL trigger tests if new immutable tables.

### G.6 Browser tests (optional)
- Smoke test new booking flows.

---

## H. Migration and Backward Compatibility Plan

### H.1 Backward compatibility
- All new FKs nullable; existing Booking rows remain valid.
- Existing product_type values (PACKAGE, HOTEL) unchanged.
- Existing migrations remain; new migrations append.
- Existing API responses unchanged (additive only).
- Existing permissions unchanged (additive).
- Existing translations unchanged (additive).

### H.2 Migration order
1. Enum changes (code only, no DB).
2. Add new models (tables).
3. Add Booking FKs + constraint updates.
4. Add PriceSnapshot FKs.
5. Add PriceBookRule FKs.
6. Add inventory capacity holds.
7. MySQL triggers for new immutable tables (if any).

### H.3 MySQL/MariaDB compatibility
- Use standard Django migrations; avoid SQLite-only features.
- Test on MySQL if triggers added.
- Keep check constraints (Django 4+ supports).

### H.4 Rollback
- Each migration reversible where possible.
- New tables can be dropped; nullable FKs can be removed.
- No data migration required (additive).

---

## I. Dependency-based Implementation Roadmap

### Phase 0 — Architecture foundations (already present)
Shared auth, booking aggregate, payments, notifications, inventory, pricing, quotes, suppliers, destinations.

### Phase 1 — Package booking readiness (highest priority)
1. Hotel components, departures, cost sheets, pricing, publish for 80 samples.
2. Readiness gate before publish.
3. Verify booking flow end-to-end.

### Phase 2 — Activities and Experiences as bookable products
Dependencies: Phase 0, Phase 1 (for pricing/booking patterns).  
Parallelizable: Activity slot model + Experience session model can be built in parallel.
1. Add availability slot/session models.
2. Add booking FKs + constraints (shared with Phase 3).
3. Add booking factories reusing shared helpers.
4. Add pricing services.
5. Add APIs + templates + admin.
6. Add tests.

### Phase 3 — Destination-based Services
Dependencies: Phase 0, Phase 2 (booking FKs/constraints shared).  
Parallelizable: Service model + availability can be built in parallel with Phase 2 testing.
1. Define service types (transfer, guide, excursion, vehicle).
2. Add service availability.
3. Add booking flow.
4. Add APIs/templates/admin.
5. Add tests.

### Phase 4 — Holiday Packages differentiation
Dependencies: Phase 1.
1. Decide PackageType or category (business decision).
2. Add on-request/custom pricing (already via quotes).
3. Family/couple rules.

### Phase 5 — Unified discovery and customer experience
Dependencies: Phases 1-3.
1. Extend unified search to all product types (already partial).
2. Destination page showing all products.
3. Comparison/filtering.
4. Customer dashboard product-type display.

### Phase 6 — Payment, notifications and launch hardening
Dependencies: All.
1. Live payment gateway integration.
2. Notification config & monitoring.
3. Performance & security audit.
4. Production readiness.

### Dependency graph
```
Phase 0 → Phase 1 → Phase 2 → Phase 3 → Phase 5 → Phase 6
                      ↘ Phase 4 ↗
```
Phase 2 and Phase 3 share Booking FK/constraint changes; do them together. Phase 4 can run in parallel with Phase 2/3. Phase 5 needs all product types. Phase 6 is final.

---

## J. Risks and Unresolved Business Decisions

### Risks
| Risk | Impact | Mitigation |
|---|---|---|
| Extending Booking aggregate complexity | High | Keep product-specific FKs nullable; use product_type guards |
| Pricing inconsistency across products | Medium | Reuse resolve_price; direct base prices on products |
| Inventory overbooking for new products | Medium | Capacity holds with expiry; slot constraints |
| MySQL trigger maintenance | Medium | Add triggers for new immutable tables; test on MySQL |
| i18n gaps | Medium | Add Bengali strings; compile .mo |
| Live payment security | High | Keep sandbox until gateway verified; HMAC webhooks |
| Backward compat of constraints | Medium | Additive migrations; nullable FKs |
| Admin complexity | Low | Reuse existing admin patterns |
| Business data missing | High | Do not invent data; require owner input |

### Unresolved business decisions
1. Should Holiday Packages be a separate model or a PackageType/category?
2. Should destination services be unified (TransportService + Attraction + Guide) or separate product models?
3. Should activities/experiences use IN_PROGRESS status or go directly to COMPLETED?
4. What is the cancellation/penalty policy per product type?
5. Are guides bookable standalone or only as part of packages/experiences?
6. What is the live payment gateway provider and credentials?
7. What is the notification provider (email/WhatsApp/SMS) configuration?
8. Should DMC/Operator be a separate entity or reuse Supplier?

---

## Verification Evidence (read-only)

- `manage.py check`: 0 issues (from prior audit).
- `makemigrations --check`: no changes (prior audit).
- Tests: sample catalogue/API 51 passed; bookings/payments/pricing/API 133+ passed (prior audit).
- Production HTTP: `/api/v1/packages/` total 80, all `is_sample=true`, `from_price=null`; detail shows itinerary days but 0 hotels/activities/departures; availability/price 404; `/en/packages/` 200.
- Code inspection: Booking aggregate, transitions, services, models, enums, inventory, pricing, quotes, finance, unified search, admin.
- Production DB: not accessible; only HTTP/code evidence.

**Recommendation:** Reuse the existing Django modular monolith and single `Booking` aggregate. Extend `product_type` and add nullable product FKs + constraints. Reuse shared services (pricing, holds, payments, notifications, quotes, audit, idempotency). Do not create duplicate engines. Complete Phase 1 (packages) first, then Phase 2 (activities/experiences), then Phase 3 (destination services).
