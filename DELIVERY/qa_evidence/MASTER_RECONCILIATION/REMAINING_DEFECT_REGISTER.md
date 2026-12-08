# Remaining Defect Register (reconciled)

**Document:** 05/10 of the Master Reconciliation set
**Date:** 2026-12-08
**Supersedes:** `docs/ATLAS_SITE_WIDE_REMAINING_DEFECT_REGISTER.md` for status only

---

## 1. Status after this pass

| ID | Defect | Status before | Status now | Evidence |
|---|---|---|---|---|
| SW-01 | ON_REQUEST pending booking offers "Pay now"; pay page opens | OPEN — APPROVAL (WP06.2a) | **OPEN — BLOCKED BY APPROVAL** (unchanged) | Reproduced: `_detail_context` sets `can_pay` from status+outstanding only; `pay` GET renders before the guard |
| SW-02 | ON_REQUEST departure not visibly distinct in selectors | OPEN — APPROVAL | **PARTIALLY IMPLEMENTED** (unchanged) | Package detail already shows an ON_REQUEST alert + "Request this departure"; the departure `<select>` still reads "(N seats left)" |
| SW-03 | Post-payment flash described the wrong state | FIXED | FIXED (verified) | `payments/views.py` reloads before messaging |
| SW-04 | Outbound email link used the request host | OPEN — APPROVAL | **FIXED this pass** | `accounts/services.py` uses `ATLAS_SITE_URL`; `test_verification_email_uses_the_configured_site_url` |
| SW-05 | No confirmation after saving notification preferences | OPEN — APPROVAL | **FIXED this pass** | `messages.success`; browser alert observed; `test_saving_notification_preferences_confirms_the_save` |
| SW-06 | Quote request accepted a return before travel | FIXED | FIXED (verified) | `quotes/views.py`, `test_site_wide_qa_fixes.py` |
| SW-07 | Payment heading rendered a dangling "·" | OPEN — APPROVAL | **FIXED this pass** | `bookings/pay.html` conditional; `test_payment_heading_has_no_dangling_separator_for_a_custom_booking` |
| SW-08 | B2B net pricing not applied (A-06-17) | APPROVED, not authorized | **BLOCKED BY APPROVAL** | No change; commercial policy must be authorized |
| SW-09 | MFA step rendered at login URL; refresh/back odd | OPEN — APPROVAL | **FIXED this pass** | `accounts/views.py` redirects a satisfied session; `test_verified_mfa_session_is_redirected_away_from_the_verify_page` |
| SW-10 | Staff dashboard counted the wrong quote metric | FIXED | FIXED (verified) | `core/views.py` |
| SW-11 | "INTERNATIONAL" untranslated in Bengali | OPEN — needs migration | **FIXED this pass** | Lazy `PackageType` labels; **no migration needed** (values unchanged, autodetector reports no changes); browser shows "আন্তর্জাতিক" |
| SW-12 | 2027 departure booking raised HTTP 500 | FIXED | FIXED (verified) | `packages/views.py` |
| SW-13 | Departed year outside the price book (A-06-16) | APPROVED, not authorized | **BLOCKED BY APPROVAL** | No change |
| SW-13a | Page showed a price/Book CTA with no covering book | FIXED | FIXED (verified) | `tests/test_unpriced_departure.py` passes |
| SW-14 | No autocomplete in the search UI | OPEN — FRONTEND | **FIXED this pass** | `atlas.js`, `search.html`, `atlas.css`; 2 tests; browser run at 390 and 1440 |
| SW-15 | Agency portal had no KYC upload/submit | OPEN — FEATURE | **FIXED this pass** | `agency/kyc/` route + view + form + template; 6 tests |
| SW-16 | No public agency self-registration | OPEN — APPROVAL | **BLOCKED BY APPROVAL** | Requires owner approval of the business workflow |
| SW-17 | Reviews and CMS are not implemented | OPEN — APPROVAL | **BLOCKED BY APPROVAL** | `apps/reviews/models.py` and `apps/cms/models.py` are 0 bytes |

## 2. Defects found during this pass (new)

| ID | Severity | Finding | Resolution |
|---|---|---|---|
| NEW-01 | Low | In Bengali, autocomplete result-type badges rendered the API codes ("DESTINATION", "PACKAGE", "HOTEL") | Fixed in the same pass: translated via `data-kind-*` attributes; browser-verified ("গন্তব্য", "প্যাকেজ", "হোটেল") |
| NEW-02 | Low | Notification preferences table renders raw event codes (`booking.created`) rather than human labels | **Recorded, not fixed** — pre-existing copy that is outside the authorized scope of SW-05; needs wording approval |

## 3. Why SW-01 and SW-02 were not implemented

Both are explicitly gated. The master prompt states for Phase 01:

> "WP06.2a remains a separately gated work package. Implement this phase only if
> the current owner authorization explicitly covers it. The general
> project-completion objective must not be interpreted as automatic G2
> authorization."

No owner authorization for WP06.2a exists in this conversation. The defect was
therefore **verified and documented, not fixed**. The money is safe: the central
`start_payment` guard still refuses an ON_REQUEST booking (`DepartureOnRequest`),
and `tests/test_on_request_gate.py` passes. The gap is UI-only.

The exact fix, ready to apply when authorized:

1. `apps/bookings/views.py::_detail_context` — `can_pay` must also require
   `not (booking.departure and booking.departure.status == "ON_REQUEST")`.
2. `apps/bookings/views.py::pay` (GET) — for such a booking, `messages.info` +
   redirect to the booking detail (or quote form), before rendering the form.
3. `templates/bookings/detail.html` — show the enquiry CTA instead of "Pay now".
4. `templates/packages/detail.html` — label the option `ON_REQUEST` as
   "On request — enquiry only" instead of "(N seats left)".
5. Regression tests in `tests/test_on_request_gate.py`.

## 4. Why SW-08 and SW-13 were not implemented

Both have a recorded owner **decision** (A-06-16, A-06-17), and both are recorded
in the project's own documentation as **NOT AUTHORISED** for implementation. An
approval of policy is not an implementation instruction, and the master prompt
explicitly says not to decide unresolved commercial questions. They remain
untouched; no price, seed value or B2B calculation was changed.

## 5. Counts

| Status | Count |
|---|---|
| Fixed and verified in this pass | 7 (SW-04, 05, 07, 09, 11, 14, 15) |
| Already fixed (verified unchanged) | 5 (SW-03, 06, 10, 12, 13a) |
| Blocked by approval | 5 (SW-01, 02, 08, 16, 17) |
| Blocked by approval (policy) | 1 (SW-13) |
| Newly recorded, not fixed | 1 (NEW-02) |
