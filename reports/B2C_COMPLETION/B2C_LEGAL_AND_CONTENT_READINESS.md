# Legal and content readiness (B2C)

Date: 2026-12-11
Rule applied: no legal text was invented, and no destination, price, review,
availability or testimonial was fabricated.

## 1. Legal documents

| Document | Exists? | Where it would appear | Status |
|---|---|---|---|
| Terms of service | No | Signup consent, footer | **BLOCKED** — owner must supply approved text and a URL |
| Privacy policy | No | Signup consent, footer, WhatsApp opt-in | **BLOCKED** — same |
| Refund and cancellation policy (customer summary) | No | Footer, booking detail, package detail | **BLOCKED** — same |
| Company registration block (legal name, address, trade licence, TIN) | No | Footer | **BLOCKED** — same |
| Cookie notice | Not needed today | — | No analytics, advertising or third-party cookies are loaded. Only the session and CSRF cookies exist, which are strictly necessary. Re-open this if analytics is added. |

### Consent links: what was found and what changed

- The signup checkbox said "I accept the terms of service and privacy policy"
  but rendered **no link**, because no document or URL existed. That is an
  uninformed consent.
- Change made: `ATLAS["TERMS_URL"]`, `ATLAS["PRIVACY_URL"]`,
  `ATLAS["REFUND_POLICY_URL"]` are read from the environment and exposed to the
  templates. When a value is set, the signup form and the footer show a real
  link. When it is empty, **no link and no placeholder policy page** is shown.
  Nothing is invented and there is no dead link.
- The WhatsApp opt-in records `consent_version` (`WHATSAPP_CONSENT_VERSION`,
  default `2026-12`) and the source screen. The wording is in the app
  (`templates/auth/whatsapp_phone.html`), but it does not yet link to a privacy
  notice that explains WhatsApp processing, because that notice does not exist.

### Exact inputs the owner must supply

| Field | Used by | Format |
|---|---|---|
| `ATLAS_TERMS_URL` | Signup consent, footer | Absolute `https://` URL to the approved terms |
| `ATLAS_PRIVACY_URL` | Signup consent, footer, WhatsApp opt-in (once linked) | Absolute `https://` URL |
| `ATLAS_REFUND_POLICY_URL` | Footer, booking/package pages (once linked) | Absolute `https://` URL |
| Terms body | — | Approved text, at least: who the contract is with, what a deposit means, what a cancellation costs, governing law and dispute route |
| Privacy body | — | Approved text, at least: data collected (name, e-mail, phone, passport data, payment reference), purpose, retention, processors (hosting, payment, WhatsApp/Meta), customer rights and the contact for requests |
| Refund summary | — | Must agree with `ATLAS["PACKAGE_CANCEL_TIERS"]` and `HOTEL_CANCEL_POLICY_DEFAULT`, and with how refunds are processed |
| Company block | — | Legal name, registered address, trade licence number, TIN, support phone |

Until these exist, the site must not be described as legally launch-ready.

## 2. Catalogue content

Measured on the development database on 2026-12-11:

| Content | Count | Comment |
|---|---|---|
| Destinations | 2 (Bangkok, Cox's Bazar) | Demo data |
| Packages | 2 | Demo data |
| Package departures | 7 | Demo data |
| Hotels | 3 | Demo data |
| Travel guides (published posts) | 0 | The journal is empty |
| Photography | 0 real images | Slots render typographic "plates" by design; no stock images were added |

Consequences:

- The homepage, destination pages and package pages render correctly, but the
  catalogue is too thin to be a credible launch. Two destinations and two
  packages do not support "destinations across Bangladesh and beyond".
- The travel journal has no posts, so the "Travel journal" link leads to an
  empty state. That is honest but it is not launch content.
- Destination and package copy that exists was written for the demo. The owner
  must confirm every fact (season, inclusions, price book, hotel names, meal
  plans) before publication.

### Exact inputs the owner must supply

| Field | Where | Note |
|---|---|---|
| Destination list | Admin → Destinations | Name, slug, country, short and long description, best season, highlights, hero image, alt text |
| Package list | Admin → Packages | Name, itinerary days, inclusions/exclusions, hotel component, 2027 cost sheet and price book, cancellation policy, hero image |
| Departure calendar | Admin → Package departures | Real dates, seats, status (`SCHEDULED` or `ON_REQUEST`) |
| Hotel list | Admin → Hotels | Real names, room types, base prices, tax, check-in/out times, house rules |
| Photography | Media upload | Owned or licensed images plus alt text. Until then the typographic plates remain. |
| Guide posts | Admin → CMS | At least three real articles with an author and a publication date |

Do not publish a price, availability or review that has not been confirmed.

## 3. Marketing claims already on the site

The following are shown to customers today and must be confirmed by the owner
before launch, because they are promises:

- "Real inventory, never overbooked"
- "Human travel designers on call"
- "Transparent pricing"
- "Saturday–Thursday, 9am–8pm (GMT+6)" and `support@atlas.local`
- Category labels are English on Bengali pages (recorded decision D-B2C-05)

## Status

| Item | Status |
|---|---|
| Code supports legal document links | PASS (waiting on URLs) |
| Terms of service | BLOCKED |
| Privacy policy | BLOCKED |
| Refund and cancellation summary | BLOCKED |
| Company registration block | BLOCKED |
| Catalogue depth | BLOCKED (2 destinations, 2 packages, 0 guides) |
| Photography | PARTIAL (typographic plates, no images) |
| Invented content | None |
