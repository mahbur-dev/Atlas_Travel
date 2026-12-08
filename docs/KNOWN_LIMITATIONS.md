# Known limitations and unresolved risks

Last updated 2026-12-02. Every item below is a real, current limitation. Nothing
here is a defect that was silently accepted: each has a reason and, where
relevant, the impact.

## 1. Payments

| Limitation | Reason | Impact |
| --- | --- | --- |
| Only a sandbox gateway exists | No live gateway account, credentials or TLS callback endpoint was available | Real card and mobile-wallet payments cannot be taken |
| No live webhook signature verification against a provider | The sandbox signs with a local secret | Webhook handling is proven for the sandbox only |
| Refund and credit-note flows are exercised against the sandbox | Same | Finance documents are correct in shape and totals, not against a real settlement file |

## 2. Deliberately mutable data

| Limitation | Reason | Impact |
| --- | --- | --- |
| Published package **departures** remain editable (seats, status) | Operationally required to sell or cancel seats after publication | A published package is not byte-for-byte frozen: its composition, itinerary and price are, its departure counters are not |
| Merchandising fields on a published package (featured flag, sort order) stay editable | Storefront curation without versioning | Cosmetic change only; no price or content change |

## 3. Pricing

| Limitation | Reason | Impact |
| --- | --- | --- |
| Pricing policy awaits written owner approval | Commercial decision, see `docs/PRICING_POLICY_APPROVAL.md` | Behaviour is implemented and tested but not contractually approved |
| No multi-currency price book per agency beyond the configured books | Out of the approved scope | An agency without a matching book in its currency fails loudly rather than converting silently |

## 4. Localisation

| Limitation | Reason | Impact |
| --- | --- | --- |
| Bengali is the only non-English locale | Approved scope | No other language |
| 458 interface and catalogue strings are translated, but new strings added later need a dictionary entry | Translation memory is a Python dictionary extracted to `.po` | Untranslated new copy would fall back to English until translated |
| Bengali PDF documents use the same layout as English | Font embedding and shaping for Bengali PDFs is out of scope | Invoice and voucher PDFs are English-only |

## 5. Accessibility

| Limitation | Reason | Impact |
| --- | --- | --- |
| No human screen-reader walkthrough | No assistive-technology tester in this environment | Automated axe (0 serious/critical) plus manual structure checks only |
| Lighthouse accessibility is measured on five public pages | Admin (Jazzmin) screens are not covered by Lighthouse | Admin accessibility is unverified beyond axe on public pages |

## 6. Performance

| Limitation | Reason | Impact |
| --- | --- | --- |
| Performance scores 86–90 come from `runserver` | No compression, HTTP/2, CDN or cache headers in development | The scores are a floor, not a production measurement |
| No load or concurrency test beyond the inventory and quote concurrency tests | No load-generating environment | Throughput under real traffic is unknown |

## 7. Infrastructure and operations

| Limitation | Reason | Impact |
| --- | --- | --- |
| Production readiness is **not** claimed | TLS, secret management, real email delivery, monitoring and backups in a live environment were not verified | A production deployment still needs an operational review |
| No live email delivery was tested | Console email backend in development | Only message construction and queuing are verified |
| No pinned WSGI/ASGI server | Deployment platform supplies it | The operator must choose and harden it |
| Celery beat was verified by dispatching the scheduled tasks, not by leaving beat running for a day | Time-boxed environment | Scheduler drift over long periods is unverified |
| MySQL is required; SQLite is unsupported | Immutability lives in MySQL triggers | The project cannot run on SQLite |
| Sitemap counts depend on the catalogue | Only published packages, active destinations and hotels are listed | A seeded database yields 24 URLs / 72 alternates; live data yields more |
| Archived versions are retained, never deleted or unarchived | ARCHIVED is an immutable state like PUBLISHED (Python guards and MySQL triggers) | Removal requires a documented retention/DBA procedure outside the app |

## 8. Tooling

| Limitation | Reason | Impact |
| --- | --- | --- |
| The MySQL command-line client on this image is broken (missing `libncurses.so.5`) | Image packaging | Verification used PyMySQL and the ORM instead; `mysqldump` restore commands in `docs/OPERATIONS.md` were not executed here |
| Browser QA creates uniquely named fixtures in the development database | The harness needs real records | The development database accumulates QA rows; the audits were run against a clean seeded database instead |

## 9. Open Phase 05 readiness defects

These are not accepted limitations. They are open defects found by the
2026-12-03 audit (`PHASE_05_AUDIT.md`) and planned in `PHASE_05_PLAN.md`. The
current build must not be described as commercially complete while they remain.

| Defect | Current state | Planned work package |
| --- | --- | --- |
| Passport numbers stored and displayed in plaintext | `CharField` in `accounts` and `bookings`; admin list shows the raw value | WP-05.1 |
| No PII scrubbing in logs | Only a request-id filter exists | WP-05.1 |
| KYC documents and private storage absent | No model, upload, validation or signed access | WP-05.1, WP-05.3 |
| Booking status machine not enforced | `set_status()` accepts any state; admin can edit the status field | WP-05.2 |
| Check-in/check-out/no-show not implemented | Status values exist; no rules, views or actions | WP-05.2 |
| Agency application and KYC upload have no public form | The services and the portal dashboard/statement exist; there is no public signup or upload page yet, so AC-05.3-01's browser journey is covered by the service and portal tests | WP-05.8 browser QA |
| KYC retention period not approved | A policy can be configured, but `is_active` requires an approved period and no document is ever deleted automatically (A-4) | Owner decision (A-4) |
| Credit limits can only be changed through the audited service | `credit_limit` is read-only in the admin and no platform-admin action form exists; approval is platform-administrator only (`agencies.services.credit_limit_change`), an owner must request through an independent approver, and a reduction below outstanding credit is refused | WP-05.4 API or a later admin action |
| No self-service limit-request page | An owner can request through the service, but there is no portal form to submit or track a request | WP-05.4 API or a later portal action |
| Statement PDF absent | The statement and its CSV export come from the ledger; only invoices, credit notes and receipts are rendered as PDFs | WP-05.5 |
| Commerce API beyond the WP-05.4 surface | Catalogue, pricing, quotes, bookings, payments, refunds and agency statements are live; traveller profiles, payment proofs, partner member/customer administration, price lists, partner reports/settlements, partner hotel bookings and the email webhook are not | Later work packages |
| API request shapes differ from the planning table | The shipped v1 uses `contact_name`/`contact_email`/`travellers`, not `contact{}`/`children_ages`/`addons`; documented in `API_CONTRACTS.md` §0 and the WP-05.4 report | Contract revision or add-on pricing work |
| Refresh-token replay is rejected but does not revoke the account's tokens | Rotation is a compare-and-swap; a spent token cannot be reused, but no forced re-login is triggered. Concurrency is covered by `tests/test_api_refresh_concurrency.py` (one winner, three 401) | Acceptable for v1; revisit with a token table if required |
| A pending refund reserves its amount until staff decide | Reservation is what makes concurrent refunds safe; there is no automatic expiry for a refund left `PENDING` | Review pending refunds operationally; a stuck request keeps the amount unavailable |
| The webhook rate limit is application-level and per source address | `WebhookRateThrottle` uses the shared Redis cache in production, but no CDN/WAF rule is configured here | A deployment must keep an edge/WAF limit in front of the app; the app limit alone is not a DDoS defence |
| No browser QA for WP-05.4 | The work package adds no HTML page; Swagger/ReDoc are covered by an HTTP render test only | UI/API journeys J19–J20 remain HTTP-level |
| No voucher | **Resolved in WP-05.5** — a travel voucher PDF is issued on confirmation and downloadable by owner/staff | WP-05.5 (done) |
| Notifications are English email only | No in-app inbox, preferences or SMS/WhatsApp adapter | WP-05.6 |
| CMS, reviews, FAQ, galleries, contact and analytics absent | Empty `cms`/`reviews` apps and no analytics app | Phase 06–07 |
