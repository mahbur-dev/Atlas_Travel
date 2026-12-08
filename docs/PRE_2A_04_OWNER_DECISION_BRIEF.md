# PRE-2A-04 — Owner Decision Brief (OD-04 and OD-05)

**Project:** Atlas — International Travel Package Marketplace
**Work item:** PRE-2A-04 — reference timezone and date boundaries
**Document:** PRE-2A-04-BRIEF
**Status:** **OD-04 AND OD-05 APPROVED 2026-12-06 — this brief remains the option record; implementation is not authorized**
**Date:** 2026-12-06
**Baseline commit:** `c34df8c51785dc3cdd70f47f4284a8c2a19af3f8`
**Authorities:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4, `docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` §3–§5, `docs/WP06_2A_OWNER_DECISIONS_REQUIRED.md` §OD-04/§OD-05, `docs/WP06_2A_GAP_AND_RISK_REPORT.md` §5.1

---

## 0. Approval record (2026-12-06)

**Approval authority:** project owner (owner authorization message dated
2026-12-06). No personal signature is recorded.

| Decision | Status | Approved wording |
|---|---|---|
| OD-04 — Reference timezone | **APPROVED 2026-12-06** | Recorded verbatim in `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 (OD-04 detail) and `docs/PHASE_06_OWNER_DECISIONS.md` §5 |
| OD-05 — Date-boundary rule | **APPROVED 2026-12-06** | Recorded verbatim in `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 (OD-05 detail) and `docs/PHASE_06_OWNER_DECISIONS.md` §5 |

All eight recommendations in this brief were approved: a single `Asia/Dhaka`
business timezone fixed in configuration, UTC storage and `TIME_ZONE="UTC"`
unchanged, a dedicated helper scoped to package discovery, departure-date
eligibility and booking cutoff, business date for "today", exact date = departure
start date, month = calendar month, no flexible window, and no rewrite of
existing rows. The recommendation labels below remain labels; they were accepted
by the owner rather than converted into engineering decisions.

This approval authorizes **policy only**. It does not authorize implementation,
and PRE-2A-04 still requires separate implementation authorization.

---

## 1. Why this brief exists

PRE-2A-04 cannot start until the owner decides two things:

1. **OD-04 — which timezone is the reference** for package dates and eligibility.
2. **OD-05 — which date-boundary rule** turns "today", a month filter and a
   departure date into an eligibility decision.

At the time this brief was prepared the owner had not decided either. Both were
approved on 2026-12-06 (§0), with the wording recorded in the decision register.
This document is retained as the record of the questions, the options, their
operational consequences and the engineering recommendations that were accepted.

---

## 2. Exact wording of the decisions

### 2.1 OD-04 — Reference timezone

Decision register §4 row **as recorded before the 2026-12-06 approval**
(historical wording; current status is APPROVED — see §0):

| ID | Decision | Status | Recommendation | Dependencies | Implementation boundary |
|---|---|---|---|---|---|
| OD-04 | Reference timezone | PENDING | `Asia/Dhaka` business helper with UTC storage | PRE-2A-04 | No global `TIME_ZONE` change; no destination time zones |

`docs/WP06_2A_OWNER_DECISIONS_REQUIRED.md` §OD-04, verbatim:

> **Question:** which timezone should define package date eligibility and cutoffs?
>
> Options:
>
> 1. Keep UTC globally.
> 2. Use a business timezone helper while retaining UTC storage.
> 3. Use destination time zones.
>
> Recommendation: option 2, with `Asia/Dhaka` unless the owner specifies
> another business timezone.

### 2.2 OD-05 — Date-boundary rule

Decision register §4 row **as recorded before the 2026-12-06 approval**
(historical wording; current status is APPROVED — see §0):

| ID | Decision | Status | Recommendation | Dependencies | Implementation boundary |
|---|---|---|---|---|---|
| OD-05 | Date-boundary rule | PENDING | Business date for "today"; calendar dates for departures | OD-04; PRE-2A-04 | Exact date = departure starts on that date; month = calendar month; no flexible window |

`docs/WP06_2A_OWNER_DECISIONS_REQUIRED.md` §OD-05, verbatim:

> **Question:** how should "today", month filters and departure eligibility be calculated?
>
> Options:
>
> 1. UTC date.
> 2. Business date for "today"; calendar date for departures.
> 3. Per-destination date.
>
> Recommendation: option 2.

### 2.3 The underlying technical questions these decisions subsume

`docs/WP06_2A_GAP_AND_RISK_REPORT.md` §5.1 records the same issues as open
technical questions. They are subsumed by OD-04/OD-05 and are **not** separate
owner decisions:

| ID | Question | Options | Status |
|---|---|---|---|
| Q-2A-03 | What reference timezone defines "today" and a past date? | (a) `Asia/Dhaka`; (b) site-configured operating timezone; (c) customer timezone | PENDING OWNER DECISION |
| Q-2A-04 | Does an exact date mean the departure starts on that date, or a travel window? | (a) exact start date; (b) departure within a week; (c) departure on or after the date | PENDING OWNER DECISION |

### 2.4 Exit condition for PRE-2A-04

`docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` §3:

> Business-timezone helper in place; UTC storage retained; boundaries tested at
> UTC and business midnight.

---

## 3. What the system does today (code-verified)

| Fact | Evidence |
|---|---|
| Django runs in UTC; timezone support is on | `atlas/settings.py:232` `TIME_ZONE = "UTC"`, `:234` `USE_TZ = True` |
| All date eligibility uses the **server's UTC date** | `timezone.localdate()`, used at every package, booking, inventory, pricing and quote date decision (full list in `PRE_2A_04_IMPLEMENTATION_READINESS.md` §3) |
| No business-timezone concept exists | no helper and no `ZoneInfo`, `zoneinfo`, `pytz` or `business_today` anywhere in `apps/` or `atlas/`; the only `Asia/Dhaka` string is the unused `User.timezone` default (`apps/accounts/models.py:38`) |
| A per-user timezone exists but is unused for eligibility | `apps/accounts/models.py:38` `timezone = models.CharField(max_length=64, default="Asia/Dhaka")` |
| A per-city timezone exists but is unused | `apps/destinations/models.py:71` `City.timezone = CharField(max_length=64, blank=True)` |
| No timezone is attached to a package, departure or booking | only the two fields above match `timezone = models` |
| No operating-timezone site setting exists | `SiteSetting.get(...)` is used only for `DEFAULT_CURRENCY`, `PAYMENT_GATEWAY`, `CHECKOUT_HOLD_MINUTES` |
| The documented cutoff rule is not implemented | `BR-AVL-03` (`departure_date >= today + booking_cutoff_days`) has no code: `booking_cutoff_days` appears nowhere in `apps/`; the A-06-11 controls are approved future scope |

**Consequence for a Dhaka-based business (UTC+6, no daylight saving).** Between
00:00 and 05:59 Asia/Dhaka the UTC date is still the previous day. With a UTC
reference:

- A departure dated **yesterday in Dhaka** still satisfies
  `departure_date >= UTC today` for up to six hours, so a departed departure can
  remain listed and instant-bookable.
- "This month" and "no earlier than the current month" validations evaluated in
  UTC disagree with the business calendar for six hours at each month boundary.
- A departure dated **today in Dhaka** is not lost, because the UTC date is
  behind, not ahead. The defect direction is "stale offers", not "missing
  offers", for a UTC+6 business.

This is the operational meaning of OD-04/OD-05 and of AC-2A-04, which
`docs/WP06_2A_ACCEPTANCE_CRITERIA.md` §8 currently lists as blocked with
"Timezone is `UTC` and owner intent for 'today' is not decided".

---

## 4. OD-04 — options, consequences, recommendation

| Option | What it means | Advantages | Disadvantages | Operational consequence |
|---|---|---|---|---|
| **A — keep UTC globally** | No helper; UTC date is the business date | No code change; nothing to test; no ambiguity | Bangladesh "today" is wrong by six hours every night; departed departures stay bookable until 05:59; month boundaries drift; AC-2A-04 cannot pass truthfully | Support and operations must explain why today's departures vanish from "past" and why yesterday's can be booked |
| **B — business-timezone helper, UTC storage** *(recommended)* | One helper resolves the business date in a fixed IANA zone; all datetimes stay UTC; no global `TIME_ZONE` change | Correct business date for eligibility, cutoffs and reports; one place to change; no data migration; does not disturb stored timestamps or other apps | A new concept to document and test; every existing `timezone.localdate()` site must be reviewed; a wrong default would need a follow-up fix | Sales, cutoffs and month boundaries match the Dhaka business day; overnight support sees the same date as the website |
| **C — destination time zones** | Eligibility follows each destination's local date | Most "local" feeling for multi-country travel | A departure can be "today" in two places at once; seats are shared across one departure; capacity, reports and cutoffs become per-row; requires decisions per destination and populated `City.timezone` data; already classified FUTURE-2A-02 with its own gate | A single departure could be simultaneously past for one customer and future for another; support cannot state one business date |

### 4.1 Sub-questions OD-04 does **not** answer

These are real ambiguities in the authoritative text. They must be answered
before implementation, either inside the OD-04 approval or explicitly deferred.

| # | Ambiguity | Why it matters |
|---|---|---|
| A1 | Is the reference zone **fixed** (`Asia/Dhaka`) or **configurable** (a `SiteSetting`, e.g. `BUSINESS_TIME_ZONE`)? | The register recommends `Asia/Dhaka`; `WP06_2A_OWNER_DECISIONS_REQUIRED.md` says "unless the owner specifies another business timezone". A fixed zone is simpler; a configurable one lets operations change it without a deploy but adds a setting, an admin field and a validation path |
| A2 | Does the helper apply **only** to package discovery, departure eligibility and booking cutoff (the register's wording), or to **every** date computation (quote expiry and numbering, FX `effective_date` defaults, inventory release, hotel date defaults, reports)? | The same `timezone.localdate()` pattern is used in 26 places across nine modules (full list in `PRE_2A_04_IMPLEMENTATION_READINESS.md` §3). Applying it only where specified leaves inconsistent dates in adjacent features; applying it everywhere is a wider behavioural change that must be approved |
| A3 | Does OD-04 govern **display** as well as eligibility? | Approved `BR-I18N-07` says display uses the destination timezone for travel dates and the user's timezone for account events, while the OD-04 boundary says "no destination time zones". Both cannot be implemented at once; this brief recommends eligibility/cutoff only, leaving display as-is until the destination-timezone work package |
| A4 | For a configurable zone with daylight saving (not Dhaka), are DST transitions in scope? | `Asia/Dhaka` has no DST; any other zone would need DST-boundary tests |

**Engineering recommendation (not an owner decision):** Option B with a fixed
`Asia/Dhaka` reference for the PRE-2A-04 scope only (package discovery,
departure eligibility, booking cutoff when it exists), implemented as one helper,
with a single documented setting seam so A1 can be revisited without touching
call sites. Leave display and destination time zones untouched.

**Approved 2026-12-06 as recommended** (OD-04 items 1–8), except that item 5
resolved A1 as *fixed in configuration*: no setting seam and no Admin-editable
zone is to be built.

---

## 5. OD-05 — options, consequences, recommendation

| Option | What it means | Advantages | Disadvantages | Operational consequence |
|---|---|---|---|---|
| **A — UTC date** | "Today" and month boundaries are UTC | Zero change | Same six-hour defect as OD-04 option A; inconsistent with any Dhaka business calendar; AC-2A-04 blocked | Yesterday's departure bookable until 05:59 |
| **B — business date for "today", calendar dates for departures** *(recommended)* | "Today" = business date; an exact requested date matches a departure whose start date equals it; a month matches departures in that calendar month | Matches how a travel business sells; exact-date and month semantics are simple and explainable to customers; testable at both midnights | Every eligibility site must use the helper; fixtures and tests that build dates from `localdate()` must be reviewed | "Today" on the site always equals today in Dhaka; a customer asking for 14 March sees departures that start on 14 March |
| **C — per-destination date** | Each result is judged against its destination's local date | Locally intuitive per row | One departure, two "todays"; filtering, pagination and counts become ambiguous; needs populated city timezones; FUTURE-2A-02 territory | Inconsistent result sets and support confusion |

### 5.1 Sub-questions OD-05 does **not** answer

| # | Ambiguity | Why it matters |
|---|---|---|
| B1 | Does an exact date match **departure start date only**, or any date inside the travel window? | The register says "departure starts on that date", which excludes matching a date in the middle of a trip; this should be confirmed because it changes what customers see for long itineraries |
| B2 | Is month matching by **departure start date** only? | Same reason; the API's month filter compares `departure_date` |
| B3 | Does "no flexible window" also forbid an "on or after" interpretation? | The register says no flexible window; the gap report listed "on or after" as an option, so the approved answer should state that "on or after" is **not** chosen |
| B4 | At what instant does a cutoff day flip: business midnight (00:00 Asia/Dhaka) or a configured hour? | Booking cutoff is not implemented (A-06-11/FUTURE-2A-01). PRE-2A-04 only supplies the date helper; the flip instant matters when cutoff is built, and should be stated now to avoid a second decision later |
| B5 | Are existing bookings, quotes and departures re-evaluated under the new rule? | Recommended: no. Date columns store dates, not instants, so no data conversion is needed; only new eligibility checks change. This must be stated so nobody rewrites historical rows |

**Engineering recommendation (not an owner decision):** Option B — business
date for "today"; an exact date matches the departure that **starts** on that
date; a month matches all departures that start in that calendar month; no
flexible window and no "on or after"; existing rows unchanged.

**Approved 2026-12-06 as recommended** (OD-05 items 1–7).

---

## 6. Precise questions requiring an owner answer

The owner can answer these in one message. Each answer maps to a decision or a
named ambiguity above.

| # | Question | Maps to | Approved answer (2026-12-06) |
|---|---|---|---|
| Q1 | Which reference timezone governs package date eligibility and cutoffs: UTC, a single business timezone, or destination time zones? | OD-04 (options A/B/C) | A single business timezone (option B) |
| Q2 | If a single business timezone: is it `Asia/Dhaka`, or another named zone? | OD-04 / A1 | `Asia/Dhaka` |
| Q3 | Must that zone be changeable by operations without a deploy (a site setting), or fixed in configuration? | A1 | Fixed in project configuration; no Admin-editable site setting |
| Q4 | Does the business-date rule apply only to package discovery, departure eligibility and booking cutoff, or to every date computation (quote expiry and numbering, price-book `effective_date`, inventory release, hotel defaults, reports)? | A2 | Only package discovery, departure-date eligibility and booking-cutoff calculations; unrelated date computations are unchanged unless separately authorized |
| Q5 | Does the decision change customer-facing **display** of dates, or only eligibility? (Approved `BR-I18N-07` mentions destination-timezone display; the OD-04 boundary excludes destination time zones.) | A3 | Eligibility only; destination-timezone display remains a separate concern under the existing internationalization requirements |
| Q6 | Confirm the date rule: "today" = business date; an exact date matches a departure that **starts** on that date; a month matches departures starting in that calendar month; no ±N window and no "on or after". | OD-05 / B1–B3 | Confirmed exactly as stated |
| Q7 | When booking cutoff is eventually implemented (A-06-11, FUTURE-2A-01), should the cut-off day flip at business midnight? PRE-2A-04 would not implement cutoff. | B4 | Yes — cutoff boundaries use business midnight when the feature is implemented; PRE-2A-04 does not implement cutoff |
| Q8 | Confirm that existing bookings, quotes and departures are **not** re-evaluated or rewritten. | B5 | Confirmed — no rewrite and no retrospective re-evaluation |

If any answer is "defer", PRE-2A-04 stops at the helper and its tests; the
deferred part stays blocked and is recorded as such.

---

## 7. What approval would authorize (and what it would not)

Approval of OD-04 and OD-05 would authorize PRE-2A-04 to:

- add one business-timezone helper and replace the in-scope date computations
  with it;
- add boundary tests at UTC midnight and business midnight;
- update the affected documentation statements.

It would **not** authorize: any global `TIME_ZONE` change, any stored-datetime
conversion, any model or migration change, any destination timezone, any
booking-cutoff implementation (A-06-11/FUTURE-2A-01), any `ON_REQUEST` change
(PRE-2A-01), any allotment or rooms change (PRE-2A-02/03), or any WP06.2a
discovery implementation (G2).

---

## 8. Documented inconsistency found while preparing this brief

`docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` §3 names the PRE-2A-04 technical
evidence as "T-02 (boundary tests)", but
`docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §8 defines **T-02** as the
"Index check: `EXPLAIN` for inventory/reservation/allotment/departure".
Boundary tests are a PRE-2A-04 exit condition, not a T-* item. This is a
documentation identifier collision, not an owner decision; it is recorded here
and in `PRE_2A_04_IMPLEMENTATION_READINESS.md` §8 so the evidence naming is not
silently propagated.

## 9. Non-authorization statement

This brief records options and an engineering recommendation. It does not
approve OD-04, OD-05 or PRE-2A-04, does not change any code, model, migration,
setting or test, and does not authorize WP06.2a.

**END OF PRE-2A-04 OWNER DECISION BRIEF — OD-04 AND OD-05 APPROVED 2026-12-06; IMPLEMENTATION STILL REQUIRES SEPARATE AUTHORIZATION.**
