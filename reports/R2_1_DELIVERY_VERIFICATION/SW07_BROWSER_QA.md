# R2.1 — SW-07 Browser QA: custom booking payment heading

**Date:** 2026-12-08
**Feature under test:** SW-07 — a quote-converted (custom) booking has no package title, so the payment page must not render a dangling separator.
**Browser:** Chromium (cloud browser session), real requests against the running Django dev server at `127.0.0.1:3000` via its preview origin.
**Commit under test:** `db08673`

## 1. Fixture

A synthetic custom booking was created through the ORM in the development database, following the same shape the regression test uses:

| Field | Value |
|---|---|
| Reference | `ATL-2026-114849` |
| Owner | `qa.custom@atlas.local` (CUSTOMER, email verified) |
| Product type | `PACKAGE`, `is_custom = True` |
| Quote | accepted quote, BDT 150,000.00 |
| Status | `PENDING_PAYMENT` (so the payment page renders) |
| Package version / departure | none — this is the defect condition |

## 2. Procedure

Log in as the fixture owner, open `/en/booking/ATL-2026-114849/pay/`, and repeat under the Bengali locale (`/bn/...`). For each of the four captures the rendered heading block was read from the DOM (text and inner HTML), the trailing separator was tested with `/·\s*$/`, and horizontal overflow was measured as `document.documentElement.scrollWidth - window.innerWidth`.

## 3. Results

| Capture | Width | HTTP | H1 | Booking reference | Description line | Trailing “·” | Overflow |
|---|---|---|---|---|---|---|---|
| `sw07-pay-en-1440.png` | 1440 | 200 | Complete your payment | ATL-2026-114849 | `Custom itinerary` | no | 0 px |
| `sw07-pay-en-390.png` | 390 | 200 | Complete your payment | ATL-2026-114849 | `Custom itinerary` | no | 0 px |
| `sw07-pay-bn-1440.png` | 1440 | 200 | পেমেন্ট সম্পন্ন করুন | ATL-2026-114849 | `কাস্টম ভ্রমণসূচি` | no | 0 px |
| `sw07-pay-bn-390.png` | 390 | 200 | পেমেন্ট সম্পন্ন করুন | ATL-2026-114849 | `কাস্টম ভ্রমণসূচি` | no | 0 px |

The rendered description element for the English case was:

```html
<p class="small atlas-muted mb-1">
  Custom itinerary
</p>
```

The fallback branch (`{% if booking.is_custom %}{% trans "Custom itinerary" %}`) is taken, the `package_version_id` branch is skipped, and because there is no departure the ` · {{ departure_date }}` fragment is not emitted. The heading therefore ends with the identification text and no separator, in both locales.

## 4. Supporting observations

- The booking reference is shown as the card heading and matches the URL and the fixture.
- The payment action (“Pay in sandbox gateway”) is present; this booking is not ON_REQUEST, so no PRE-2A-01 guard applies here.
- Bengali page renders with the full translated heading and translated fallback text; no raw English leaked into the description line.
- No horizontal overflow at either breakpoint.

## 5. Verdict

SW-07 is **verified in the browser**: correct identification, no dangling separator, correct English and Bengali presentation, and a clean layout at desktop and mobile widths. No defect found; no code change made in this phase.
