# SW-13 and SW-08 — Implementation Readiness

**Document ID:** PLAN-SW13-SW08-001
**Status:** Planning only — no implementation authorised
**Date:** 2026-12-08
**Owner decisions covered:** A-06-16 (SW-13), A-06-17 (SW-08)
**Baseline verified at:** branch `freebuff/896e1c0ba7768433881cbbf3`, HEAD `ae3119a`

---

## 1. Baseline verification (performed, not assumed)

| Check | Result |
|---|---|
| Current branch | `freebuff/896e1c0ba7768433881cbbf3` |
| Current HEAD | `ae3119aff2c065fad36bf2d84919f47e9e4c8a17` |
| Tracked working tree | clean — `git status --porcelain` shows no tracked modification |
| Commit `ae3119a` present | yes — "Record the owner approvals for SW-13 and SW-08 pricing" |
| Files in `ae3119a` | 8 documentation files, +294/−69 (the five audit documents, `PHASE_06_OWNER_DECISIONS.md`, `PRICING_POLICY_APPROVAL.md`, `BUSINESS_RULES.md`) |
| SW-13 decision document | `docs/ATLAS_SW13_B2C_PRICEBOOK_OWNER_DECISION.md` — status "OWNER APPROVED 2026-12-08", §1.1 approval record, four-state policy |
| SW-08 decision document | `docs/ATLAS_SW08_B2B_PRICING_OWNER_DECISION.md` — status "OWNER APPROVED 2026-12-08", §1.1 formula and evidence |
| Business rules | `docs/BUSINESS_RULES.md` §5.2, BR-PRC-36…41 (marked PENDING where not shipped) |
| Pricing policy record | `docs/PRICING_POLICY_APPROVAL.md` §4 — A5 and the reseller formula confirmed, A1–A4 still pending |
| Data state | 2 price books, both 2026-01-01…2026-12-31; 7 departures, 5 without coverage (verified by direct `price_party` calls in the previous pass) |

## 2. What the approvals cover

| Approval | Authorises | Does not authorise |
|---|---|---|
| A-06-16 | The policy: Admin-published 2027 books, seeder guardrail, no fallback price/CTA/JSON-LD offer for an unpriced departure, four-state distinction | Creating or publishing any book, editing the seeder, touching templates or views |
| A-06-17 | The policy: `B2B net = B2C list × (1 − configured trade discount)`, discount stays configurable | Editing seed values, pricing code, existing `PackagePricing` rows, or repricing bookings |

This document plans the work those approvals enable. It implements nothing.

## 3. Readiness verdict by workstream

Verdicts are per implementation gate, kept separate so nothing is bundled.

| Gate | Work | Plan | Readiness verdict | Blocker |
|---|---|---|---|---|
| **A (C1)** | SW-13 unpriced dated-departure UI protection | protection spec | **DELIVERED 2026-12-08** — implemented, tested and browser-verified (see `SW13_C1_IMPLEMENTATION_REPORT.md`) | None — delivered without D-3 |
| **B (C2)** | Seeder and price-coverage guardrail | admin and seeder plan | **READY** — executable on authorization | None |
| **C (C3)** | SW-08 B2B reseller seed correction | SW-08 spec | **CONDITIONAL** — the seeder half is ready; correcting the two published demo versions is not | D-2 (correction route for published versions) |
| **D (O1)** | Admin creation and activation of 2027 books | admin runbook | **NOT READY** | **The owner must supply the 2027 price basis and values** (D-1); no value may be invented, copied or derived |
| **E (C4)** | Agency-specific detail preview | this document, constraint 4 | **READY (OPTIONAL)** — small, isolated, not required by A-06-16/17 | None; sequence after C1 because it edits the same view |

## 4. Technical constraints discovered during this trace

These are facts about the current system that change how the approved policy must be
implemented. They are not defects and not owner decisions.

> **A PriceBook does not independently create a base price.** A `PriceBook` supplies
> coverage (segment, currency, validity window), a currency and optional rules. The
> base amount always comes from the published `PackageVersion`'s approved cost sheet
> (`PackagePricing.b2c_selling_price` or `b2b_selling_price`), and the rules adjust
> that base. Creating a 2027 book therefore makes the existing approved list price
> applicable to 2027 dates; it does not define, copy or invent a new 2027 price. A
> different 2027 price requires a new version (BR-PRC-19) or a `SEASONAL` rule in the
> 2027 book, both of which are owner decisions.

1. **The base price is version-level, not year-level.** `price_party` takes
   `PackagePricing.b2c_selling_price` / `b2b_selling_price` from the published
   version's approved cost sheet (`apps/packages/services.py:250-261`). A price book
   supplies coverage, currency and rules — it does not carry a base price.
   Consequently, publishing a 2027 book does **not** create new 2027 prices: it makes
   the existing approved list price applicable to 2027 dates.
2. **A different 2027 price therefore needs either a new package version** (BR-PRC-19:
   "changing any price-relevant input requires a new `PackageVersion`") **or a
   `SEASONAL` rule inside the 2027 book** (for example a percentage uplift). The owner
   must choose, because "2027 prices" cannot be entered on the book itself.
3. **Published pricing is immutable.** BR-PRC-25 and the immutability tests
   (`tests/test_immutability.py`, `tests/test_immutability_round2.py`) forbid editing
   a published version's cost sheet or pricing. Correcting the seeded B2B figure on the
   existing versions is therefore **not** a plain data edit; it needs either new
   versions or an explicitly approved correction path with `PricingOverrideLog`
   evidence.
4. **The detail page's B2B preview does not pass the agency.**
   `apps/packages/views.py:142-148` calls `price_party(..., segment=B2B)` without
   `agency=`, so it resolves only a global B2B book. The booking path
   (`apps/bookings/services.py:331-335`) and the partner quote API
   (`apps/agencies/api_views.py:219-221`) do pass the agency. With the seeded global
   book the two agree; with an agency-specific book they would not.
5. **The detail page currently falls back to the cost-sheet price.** `price` is set to
   `None` on any exception (`views.py:139-151`) and the template renders
   `{{ price.unit_price|default:package.from_price }}` (`templates/packages/detail.html:52`),
   while the Book form renders for every non-`ON_REQUEST` status.
6. **JSON-LD is fed the same fallback.** `offer_price =
   getattr(price, "unit_price", None) or package.from_price` (`views.py:160`), and
   `product_offer` marks the offer `InStock` when `is_bookable` and capacity allow it
   (`views.py:178-186`, `apps/core/seo.py:130-139`).
7. **The availability API exposes status and seats but no price**, so it cannot be used
   to detect missing coverage (`apps/packages/api_views.py:116-146`).
8. **The price API already fails correctly**: `PriceBookNotFound` is an `AtlasError`
   with `422` and code `PRICE_BOOK_NOT_FOUND` (`apps/core/exceptions.py:105-110`),
   raised from `apps/packages/api_views.py:202`.
9. **The seeder writes calendar-year books with a literal year in the name**
   (`f"B2C default 2026"` is actually a plain string, `seed_demo.py:630-645`), while
   departures are relative to today (`seed_demo.py:584-596`). This mismatch is the
   mechanical cause of the gap and must be handled explicitly by the guardrail.

### 4.1 Reconciliation invariants (checked 2026-12-08)

Every planning document was re-read against the approved boundaries. Each invariant
below is honoured, and the table says where.

| Invariant | Where it is honoured |
|---|---|
| No invented 2027 prices | No document contains a 2027 amount; D-1 is an owner input (readiness §5, admin plan §2) |
| No automatic creation or activation of 2027 books | Admin runbook is manual; the guardrail explicitly refuses to create or activate a book (admin plan §6) |
| No copying of 2026 prices into 2027 | Rejected options E and F in the SW-13 decision document; restated in the admin plan §1 |
| No repricing of bookings, quotes, invoices or payments | Readiness §8 risk row, SW-08 spec §4 and §9, QA regression §6 |
| No unapproved SW-08 Option C upper-bound guard | SW-08 spec §8 states it is excluded; decision register in the map §10 |
| No unapproved staff coverage dashboard or warning (D3) | Deferred in the SW-13 decision document §11; absent from every implementation step |
| No unapproved API contract change | QA plan §6 and map §6 keep the API untouched; D-3 remains an owner question |
| No hidden pricing change combined with UI protection | Map §3 requires C1 and C3 to be separate commits |
| No alteration of published immutable versions without an approved correction route | SW-08 spec §4 routes R1–R3; D-2 must be answered first |
| Base price is not created by a price book | The callout above, the admin plan §1 and the SW-08 spec §1 |

## 5. Decisions still required from the owner

| ID | Question | Why it blocks | Safe default if unanswered |
|---|---|---|---|
| D-1 | What are the 2027 price values, and are they the same as 2026 or different? | The approval forbids inventing or copying prices; the base price is version-level (constraint 1) | Do nothing; 2027 stays unbookable |
| D-2 | How should the incorrect B2B base on **already published** versions be corrected: new versions, or an approved one-off data correction with override logs? | Published pricing is immutable (constraint 3) | Fix the seeder only; leave existing demo rows as historical |
| D-3 | Should the public price API / availability API expose price coverage (for example a `priced` flag) so third parties can distinguish "no price" from "sold out"? | It is an API contract change (`docs/API_CONTRACTS.md`), outside the approved UI scope | No API contract change; keep `422` on the price endpoint |
| D-4 | Should `SOLD_OUT`/`CANCELLED`/`COMPLETED` departures stay hidden from the selector (current behaviour) or be shown as disabled? | Affects the QA expectations for the sold-out journey | Keep hidden; exhaustion of seats is shown as sold out |

## 6. Recommended execution order

| Step | Work | Depends on | Suggested commit |
|---|---|---|---|
| 1 | SW-13a unpriced-departure protection (view, template, JSON-LD, tests, Bengali copy) | nothing but authorization | one commit, UI only |
| 2 | SW-13 seeder guardrail (`seed_demo` check + `check_price_coverage` command + year-boundary tests) | nothing but authorization | one commit, tooling only |
| 3 | SW-08 configuration correction in the seeder (`b2b_selling_price` base equals list; rule keeps the discount) | D-2 for existing rows | one commit, seed only |
| 4 | SW-13 2027 book publication (operator runbook, no code) | owner supplies D-1 values | no commit — an operational action recorded in the register |
| 5 | SW-08 correction of existing published versions (only if D-2 approves it) | D-2 | separate commit or documented data action |

Steps 1 and 2 are independent and can ship together in a work package with two
commits. Step 3 must not be bundled with step 1: one is presentation, the other is
pricing configuration. Step 4 is not a code change at all and must be performed by
staff in Admin, with the owner's values.

## 7. Definition of done

- An unpriced departure shows no price, no Book CTA and no `Offer`, in English and
  Bengali, at 1440 px and 390 px, verified in the internal browser.
- `manage.py check_price_coverage` exits non-zero and lists every uncovered
  departure; `seed_demo` refuses to create one.
- A 2027 B2C and B2B book exist with the owner's values, all departures resolve, and
  the price API returns 200 for the dates.
- The agency net price equals list × (1 − configured discount) for a fresh seed, and
  every existing booking, invoice and snapshot is unchanged.
- Full suite green, `verify_docs.py` clean, no migration required.

## 8. Risks

| Risk | Mitigation |
|---|---|
| Removing the fallback price hides a package that actually has a valid price due to an unrelated error | Catch only `PriceBookNotFound`, not a broad `Exception`, so real faults still surface in logs |
| The 2027 book is published with the wrong window and never matches | Coverage command plus a browser check on a real departure date |
| The agency-specific book diverges from the detail-page preview (constraint 4) | Pass `agency` in the detail view, or scope the fix to the global book first |
| The B2B correction double-discounts | Base equals list; only the book rule applies the discount — assert the net in a test |
| Existing financial records change | Snapshot immutability is already enforced; add a regression test that a published booking's total is unchanged after the seed change |

## 9. Scope of this document

Planning. No application file, template, model, migration, seed, price book, pricing
record or database row was created or modified. Execution requires a separate
instruction, and step 4 additionally requires the owner's 2027 price values.
