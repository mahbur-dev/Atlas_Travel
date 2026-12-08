# SW-08 — B2B Agency Pricing Above Retail: Owner Decision Brief

**Document ID:** QA-SW08-001
**Status:** OWNER APPROVED 2026-12-08 — Option A (B2B net = B2C list × (1 − configured trade discount)). Implementation NOT authorised.
**Date:** 2026-12-08 (decision recorded; approval date 2026-12-08)
**Baseline:** commit `fc767a6` on `d12c0f8`
**Related:** [site-wide QA register](ATLAS_SITE_WIDE_BROWSER_QA_REGISTER.md) · [package engine](PACKAGE_ENGINE.md) §6.8 · [business rules](BUSINESS_RULES.md) §5

---

## 1. Decision requested

The seeded agency price is **higher than the retail price** for the same departure.
The original analysis below is preserved unchanged; the owner recorded a decision on
2026-12-08.

| ID | Decision | Status | Consequence if deferred |
|---|---|---|---|
| D1 | Is the B2B net rate meant to be `list × (1 − trade discount)` as `PACKAGE_ENGINE.md` §6.8 states, or a separately set figure? | **APPROVED — Option A** (list × (1 − discount)), 2026-12-08 | Agencies are quoted 38%–120% above retail and cannot resell |
| D2 | If it is a discount, what is the trade discount (the seeded rule says 8.00%)? | **CONFIRMED — 8.00%** (configured), 2026-12-08 | Any correction would be a guess |
| D3 | Should the system reject a B2B rate above the B2C list price? | **NOT APPROVED** — not part of this decision | The same configuration can be saved again by staff |

### 1.1 Approval record — 2026-12-08

**Original audit finding (SW-08, audit at `fc767a6`).** The seeded agency paid
154,560.00 for a Bangkok departure the public bought at 106,596.00 (2.20× and 1.58×
retail across the two packages), because `b2b_selling_price` was a hard-coded literal
(138,000.00 / 168,000.00) independent of the computed list price.

**Owner decision (2026-12-08).** Approved verbatim:

1. **Option A approved:** `B2B reseller net price = B2C published list price ×
   (1 − configured trade discount)`.
2. The currently verified configured trade discount is **8%**.
3. The configured trade discount must remain configurable through the existing
   approved pricing mechanism.
4. Do not hard-code 8% into application code.
5. Preserve existing booking prices and financial records.
6. Do not reprice historical or pending bookings automatically.
7. Do not change taxes, fees, markup calculations or unrelated pricing rules.
8. Verify the actual pricing engine and the existing documented reseller policy
   before any future implementation.

**Evidence recorded with the approval (not future hard-coded prices).**

| Destination | B2C list | 8% trade discount | B2B net |
|---|---:|---:|---:|
| Cox's Bazar | 62,868.00 | 5,029.44 | 57,838.56 |
| Bangkok | 106,596.00 | 8,527.68 | 98,068.32 |

These figures exist to prove the formula against the live records; they must not be
copied into code or seed data as constants.

**Future implementation status: NOT STARTED.** No seed value, `PackagePricing` row,
price book, tax, fee or markup was changed, and no historical booking was repriced.
Implementation needs a separate execution instruction.

## 2. The records as configured

Both published packages, read from `PackagePricing`, `PackageCostSheet`,
`PriceBook` and `PriceBookRule` on the live database:

| Item | Cox's Bazar Long Weekend | Bangkok–Ayutthaya Five Days |
|---|---|---|
| Final approved cost (`final_cost`) | 50,700.00 | 84,600.00 |
| Markup applied by the cost sheet | 24.00% | 26.00% |
| Calculated selling price | 62,868.00 | 106,596.00 |
| **B2C list price (`b2c_selling_price`)** | **62,868.00** | **106,596.00** |
| **B2B price (`b2b_selling_price`)** | **138,000.00** | **168,000.00** |
| B2B floor (`b2b_floor_price`) | 50,700.00 (= cost) | 84,600.00 (= cost) |
| B2B price book | `B2B agency 2026`, BASE rule −8.00% | same book, same rule |
| **Effective B2B unit after the rule** | **126,960.00** | **154,560.00** |
| B2B ÷ B2C ratio (before rule) | **2.1951** | **1.5760** |
| B2B ÷ B2C ratio (after rule) | 2.0196 | 1.4503 |
| Margin at B2C | 12,168.00 (19.35% of list) | 21,996.00 (20.64% of list) |
| Margin at effective B2B | 76,260.00 | 69,960.00 |
| Version tax | 5.00% | 5.00% |
| Service fee | 500.00 | 500.00 |

Fully priced customer totals for the 2026-12-29 departures:

| Departure | Segment | Unit | Tax | Fee | Total |
|---|---|---|---|---|---|
| Cox's Bazar, 2026-12-29 | B2C | 62,868.00 | 3,143.40 | 500.00 | **66,511.40** |
| Cox's Bazar, 2026-12-29 | B2B | 126,960.00 | 6,348.00 | 500.00 | **133,808.00** |
| Bangkok, 2026-12-29 | B2C | 106,596.00 | 5,329.80 | 500.00 | **112,425.80** |
| Bangkok, 2026-12-29 | B2B | 154,560.00 | 7,728.00 | 500.00 | **162,788.00** |

The Bangkok B2B total (162,788.00) is exactly what the agency booking created during
the audit (`ATL-2026-883395`), so the figures above are the ones the system really
charges, not a spreadsheet estimate.

## 3. How the engine computes a B2B price

`price_party(segment=B2B)` (`apps/packages/services.py:219-300`):

1. **Base** = `PackagePricing.b2b_selling_price` — a stored, admin-approved number.
2. **Departure override**, if set, replaces the base (none is set on these departures).
3. **Price book**: the active B2B book covering the travel date. The global
   `B2B agency 2026` matches, and its single `BASE` rule applies **−8.00%**.
4. **Tax** 5% on the discounted base, then the flat 500.00 service fee.
5. **Floor check**: the net rate may not fall below `b2b_floor_price` unless the
   agency has `allow_below_cost` (BR-PRC-15 / BR-PRC-31). Here the floor equals the
   final cost (50,700.00 / 84,600.00), and the net is far above it, so nothing blocks.

There is **no upper bound anywhere**: no validation compares `b2b_selling_price` with
`b2c_selling_price`, and `PackagePricing` has no `clean()` for it (the only `clean()`
in `apps/packages/models.py` is on the hotel component). A B2B rate above retail is
therefore storable, publishable and bookable — which is what happened.

## 4. What the documents say

| Source | Statement | Reading |
|---|---|---|
| `PACKAGE_ENGINE.md` §6.8 | RESELLER: `net_rate = list_price × (1 − trade_discount)`; the agency then adds its own markup | The net rate is **derived from the list price** and is therefore below it |
| `PACKAGE_ENGINE.md` §6.8 | `atlas_revenue = net_rate − cost_amount`; Atlas invoices the agency at net rate | Agency revenue is a discounted share of the same list price |
| BR-PRC-15 / BR-PRC-31 | A B2B net rate may not fall below cost / floor | Only a **lower** bound exists |
| BR-PRC-30 | Cost, margin and supplier net rates are internal | Explains why staff do not see the mismatch in the portal |
| Seed `apps/core/management/commands/seed_demo.py:107,155` | `"b2b": Decimal("138000.00")` and `Decimal("168000.00")` | The B2B figure is a **hard-coded literal**, unrelated to the computed list price on line 564 |
| Seed `seed_demo.py:570` | `"b2c_selling_price": selling, "b2b_selling_price": spec["b2b"]` | List is derived from cost × markup; B2B is pasted in |

The seeded agency itself is a RESELLER (`billing_mode = "RESELLER"`,
`commission_pct = 8.00`), which is why the global B2B book carries an 8% rule. That
8% is applied *on top of* the already-inflated 138,000/168,000 base, so the rule
reduces a wrong number rather than producing a trade price.

## 5. Why the seeded agency price is higher than retail

Three facts combine:

1. **The B2B base is a placeholder literal.** 138,000 and 168,000 look like
   gross/rack figures typed into the seed, not trade rates. Nothing derives them from
   the cost sheet or from the list price.
2. **List price is cost × markup.** 50,700 × 1.24 = 62,868 and 84,600 × 1.26 =
   106,596, so the retail side is internally consistent and reproducible.
3. **No rule forbids B2B > B2C.** The only guard is the floor, and the floor is the
   cost. A mis-typed B2B figure therefore survives publication and reaches the agency
   portal, the agency quote API and the agency booking total.

## 6. Intentional or defect?

**Assessment: a data/configuration defect, not a code defect.**

- Against the documented commercial model (§6.8 RESELLER), a net rate above list is
  impossible: the formula starts from list and subtracts a discount. The seed
  violates the documented formula.
- No business rule is technically broken (only a floor is enforced), which is why
  nothing rejected it — that absence is itself a gap worth closing (D3).
- The pattern is identical on both packages (1.58× and 2.20×), so it is systematic
  seed data, not a one-off typo.
- It cannot be intentional in a RESELLER model: an agency paying more than the
  customer would never resell, and Atlas would book revenue it cannot justify.

The counter-argument — that 138,000/168,000 are the real intended net rates and the
**retail** prices are too low — is possible but would mean the cost-sheet markup
(24%/26%) is wrong instead. That is a commercial question only the owner can settle,
which is why this document does not pick a number.

## 7. Impact today

| Effect | Detail |
|---|---|
| Agency cannot resell | Agency pays 154,560.00 for a package the public buys at 106,596.00 |
| Wrong agency statement | The statement and credit ledger record the inflated net rate as Atlas revenue |
| Margin distortion | Reported B2B margin (69,960.00) is not a real trade margin; it is a data error |
| Quote API | `POST /api/v1/agency/quote/` returns the inflated price and signs it with an input hash, so the agency can hold a quote at that price |
| Booking | `ATL-2026-883395` was created at 162,788.00 and is a valid record; it must not be rewritten retroactively |
| Public side unaffected | B2C prices and customer totals are correct |

## 8. Options for owner approval

| Option | What changes | Numbers it produces | Effort | Risk |
|---|---|---|---|---|
| **A. Treat B2B as list × (1 − 8%)** (aligns with §6.8 and the existing rule) | Seed `b2b_selling_price` = `b2c_selling_price`; let the −8% BASE rule do the discount | CXB net 57,838.56 → total 61,230.49 (margin 7,138.56, 12.34%); BKK net 98,068.32 → total 103,471.74 (margin 13,468.32, 13.73%) | Seed edit + test | **APPROVED 2026-12-08 (Option A)**; implementation pending a separate instruction |
| **B. Keep 138,000/168,000 as the intended net rate** | Raise the B2C list above them, or record that these are group/rack rates outside the RESELLER model | Requires new list prices (owner-supplied) | Owner pricing decision | High; invalidates the cost-sheet markup story |
| **C. Add a guard** | Validation that a B2B rate may not exceed the B2C list price (unless a documented exception flag is set), plus a warning in admin | No price change by itself | Small code + migration-free validation + test | **NOT APPROVED** — not part of this decision; may be reconsidered separately |
| **D. Leave as-is** | No change; document that the demo agency rate is intentionally high | Current numbers | None | Keeps a commercially impossible quote in the demo |

**Approved position (2026-12-08):** **Option A only.** It restores the documented
RESELLER model using the discount that is already configured. Option C (an
upper-bound guard) was **not approved** and is not implied by Option A; it needs its
own decision. Option B would need new owner-supplied list prices, and D leaves a
knowingly wrong agency quote in place.

Option A does not touch the public B2C price, any existing booking, any invoice, any
statement already issued, or the B2B book and its −8% rule.

## 9. What must not change

- `ATL-2026-883395` (162,788.00) and its snapshots, invoice and statement lines are
  historical facts and stay untouched.
- The B2C prices (62,868.00 / 106,596.00) and the cost sheets are not in question.
- The B2B floor (cost) and the `allow_below_cost` rule are correct as designed.
- No migration is needed for A; C would be validation logic, not a schema change.

## 10. Guardrails honoured in this pass

- No `PackagePricing`, `PriceBook`, `PriceBookRule` or booking row was modified.
- No seed file was edited.
- No code, model or migration was changed.
- Both packages were read-only inspected; the totals quoted here come from the
  engine, not from arithmetic on a spreadsheet.

## 11. Decision record

| Decision | Options | Recommended | Owner answer |
|---|---|---|---|
| D1 — model for B2B | A list − 8% / B keep literals with new list / D leave | A | **APPROVED — Option A, 2026-12-08** |
| D2 — trade discount | 8.00% (configured) / other | 8.00% unless stated | **CONFIRMED — 8.00%, 2026-12-08** |
| D3 — upper-bound guard | C add validation / none | C | **NOT APPROVED — not part of this decision** |
| Existing agency booking | Keep as historical / re-issue | Keep | **CONFIRMED — preserved, not repriced** |
| Implementation | Separate execution instruction | — | **NOT AUTHORISED** |

## 12. How to reproduce these figures

```bash
.venv/bin/python manage.py shell -c "
from apps.packages.models import PackagePricing
for p in PackagePricing.objects.select_related('cost_sheet__version__package'):
    s = p.cost_sheet
    print(s.version.package.slug, s.final_cost, p.b2c_selling_price,
          p.b2b_selling_price, p.b2b_floor_price)
"
```

## 13. Scope of this document

This document records an approved policy and the analysis behind it. No price was
changed, no validation was added, no seed was edited and no existing booking was
touched. The decision is approved; the work is **not started** and needs a separate
execution instruction.
