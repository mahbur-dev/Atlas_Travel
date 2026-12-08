# Testing Strategy

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** QA-001
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning
**Version:** 1.1
**Last updated:** 2026-11-27
**Revision:** 1.1 — adds BD-01 hotel inventory/pricing tests and BD-02 costing tests
**Related:** `BOOKING_WORKFLOW.md` §15, `PACKAGE_ENGINE.md` §7, `SECURITY.md` §16, `ROLES_PERMISSIONS.md` §11

---

## 1. Objectives

1. **Protect money.** Pricing, payment and ledger logic is tested harder than anything else.
2. **Protect history.** A published package or a past booking must never change unexpectedly.
3. **Protect tenants.** No agency or customer can read another's data.
4. **Catch regressions early.** Fast unit tests on every commit; slower integration tests on
   every push.
5. **Stay honest.** A test that cannot fail is worse than no test.

---

## 2. Test pyramid and targets

| Level | Share | Runtime budget | Runs on |
|---|---|---|---|
| Unit (models, services, engine, policies) | ~65% | < 90 s | every commit |
| Integration (DB, HTTP, Celery eager, webhooks) | ~28% | < 6 min | every push |
| End-to-end / smoke (critical user journeys) | ~7% | < 10 min | pre-merge, nightly |

### Coverage gates

| Area | Minimum |
|---|---|
| `pricing` | 95% |
| `bookings` | 95% |
| `payments` | 95% |
| `availability` | 95% |
| `quotes` | 90% |
| `partners` | 90% |
| Everything else | 80% |
| Overall | 85% |

Coverage is a floor, not a goal. A 96% figure with untested branches in the cancellation
calculator is a failing build in spirit; reviewers check behaviour, not just the number.

---

## 3. Tooling

| Purpose | Tool |
|---|---|
| Test runner | `pytest` + `pytest-django` |
| Factories | `factory_boy` |
| Time control | `freezegun` |
| Property-based tests | `hypothesis` |
| Coverage | `coverage.py` with branch coverage |
| Lint | `ruff` |
| Types | `mypy` (on `services/`, `pricing/`, `bookings/`, `payments/`) |
| Template checks | `djlint` |
| Dependency audit | `pip-audit` |
| Accessibility | `axe` via Playwright on key templates |
| Performance | `pytest-django-querycount` (query budgets) |
| Browser smoke | Playwright (critical journeys only) |

---

## 4. Test data strategy

| Rule | Detail |
|---|---|
| No SQLite | Tests run against MySQL 8.0 (the same engine, collation and isolation level as production) |
| Factories, not fixtures | `factory_boy` factories with explicit, minimal defaults; no giant JSON dumps |
| No production data | Never copied, never anonymized into tests |
| No demo bookings in migrations | Reference data only (currencies, countries, meal plans, roles, amenities) |
| Deterministic | Fixed `freezegun` time in time-sensitive tests; no reliance on "now" |
| Isolated | Each test gets a transaction rolled back; no ordering dependencies |

Factory examples required in Phase 01: `CountryFactory`, `DestinationFactory`,
`HotelFactory`, `RoomTypeFactory`, `ActivityFactory`, `PackageFactory` (with a published
version), `PriceBookFactory`, `AvailabilityFactory`, `BookingFactory` (each status),
`PaymentFactory` (each status), `AgencyFactory`, `QuoteFactory`.

---

## 5. Unit testing focus

### 5.1 Pricing engine

| # | Test |
|---|---|
| PR-01 | The reference case in `PACKAGE_ENGINE.md` §7 returns exactly `200420.00` |
| PR-02 | Season resolution: overlapping seasons pick the higher priority |
| PR-03 | Tie on priority resolves by specificity, then by `start_date` |
| PR-04 | `PROMO` beats `SEASONAL` beats `BASE` |
| PR-05 | Occupancy-specific rule beats a wildcard rule |
| PR-06 | No adult rule raises `PriceUnavailable` (never zero) |
| PR-07 | Child age bands map to the correct pax type and rule |
| PR-08 | Add-on basis: `PER_PERSON`, `PER_BOOKING`, `PER_NIGHT`, `PER_UNIT` |
| PR-09 | Add-on `applies_to_pax_type` excludes non-matching travellers |
| PR-10 | Coupon: percent with cap; fixed; min spend; expiry; per-user limit |
| PR-11 | Coupon below min spend is rejected with the right code |
| PR-12 | Tax exclusive adds; tax inclusive extracts and leaves the total unchanged |
| PR-13 | Multiple tax rules do not cascade |
| PR-14 | Rounding: line-level `ROUND_HALF_UP`, totals are sums (parametrized edge values) |
| PR-15 | FX conversion applied once at the total; rate and date recorded |
| PR-16 | B2B reseller net rate and agent commission both resolve correctly |
| PR-17 | Net rate below cost is rejected unless the agency allows it |
| PR-18 | `input_hash` is stable across runs and changes when any input changes |

### 5.2 Property-based tests (`hypothesis`)

| # | Property |
|---|---|
| PB-01 | For any valid input set, `subtotal == Σ package_lines + Σ addon_lines` |
| PB-02 | `grand_total == taxable_base + tax + service_fee` (exclusive tax) |
| PB-03 | `0 ≤ discount ≤ subtotal` |
| PB-04 | Shuffling price-rule insertion order never changes the result |
| PB-05 | Doubling pax doubles the per-person lines exactly |
| PB-06 | No monetary value is ever negative |
| PB-07 | Sum of rounded lines equals the stored total (no rounding drift) |

### 5.3 Other units

- Cancellation penalty across every tier boundary (parametrized on days-before-departure).
- Quote validity and supersession logic.
- Booking transition matrix: every allowed pair passes, every forbidden pair raises.
- Permission matrix generated from the role registry (`ROLES_PERMISSIONS.md` §11 P-01).
- Slug and business-number generation uniqueness under repetition.

---

### 5.4 Costing, override and margin (BD-02)

Required by the approved decision. Coverage gate for `pricing.services.costing` is **95%**, the
same as the pricing engine.

| # | Test |
|---|---|
| CS-01 | Automatic component cost aggregation: components sum to `calculated_cost_total` |
| CS-02 | Manual component override replaces only that component and updates `component_override_delta` |
| CS-03 | Manual total cost override replaces the computed total entirely, and is reversible |
| CS-04 | Markup: `PERCENT` and `AMOUNT` produce the expected selling price; `NONE` leaves cost |
| CS-05 | Currency conversion: cost currency → selling currency uses the frozen rate, applied once |
| CS-06 | Seasonal pricing: a cost component linked to a seasonal rate uses the season in force |
| CS-07 | B2B pricing: net rate honours `b2b_floor_amount`; below-floor is rejected without `allow_below_cost` |
| CS-08 | Negative margin: publish is blocked, the error names the shortfall, override requires the permission **and** a reason |
| CS-09 | Published version immutability: editing a cost or price on a `PUBLISHED` version raises `PublishedVersionImmutable` through service, model and admin paths |
| CS-10 | Historical booking price preservation: re-costing and re-publishing leaves an existing `PriceSnapshot` (price, cost, margin) byte-identical |
| CS-11 | Concurrent pricing updates: two simultaneous recalculation/override attempts on one draft serialise, and the later one sees the earlier revision |
| CS-12 | Every override writes exactly one `PricingOverrideLog` row with previous value, new value, actor, timestamp and reason |
| CS-13 | An override with a reason shorter than 10 characters is rejected (`OVERRIDE_REASON_REQUIRED`) |
| CS-14 | Cost and margin keys are absent from every customer, public and agency serialiser (contract test) |
| CS-15 | `PriceRule` derivation reconciles with `b2c_selling_price`; a mismatch blocks publication |

### 5.5 Hotel pricing and inventory (BD-01)

| # | Test |
|---|---|
| HT-01 | Hotel reference case in `PACKAGE_ENGINE.md` §7.2 returns `37,670.00` exactly |
| HT-02 | A four-night stay spanning two seasons prices each night from its own rate |
| HT-03 | Rate resolution is deterministic under shuffled insertion order (priority → narrower window → newer id) |
| HT-04 | `closed_to_arrival` / `closed_to_departure` reject the correct edge nights only |
| HT-05 | `min_nights`, `max_nights` and `min_stay_through` are evaluated against the stay, not a single night |
| HT-06 | Occupancy over `max_occupancy` raises `OCCUPANCY_EXCEEDED` rather than adding a hidden charge |
| HT-07 | Extra beds: allowed count, per-night charge, and rejection beyond `max_extra_beds` |
| HT-08 | Child policy variants: free under age, percent of adult, flat per night |
| HT-09 | No rate for one night raises `RATE_UNAVAILABLE` for the whole stay (never a partial price) |
| HT-10 | Meal plan selection changes the nightly rate, not an add-on line |
| HT-11 | Cancellation with a `NIGHTS` penalty charges the actual nights in the stay |
| HT-12 | Hotel `input_hash` is stable, and changes on any date, room, meal plan or pax change |
| HT-13 | Availability search excludes a room type that is unsellable on any one night |
| HT-14 | `total_rooms − blocked − held − sold` never goes negative under randomized block/release/reserve sequences |

### 5.6 Hotel inventory concurrency (BD-01)

These are the tests that justify the per-night ledger design; they are merge gates.

| # | Test |
|---|---|
| HC-01 | 20 parallel bookings for the last room on the same nights → exactly 1 succeeds, 19 get `ROOM_SOLD_OUT` |
| HC-02 | Two bookings with overlapping but non-identical ranges → correct one wins, never both |
| HC-03 | A package booking and a standalone booking competing for the last room → one wins, capacity shared |
| HC-04 | Lock acquisition is always ascending by `stay_date`; a deliberate reverse-order caller is rejected in review |
| HC-05 | Allotment release racing with a package booking never releases a consumed room |
| HC-06 | Expiry sweep and payment confirmation racing → exactly one terminal outcome per reservation |
| HC-07 | Reconciliation detects a seeded counter drift and does not repair it without the audited action |
| HC-08 | `CHECK (held + sold + blocked <= total)` fires when application logic is bypassed (direct SQL) |

## 6. Integration testing focus

### 6.1 Flows

| # | Test |
|---|---|
| IT-01 | Full instant booking: quote → create → pay → webhook → confirm → invoice |
| IT-02 | Manual payment: proof upload → finance verify → confirm |
| IT-03 | Quote flow: request → revision → send → accept → convert → confirm |
| IT-04 | Cancellation with policy → refund → credit note |
| IT-05 | Expiry sweep releases capacity and expires the booking |
| IT-06 | Package re-published after booking: booking still renders from its snapshot |
| IT-07 | Agency booking uses net pricing and posts to the agency ledger |
| IT-08 | Standalone hotel booking: search → availability → price → create → pay → confirm → voucher |
| IT-09 | Hotel quote request: request → offer → accept → convert to hotel booking → confirm |
| IT-10 | Agency creates a hotel booking for its customer; another agency cannot see it |
| IT-11 | Package booking consumes its departure's allotment, then general inventory |
| IT-12 | Hotel cancellation produces a `NIGHTS` penalty, refund and credit note |
| IT-13 | Guest checks in and out: `CONFIRMED → CHECKED_IN → CHECKED_OUT → COMPLETED` |
| IT-14 | Publish a package with an approved cost sheet, then sell it and verify snapshot cost/margin |
| IT-08 | Webhook duplicate delivery is a no-op |
| IT-09 | Outbox relay sends exactly one notification per event |

### 6.2 Negative and security tests

| # | Test |
|---|---|
| NG-01 | A `PENDING` payment cannot confirm a booking, via any code path |
| NG-02 | A webhook with an invalid signature is rejected and logged |
| NG-03 | A webhook with a mismatched amount is rejected |
| NG-04 | Agency A gets 404 on agency B's booking, quote, ledger and documents |
| NG-05 | A customer gets 404 on another customer's booking and invoice |
| NG-06 | `AGENCY_AGENT` cannot see the ledger or accept a quote |
| NG-07 | Refund requester cannot approve their own refund |
| NG-08 | Uploading an executable with an image extension is rejected |
| NG-09 | A private document URL without a signature is rejected |
| NG-10 | A booking created with a stale `input_hash` is rejected |

---

## 7. Concurrency and consistency tests

| # | Test | Method |
|---|---|---|
| CC-01 | 20 parallel reservations on capacity 10 → exactly 10 succeed | Threads with separate DB connections |
| CC-02 | Parallel confirm + cancel → exactly one terminal state, ledger consistent | Threads |
| CC-03 | Parallel webhook + manual verify → single verification | Threads |
| CC-04 | Hold expiry during checkout → booking expires, capacity released | `freezegun` + task call |
| CC-05 | Ledger balance invariant after a randomized sequence of payments and refunds | Property test |
| CC-06 | Agency `outstanding_balance` equals the sum of its ledger entries | Consistency task test |
| CC-07 | Availability counters match confirmed bookings after the sweep | Consistency task test |
| CC-08 | No deadlocks in the documented lock order under mixed load | Stress script (nightly) |

---

| # | Concurrency test (BD-01/BD-02) |
|---|---|
| CC-08 | Room ledger: N parallel stays on overlapping nights never oversell (see HC-01…HC-08) |
| CC-09 | Two staff override the same component simultaneously; both log entries exist and the last write wins deterministically |
| CC-10 | Recalculation racing with an approve action cannot produce an approved sheet with a stale fingerprint |
| CC-11 | Allotment consumption and release racing on the same nights leave counters consistent |

## 8. Security testing

Implemented per `SECURITY.md` §16:

- Permission matrix test generated from the role registry.
- Cross-tenant access tests for every scoped endpoint (parameterized over endpoint list).
- CSRF: a POST without a token is rejected on every state-changing HTML endpoint.
- XSS: review and enquiry content containing script tags renders escaped.
- Rate limits: each configured limit has a test that triggers `429`.
- Headers: a test asserts the presence and values of the security headers.
- Dependency audit runs in CI and fails on high/critical.

---

## 9. Localization testing

| # | Test |
|---|---|
| I18N-01 | Every public page renders in both `en` and `bn` without missing translation keys |
| I18N-02 | `hreflang` tags present and correct on all public templates |
| I18N-03 | Language switch preserves the path and query |
| I18N-04 | Money formatting respects currency decimal places and locale separators |
| I18N-05 | Date rendering is localized and unambiguous |
| I18N-06 | Email templates exist for both languages for every notification code |
| I18N-07 | Bengali content fallback shows English with a notice when translation is missing |

A management command `check_translations` reports missing `msgstr` entries and untranslated
model fields; it runs in CI as a warning and is a release blocker above a threshold.

---

## 10. Performance and query budget testing

| # | Test |
|---|---|
| PF-01 | Package listing page ≤ 25 queries |
| PF-02 | Package detail page ≤ 40 queries |
| PF-03 | Checkout page ≤ 30 queries |
| PF-04 | Price endpoint responds in < 40 ms with a warm price book (assert on a benchmark fixture, not wall clock in CI) |
| PF-05 | No N+1 on destination page (assert query count does not grow with package count) |
| PF-06 | Admin booking list ≤ 15 queries for 50 rows |

Query-count tests are exact assertions, not soft warnings. A regression fails the build.

Load testing (k6 or Locust) is a Phase 08 activity against staging: 200 concurrent checkout
attempts per minute with zero oversell and p95 within the NFR targets.

---

## 11. Frontend and manual QA

Automated where cheap, manual where judgement is needed.

| Check | Method |
|---|---|
| Critical journeys (search → detail → checkout → confirmation) | Playwright smoke on Chromium and Mobile Safari viewport |
| Keyboard navigation on checkout | Manual, per release |
| Screen-reader pass on package detail and checkout | Manual, per release |
| 320 px and 200% zoom | Manual, per release |
| Bengali layout with 30% longer strings | Manual, per release |
| Cross-browser (Chrome, Safari, Firefox, Android Chrome) | Manual, per release |
| Email rendering (Gmail, Outlook) | Manual, per template change |

Manual results are recorded in a release checklist, not in chat history.

---

## 12. CI pipeline

```mermaid
flowchart LR
    A[Lint + format] --> B[Type check]
    B --> C[Unit tests]
    C --> D[Integration tests]
    D --> E[Coverage gate]
    E --> F[Query budgets]
    F --> G[Dependency audit]
    G --> H[Schema drift check]
    H --> I[Build assets]
    I --> J[Playwright smoke]
```

| Stage | Blocking |
|---|---|
| `ruff` lint and format check | Yes |
| `mypy` on money-handling modules | Yes |
| Unit tests | Yes |
| Integration tests | Yes |
| Coverage gate | Yes |
| Query budget tests | Yes |
| `pip-audit` high/critical | Yes |
| OpenAPI schema drift | Yes |
| Playwright smoke | Yes on `main`, advisory on branches |
| Translation coverage | Warning; blocking above threshold |

Maximum pipeline duration target: 12 minutes.

---

## 13. Phase-by-phase test matrix

| Phase | Must be tested before exit |
|---|---|
| 01 Foundation | User model, roles sync, audit writer, sequence counter, permission scaffolding, settings boot |
| 02 Geography/Inventory | CRUD invariants, slug uniqueness, usage-report query, import validation, deletion guards |
| 03 Packages/Pricing | All of §5.1–5.2, version immutability, publish validation, availability locking |
| 04 Storefront | Template rendering both languages, query budgets, SEO tags, sitemap correctness |
| 05 Booking/Payments | All of §6, §7, §8 |
| 06 Quotes/B2B | Quote lifecycle, conversion, tenant isolation, ledger, credit limit |
| 07 CMS/Reviews | Moderation, rich-text allow-list, media privacy, review uniqueness |
| 08 Analytics | Metric rollups, export permissions, dashboard query cost |
| 09 Hardening | Full regression, load test, penetration test, restore drill |

---

## 14. Definition of done (per feature)

A feature is done only when:

1. Service-layer tests cover the happy path and every documented failure code.
2. Permission and scope tests exist for every new endpoint.
3. Query count is asserted for any new list or detail page.
4. Both languages render.
5. Audit events are emitted for mutations.
6. Documentation is updated if a rule, state or endpoint changed.
7. No new `# noqa`, no skipped tests, no `pytest.mark.xfail` without a linked issue.

---

## 15. What is deliberately not tested

| Not tested | Why |
|---|---|
| Third-party gateway UI | Out of our control; we test our adapter contract and webhook handling |
| Django framework internals | Upstream responsibility |
| Exhaustive visual regression of every page | Cost outweighs value at this stage; targeted snapshots only |
| Load beyond year-1 projections | Premature; revisit after real traffic data |
| Email client rendering pixel-perfect | Manual spot checks instead |

---

## 16. Revision 1.2 mandatory test additions

Groups required by the Phase 00 audit. Each ID is normative and must exist (as a Django test
name) before the owning phase can exit.

| Group | IDs | Proves |
|---|---|---|
| Hold lifecycle | `HL-01…HL-15` | One hold authority; extension bounds; confirmation gate; late and duplicate callbacks |
| Capacity | `CAP-01…CAP-12` | Party-unit capacity, per-night minimum, multi-hotel, zero-night, mixed occupancy |
| Custom quote | `QC-01…QC-08` | Discriminator CHECK, snapshot immutability, expiry, idempotent conversion |
| Ledger | `LD-01…LD-10` | Allocation ≤ payment, overpayment refund, refundable balance, append-only |
| Documents | `FD-01…FD-08` | Many documents per booking, numbering, supersede, void, immutability |
| FX | `FX-01…FX-08`, `CS-16` | Conversion stored, no future rate, missing rate blocks, no cross-currency sum |
| PriceBook | `PB-01…PB-06` | Deterministic ordering, no expired fallback, segment isolation |
| FX resolution | `FXR-01…FXR-05` | Direct, inverse, as-of semantics, manual rate permission |
| Traceability | `TR-01…TR-05` | Reservation → component → hotel chain |
| Allotment | `AL-01…AL-08` | Held-out rooms invisible, consumption/release bounds, expiry |
| Series | `SR-01…SR-05` | Idempotent generation, owner CHECK, conflict refusal |
| Inventory day race | `ID-01…ID-05` | Concurrent creation, reread, lock order |


---

## 14. Remediation test additions (2026-11-30)

Commands (MySQL and, for non-test settings, Redis must be running):

```bash
DJANGO_ENV=test .venv/bin/python -m pytest -q
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run
```

`DJANGO_ENV=test` selects the consolidated settings' test branch (locmem cache,
DB sessions, eager Celery, locmem email, Argon2 hashing).

| Module | Covers |
|---|---|
| `tests/test_security.py` | Argon2id + legacy upgrade, TOTP enrolment/verify/replay/recovery, staff/agency MFA enforcement middleware, email verification single-use/expiry/booking gate, account and IP throttling, trusted-proxy resolution |
| `tests/test_immutability.py` | Direct saves, `queryset.update`, child save/delete/bulk, cost sheet/pricing freeze, new-version workflow, admin inline permissions |
| `tests/test_publishing.py` | Readiness failures, valid publish, catalogue visibility, booking refusal, archiving |
| `tests/test_pricing_precedence.py` | B2C/B2B with and without departure override, agency book, seasonal/promo, missing-book error, tax/fee |
| `tests/test_quote_concurrency.py` | Threaded double acceptance, one booking/snapshot/hold, unique constraint, idempotent retry, rollback |
| `tests/test_immutability_round2.py` | Removed escape hatch, bulk_create/bulk_update guards at every layer, package content + M2M freeze, admin read-only, historical snapshots, publish rollback and concurrent publication |
| `tests/test_production_settings.py` | Subprocess imports of `DJANGO_ENV=prod` for a complete config and 15 unsafe/incomplete configurations |
| `tests/test_totp_encryption.py` | Fernet round-trip, wrong key, rotation with old key, invalid key, legacy plaintext, model save encryption, migration command + dry run |
| `tests/test_session_and_guest.py` | Staff 8 h/customer 30 d idle expiry, staff absolute logout, guest checkout disabled, anonymous verification refusal, login-required checkout |

The suite is **200 tests** (round 2 added 49). `manage.py test` still discovers zero because the
tests are pytest-style by design; pytest is the gate.
