# WP06.2a — Package Accommodation Discovery Acceptance Criteria

**Project:** Atlas — International Travel Package Marketplace
**Work package:** WP06.2a — Package Accommodation Discovery
**Document:** WP06.2A-AC
**Status:** **PROPOSED ACCEPTANCE CRITERIA — NOT AUTHORIZED FOR IMPLEMENTATION**
**Date:** 2026-12-06
**Gate:** G2 — **NOT SUBMITTED**

These criteria are proposed for a future G2 gate. They are not evidence that
anything was implemented or tested. No test listed here has been run as part of
this planning task.

---

## 1. How to read this document

- **DECIDED** criteria derive from an approved owner decision or an existing
  binding rule.
- **PROPOSED** criteria are this specification's recommended testable wording
  and need G2 approval.
- **PENDING** criteria cannot be finalized until the named owner or technical
  question is resolved.
- **EXISTING BEHAVIOUR** criteria protect verified current behaviour.

A criterion is passed only when its stated measurement is satisfied with
evidence. A planning document, a code review or a screenshot of a different
build is not acceptance evidence.

---

## 2. Gate conditions

G2 may be submitted only when all of the following are documented:

| Gate item | Required evidence | Status |
|---|---|---|
| Scope | A-06-8, A-06-9, A-06-10 and A-06-13 quoted with their correct interpretation | Available |
| Design | This acceptance set, technical spec, data/query design, gap/risk report and readiness assessment reviewed | Produced |
| Unresolved matters | Requested rooms, `ON_REQUEST` booking contradiction, timezone and date-price display explicitly decided or explicitly deferred | **PENDING OWNER DECISION** |
| Query budgets | New budgets stated and approved for discovery with date/party | **PENDING APPROVAL** |
| Schema | Confirmation that no migration is needed for the approved scope, or a separate schema work package | **PENDING DECISION** |
| Regression | WP06.1 and standalone hotel protections named | Available |
| Authorization | Explicit owner statement that WP06.2a implementation may start | **NOT GIVEN** |

---

## 3. Functional acceptance criteria

| ID | Criterion | Measurement | Basis |
|---|---|---|---|
| AC-2A-01 | Discovery accepts destination, date or month, adults, children and rooms | All five inputs are accepted by the server; an integration test posts each combination and asserts a 200 page or documented validation error | A-06-9 |
| AC-2A-02 | Only published packages are discoverable | A published package with a published current version appears; a draft package, a package with a draft current version and an archived version never appear | Existing `package_queryset` stability |
| AC-2A-03 | Only eligible departures count | A package with no future departure in the requested date/month is excluded from date results, not shown as available | A-06-9 |
| AC-2A-04 | Date matching is exact for an exact date and monthly for a month | A departure on the requested date appears; a departure one day earlier or later does not; every departure in the requested month appears in month mode | **PROPOSED** |
| AC-2A-05 | Party matching honours adults and children | A party that exceeds seat capacity is excluded; a party that fits seats but not rooms is excluded; the accepted party is shown with its actual matched departure | A-06-9 |
| AC-2A-06 | Every hotel night must be sellable | A package with one short night is excluded or shown `SOLD_OUT` for that departure; no partial stay is offered | BR-AVL-12 |
| AC-2A-07 | Stop-sell makes the stay unsellable in discovery | A stop-sell night yields `SOLD_OUT` for that departure; discovery does not override it | Existing inventory rule |
| AC-2A-08 | Package allotments are included in package capacity | A package whose own allotment is the only remaining source is discoverable and its sellable parties include the allotment | **PROPOSED**; current detail omits it |
| AC-2A-09 | `ON_REQUEST` is never presented as instant | An `ON_REQUEST` departure renders `On request — confirmation required` and an enquiry CTA; no `Book now`, `Instant` or confirmed badge appears | A-06-10, BR-AVL-06 |
| AC-2A-10 | Instant and enquiry states are distinguishable | A scheduled departure shows an instant CTA; an `ON_REQUEST` departure shows an enquiry CTA; both states appear in the API envelope | A-06-10 |
| AC-2A-11 | Availability is truthful | Every result state maps to a documented ledger condition; no live supplier or GDS claim appears; no state is invented from a missing record | A-06-12 |
| AC-2A-12 | Price display is honest | A card shows a from-price with a "from" qualifier or `Price on request`; a zero, a party total without a price call and a B2B price in a B2C response are failures | Existing pricing rules |
| AC-2A-13 | Accommodation components are discoverable | Hotel, star rating, room type, nights and meal plan are rendered from `PackageHotelComponent`; no invented facility or board is shown | A-06-13 |
| AC-2A-14 | Component filters use real data | A star, room type, meal-plan or facility filter excludes non-matching packages and returns only packages whose actual components match | **PROPOSED** |
| AC-2A-15 | Standalone hotels remain reachable | `/hotels/`, hotel detail, hotel availability, hotel price and hotel booking still work; no route, permission or workflow is removed | A-06-8 preservation |
| AC-2A-16 | WP06.1 remains accepted | Unified search grouping, preview cap, autocomplete and visibility tests still pass; no WP06.1 page is rewritten | Preservation |
| AC-2A-17 | Empty and unavailable states are distinct | No-match, no-departure, party-too-large and sold-out states render different messages and do not claim availability | **PROPOSED** |
| AC-2A-18 | No review, map or activity marketplace appears | No review filter, review aggregate, map UI, activity marketplace or external search provider is present | A-06-2, A-06-13 |
| AC-2A-19 | No supplier inventory authority is introduced | No GDS, channel-manager or supplier confirmation call exists in the code path; no supplier state is displayed | A-06-14 |
| AC-2A-20 | Requested rooms is not silently faked | If the rooms decision is unresolved, the rooms control is absent or explicitly disabled with an honest message; it is not accepted and ignored | **PENDING OWNER DECISION** |

---

## 4. Non-functional acceptance criteria

| ID | Criterion | Measurement | Basis |
|---|---|---|---|
| AC-2A-21 | No N+1 on discovery | With 20 candidate packages, discovery executes at most the approved budget; no per-package, per-departure or per-night `sellable_rooms` loop | Query design |
| AC-2A-22 | Query budgets are met | Package list without date/party stays at most 12 queries; with date/party at most the approved budget; autocomplete at most 6; package detail at most 20 unless a new approved budget exists | WP-05.7 plus new approval |
| AC-2A-23 | Indexes are used | `EXPLAIN` for departure date/status and room-type/stay-date aggregates shows the documented indexes; no full table scan of `RoomInventoryDay` or `RoomReservation` on a realistic fixture | Data design |
| AC-2A-24 | Visibility is enforced server-side | A client-supplied draft slug, unpublished version or inactive hotel cannot be returned by altering query parameters | Security |
| AC-2A-25 | No internal cost or PII leaks | Response bodies and HTML contain no `cost_per_night`, `final_cost`, markup, margin, B2B floor, passport, traveller or contact PII | Security |
| AC-2A-26 | B2B isolation holds | Agency A's price book or allotment changes do not alter Agency B's response; a B2C response never contains an agency-specific price | Existing agency rules |
| AC-2A-27 | Invalid input is a clean error | A malformed date, invalid month, negative party or unknown destination returns the standard envelope with field details and no stack trace | Existing error contract |
| AC-2A-28 | Throttling remains in place | Discovery and availability use the existing search/quote scopes; a burst returns 429, not an unthrottled success | Existing API rules |
| AC-2A-29 | English and Bengali parity | Every new label has a Bengali translation; missing Bengali content falls back to English; the language switch preserves the query and date/party state | Existing i18n rules |
| AC-2A-30 | Responsive layout has no overflow | At 360, 390, 768, 1024 and 1440 pixels, no horizontal overflow and no console error occurs on the package discovery and detail journeys | WP06.1 QA baseline |

---

## 5. Explicit test cases

The following are proposed test cases. **None has been run for WP06.2a.**

| ID | Setup | Action | Expected |
|---|---|---|---|
| TC-2A-01 | Published package with a published version, one future SCHEDULED departure with seats and rooms | `GET /packages/?departure_date=<date>&adults=2&children=0` | 200; the package appears once; date, duration and accommodation are correct |
| TC-2A-02 | Same package but departure is `ON_REQUEST` | Same request | Package appears; state is `ON_REQUEST`; CTA is enquiry; no `Book now` text |
| TC-2A-03 | Same package but departure is `CANCELLED` | Same request | Package is excluded; no availability promise |
| TC-2A-04 | Departure one day before the requested date | Exact-date request | Package is excluded |
| TC-2A-05 | Departure in the requested month, different day | Month request | Package appears with that departure |
| TC-2A-06 | Departure with one seat party and a 2-adult party | Request 2 adults | Package is excluded or sold out; no over-capacity result |
| TC-2A-07 | Seats sufficient, but one hotel night has zero sellable rooms | Request | Package is excluded; `SOLD_OUT` on direct detail; no partial stay |
| TC-2A-08 | Stop-sell on the second of three nights | Request | Package is not available; discovery does not override stop-sell |
| TC-2A-09 | Package's own `PACKAGE` allotment has the only remaining rooms | Request | Package's capacity includes the allotment; it is not omitted |
| TC-2A-10 | Draft package, draft version and archived version fixtures | Search by their names | None appears in page, API or autocomplete |
| TC-2A-11 | Published package with no approved `PackagePricing` | Request | `Price on request`; no 500, no zero price |
| TC-2A-12 | Package with a departure `price_override` | List and detail | List shows the cost-sheet from-price; detail shows the override-based price with the real breakdown |
| TC-2A-13 | Package with hotel A (4-star, DLX, MAP) and hotel B (3-star, STD, CP) | Filter 4-star + MAP | Only the package with hotel A matches |
| TC-2A-14 | Two packages, one with a future departure, one without | Date search | Only the package with a future departure appears |
| TC-2A-15 | Request rooms=3 where the model cannot persist requested rooms | UI submission | The control is not silently accepted; the owner decision is reflected honestly |
| TC-2A-16 | 20 published packages in the fixture | Discovery page | Query count is within the approved budget; no repeated per-package availability query |
| TC-2A-17 | Malformed `departure_date=2026-13-40` | Request | 400/422 with field detail; no traceback; no partial results |
| TC-2A-18 | Past date | Request | Validation message; no package is presented as bookable |
| TC-2A-19 | Agency member requests a B2B price view | Request | Agency price only for that agency; B2C response contains no agency price |
| TC-2A-20 | Bengali active language | Request | All new labels render in Bengali; missing value falls back to English |
| TC-2A-21 | 360-pixel viewport, date/party filters open | Render discovery and detail | No horizontal overflow; no console error; controls remain operable |
| TC-2A-22 | Standalone hotel booking fixture | Run the existing hotel tests | All pass unchanged; no route or permission removed |
| TC-2A-23 | `/hotels/` after the change | Open hotel search and detail | Standalone pages, availability and booking work as before |
| TC-2A-24 | WP06.1 unified search and autocomplete fixtures | Run the accepted tests | Grouping, preview cap, autocomplete, visibility and URL state still pass |
| TC-2A-25 | Published package with no hotel components | Discovery | Documented seat-only or excluded state; no fake hotel availability |
| TC-2A-26 | Package component hotel is `INACTIVE` | Discovery | No public hotel result and no published-package claim; package handling follows the approved component rule |
| TC-2A-27 | Price book missing | Detail price path | `Price on request`; no exception page |
| TC-2A-28 | `ON_REQUEST` direct booking POST | Attempt instant booking | The current defect is documented; WP06.2a discovery must not claim this path is safe |
| TC-2A-29 | Audit that no migration exists | `git diff` and migration check | No migration or model change is part of WP06.2a |
| TC-2A-30 | Docs verification | `scripts/verify_docs.py docs` | No structural problem in the documentation set |

---

## 6. Evidence required at G2 completion

| Evidence | Requirement |
|---|---|
| Test suite | Full suite result with pass/skip counts; no new failure and no weakened assertion |
| Query budgets | Captured query counts for package list without and with date/party, autocomplete, package detail and unified search |
| API contract | OpenAPI diff showing only additive parameters and no removed field |
| Browser QA | Five viewports, screenshots per journey step, overflow measurements, console log, zero console errors |
| Regression | WP06.1 acceptance tests, standalone hotel search/detail/booking tests and immutability tests pass |
| Security | Server-side visibility, PII/cost leak and B2B isolation checks |
| i18n | Bengali catalogue updated; untranslated-label check is zero for new strings |
| Data | No unauthorized migration; if one exists, it belongs to a separately approved work package and is not part of this evidence |
| Archive | Fresh source and QA evidence archives with SHA256, labeled as WP06.2a, not as a Phase 06 baseline |

---

## 7. Definition of done and not done

WP06.2a is done only when every approved criterion has evidence and the owner
has accepted the delivered result.

It is **not done** if any of the following is true:

- a requested-rooms control is accepted but ignored;
- `ON_REQUEST` still shows an instant CTA or confirmed state;
- a package is shown as available when one hotel night is not sellable;
- discovery makes a per-package or per-night availability query loop;
- the query budget is met only by caching responses across requests without
  an approved caching decision;
- standalone hotel pages or booking are changed, disabled or removed;
- WP06.1 is rewritten or its acceptance evidence is discarded;
- a migration, price rule, booking state or supplier integration is smuggled
  into the change;
- test assertions are weakened to make the suite green;
- documentation claims availability or confirmation that the ledger cannot
  prove.

---

## 8. Criteria that cannot pass yet

| Criterion | Blocker | Required resolution |
|---|---|---|
| AC-2A-01 (rooms input) | Requested rooms cannot be persisted or honoured end to end | **PENDING OWNER DECISION** |
| AC-2A-09 (ON_REQUEST) | Current booking path accepts `ON_REQUEST` as instant | **PENDING OWNER DECISION** on a separate booking-eligibility work package or an amended WP06.2a scope |
| AC-2A-04 (exact date) | The owner-approved business timezone (`Asia/Dhaka`) is not implemented; the code still uses the UTC date | **RESOLVED 2026-12-06** (OD-04/OD-05 approved); PRE-2A-04 implementation pending |
| AC-2A-22 (budgets) | No approved discovery budget yet | **PENDING APPROVAL** |
| AC-2A-08 (allotment capacity) | Current detail omits the package's own allotment | **PROPOSED FIX**, needs approval |
| AC-2A-12 (date-specific card price) | No approved bulk price resolution | **PENDING TECHNICAL INVESTIGATION** |
| AC-2A-25 (component-less package) | No owner rule for seat-only packages in accommodation discovery | **PENDING OWNER DECISION** |

These blockers must be resolved or explicitly deferred in writing before G2
can pass. They are not permission to implement a workaround.

**END OF ACCEPTANCE CRITERIA — NO TEST HAS BEEN EXECUTED FOR WP06.2a.**
