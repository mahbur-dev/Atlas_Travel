# SW-13 and SW-08 — Dependency and File Impact Map

**Document ID:** MAP-SW13-SW08-001
**Status:** Proposed — no file outside `docs/` changed
**Date:** 2026-12-08
**Baseline:** `ae3119a`

---

## 1. Dependency graph

```
authorization
  ├── C1 unpriced-departure protection (SW-13a)
  │     └── new tests/test_unpriced_departure.py
  │           └── needs Bengali copy for 2–3 strings
  ├── C2 seeder guardrail + check_price_coverage (SW-13 Option B)
  │     └── independent of C1; both may ship in one WP as two commits
  ├── C3 SW-08 seed configuration (Option A)
  │     ├── depends on D-2 only for the *existing* published rows
  │     └── must not be bundled with C1
  ├── O1 operational 2027 publication (no code)
  │     └── blocked by D-1 (owner supplies 2027 values)
  └── C4 agency preview passes agency (follow-up, optional)
        └── depends on nothing; touches the same view as C1, so sequence after it
```

The pricing engine (`apps/packages/services.py`, `apps/pricing/services.py`) is a
**shared dependency that must not change** for any of C1–C4: the approved behaviour is
already correct, and the defects are in presentation, seed data and tooling.

## 2. File impact map

| File | Current behaviour | Proposed change | Workstream | Risk |
|---|---|---|---|---|
| `apps/packages/views.py` | `except Exception` around `price_party`; `offer_price` falls back to `package.from_price`; JSON-LD always built for non-`ON_REQUEST` | Catch only `PriceBookNotFound`; compute `priced`; never use the list price for a dated offer; gate the `Offer` node | C1 | Medium — touches the main sales page |
| `templates/packages/detail.html` | Renders the unit price with a `default` filter falling back to `package.from_price`; Book form for all non-`ON_REQUEST` | Render price/Book only when priced; coverage message + enquiry CTA; sold-out label | C1 | Medium — customer-facing |
| `templates/packages/list.html` | "from" price, or "Price on request" when absent | **No change** — catalogue price is legitimate | — | None |
| `apps/core/seo.py` | `product_offer` accepts any non-null price | No change; the caller stops passing a fallback price | — | None |
| `apps/packages/api_views.py` | Price API `422`; availability has status/seats only | No change unless D-3 approves a coverage flag | C1 (optional) | Low |
| `apps/core/management/commands/seed_demo.py` | Departures `today + 3/5/8 weeks`; books literal 2026; `b2b` literals 138,000/168,000 | Pre-flight coverage check with `--allow-unpriced`; `b2b_selling_price = selling` | C2, C3 | Medium — changes demo data generation |
| `apps/pricing/management/commands/check_price_coverage.py` | does not exist | New read-only command, exit 1 on gaps | C2 | Low |
| `apps/pricing/management/commands/__init__.py`, `apps/pricing/management/__init__.py` | do not exist | New empty packages | C2 | None |
| `apps/packages/views.py` | B2B preview calls `price_party` without `agency=` | Pass the membership's agency | C4 | Low |
| `locale/bn/LC_MESSAGES/django.po`, `django.mo`, `scripts/bn_travel.py` | 566 translated strings | Add 2–3 new strings, regenerate | C1 | Low |
| `tests/test_unpriced_departure.py` | does not exist | New 9-test module | C1 | None |
| `tests/test_seed_price_coverage.py` | does not exist | New guardrail module (9 cases) | C2 | None |
| `tests/test_b2b_reseller_pricing.py` | does not exist | New formula module (7 cases) | C3 | None |
| `tests/conftest.py` | Fixtures set `b2b_selling_price` 138,000 | Leave unchanged — engine tests rely on it | — | None |
| `docs/BUSINESS_RULES.md` | BR-PRC-36…41 marked PENDING | Mark enforced with the implementing commit | C1–C3 | None |
| `docs/ATLAS_SITE_WIDE_REMAINING_DEFECT_REGISTER.md` | SW-13, SW-13a, SW-08 "approved, pending" | Update to FIXED with retest evidence | C1–C3 | None |
| `docs/CHANGELOG.md` | last entry 2026-12-08 audit remediation | New entry per implementation commit | C1–C3 | None |

**No migration, no model field, no new status, no schema change** is required by any
item in this map.

## 3. Commit and work-package split

| Commit | Content | Why separate |
|---|---|---|
| A (C1) | View + template + JSON-LD protection, Bengali copy, `tests/test_unpriced_departure.py` | One behaviour, one reviewable diff; revertable without touching pricing |
| B (C2) | Seeder guard + `check_price_coverage` command + tests | Tooling and demo generation, not customer behaviour |
| C (C3) | `b2b_selling_price = selling` in the seed + formula tests | Pricing configuration; must be reviewed by whoever owns pricing |
| E (C4) | Agency passed in the detail preview | Optional follow-up; shares a file with C1, so it must not be squashed into C1 |
| D (O1) | Admin creation and activation of the 2027 books | No commit; an operational action with the owner's values |

`O1` (creating and activating the 2027 books) produces **no commit**: it is an Admin
action with the owner's values, recorded in the decision register and the audit log.
Mixing C1 and C3 in one commit would hide a pricing change inside a UI diff; the
assignment forbids that combination.

## 4. Fixtures and database preparation

| Need | Preparation |
|---|---|
| Unpriced departure | Existing dep 11 (2027-01-12) works; no fixture needed for browser QA |
| Priced departure | Dep 7 (2026-12-29) works |
| Sold-out departure | Dep 10 (8/8) works |
| Coverage boundary | Unit tests create books ending 2026-12-31 and travel dates on 2026-12-31 / 2027-01-01 |
| 2027 publication | Requires owner values; do not fabricate fixtures for the operational journey |
| B2B after correction | Unit tests build the book + rule and assert the net; the demo database needs D-2 before it matches |

No test may depend on the wall clock: use `freezegun`/`time_machine` (whichever the
suite already uses) or pass dates explicitly.

## 5. Documentation and i18n follow-through

| After | Update |
|---|---|
| C1 | Business rule BR-PRC-36/37/39 → enforced; register SW-13a → FIXED with browser evidence; CHANGELOG entry |
| C2 | BR-PRC-38 stays procedural; register SW-13 Option B delivered; operations note for `--allow-unpriced` |
| C3 | BR-PRC-40 → enforced; register SW-08 → FIXED with the new figures; PRICING_POLICY §4 note that the formula is now configuration |
| O1 | Record the actual 2027 values and windows in the decision register; never in code |

## 6. API contract impact

| Endpoint | Impact |
|---|---|
| `POST /api/v1/packages/<slug>/price/` | None — still `422 PRICE_BOOK_NOT_FOUND` |
| `GET /api/v1/packages/<slug>/availability/` | None unless D-3 approves a coverage field |
| `POST /api/v1/partner/quotes/…` | None — already `422` without a B2B book |
| `POST /api/v1/partner/bookings/` | None — same guard, same totals formula |
| `GET /api/v1/search/autocomplete/` | Unrelated; not touched |

Any contract change would require `docs/API_CONTRACTS.md` and a versioned decision,
which is why D-3 is an owner question rather than an implementation detail.

## 7. Verification gates per commit

| Gate | C1 | C2 | C3 |
|---|---|---|---|
| Targeted tests | `tests/test_unpriced_departure.py` | `tests/test_seed_price_coverage.py` | `tests/test_b2b_reseller_pricing.py` |
| Regression suite | pricing, SEO, bookings | pricing, seed | pricing, immutability, bookings |
| `manage.py check` | required | required | required |
| `makemigrations --check` | required (no changes) | required | required |
| `verify_docs.py` | required | required | required |
| Browser QA | C1–C8, G1, G2 (planned doc) | AD1, plus command output | G2–G4 |
| Evidence saved | yes | command log | snapshot dump |

## 8. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Broad exception removal surfaces a latent pricing bug in production | Low | Medium | Catch only `PriceBookNotFound`; monitor 500s for one release |
| Guardrail blocks every December seed run | High | Low | `--allow-unpriced` with a loud diagnostic, documented |
| Guardrail accidentally creates a book | Low | High | Test asserts book count unchanged |
| B2B correction double-discounts | Medium | High | Base equals list; assert net against the rule |
| Published-version immutability blocks the correction | High | Medium | D-2 decision; R1 seed-only is the safe default |
| Agency-specific book invisible on the detail page | Medium | Medium | C4 follow-up; document until fixed |
| QA verdict claimed without execution | Medium | High | Explicit "NOT PERFORMED" status; evidence filenames required |

## 9. Implementation gates A–E

Each gate is a separate authorisation and a separate review. Gate letters A–E map to
commits C1–C4 and the operational step O1 above.

| Gate | Exact scope | Dependencies | Files likely to change | Tests and browser journeys | Owner decisions still required | What must not change |
|---|---|---|---|---|---|---|
| **A (C1)** | Hide price, Book CTA and JSON-LD `Offer` for a dated departure with no valid book; show the enquiry path; sold-out presentation | Authorization only | `apps/packages/views.py`, `templates/packages/detail.html`, `locale/bn/*`, `scripts/bn_travel.py`, new `tests/test_unpriced_departure.py` | 9 unit tests; QA C1–C8 | None for the core change; D-3 only for an optional API flag | Price engine, booking guards, `422` contract, catalogue from-prices, stored snapshots |
| **B (C2)** | Pre-flight coverage check in `seed_demo` plus a read-only `check_price_coverage` command; no book creation | Authorization only | `apps/core/management/commands/seed_demo.py`, new `apps/pricing/management/commands/check_price_coverage.py`, new `tests/test_seed_price_coverage.py` | 9 year-boundary tests; QA AD1 plus command output | None | Must never create, extend, activate or copy a book; no price values in code |
| **C (C3)** | Seed sets `b2b_selling_price = selling`; the existing BASE −8.00% rule produces the net | D-2 only for the two already-published demo versions | `apps/core/management/commands/seed_demo.py`, new `tests/test_b2b_reseller_pricing.py` | 7 formula tests; QA G2–G4 | D-2 (R1 seed only, R2 new versions, R3 audited correction) | No engine change, no migration, no B2C/tax/fee/markup change, no repricing, no hard-coded 8% |
| **D (O1)** | Create and activate `B2C default 2027` and `B2B agency 2027` in Admin with the owner's values | D-1 (price basis and values); A for honest presentation while uncovered | No code; Admin data only | QA AD4–AD6, C2 after activation | **D-1** — the actual 2027 basis and values | No copying of 2026 rules, no invented amounts, no automatic activation, no historical repricing |
| **E (C4)** | Pass the membership agency into the detail-view B2B preview so agency-specific books are reflected | A (same view; sequence after it) | `apps/packages/views.py` | Pricing regression tests; QA G1–G2 | None | B2C preview, global-book behaviour, booking path |

## 10. Decision and scope register

**Already approved (2026-12-08)**

| ID | Decision |
|---|---|
| A-06-16 | Option A (Admin-published 2027 books), Option B (seeder guardrail), unpriced-departure UI protection, four-state distinction, Admin authority, no copying/invention |
| A-06-17 | `B2B net = B2C list × (1 − configured trade discount)`, discount configurable, verified 8.00%, no repricing, no tax/fee/markup changes |

**Technical choices covered by those approvals**

| Choice | Basis |
|---|---|
| Catch only `PriceBookNotFound` in the detail view | Necessary to stop the fallback without hiding real faults |
| Omit the JSON-LD `Offer` rather than emit a price-less offer | "No misleading JSON-LD Offer" |
| Keep the catalogue "from" price on list cards | The prohibition is about a dated offer, not a catalogue entry |
| Seeder pre-flight check + read-only command | Option B "detected … cannot silently recur" |
| Discount stays a `PriceBookRule` | "Existing approved pricing mechanism" |
| Seed sets base equal to list | Approved Option A as written in the SW-08 brief |

**Still requiring owner input**

| ID | Question |
|---|---|
| D-1 | The actual 2027 price basis: same as 2026, or a different number, and if different, via a new version or a `SEASONAL` rule |
| D-2 | Correction route for the published demo versions: R1 seed only, R2 new versions, or R3 approved audited correction |
| D-3 | Whether the public API should expose a price-coverage flag (contract change) |
| D-4 | Whether `SOLD_OUT`/`CANCELLED`/`COMPLETED` departures should be shown disabled instead of hidden |

**Explicitly unapproved**

| Item | Status |
|---|---|
| SW-08 Option C upper-bound B2B guard | Not approved; must not be implemented |
| Auto-creating or auto-activating next year's book | Rejected in A-06-16 |
| Copying 2026 prices into 2027 | Rejected in A-06-16 |
| Repricing existing bookings or editing published pricing | Forbidden unless D-2 explicitly selects R3 |
| API contract changes | Not approved (D-3 open) |
| PRE-2A-02, PRE-2A-03, WP06.2a | Out of scope; no execution |

## 11. Scope statement

This map plans files; it does not edit them. No application file, template, model,
migration, seed, price book, pricing record or database row was changed. Execution
requires a separate instruction and, for the operational step, the owner's 2027 values.
