# API Contracts

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** API-001
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning; §0 updated for the WP-05.4 implementation; §3.3 and §6.1 reconciled with the code by revision 1.3; §3.3, §4.2 and §4.3 updated by revision 1.4 (PRE-2A-01)
**Version:** 1.4
**Last updated:** 2026-12-07
**Revision:** 1.4 — PRE-2A-01 records the `DEPARTURE_ON_REQUEST` rejection, the `quote_request_url` error member and the narrowed `is_bookable` meaning
**Previous revision:** 1.3 (2026-12-06) — PRE-2A-05 reconciliation: implemented-versus-documented parameters and body fields corrected; no endpoint behaviour changed
**Related:** `ARCHITECTURE.md` §5.3, `BOOKING_WORKFLOW.md`, `SECURITY.md` §7, `ROLES_PERMISSIONS.md`

## 0. Implementation status — 2026-12-05 (WP-05.4)

WP-05.4 implements the catalogue, pricing, quote, booking, payment, refund and
agency-statement surface of this document behind `/api/v1/`, with bearer token
authentication (session + CSRF still accepted same-origin), the `{"data", "meta"}`
envelope, the single error envelope, `Idempotency-Key` handling, scoped throttles
and a generated OpenAPI 3.1 schema (`docs/openapi-wp054.yaml`).

Implemented and tested: authentication/account, destinations, packages
(incl. availability and price), hotels (incl. availability, price and calendar),
package and hotel bookings, cancellation and staff transitions, payments,
refunds, the payment webhook, quote requests/offers/messages/accept/decline, and
the agency profile, credit, ledger, statement and CSV with scoped bookings and
quotes.

**v1 differences from the tables below** (also in
`docs/WP-05.4_IMPLEMENTATION_REPORT.md` §3.2):

* the booking body uses `contact_name`, `contact_email`, `contact_phone`,
  `parties` and `travellers[].traveler_type`; `contact{}`, `children_ages` and
  `addons` are not accepted because the services do not price add-ons or child
  ages yet;
* customer and hotel-booking details use `/bookings/{reference}/` and
  `/bookings/{reference}/cancel/`; the caller's hotel bookings are listed at
  `GET /hotel-bookings/`;
* coupon preview/application happens in the price request and the booking body,
  not through a separate `POST /bookings/{id}/coupon`;
* `/me/travellers`, `/me/reviews`, payment proofs, partner member/customer
  administration, price lists, monthly statement PDFs, partner settlement
  payments, `/partner/hotel-bookings` and `/webhooks/email/…` are **not
  implemented** and are deferred to later work packages.

Endpoints not listed as implemented above must not be treated as live. This
remains a local-first project: production deployment and security approval are
separate work.

### 0.1 Revision 1.3 — contract reconciliation (PRE-2A-05)

Revision 1.2 left two verified contract defects: §3.3 promised package filters
that `search_packages` does not implement, and the package price body in §6.1
named fields the serializer does not accept. Revision 1.3 corrects this
document to the implemented surface. No endpoint behaviour, serializer,
service, model, migration or fixture was changed to match the document; the
document was changed to match the code.

The precise implemented-versus-documented list, the method used to establish it
and the items deferred to later work packages are in
`docs/API_CONTRACT_RECONCILIATION.md`. Contract tests in
`tests/test_api_contract.py` assert that the parameter and body lists in this
document equal the implemented ones.

Parameters that appeared in earlier revisions of §3.3 but are not implemented
are now listed explicitly as ignored, so a client can tell a working filter
from a planned one.

---

## 1. Conventions

| Item | Decision |
|---|---|
| Base path | `/api/v1/` |
| Protocol | HTTPS only; HTTP requests are redirected, never served |
| Format | JSON (`application/json`), UTF-8 |
| Date format | `YYYY-MM-DD` (ISO 8601 date) |
| Datetime format | ISO 8601 with `Z`, always UTC (`2026-03-14T09:30:00Z`) |
| Money in JSON | **String decimal**, never a float: `"total_amount": "200420.00"` with a sibling `"currency": "BDT"` |
| Identifiers | Public endpoints use `public_id` (UUID) or `slug`; internal `id` is not exposed |
| Versioning | Path-based (`/v1/`); additive changes only within a version |
| Documentation | Generated OpenAPI 3.1 schema via `drf-spectacular` at `/api/v1/schema/`; Swagger UI at `/api/v1/docs/` and ReDoc at `/api/v1/redoc/` outside production |
| Pagination | Page-number by default; cursor for search and analytics |
| Errors | Single envelope, stable machine-readable `code` (§4) |
| Idempotency | `Idempotency-Key` header on every `POST` that creates or moves money |

**Why money is a string.** JavaScript cannot represent all `Decimal` values exactly. Sending
strings forces the client to treat money as opaque and prevents silent rounding drift between
the API and the server.

---

## 2. Authentication and authorization

| Client | Mechanism |
|---|---|
| Same-origin HTML and HTMX | Django session cookie + CSRF token |
| Customer mobile / third-party | Bearer access token (short-lived) + refresh token |
| Agency portal (server-rendered) | Session cookie, same as HTML |
| Webhooks | Provider signature over the raw body (§8) |
| Internal service calls | Not exposed publicly |

**Rules.**

1. Session authentication is **not** accepted on `/api/` for state-changing requests from
   cross-origin contexts; `SessionAuthentication` is enabled only for same-origin, and CSRF is
   enforced for it.
2. Tokens carry `user_id`, `role_code`, `agency_id` (if any) and expire in 60 minutes; refresh
   tokens rotate on use.
3. Every response includes `X-Request-Id`; include it in support tickets.
4. A token issued before a role or agency change is invalidated by a `token_version` bump on
   the user record.
5. Object scope is always derived server-side (`ROLES_PERMISSIONS.md` §7); no endpoint accepts
   an `agency_id` from the client.

---

## 3. Request conventions

### 3.1 Standard headers

| Header | Required | Purpose |
|---|---|---|
| `Accept-Language` | No | `en` (default) or `bn`; selects content language |
| `X-Currency` | No | Display currency (ISO 4217); defaults to the visitor's country currency |
| `Idempotency-Key` | On money-creating POSTs | UUID v4; reused on retry |
| `X-Request-Id` | No | Client correlation id; echoed back |
| `Authorization` | Token clients | `Bearer <access_token>` |

### 3.2 Pagination

```json
{
  "data": [ ... ],
  "meta": {
    "page": 1,
    "page_size": 20,
    "total": 137,
    "total_pages": 7
  }
}
```

`page_size` defaults to 20, maximum 100. Requests above the maximum are clamped, not rejected.

### 3.3 Filtering and sorting (catalogue endpoints)

Only the parameters listed here are implemented. Any other parameter is
**ignored**, so an unimplemented filter returns the unfiltered list rather than
an error. Planned-but-unimplemented parameters are named explicitly below so a
client can tell a working filter from a planned one.

#### 3.3.1 `GET /packages`

Implemented on `GET /packages`: `q`, `destination`, `theme`, `package_type`, `duration_min`, `duration_max`, `ordering`, `sort`.

| Parameter | Behaviour |
|---|---|
| `q` | Free text over name, bilingual name, summary, destination name and package code |
| `destination` | Destination slug |
| `theme` | One `PackageType` value (`DOMESTIC`, `INTERNATIONAL`, `COMBO`); not repeatable |
| `package_type` | Alias of `theme` |
| `duration_min` / `duration_max` | Bounds on `duration_days`; digits only, any other value is ignored |
| `ordering` | `recommended` (default), `price_asc`, `newest`, `duration`; an unknown value falls back to `recommended` |
| `sort` | Alias of `ordering` |

`price_asc` is accepted but orders by the editorial `sort_order` and name, not
by price; price ordering is planned (see
`docs/API_CONTRACT_RECONCILIATION.md` §13).

Not implemented on `GET /packages`: `country`, `price_min`, `price_max`, `star_rating`, `departure_from`, `departure_to`, `pax`.

#### 3.3.2 `GET /destinations`

Implemented on `GET /destinations`: `q`, `country`, `domestic`, `featured`, `category`.

| Parameter | Behaviour |
|---|---|
| `q` | Free text over name, country, city and short description, English and Bengali |
| `country` | ISO2 country code, case-insensitive |
| `domestic` | `1`/`true` or `0`/`false` |
| `featured` | `1`/`true` or `0`/`false` |
| `category` | Destination category slug |

#### 3.3.3 `GET /hotels`

Implemented on `GET /hotels`: `q`, `destination`, `star_rating`, `min_star`, `facility`, `property_type`, `min_price`, `max_price`, `ordering`, `sort`.

| Parameter | Behaviour |
|---|---|
| `q` | Free text over name, bilingual name, destination, city and address |
| `destination` | Destination slug |
| `star_rating` | Comma-separated list; the **minimum** value is used as a floor (`?star_rating=4,5` means four stars and above) |
| `min_star` | Minimum star rating; ignored when `star_rating` is also sent |
| `facility` | Facility slug, repeatable (`?facility=pool&facility=spa`) and ANDed |
| `property_type` | One `PropertyType` value |
| `min_price` / `max_price` | Numeric bounds on the hotel's lowest active room price |
| `ordering` | `recommended` (default), `price_asc`, `price_desc`, `rating`, `name` |
| `sort` | Alias of `ordering` |

Not implemented on `GET /hotels`: `check_in`, `check_out`, `adults`, `children_ages`, `rooms`, `meal_plan`, `refundable`. Per-night availability is
`GET /hotels/{slug}/availability/`; the list endpoint does not filter by night.

`GET /activities`, `GET /search`, `GET /blog`, `GET /faqs` and the partner
endpoints were not part of the revision 1.3 reconciliation pass; their
revision 1.2 descriptions stand unchanged.

Unknown parameters are **ignored** (not an error), which keeps old clients working.

---

## 4. Response envelope and errors

### 4.1 Success

```json
{ "data": { "public_id": "…", "title": "Bali 7 Days" }, "meta": {} }
```

Collections use `data: []` plus `meta` pagination. `204 No Content` returns no body.

### 4.2 Error

```json
{
  "error": {
    "code": "SOLD_OUT",
    "message": "This departure no longer has enough seats.",
    "fields": {},
    "request_id": "0f3a…"
  }
}
```

`message` is human-readable and localised by `Accept-Language`. `code` is stable and is what
clients branch on. `fields` carries per-field validation messages.

A rejection may add one further top-level member beside `code` and `message`:
`quote_request_url` (implemented by `DEPARTURE_ON_REQUEST`), the customer
enquiry route that replaces the refused instant-booking path.

```json
{
  "error": {
    "code": "DEPARTURE_ON_REQUEST",
    "message": "This departure is available on request only. Request a quote and our travel designers will confirm availability before any payment.",
    "quote_request_url": "/quotes/request/?package=12",
    "request_id": "0f3a…"
  }
}
```

### 4.3 Error code catalogue

| HTTP | Code | Meaning |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Field validation failed; see `fields` |
| 400 | `PRICE_CHANGED` | Price inputs changed since the snapshot; re-confirm |
| 400 | `PRICE_UNAVAILABLE` | No price rule matches the requested combination |
| 400 | `INVALID_TRANSITION` | Illegal booking/quote state change |
| 400 | `IDEMPOTENCY_CONFLICT` | Same key, different payload |
| 401 | `AUTH_REQUIRED` | Missing or expired credentials |
| 403 | `FORBIDDEN` | Authenticated but not permitted |
| 403 | `AGENCY_NOT_APPROVED` | Agency not yet approved |
| 404 | `NOT_FOUND` | Missing **or out of scope** (deliberate: prevents enumeration) |
| 409 | `SOLD_OUT` | Insufficient capacity |
| 409 | `CUTOFF_PASSED` | Booking window closed for this departure |
| 409 | `DEPARTURE_CLOSED` | Departure not open for sale |
| 409 | `DEPARTURE_ON_REQUEST` | Departure is sold on request only; book by enquiry (`quote_request_url`) |
| 409 | `COUPON_INVALID` | Coupon does not apply |
| 409 | `COUPON_EXPIRED` | Coupon outside its validity window |
| 409 | `CREDIT_LIMIT_EXCEEDED` | Agency credit limit would be breached |
| 409 | `QUOTE_ALREADY_ACCEPTED` | Another revision/accept won |
| 409 | `QUOTE_EXPIRED` | Quote past `valid_until` |
| 413 | `UPLOAD_TOO_LARGE` | File exceeds the configured limit |
| 415 | `UPLOAD_INVALID_TYPE` | MIME type not allowed |
| 422 | `PAYMENT_AMOUNT_MISMATCH` | Declared amount differs from the booking |
| 429 | `RATE_LIMITED` | Throttled; see `Retry-After` |
| 500 | `INTERNAL_ERROR` | Unexpected failure; `request_id` logged |
| 503 | `MAINTENANCE` | Site in maintenance mode |

---

### 4.4 Hotel and pricing error codes (BD-01, BD-02)

Added to the catalogue in §4.3 by this revision. Codes are stable; messages are translatable.

| Code | HTTP | Meaning |
|---|---|---|
| `INVALID_STAY_DATES` | 422 | `check_out` is not after `check_in`, or a date is in the past |
| `STAY_TOO_LONG` | 422 | Stay exceeds `SiteSetting.max_hotel_nights` (default 30) |
| `ROOM_SOLD_OUT` | 409 | One or more nights cannot supply the requested room count |
| `ROOM_CLOSED` | 409 | `stop_sell` or a closed night blocks the stay |
| `RATE_UNAVAILABLE` | 409 | No rate exists for at least one night; the whole stay is refused |
| `MIN_STAY_NOT_MET` | 422 | Stay shorter than the rate's `min_nights` (or `min_stay_through`) |
| `MAX_STAY_EXCEEDED` | 422 | Stay longer than the rate's `max_nights` |
| `CLOSED_TO_ARRIVAL` | 422 | The first night is closed to arrival |
| `CLOSED_TO_DEPARTURE` | 422 | The last night is closed to departure |
| `OCCUPANCY_EXCEEDED` | 422 | Adults + children exceed `RoomType.max_occupancy` |
| `EXTRA_BED_UNAVAILABLE` | 422 | Requested extra beds exceed `max_extra_beds` or are not allowed |
| `HOTEL_UNAVAILABLE` | 409 | A package departure's rooms cannot be secured (`hotel_allocation_mode` blocks the sale) |
| `PRODUCT_TYPE_TRANSITION_FORBIDDEN` | 409 | A hotel state was requested on a package booking, or the reverse |
| `COST_SHEET_NOT_APPROVED` | 409 | Publication attempted without an approved cost sheet |
| `PRICE_RULE_MISMATCH` | 409 | The price book does not reconcile with `PackagePricing.b2c_selling_price` |
| `MARGIN_BELOW_THRESHOLD` | 409 | Margin is negative or under the configured warning threshold without approval |
| `OVERRIDE_REASON_REQUIRED` | 422 | A manual price/cost change was submitted without a reason of at least 10 characters |

---

## 5. Rate limits

| Scope | Limit | Window |
|---|---|---|
| Anonymous catalogue reads | 120 requests | minute / IP |
| Search | 30 requests | minute / IP |
| Login | 5 attempts | 15 minutes / account + IP |
| Registration | 3 requests | hour / IP |
| Price quote (POST) | 60 requests | minute / session |
| Booking creation | 10 requests | hour / user |
| Payment initiation | 10 requests | hour / booking |
| Quote request submission | 5 requests | day / user |
| File upload | 20 requests | hour / user |
| Partner API (aggregate) | 600 requests | hour / agency |
| Webhooks | 120 requests | minute / IP (signature-verified; idempotent retries stay accepted) |

Throttled responses include `Retry-After` and `X-RateLimit-Remaining`.

---

## 6. Endpoint catalogue

### 6.1 Public catalogue (no authentication)

| Method | Path | Purpose | Notes |
|---|---|---|---|
| GET | `/countries` | List active countries | Cached 1 h |
| GET | `/countries/{iso2}` | Country detail with regions and featured destinations | |
| GET | `/destinations` | List destinations | Filter `country`, `featured` |
| GET | `/destinations/{slug}` | Destination detail | Includes attractions, gallery, related packages |
| GET | `/attractions` | List attractions | Filter `destination` |
| GET | `/packages` | List published packages | Filters per §3.3 |
| GET | `/packages/{slug}` | Package detail | Itinerary, inclusions, add-ons, policy summary. `upcoming_departures[].is_bookable` is true only for **immediately** bookable departures, so an `ON_REQUEST` row is listed with `status` visible and `is_bookable: false` |
| GET | `/packages/{slug}/availability` | Departures for a month | `month=YYYY-MM`; `adults` and `children` add `sellable_parties` and `sellable_passengers`, and `date` only signals that capacity is wanted. Rows expose `status` and `seats_available`; neither is a claim of instant bookability |
| POST | `/packages/{slug}/price` | Price quote | Body: `departure_date`, `adults`, `children`, `parties`, `coupon_code`, `currency`. An ON_REQUEST departure is refused with 409 DEPARTURE_ON_REQUEST and never returns an input_hash (see §4.2) |
| GET | `/packages/{slug}/reviews` | Approved reviews | Paginated |
| GET | `/hotels` | Search hotels | Filters per §3.3.3; paginated with `page` and `page_size` |
| GET | `/hotels/{slug}` | Hotel detail | Facilities, policies, check-in/out times, room types with capacity and room amenities |
| GET | `/hotels/{slug}/availability` | Sellable room types for a stay | Required `check_in`, `check_out`; optional `adults` (default 2), `children` (default 0), `rooms` (default 1). Returns only room types sellable for **every** night |
| POST | `/hotels/{slug}/price` | Price a stay | Body: `room_type_id` (or `room_type_public_id`), `meal_plan_id` (or `meal_plan_code`), `check_in`, `check_out`, `rooms`, `adults`, `children`, `coupon_code`, `currency` |
| GET | `/hotels/{slug}/rooms/{room_public_id}/calendar/` | Nightly rates and availability | `from`, `to` — maximum 62 nights per request; the room identifier is the room type's `public_id` |
| GET | `/activities` | List activities | Filter `destination`, `category` |
| GET | `/activities/{slug}` | Activity detail | |
| GET | `/search` | Cross-entity search | Cursor pagination; logs query for analytics |
| GET | `/blog` | Published posts | Filter `category`, `tag`, `destination` |
| GET | `/blog/{slug}` | Post detail | |
| GET | `/pages/{slug}` | CMS page | Legal, about, contact |
| GET | `/faqs` | FAQs | Filter `scope`, `package`, `destination` |
| GET | `/currencies` | Active currencies with decimal places | |
| GET | `/settings/public` | Site name, contact, social links, default currency | Never exposes secrets |
| POST | `/contact` | Contact enquiry | Rate limited; spam-protected |
| POST | `/newsletter` | Subscribe (double opt-in) | |

**`POST /packages/{slug}/price` response (implemented shape, abridged):**

```json
{
  "data": {
    "currency": "BDT",
    "package": { "slug": "bali-7-days", "name": "Bali 7 Days" },
    "departure": { "public_id": "6f3a…", "departure_date": "2026-03-14" },
    "pax": { "adults": 2, "children": 1, "parties": 1 },
    "availability": { "sellable_parties": 4, "sellable_passengers": 9 },
    "package_lines": [
      { "code": "PKG-PARTY", "quantity": 1,
        "unit_amount": "149000.00", "total_amount": "149000.00" }
    ],
    "discounts": [],
    "taxes": [ { "code": "PKG-TAX", "rate": "5.0000", "amount": "7450.00" } ],
    "service_fee": { "label": "Service fee", "amount": "500.00" },
    "totals": { "subtotal": "149000.00", "discount": "0.00",
                "tax": "7450.00", "service_fee": "500.00",
                "grand_total": "156950.00", "currency": "BDT" },
    "input_hash": "sha256:9f2c…"
  }
}
```

This endpoint is **read-only and idempotent**; it never reserves capacity and never consumes a
coupon.

### 6.2 Authentication and account

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/auth/register` | — | Create customer account |
| POST | `/auth/login` | — | Obtain tokens (or start a session) |
| POST | `/auth/logout` | ✔ | Invalidate the current token/session |
| POST | `/auth/token/refresh` | refresh token | Rotate access token |
| POST | `/auth/password/reset` | — | Send reset link |
| POST | `/auth/password/reset/confirm` | — | Set a new password with a token |
| POST | `/auth/email/verify` | ✔ | Confirm a new email address |
| GET | `/me` | ✔ | Profile |
| PATCH | `/me` | ✔ | Update profile, language, currency |
| GET | `/me/travellers` | ✔ | Saved traveller profiles |
| POST | `/me/travellers` | ✔ | Add a traveller |
| PATCH | `/me/travellers/{id}` | ✔ | Edit a traveller |
| DELETE | `/me/travellers/{id}` | ✔ | Remove a traveller |
| GET | `/me/bookings` | ✔ | Own bookings |
| GET | `/me/bookings/{public_id}` | ✔ | Own booking detail |
| GET | `/me/bookings/{public_id}/documents` | ✔ | Signed download links |
| POST | `/me/bookings/{public_id}/cancel` | ✔ | Request cancellation |
| GET | `/me/reviews` | ✔ | Own reviews |

### 6.3 Booking flow

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/bookings` | ✔ or guest | Create an instant booking; requires `Idempotency-Key` |
| GET | `/bookings/{public_id}` | ✔ | Status, totals, travellers, documents |
| GET | `/bookings/{public_id}/status` | ✔ | Lightweight polling endpoint |
| POST | `/bookings/{public_id}/payments` | ✔ | Initiate a payment; returns redirect URL or instructions |
| POST | `/bookings/{public_id}/payment-proofs` | ✔ | Upload manual payment proof (multipart) |
| POST | `/bookings/{public_id}/coupon` | ✔ | Apply a coupon before payment |

**`POST /bookings` request (abridged):**

```json
{
  "package_slug": "bali-7-days",
  "departure_date": "2026-03-14",
  "adults": 2,
  "children_ages": [7],
  "infants": 0,
  "addons": [{ "addon_id": 88, "quantity": 2 }],
  "coupon_code": "EID10",
  "currency": "BDT",
  "input_hash": "sha256:9f2c…",
  "contact": { "name": "…", "email": "…", "phone": "…" },
  "travellers": [
    { "pax_type": "ADULT", "first_name": "…", "last_name": "…", "date_of_birth": "1990-05-02" }
  ],
  "special_requests": "…"
}
```

`input_hash` is mandatory: the server recomputes it and rejects with `PRICE_CHANGED` on
mismatch. This closes the gap between the price shown and the price charged.

**`POST /hotels/{slug}/price` response (implemented shape, abridged):**

```json
{
  "data": {
    "currency": "BDT",
    "hotel": { "slug": "bali-beach-resort", "name": "Bali Beach Resort" },
    "room_type": { "public_id": "0b7c…", "name": "Deluxe Garden View", "max_occupancy": 3 },
    "meal_plan": "BB",
    "stay": { "check_in": "2026-03-14", "check_out": "2026-03-18", "nights": 4 },
    "pax": { "adults": 2, "children": 1, "rooms": 1 },
    "nightly_lines": [
      { "date": "2026-03-14", "rate": "9500.00", "rooms": 1,
        "unit_amount": "9500.00", "total_amount": "9500.00" },
      { "date": "2026-03-15", "rate": "9500.00", "rooms": 1,
        "unit_amount": "9500.00", "total_amount": "9500.00" },
      { "date": "2026-03-16", "rate": "8200.00", "rooms": 1,
        "unit_amount": "8200.00", "total_amount": "8200.00" },
      { "date": "2026-03-17", "rate": "8200.00", "rooms": 1,
        "unit_amount": "8200.00", "total_amount": "8200.00" }
    ],
    "discounts": [],
    "taxes": [ { "code": "HOTEL-TAX", "rate": "5.0000", "amount": "1770.00" } ],
    "service_fee": { "label": "Service fee", "amount": "500.00" },
    "stay_charges": { "room_subtotal": "35400.00", "meal_amount": "0.00",
                      "extra_beds": 0, "extra_bed_amount": "0.00" },
    "totals": { "subtotal": "35400.00", "discount": "0.00", "tax": "1770.00",
                "service_fee": "500.00", "grand_total": "37670.00",
                "currency": "BDT" },
    "cancellation_policy": { "tiers": [ "…" ] },
    "input_hash": "sha256:4ab1…"
  }
}
```

Nightly lines are mandatory, never optional. A stay that spans two seasons must show both, or
the guest cannot verify a date change.

### 6.3.1 Standalone hotel bookings (BD-01)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/hotel-bookings` | optional (guest allowed) | Create a hotel booking; `Idempotency-Key` required |
| GET | `/hotel-bookings` | ✔ | The caller's hotel bookings |
| GET | `/hotel-bookings/{booking_no}` | ✔ | Detail with room lines, voucher and invoice links |
| POST | `/hotel-bookings/{booking_no}/cancel` | ✔ | Request cancellation; returns the computed penalty and refund |
| POST | `/hotel-bookings/{booking_no}/documents/{type}` | ✔ | Re-issue voucher or invoice |

The create body mirrors the price request and adds guest and traveller details. The response
is the same `Booking` envelope used by package bookings, plus `product_type: "HOTEL"` and a
`rooms[]` array. A hotel booking **never** contains a `version_id` or `availability_id`.

### 6.4 Quotes

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/quote-requests` | ✔ or guest | Submit a request |
| GET | `/quote-requests/{public_id}` | ✔ | Status and offers |
| POST | `/quote-requests/{public_id}/messages` | ✔ | Ask a question or negotiate |
| GET | `/quotes/{public_id}` | ✔ | Read an offer |
| POST | `/quotes/{public_id}/accept` | ✔ | Accept (converts to booking) |
| POST | `/quotes/{public_id}/decline` | ✔ | Decline with an optional reason |

### 6.5 Partner (agency) API

All partner endpoints require an `APPROVED` agency and an active membership. Scope is derived
from the membership, never from the request.

| Method | Path | Min role | Purpose |
|---|---|---|---|
| GET | `/partner/agency` | AGENT | Agency profile |
| PATCH | `/partner/agency` | OWNER | Update profile and bank details (re-verification required) |
| GET | `/partner/members` | MANAGER | List members |
| POST | `/partner/members` | OWNER | Invite a member |
| PATCH | `/partner/members/{id}` | OWNER | Change role or deactivate |
| GET | `/partner/customers` | AGENT | Agency's own customer records |
| POST | `/partner/customers` | AGENT | Create a customer |
| GET | `/partner/price-list` | AGENT | Net rates for the agency |
| GET | `/partner/bookings` | AGENT | Agency bookings (scoped) |
| POST | `/partner/bookings` | AGENT | Create a booking for an agency customer |
| GET | `/partner/bookings/{public_id}` | AGENT | Booking detail |
| POST | `/partner/bookings/{public_id}/cancel` | MANAGER | Cancel |
| GET | `/partner/quotes` | AGENT | Agency quotes |
| POST | `/partner/quotes/{public_id}/accept` | MANAGER | Accept an offer |
| GET | `/partner/ledger` | FINANCE | Ledger entries with running balance |
| GET | `/partner/statements` | FINANCE | Monthly statements |
| GET | `/partner/reports/summary` | MANAGER | Volume, margin, outstanding |
| POST | `/partner/payments` | FINANCE | Record a settlement payment |

`AGENCY_AGENT` responses omit `cost_amount`, `margin_amount` and Atlas internal notes.

| POST | `/partner/hotel-bookings` | `AGENCY_MANAGER`+ | Create a hotel booking for one of the agency's customers |
| GET | `/partner/hotel-bookings` | agency staff | The agency's hotel bookings only |

Agency hotel bookings resolve agency pricing, set `agency_id` from the authenticated membership
(never from the body), and post to the agency ledger on confirmation.

### 6.6 Webhooks (inbound)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/webhooks/payments/{provider_code}` | Signature | Payment status notifications |
| POST | `/webhooks/email/{provider_code}` | Signature | Bounces and complaints |

Webhooks are excluded from session/CSRF handling but are signature-verified and idempotent.
They live under `/api/` only for routing convenience; they are not part of the public API
contract for third-party developers.

---

## 7. Idempotency contract

| Aspect | Rule |
|---|---|
| Header | `Idempotency-Key: <uuid v4>` |
| Scope | Per user and operation, bound to the target resource (booking reference, refund target, quote, package); a key reused against another resource is a conflict |
| Storage | Unique column on the created aggregate; retention 30 days |
| Same key + same payload | Return the original response, `200`, with `Idempotent-Replay: true` |
| Same key + different payload | `400 IDEMPOTENCY_CONFLICT` |
| Missing key on a money-creating POST | `400 VALIDATION_ERROR` (the key is mandatory) |
| Concurrent duplicate requests | One wins; the other waits or receives the stored response |

---

## 8. Webhook security contract

```mermaid
sequenceDiagram
    participant P as Payment provider
    participant W as Atlas webhook handler
    participant DB as MySQL

    P->>W: POST /webhooks/payments/{provider} (raw body + signature header)
    W->>W: read raw body BEFORE parsing
    W->>W: verify HMAC signature with shared secret (env)
    alt signature invalid
        W-->>P: 401 (no processing, logged as security event)
    else valid
        W->>DB: SELECT WebhookEvent by (provider, event_id)
        alt already processed
            W-->>P: 200 (ignored, idempotent)
        else new
            W->>DB: insert WebhookEvent + process in one transaction
            W-->>P: 200
        end
    end
```

Requirements:

1. Verify the signature over the **raw request body**, before JSON parsing.
2. Reject timestamps older than 5 minutes (replay window).
3. Store the full payload for audit; never log the signature secret.
4. Respond `200` for duplicates so the provider stops retrying.
5. Never perform the business action outside a transaction that also records the
   `WebhookEvent`.
6. A handler must be safe to run twice; the dedupe row is the guard.
7. The endpoint is rate limited per source address (default `120/min`, configurable
   through `REST_FRAMEWORK`). The limit applies before the signature is checked,
   so abuse is bounded; a legitimate retry of a transient failure is cheap and
   stays well inside it. In production the counters live in the shared Redis
   cache; a deployment should also keep the edge/WAF limit in front of it.

---

## 9. Versioning and deprecation

| Rule | Detail |
|---|---|
| Path version | `/api/v1/`; a breaking change requires `/v2/` |
| Additive only | New optional fields and new endpoints are allowed in `v1` |
| Removals | Never removed inside a version; deprecated first |
| Deprecation notice | `Deprecation` and `Sunset` response headers plus documentation |
| Minimum support | A deprecated endpoint stays available for 6 months |
| Client tolerance | Clients must ignore unknown fields |

---

## 10. Contract testing and documentation

| Requirement | Detail |
|---|---|
| Schema | `drf-spectacular` generates OpenAPI 3.1; the committed snapshot is `docs/openapi-wp054.yaml` |
| Schema drift | **Not enforced yet.** `tests/test_api_contract.py` proves the schema generates and validates and that the package price request body matches §6.1, but no test compares the committed snapshot with the generator, and that snapshot is stale (revision 1.3 measured a 346-line difference and a missing `/api/v1/search/autocomplete/`). Regeneration and a drift gate are deferred; see `docs/API_CONTRACT_RECONCILIATION.md` §11 |
| Response validation | API tests assert response shape against serializers |
| Error codes | Every error code in §4.3 has at least one test that produces it |
| Examples | Each endpoint has at least one documented example response |
| Local explorer | Swagger UI at `/api/v1/docs/` in local and staging only (never production) |

---

### 10.1 Confidentiality boundary: cost and margin (BD-02)

Cost, supplier net rates, override history and margin are **not** part of any external contract
(`BR-PRC-30`, ADR-027). Concretely:

- No response schema in this document includes `cost_amount`, `cost_total_amount`,
  `final_cost_total`, `margin_amount`, `margin_pct`, `expected_gross_profit` or
  `PricingOverrideLog` fields.
- `cost_amount` inside a `PriceSnapshot.breakdown` line is stripped by the serializer, not
  merely omitted from documentation.
- Contract tests assert the absence of these keys on every customer, public and agency
  endpoint, so a future serializer change cannot leak them silently.
- Staff pricing work happens in Django admin behind `pricing.view_cost_breakdown`, not in
  `/api/v1/`.

---

## 11. Explicitly not part of the API

- Django admin operations (HTML only; no API surface).
- Internal staff tooling beyond the documented partner endpoints.
- Supplier integrations (none contracted).
- Bulk data synchronisation or event streaming to third parties.
- GraphQL (not needed; DRF + HTMX covers the product).

---

## 12. Revision 1.2 endpoint and error additions

### 12.1 Endpoints

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/cart/hold/` | Create/extend a `CHECKOUT` inventory hold (cart token) |
| `DELETE` | `/api/v1/cart/hold/` | Release a checkout hold explicitly |
| `GET` | `/api/v1/bookings/{ref}/hold/` | Hold status, `expires_at`, `extended_count` |
| `POST` | `/api/v1/bookings/{ref}/payments/` | Initiate payment (may extend the hold, HL-05) |
| `GET` | `/api/v1/bookings/{ref}/documents/` | All financial documents (many per booking) |
| `GET` | `/api/v1/documents/{public_id}/pdf/` | Download an issued document |
| `GET` | `/api/v1/admin/fx-rates/?base=&quote=&as_of=` | Resolved rate and its effective date |
| `POST` | `/api/v1/admin/fx-rates/` | Create a `MANUAL` rate (permission `pricing.manage_fxrate`) |
| `GET` | `/api/v1/packages/{slug}/availability/?date=&adults=&children=` | `capacity_for_mix` result |

### 12.2 Error codes

| Code | HTTP | Meaning |
|---|---|---|
| `INVENTORY_HOLD_EXPIRED` | 409 | Hold expired or released before confirmation |
| `INVENTORY_HOLD_NOT_FOUND` | 404 | No active hold for cart/booking |
| `PAYMENT_RECEIVED_UNFULFILLED` | 409 | Money captured but inventory could not be secured; refund queued |
| `PAYMENT_ALREADY_APPLIED` | 200 | Duplicate callback, ignored idempotently |
| `FX_RATE_MISSING` | 422 | No rate with `effective_date <= as_of` |
| `FX_RATE_FUTURE_NOT_ALLOWED` | 422 | Requested rate date may not be in the future |
| `PRICE_BOOK_NOT_FOUND` | 422 | No valid price book for segment/currency/date |
| `COST_FX_INCOMPLETE` | 422 | Cost sheet has components without conversion |
| `QUOTE_EXPIRED` | 409 | Quote past `valid_until` |
| `ALLOTMENT_CONFLICT` | 409 | Overlapping allotment owner for a night |
| `DOCUMENT_IMMUTABLE` | 409 | Attempt to edit an `ISSUED` document |
| `SEG_ZERO_NIGHTS` | 422 | Hotel component with no occupied night |
| `PKG_OVERLAP_NIGHTS` | 422 | Two hotel components claim the same night |
