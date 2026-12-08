# API Contract Reconciliation — PRE-2A-05

**Project:** Atlas — International Travel Package Marketplace
**Work item:** PRE-2A-05 — API contract reconciliation (reclassified from OD-10)
**Document:** PRE-2A-05 / T-06 evidence
**Status:** COMPLETE — documentation correction only; no endpoint behaviour changed
**Date:** 2026-12-06
**Baseline commit:** `cca972f` (HEAD at the start of PRE-2A-05)
**Authoritative sequence:** `docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md`
**Decision authority:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §5 (OD-10 reclassified; no owner decision required)

---

## 1. Purpose

`docs/API_CONTRACTS.md` revision 1.2 documented parameters and request-body
fields that the shipped API does not implement. A client following the
document would send filters that are silently ignored and body fields that are
silently dropped, and would receive a response with keys the document did not
describe.

PRE-2A-05 reconciles the document with the implementation and records the
precise implemented-versus-documented list required by technical evidence
**T-06**. It is the first item in the approved prerequisite sequence and blocks
`WP06.2A-DISC`.

## 2. Scope and boundaries

| In scope | Out of scope |
|---|---|
| Correct false parameter/body claims in `docs/API_CONTRACTS.md` | Implementing any undocumented filter |
| List implemented vs documented parameters and body fields (T-06) | Any serializer, service, model, migration or view change |
| Contract tests that fail if document and code diverge | Adding new endpoints or new response fields |
| Record deferred filters and their destination work package | Reconciling booking, quote, payment, refund, document and partner bodies (their WP-05.4 §0 statements stand unchanged) |
| Record the schema-snapshot limitation | Regenerating `docs/openapi-wp054.yaml` or adding a drift gate |

**Chosen remediation option: A** from `docs/WP06_2A_REMEDIATION_PLAN.md` §5.6 —
correct the documentation now; add filters only with implementation and tests,
additively, under a separate gate. Options B (implement every documented
filter now) and C (delete the capability claims without recording them) were
rejected: B expands the work beyond this prerequisite, C loses approved planned
capability without an owner decision.

## 3. Method

1. Read the endpoint implementations and their serializers/services:
   `apps/packages/api_views.py`, `apps/packages/api_serializers.py`,
   `apps/packages/services.py`, `apps/hotels/api_views.py`,
   `apps/hotels/services.py`, `apps/destinations/api_views.py`,
   `apps/destinations/services.py`, `apps/packages/api_urls.py`.
2. Generated the OpenAPI 3.1 schema from the code with
   `python manage.py spectacular` and read the price request component.
3. Compared each documented parameter and body field with the code, one
   endpoint at a time.
4. Corrected `docs/API_CONTRACTS.md` to the implemented surface, naming
   planned-but-unimplemented parameters explicitly instead of deleting them.
5. Added contract tests in `tests/test_api_contract.py` that read the corrected
   document and assert it equals the implementation.

No source, model, migration, settings, template or fixture was edited.

## 4. `GET /packages` — parameters

| Parameter | Documented (1.2) | Implemented | Action |
|---|---|---|---|
| `q` | ✅ | ✅ name, bilingual name, summary, destination name, code | kept |
| `destination` | ✅ | ✅ destination slug | kept |
| `theme` | ✅ repeatable | ✅ single `PackageType` value, not repeatable | corrected: not repeatable |
| `package_type` | — | ✅ alias of `theme` | added to the document |
| `duration_min` / `duration_max` | ✅ | ✅ digits only, else ignored | kept |
| `ordering` | `price`, `-price`, `popularity`, `-created_at`, `duration` | `recommended`, `price_asc`, `newest`, `duration`; unknown → `recommended` | corrected to the accepted values |
| `sort` | — | ✅ alias of `ordering` | added to the document |
| `country` | ✅ | ❌ ignored | recorded as not implemented |
| `price_min` / `price_max` | ✅ | ❌ ignored (`search_packages` accepts the arguments but the view never passes them and the service does not filter on them) | recorded as not implemented |
| `star_rating` | ✅ | ❌ ignored | recorded as not implemented |
| `departure_from` / `departure_to` | ✅ | ❌ ignored | recorded as not implemented |
| `pax` | ✅ | ❌ ignored | recorded as not implemented |

`ordering=price_asc` is accepted but is not price ordering: it maps to
`sort_order, name` (`apps/packages/services.py`, orderings map). The document
now says so instead of implying price ordering.

## 5. `POST /packages/{slug}/price` — request body

| Field | Documented (1.2) | Implemented (`PackagePriceRequestSerializer`) | Action |
|---|---|---|---|
| `departure_date` | ✅ required | ✅ required `DateField` | kept |
| `adults` | ✅ | ✅ 1–50, default 2 | kept |
| `children` | — | ✅ 0–50, default 0 | added to the document |
| `parties` | — | ✅ 1–50, default 1 | added to the document |
| `coupon_code` | ✅ | ✅ max 32, optional | kept |
| `currency` | ✅ | ✅ max 3, optional | kept |
| `children_ages[]` | ✅ | ❌ ignored | recorded as not accepted |
| `infants` | ✅ | ❌ ignored | recorded as not accepted |
| `addon_ids[]` | ✅ | ❌ ignored | recorded as not accepted |

The price service prices whole package parties, so child ages and add-on ids
have no meaning yet; `children` is a count, not a list of ages. Documented as
not accepted rather than left ambiguous.

## 6. `POST /packages/{slug}/price` — response

| Key | Documented (1.2) | Implemented | Action |
|---|---|---|---|
| `currency` | ✅ | ✅ | kept |
| `package` | — | ✅ `{slug, name}` | added |
| `departure` | — | ✅ `{public_id, departure_date}` | added |
| `availability` | — | ✅ `{sellable_parties, sellable_passengers}` | added |
| `pax` | `{adults, children, infants}` | `{adults, children, parties}` | corrected |
| `package_lines[]` | `{code, label, quantity, unit_amount, total_amount}` | `{code, quantity, unit_amount, total_amount}` | corrected: no `label` |
| `addon_lines` | ✅ | ❌ | removed from the example |
| `discounts` | ✅ | ✅ `[]` or `[{code, amount}]` | kept |
| `taxes[]` | `{code, rate, amount}` | `{code, rate, amount}` (`PKG-TAX`) | kept |
| `service_fee` | ✅ | ✅ `{label, amount}` | kept |
| `totals` | includes `base_grand_total` | `{subtotal, discount, tax, service_fee, grand_total, currency}` | corrected |
| `fx_rate` | ✅ | ❌ | removed from the example |
| `input_hash` | ✅ | ✅ | kept |

## 7. `GET /packages/{slug}/availability` — parameters

| Parameter | Documented (1.2) | Implemented | Action |
|---|---|---|---|
| `month` | ✅ `YYYY-MM` | ✅ `YYYY-MM`, validated, 400 on a bad month | kept, validation now stated |
| `adults` | — | ✅ default 2; triggers capacity calculation | added |
| `children` | — | ✅ default 0 | added |
| `date` | — | ✅ only signals "compute capacity"; it is not a date filter | added, with that limit stated |

## 8. `GET /hotels` — parameters

| Parameter | Documented (1.2) | Implemented | Action |
|---|---|---|---|
| `q` | ✅ | ✅ name (EN/BN), destination, city, address | kept |
| `destination` | ✅ | ✅ | kept |
| `star_rating` | ✅ `star_rating[]` | ✅ comma list, **minimum** value used as a floor | corrected: floor, not a set match |
| `min_star` | — | ✅ ignored when `star_rating` is sent | added |
| `facility` | ✅ `facility[]` | ✅ repeatable slug, ANDed | kept |
| `property_type` | — | ✅ | added |
| `min_price` / `max_price` | ✅ | ✅ bounds on the lowest active room price | kept |
| `sort` / `ordering` | ✅ `sort` | ✅ `recommended`, `price_asc`, `price_desc`, `rating`, `name` | corrected |
| `check_in`, `check_out`, `adults`, `rooms`, `children_ages[]`, `meal_plan[]`, `refundable` | ✅ on the list endpoint | ❌ ignored; per-night availability lives on `/hotels/{slug}/availability/` | recorded as not implemented |

## 9. Hotel availability and hotel price

| Item | Documented (1.2) | Implemented | Action |
|---|---|---|---|
| `GET /hotels/{slug}/availability` | required `check_in`, `check_out`, `adults`, `rooms`; optional `children_ages[]` | `check_in`, `check_out` required; `adults` default 2, `children` default 0, `rooms` default 1; no `children_ages` | corrected |
| `POST /hotels/{slug}/price` body | `room_type_id`, `meal_plan_id`, `check_in`, `check_out`, `rooms`, `adults`, `children_ages[]`, `extra_beds`, `coupon_code`, `currency`, `market` | `room_type_id` (or `room_type_public_id`), `meal_plan_id` (or `meal_plan_code`), `check_in`, `check_out`, `rooms`, `adults`, `children`, `coupon_code`, `currency` | corrected; `children_ages`, `extra_beds`, `market` recorded as not accepted |
| `POST /hotels/{slug}/price` response | `room_type.id`, `stay.rooms`, `pax.infants`, `pax.extra_beds`, `nightly_lines[].rate_id/.season`, `child_policy`, `totals.base_grand_total` | `room_type.public_id`, no `stay.rooms`, `pax{adults, children, rooms}`, `nightly_lines[].rate`, `stay_charges`, `totals.currency` | example replaced with the implemented shape |
| `GET /hotels/{slug}/rooms/{room_type_id}/calendar` | path parameter `room_type_id` | path parameter is the room type's `public_id`, trailing slash | corrected |

Extra beds are computed from the party and the room's `max_adults`; the client
cannot request a number of extra beds, so `extra_beds` is not accepted.

## 10. `GET /destinations` — parameters

| Parameter | Documented (1.2) | Implemented | Action |
|---|---|---|---|
| `q` | ✅ generic search | ✅ name, country, city and short description, English and Bengali | corrected |
| `country` | ✅ | ✅ ISO2, case-insensitive | kept |
| `domestic` | — | ✅ `1`/`true`/`0`/`false` | added |
| `featured` | ✅ | ✅ `1`/`true`/`0`/`false` | kept |
| `category` | — | ✅ category slug | added |

## 11. Schema snapshot limitation

`docs/openapi-wp054.yaml` is a committed snapshot from WP-05.4. Measured at
`cca972f`, the generator output differs from it by **346 diff lines**, and the
snapshot does not contain `/api/v1/search/autocomplete/`. No test compares the
snapshot with the generator, so revision 1.2's claim that "CI fails if the
generated schema differs from the committed one" was false and has been
corrected in `docs/API_CONTRACTS.md` §10.

Regenerating the snapshot and adding a drift gate are **not** part of PRE-2A-05:
the snapshot is a WP-05.4 artefact, and regenerating it would mix an unrelated
generated diff into this prerequisite. Recorded here as a known limitation and
a candidate follow-up.

The generated schema is still used as a contract oracle inside
`tests/test_api_contract.py`: the package price request component must equal the
serializer fields and the documented body.

## 12. Contract tests

Added to `tests/test_api_contract.py`:

| Test | What it asserts |
|---|---|
| `test_documented_package_list_parameters_are_the_implemented_set` | The document's implemented and not-implemented package parameter lists equal the expected sets, and every implemented parameter changes the result as documented |
| `test_documented_but_planned_package_filters_are_ignored` | Every documented-as-planned package filter returns 200 and the unfiltered total |
| `test_documented_package_price_body_matches_serializer_and_openapi` | Documented body == `PackagePriceRequestSerializer` fields == generated OpenAPI component properties |
| `test_documented_package_price_response_matches_the_payload` | The documented response example parses and its key sets equal the rendered payload's key sets |
| `test_documented_but_unaccepted_price_fields_are_ignored` | `children_ages`, `infants` and `addon_ids` do not change `pax` or the totals |
| `test_documented_hotel_list_parameters_are_the_implemented_set` | Documented hotel parameter lists equal the expected sets; implemented ones filter; planned ones are ignored |
| `test_documented_hotel_price_body_and_unaccepted_fields` | Documented hotel body == expected set; `extra_beds`, `market`, `children_ages` and `infants` do not change totals |

The tests read `docs/API_CONTRACTS.md` directly, so editing the document
without editing the code (or the reverse) fails the suite. This is the guard
that revision 1.2 lacked.

## 13. Deferred items and their destination

| Deferred item | Belongs to |
|---|---|
| Package price filtering (`price_min`, `price_max`) | `WP06.2A-DISC` (additive, contract test per parameter) |
| Package `departure_from` / `departure_to`, `pax`, `star_rating`, `country` filters | `WP06.2A-DISC` |
| Real price ordering for `ordering=price_asc` | `WP06.2A-DISC` |
| Child ages and add-on pricing in the price body | Separate pricing work package (add-on pricing is unimplemented) |
| `children_ages`, `extra_beds`, `market` in the hotel price body | Separate hotel pricing work package |
| Night filtering on `GET /hotels` | Not planned; `/hotels/{slug}/availability/` is the availability contract |
| OpenAPI snapshot regeneration and a drift gate | Separate documentation/CI work package |

## 14. Business-rule preservation

Nothing in this prerequisite changes behaviour, so no business rule can have
regressed:

- `ON_REQUEST` remains enquiry-only per A-06-10; the instant-booking defect is
  still open as PRE-2A-01 and is untouched here.
- Admin-published availability and pricing remain authoritative.
- Both Instant Booking and Request a Quote paths are unchanged.
- Standalone hotel discovery and booking are unchanged.
- Activities remain package inclusions/add-ons.
- No security, payment, KYC, booking or customer-data protection was touched.

## 15. T-06 acceptance

| Requirement | Status |
|---|---|
| Documentation corrected | ✅ `docs/API_CONTRACTS.md` revision 1.3 |
| Implemented vs documented parameters listed | ✅ §4, §7, §8, §10 |
| Implemented vs documented body fields listed | ✅ §5, §9 |
| Contract tests pass | ✅ see `PRE_2A_05_IMPLEMENTATION_REPORT.md` for the run |
| No behaviour change | ✅ documentation and tests only |

## 16. Remaining risks

| Risk | Impact | Mitigation |
|---|---|---|
| A planned filter is read as implemented by a client | Low | The document names each planned parameter explicitly as ignored |
| The price body drifts again | Medium | Serializer == document == OpenAPI component test |
| Query-parameter lists cannot be enforced by the generated schema (the views parse `request.query_params` by hand) | Medium | Behavioural tests + document-parsing tests cover them; a schema-based check would require typed filter backends (not in this scope) |
| The committed OpenAPI snapshot stays stale | Low–medium | Recorded in §11 and in `API_CONTRACTS.md` §10; regeneration deferred |
| `price_asc` remains misleading to a client that sorts by price | Low | Behaviour documented in §4 and in `API_CONTRACTS.md` §3.3.1 |

**END OF PRE-2A-05 RECONCILIATION EVIDENCE**
