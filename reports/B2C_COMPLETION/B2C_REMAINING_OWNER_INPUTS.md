# Atlas — Phase B2C Remaining Owner Inputs

**Date:** 2026-12-09
**Git HEAD:** `c486bdb846b3b9d16e2acfc1ec5185b138a8da36`
**Purpose:** the exact inputs, decisions and content that the owner must supply before the B2C experience can be called delivery-ready. Nothing in this list was invented or filled in during this phase.

---

## 1. Legal content (blocking account signup quality and B2C-05)

The signup form requires the customer to accept "the terms of service and privacy policy", but **no legal page exists** in the repository (`/terms/`, `/privacy/` and similar routes do not exist; no template or document contains owner-approved legal text). I did not write placeholder policies.

Required from the owner, as approved text:

1. **Terms of Service** — booking contract, payment terms, cancellation and refund rules, traveller responsibilities, passport/visa responsibility, limitation of liability, governing law and jurisdiction.
2. **Privacy Policy** — data categories collected (name, e-mail, phone, passport/identity data, payment references), purpose and legal basis, retention period, processor/sub-processor list, cross-border transfer position, and the customer rights procedure.
3. **Cookie notice** — if cookies beyond the session and CSRF cookies are used.
4. **Cancellation and refund policy summary** — the customer-facing wording of the penalty schedule that the booking engine already applies. The engine uses the configured policy; the public wording must match it exactly.
5. **Company identity and contact block** — legal entity name, registration number, registered address, support e-mail and phone, and a complaints contact.
6. **Effective date and version** for each document.

Format requested: final text per page (Markdown or HTML is acceptable) plus the page slug, title, meta title and meta description. If the owner wants a Bengali version, provide both languages; otherwise the English text will be shown on both locales and that must be an explicit choice.

Until this exists, the signup checkbox points at no document. That is a live customer-facing gap.

---

## 2. Content backlog (B2C-04)

The demo catalogue has 2 destinations, 2 packages and **0 travel guides**. The following records lack customer-facing content. Record identifiers are from the local development database; production identifiers may differ, but the field list is exact.

### Destinations

| Record | Missing |
|---|---|
| Destination 1 `coxs-bazar` | `hero_image`, `hero_image_alt`, `hero_image_alt_bn` (English meta title present) |
| Destination 2 `bangkok` | `hero_image`, `hero_image_alt`, `hero_image_alt_bn`, `meta_title`, `meta_description` |

### Packages

| Record | Missing |
|---|---|
| Package 1 `coxs-bazar-long-weekend` | `hero_image`, `hero_image_alt`, `hero_image_alt_bn`, `meta_title`, `meta_description` |
| Package 2 `bangkok-ayutthaya-five-days` | `hero_image`, `hero_image_alt`, `hero_image_alt_bn`, `meta_title`, `meta_description` |

Both packages have Bengali summaries, highlights and day-by-day itineraries. The card layouts fall back to a letter placeholder, so **every package and destination card on the homepage and listings is currently an empty image block**. That is the single most visible content gap.

### Travel guides

There are **no published or draft guides**. `/guides/` renders the empty state and the homepage shows "Travel ideas will appear here as the catalogue grows."

Required: at least 3 approved guides (title, slug, summary, hero image + alt, body, author, Bengali title/summary/body if Bengali is to be shown) so that the guide listing, guide detail, related-guides block and homepage "Ideas for your next trip" section can be accepted.

### Departures and pricing coverage

Only 30 Dec 2026, 13 Jan 2027 and 3 Feb 2027 are priced and scheduled on the tested package. Later dates, including the 10 Mar 2027 QA fixture, are reachable only by quote. Required: the owner-approved 2027 B2C price book and departure schedule. (Creating them is B2B-adjacent price-book administration and was not done in this phase; see the SW-13 authorisation record.)

### Image specification

Recommended, to avoid rework: 1600×900 JPEG/WebP hero images, under 300 KB each, with alt text that describes the scene in both languages. Images must be owner-approved for licence and destination accuracy.

---

## 3. Decision needed: Bengali labels for statuses and types (D-B2C-05)

On Bengali pages the customer sees English model labels: "Cancelled", "Confirmed", "Pending", "Succeeded", "Refunded", "Credit note", "Voucher", "Invoice", "TRAVEL PACKAGE · INSTANT BOOKING", and the My-bookings status filter.

**Why this needs an owner decision:** translating `TextChoices` labels changes each field's `choices`. Django treats that as a schema change and generates an `AlterField` migration for every model that uses those enums (bookings, payments, documents, inventory, quotes and others). It also changes the values returned by display methods and by the API's choice fields.

**Options:**
- **A. Approve the migration batch.** I add `gettext` to the enum labels, generate and review the migrations, translate the labels, and re-run the full suite. Larger diff, but the correct long-term fix.
- **B. Translate at the template layer only.** Add a display filter that maps known values to Bengali strings in the customer templates. No migration, but duplicated vocabulary and a second source of truth.
- **C. Accept English status labels in Bengali** for this phase and record it as a known limitation.

Recommendation: **A**, planned as its own work package with a migration review, not mixed into a UI patch.

---

## 4. Copy decisions (D-B2C-06, D-B2C-07)

1. **Pluralisation.** Approve corrected wording for "1 nights" → "1 night", "1 room(s)" → "1 room", "1 children" → "1 child", and confirm the preferred party-size phrasing ("2 adults, 1 child" vs "2 adults + 1 child"). Bengali equivalents are also needed.
2. **Notification preferences.** Approve human labels for channels (`email` → "E-mail", `inapp` → "In-app") and events (`booking.created` → "Booking created" and so on), in both languages, or confirm that raw identifiers are acceptable for this phase.

---

## 5. Policy decisions that remain out of scope

These were not implemented and are not part of this phase's authorisation:

- **Customer reviews and moderation (SW-17):** needs a separate owner policy approval before any model or workflow is built. No review model, form or moderation queue exists.
- **D1 Bengali SEO fields:** SKIPPED. `meta_title_bn` and `meta_description_bn` were not added.
- **D3 Bengali editorial review gate, D4 SEO publication gate, D5 destination activation gate:** DEFERRED. Existing warning and activation behaviour is unchanged.
- **D12 MediaAsset library, D13 author/updated-by foreign keys:** REJECTED. Not implemented.
- **B2B:** SW-08 net pricing, SW-13 coverage tooling and seeder guardrail, SW-16 agency self-registration, agency KYC, agency pricing, credit and settlement were not touched.

---

## 6. Production configuration inputs

| Input | Why it is needed |
|---|---|
| `ATLAS_SITE_URL` | Canonical URLs, sitemap, hreflang and the e-mail verification link. It currently defaults to `http://localhost:8000`; the verification e-mail in testing contained that host. |
| SMTP credentials and sender identity | Transactional e-mail currently uses the console backend. Real delivery, bounce handling and Bengali e-mail rendering are unverified. |
| Final legal pages and their URLs | The signup consent checkbox must link to them. |
| Production image/CDN policy | Hero images are stored through Django media; confirm the storage and cache policy before launch. |
| Confirmation of the cancellation penalty schedule wording | The engine applied an 18,860.40 BDT penalty (30 %) on the tested booking. The public policy text must state the same rule. |

---

## 7. What is not blocked

The B2C journeys do not need these inputs to function: browsing, search and autocomplete, package detail, instant booking, sandbox payment, My Trips, booking detail, cancellation, quote request and account management all ran end to end. The owner inputs above are needed for **customer acceptance and launch**, not for continued development.
