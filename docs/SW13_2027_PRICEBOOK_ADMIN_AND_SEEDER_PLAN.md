# SW-13 — 2027 PriceBook Administration and Seeder Guardrail Plan

**Document ID:** PLAN-SW13-002
**Status:** Proposed — no book created, no seeder changed
**Date:** 2026-12-08
**Approval basis:** A-06-16 (Option A and Option B)
**Baseline:** `ae3119a`

---

## 1. What the model and the selector actually allow

| Field | Type / values | Notes for 2027 |
|---|---|---|
| `name` | free text | Must be distinct; the seeded names embed a literal year |
| `segment` | `B2C` or `B2B` | One book per segment |
| `currency` | 3-letter code | Must match the cost sheet currency (BDT) |
| `valid_from` / `valid_to` | dates, `valid_to >= valid_from` | Checked by `ck_pricebook_validity` |
| `date_scope` | `TRAVEL_DATE` or `BOOKING_DATE` | `TRAVEL_DATE` is correct for seasonal pricing |
| `priority` | small int, higher wins | Tie-break after agency specificity |
| `agency` | nullable FK | B2C **must** be null (`ck_pricebook_b2c_has_no_agency`); B2B may be null (global) or one agency |
| `is_active` | boolean | The only on/off switch; there is no draft state |
| rules (inline) | `kind`, `adjustment_pct`, `fixed_amount`, `priority`, departure-date range, `is_active` | One rule wins: PROMO > SEASONAL > BASE |

Selection order (`apps/pricing/services.py:111-150`): active → segment + currency →
validity on the travel date → sort by `-priority`, agency-specific before global,
date-scope match, `-valid_from`, `pk`.

**Consequence the owner must understand:** a price book carries **no base price**.
The base comes from the published version's approved cost sheet
(`apps/packages/services.py:250-261`). Creating a 2027 book makes the *existing
approved list price* applicable to 2027 dates; it does not define a new 2027 price.
A genuinely different 2027 price needs a new `PackageVersion` (BR-PRC-19) or a
`SEASONAL` rule inside the 2027 book.

## 2. Admin runbook — 2027 B2C book

Preconditions: the owner has supplied the 2027 price basis (D-1 in the readiness
document); staff are signed in as super admin at `/admin/`.

| Step | Action | Expected result |
|---|---|---|
| 1 | Open `/admin/pricing/pricebook/add/` | Empty form with the rule inline |
| 2 | Name `B2C default 2027` | Distinct from the 2026 book |
| 3 | Segment `B2C`, currency `BDT` | Matches resolution keys |
| 4 | `valid_from` 2027-01-01, `valid_to` 2027-12-31 | Covers the whole year, no overlap with 2026 |
| 5 | `date_scope` `TRAVEL_DATE`, priority `10` | Same priority as 2026 is safe: the windows do not overlap |
| 6 | Leave `agency` empty, `is_active` **unticked** | Saved but not yet serving coverage |
| 7 | Save, reopen, verify every field | The book exists and is inert |
| 8 | Tick `is_active`, save | Coverage is live immediately (no cache, no restart) |
| 9 | Run the coverage command (§5) | Every 2027 departure now resolves for B2C |

Add a `SEASONAL` rule only if the owner wants 2027 prices different from the current
list price; the rule's percentage is the owner's number, not a default.

## 3. Admin runbook — 2027 B2B book

| Step | Action | Expected result |
|---|---|---|
| 1 | Open `/admin/pricing/pricebook/add/` | Empty form |
| 2 | Name `B2B agency 2027`, segment `B2B`, currency `BDT` | — |
| 3 | Window 2027-01-01 … 2027-12-31, `TRAVEL_DATE`, priority `10` | — |
| 4 | `agency` empty for a standing rate, or a specific agency for a contracted rate | Both are supported; agency-specific outranks global |
| 5 | Add one `BASE` rule, `adjustment_pct` **−8.00** (the configured trade discount) | This is the approved discount mechanism, not a code constant |
| 6 | Save inactive, verify, then activate | Live immediately |
| 7 | Price a 2027 departure as the agency account | Net equals list × 0.92 |

If a book already has a B2B base equal to list **and** the rule applies −8%, the
result is a single discount. Do not set a reduced base *and* a discount rule — that
double-discounts (see the SW-08 spec).

## 4. Coverage verification

Run from the project root (read-only):

```bash
.venv/bin/python manage.py check_price_coverage --days 400
```

Expected after publication: `0 uncovered departures`. Expected before: the five 2027
departures listed with their dates and the newest book window.

Browser confirmation: open `/en/packages/bangkok-ayutthaya-five-days/?departure=11`
after activation — the price appears, the Book CTA returns, and the JSON-LD contains
an `Offer`.

## 5. Safe publication and rollback

| Situation | Action |
|---|---|
| Wrong window saved | Edit `valid_from`/`valid_to` and save; resolution changes on the next request |
| Book should stop applying | Untick `is_active`; coverage disappears immediately, no code deploy |
| Book created twice (duplicate) | Deactivate the wrong one; do **not** delete a book referenced by historical snapshots |
| A booking was created at a wrong price | Do not edit the booking. Follow the existing cancellation/refund process; snapshots are immutable |
| Rollback of the whole publication | Deactivate the 2027 B2C and B2B books; 2027 departures return to quote-only |

Rollback is a data action, not a deployment. It must be recorded in the audit log and
the decision register.

## 6. Seeder guardrail (Option B)

### Current behaviour

- `seed_demo._departures` (`seed_demo.py:584-596`) creates departures at
  `today + 3, 5, 8 weeks`, all `SCHEDULED`, half the seat capacity.
- `seed_demo._pricing` (`seed_demo.py:620-645`) creates `"B2C default 2026"` and
  `"B2B agency 2026"` with `date(today.year, 1, 1) … date(today.year, 12, 31)`.
- Nothing checks that the departures it creates can be priced.

### Proposed behaviour

1. **Pre-flight check before insert.** Compute the planned departure dates, then call
   `select_price_book` for B2C and for B2B (global) on each date. If any date has no
   coverage, raise `CommandError` with a table of date, package, missing segment and
   the newest book window — before any departure row is written.
2. **Explicit escape hatch.** `--allow-unpriced` downgrades the failure to a warning
   and prints the same table. It exists for demos that deliberately want quote-only
   departures; it is never the default.
3. **No automatic remedy.** The guardrail must not create, extend, activate or copy a
   price book. In particular it must not parameterise the year into the book name and
   create `B2C default 2027` on its own: an empty book would silently make the current
   list price applicable to 2027, which is exactly the automatic publication the
   approval forbids.
4. **Idempotent re-runs.** If departures already exist, the check still runs; an
   existing dataset that violates coverage fails loudly rather than being "topped up".

### Standalone command

New `apps/pricing/management/commands/check_price_coverage.py` (with the usual
`__init__.py` files):

| Aspect | Design |
|---|---|
| Scope | Future `SCHEDULED` and `ON_REQUEST` departures of published versions |
| Options | `--days N` (default 400), `--segment` (B2C, B2B or both), `--json` |
| Output | Table: package, departure date, status, B2C coverage, B2B coverage |
| Exit code | `0` all covered, `1` gaps found, `2` usage error |
| Writes | **None** — read-only |
| Use in CI | Runs after migrations against the test database; fails the build on gaps introduced by fixtures |

### Recommendation

**Both.** The seeder guard prevents the bad state from being created; the command
audits an existing database and can run in CI. The seeder alone cannot detect a live
database whose books were deactivated; the command alone cannot stop the seeder from
creating unbookable inventory.

### Tests (year-boundary and otherwise)

| Test | Scenario |
|---|---|
| `test_guard_fails_when_departure_crosses_year_end` | Today 2026-12-08, departures 2026-12-29 and 2027-01-12, only the 2026 book → failure listing 2027-01-12 |
| `test_guard_passes_when_next_year_book_exists` | A 2027 book covering the date → success |
| `test_guard_does_not_create_a_book` | Book count unchanged after a failed run |
| `test_allow_unpriced_warns_and_creates` | Flag set → rows created, warning emitted |
| `test_last_day_of_year_is_covered` | Travel 2026-12-31 resolves on a book ending 2026-12-31 |
| `test_first_day_of_next_year_is_not_covered` | Travel 2027-01-01 fails on the 2026 book |
| `test_leap_day_coverage` | Travel 2028-02-29 on a 2028 book |
| `test_command_exit_codes` | 0 covered, 1 gap, 2 bad option |
| `test_command_is_read_only` | No `PriceBook`, `PriceBookRule` or `PackageDeparture` rows change |

## 7. What this plan does not do

It does not create either 2027 book, does not activate a book, does not edit the
seeder, does not add the command, and does not publish any price. The 2027 values are
an owner input (D-1); they are not derivable from this plan.
