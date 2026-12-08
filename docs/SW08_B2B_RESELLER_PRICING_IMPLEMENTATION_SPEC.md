# SW-08 — B2B Reseller Pricing Implementation Specification

**Document ID:** SPEC-SW08-001
**Status:** Proposed — not implemented
**Date:** 2026-12-08
**Approval basis:** A-06-17 (2026-12-08) — Option A only
**Baseline:** `ae3119a`

---

## 1. Approved formula and its mapping to the engine

`B2B reseller net = B2C published list price × (1 − configured trade discount)`

| Formula term | Engine element | Location |
|---|---|---|
| B2C published list price | `PackagePricing.b2c_selling_price` of the published version | `apps/packages/models.py` (PackagePricing) |
| Configured trade discount | `PriceBookRule.adjustment_pct` on the B2B book, kind `BASE` | `apps/pricing/models.py:122-141` |
| Reseller net | `price_party(..., segment=B2B)` → `unit_price` after the rule | `apps/packages/services.py:219-294` |
| Tax | `version.tax_pct` on the net | `services.py:274` |
| Service fee | `settings.ATLAS["SERVICE_FEE"]` | `services.py:277` |

Verified current configuration: `B2B agency 2026` carries one `BASE` rule with
`adjustment_pct = −8.00`; the discount is therefore already a data record, not a
constant in code.

## 2. Current state, traced

| Element | B2C | B2B |
|---|---|---|
| Base | `b2c_selling_price` (62,868.00 / 106,596.00) | `b2b_selling_price` (**138,000.00 / 168,000.00** — hard-coded seed literals at `seed_demo.py:107,155`) |
| Book | `B2C default 2026`, no rules | `B2B agency 2026`, one BASE −8.00% |
| Net unit | 62,868.00 / 106,596.00 | 126,960.00 / 154,560.00 |
| Displayed total | 66,511.40 / 112,425.80 | 133,808.00 / 162,788.00 |
| Paths | detail view, booking service | detail view (`agency` **not** passed), booking service (`agency` passed), partner quote API (`agency` passed) |

The base is a stored admin-approved figure, so the formula is currently violated by
**configuration**, not by the calculation: 168,000 × 0.92 = 154,560, which is 45%
above the 106,596 list.

## 3. Implementation options

| Option | Mechanism | Engine change | Meets A-06-17 | Assessment |
|---|---|---|---|---|
| **A1 — configuration only** (approved) | Seeder sets `b2b_selling_price = b2c_selling_price`; the existing BASE −8.00% rule produces the net | none | yes | **Recommended.** Formula emerges from data; discount stays admin-editable |
| A2 — engine-derived base | `price_party` ignores `b2b_selling_price` and always uses the B2C list for B2B, then applies rules | `apps/packages/services.py` | yes | Not recommended: removes an approved field, contradicts PRICING_POLICY P4 and existing tests, and needs its own decision |
| A3 — stored discount field | Add a trade-discount field to the book, validate base equals list | model + migration | yes | Rejected: requires a migration the approval does not authorise |

**A1 is the only option covered by A-06-17.** It changes seed configuration and, for
the existing database, the B2B base on the published versions — see §4.

## 4. The immutability constraint (critical)

BR-PRC-25 and `tests/test_immutability.py` forbid editing a published version's cost
sheet or pricing. The seeded 138,000/168,000 figures live on **published** versions,
so correcting the demo database is not a casual edit. Three lawful routes:

| Route | What it means | Cost | Owner decision |
|---|---|---|---|
| R1 — seed only | Fix `seed_demo`; fresh installs are correct; the existing demo DB keeps its historical figures | trivial | none — but the current demo stays wrong |
| R2 — new package versions | Publish v2 of each package with corrected pricing; v1 stays as history | moderate; new versions, new departures | needed |
| R3 — approved correction with audit | One-off, explicitly authorised update of `b2b_selling_price` on the two published cost sheets, writing `PricingOverrideLog` entries with a reason | small, but bends BR-PRC-25 | **required** |

This choice is D-2 in the readiness document. No route may reprice an existing booking:
snapshots are already immutable, and the tests will assert it.

## 5. Proposed change (A1)

| # | File | Change | Notes |
|---|---|---|---|
| B1 | `apps/core/management/commands/seed_demo.py` | Set `"b2b_selling_price": selling` in the `PackagePricing` defaults (line 570), removing `spec["b2b"]` | `selling` is already computed as cost × (1 + markup) |
| B2 | `apps/core/management/commands/seed_demo.py` | Remove the now-unused `"b2b"` keys at lines 107 and 155, and the `Decimal` import if unused | Keeps the seed free of price literals |
| B3 | `apps/core/management/commands/seed_demo.py` | Keep the `BASE −8.00` rule creation unchanged | The discount remains a `PriceBookRule`, configurable in Admin |
| B4 | `apps/pricing/management/commands/check_price_coverage.py` | Optionally report B2B nets alongside coverage | Read-only, same command as the seeder plan |
| B5 | `apps/packages/views.py` | Pass `agency=membership.agency` in the detail-view B2B branch | Separate follow-up; makes the preview match the booking path |

No pricing engine change, no model change, no migration, no template change for B2B.
The 8% is never written into application code; it lives only in the rule record.

## 6. Tests

| Test | Asserts |
|---|---|
| `test_seed_b2b_base_equals_b2c_list` | After seeding, `b2b_selling_price == b2c_selling_price` for both packages |
| `test_b2b_net_is_list_times_one_minus_discount` | Net unit equals `list × (1 − rule.adjustment_pct/100)`, computed from the rule, not a literal |
| `test_changing_the_rule_changes_the_net` | Editing the rule to −10% changes the net proportionally, with no code change |
| `test_b2c_price_unaffected_by_b2b_configuration` | B2C unit and total unchanged |
| `test_tax_and_fee_apply_to_the_net` | 5% and 500.00 applied to the discounted net |
| `test_existing_booking_snapshot_unchanged` | A booking created before the change keeps its stored totals after reseeding/config correction |
| `test_no_hardcoded_discount_in_code` | Repository assertion (grep-style) that `0.92`, `-8.00` and `8.00` do not appear as discount constants in `apps/` |

Existing tests that assert 138,000 (`tests/test_pricing.py:173`,
`tests/test_pricing_precedence.py:51,125`, `tests/conftest.py:184`,
`tests/test_immutability.py:152`) exercise the **engine** with an explicitly stored
value. They remain valid and should not be rewritten to the new seed numbers; only
seed-level tests change.

## 7. Acceptance criteria

1. A fresh `seed_demo` leaves `b2b_selling_price == b2c_selling_price`.
2. The agency net equals `list × (1 − configured discount)`; with the current rule,
   Cox's Bazar 57,838.56 and Bangkok 98,068.32 (evidence values, reproduced by the
   engine, not constants).
3. Changing the rule percentage in Admin changes the net with no deploy.
4. B2C prices, taxes, fees, markup and unrelated rules are unchanged.
5. Existing bookings, invoices, payments and snapshots are byte-identical before and
   after (verified by test).
6. No migration is required.

## 8. Explicitly not implemented

- **Option C, the upper-bound guard** (reject a B2B rate above the B2C list) was not
  approved and is not part of this change. A misconfigured base can still be saved.
- No admin warning, no new validation, no model field, no audit event beyond what
  already exists.
- No change to the B2C book, to FX, coupons or cancellation economics.

## 9. Risks

| Risk | Mitigation |
|---|---|
| Double discount (reduced base **and** −8% rule) | Base equals list; a test asserts the net against the rule |
| Published-version immutability blocks the demo correction | D-2 must be answered before touching the existing rows |
| Detail preview ignores agency-specific books | B5 follow-up, tracked separately |
| Agency statement or invoice totals shift retrospectively | Impossible for stored snapshots; assert with a regression test |
| Seed literals linger in other fixtures | Repository-wide grep test (see §6) |

## 10. Owner inputs still required

D-2 (correction route for the two published versions) and confirmation that the
discount remains 8.00% at the time of execution. The 2027 B2B book is a separate
operational step in the 2027 plan.
