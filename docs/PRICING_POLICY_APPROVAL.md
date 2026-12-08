# Pricing policy approval

**Status: PENDING OWNER APPROVAL**

The pricing behaviour below is implemented and covered by executable tests, but
it changes commercial outcomes, so it needs a written decision from the product
owner before it can be treated as final. Nothing here is marked approved.

## 1. What the code does today

| # | Behaviour | Where it is proven |
| --- | --- | --- |
| P1 | A published package price uses the stored selling price of the departure as the base. | `tests/test_pricing.py::test_package_price_uses_the_stored_selling_price` |
| P2 | A B2C booking with no override uses the catalogue (B2C) price book. | `tests/test_pricing_precedence.py::test_b2c_without_override_uses_the_catalogue_price` |
| P3 | A departure price override replaces the base price but the price book is still resolved, so its rules still apply. | `tests/test_pricing_precedence.py::test_b2c_with_override_replaces_the_base_but_still_resolves_the_book` |
| P4 | A B2B booking uses the B2B price book, never the retail book. | `tests/test_pricing_precedence.py::test_b2b_without_override_uses_the_b2b_price` |
| P5 | An agency-specific B2B price book wins over a shared B2B book by priority. | `tests/test_pricing.py::test_agency_specific_price_book_wins` |
| P6 | A B2B override may not bypass the agency price book. | `tests/test_pricing_precedence.py::test_b2b_with_override_does_not_bypass_the_agency_price_book` |
| P7 | A `PROMO` rule beats a `SEASONAL` rule on the same departure. | `tests/test_pricing_precedence.py::test_promo_beats_seasonal_on_a_override` |
| P8 | Tax and fee are applied on top of the resolved price, not absorbed into it. | `tests/test_pricing_precedence.py::test_tax_and_fee_come_on_top_of_the_resolved_price` |
| P9 | B2C and B2B produce the same breakdown shape, so documents are interchangeable. | `tests/test_pricing_precedence.py::test_b2c_and_b2b_use_the_same_breakdown_shape` |
| P10 | If no active price book covers the segment, currency and travel date, pricing fails loudly with `PriceBookNotFound` instead of guessing. | `tests/test_pricing_precedence.py::test_b2b_without_any_price_book_fails_loudly`, `apps/pricing/services.py` |

Selection order is: active books for the segment and currency, restricted to
global books for B2C and to global-or-this-agency books for B2B, filtered by
validity on the travel and booking dates, then ordered deterministically by
priority.

## 2. Decisions the owner must confirm

| # | Question | Current implementation |
| --- | --- | --- |
| A1 | Should an override replace the base price **and** still receive price-book rules, or should it bypass rules entirely? | Replaces the base, rules still apply |
| A2 | Should an agency-specific B2B book always outrank the shared B2B book regardless of priority number? | Highest priority wins; agency scope is not an automatic tiebreaker |
| A3 | Are tax and fee percentages applied to the discounted price? | Yes, on the resolved price |
| A4 | Should B2B see the retail price anywhere in the UI or API? | No; B2B sees only the B2B resolution |
| A5 | Is failing with an error the desired behaviour when no book covers a date, rather than falling back to the last known price? | Yes, fail loudly |

## 3. Sign-off

| Field | Value |
| --- | --- |
| Approved by | _not yet approved_ |
| Date | _pending_ |
| Scope | P1–P10 and A1–A5 |
| Effect of approval | the pricing rules above become contractual |

Until this table is filled in, pricing remains **PENDING OWNER APPROVAL**, even
though every automated test passes.

## 4. Partial confirmation recorded 2026-12-08 (A-06-16, A-06-17)

Two pricing decisions were approved on 2026-12-08. This section records exactly
how far they reach; it does not turn the rest of this document into an approval.

| Item | Position after 2026-12-08 |
|---|---|
| A5 — fail loudly when no book covers a date instead of falling back to the last known price | **CONFIRMED** by A-06-16. The approved policy also forbids presenting a fallback cost-sheet price as an offer, so the presentation layer must reflect the engine's refusal. Implementation is pending. |
| A1 — override replaces the base but still receives price-book rules | Unchanged, still pending owner confirmation |
| A2 — agency-specific B2B book versus shared book and priority | Unchanged, still pending owner confirmation |
| A3 — tax and fee applied to the discounted price | Unchanged, still pending owner confirmation |
| A4 — B2B never sees the retail price | Unchanged, still pending owner confirmation |
| B2B reseller net basis | **APPROVED** by A-06-17: `B2C published list × (1 − configured trade discount)`, discount configurable, verified at 8.00%. See `docs/ATLAS_SW08_B2B_PRICING_OWNER_DECISION.md`. |
| P1–P10 status | Still implemented and tested; they become contractual only when the §3 sign-off is completed for all of A1–A5 |

Approval of the reseller formula and of the fail-loudly behaviour does not approve
the remaining questions, and it authorises no code, data or price change.
`docs/PHASE_06_OWNER_DECISIONS.md` §7 holds the decision record (A-06-16,
A-06-17).
