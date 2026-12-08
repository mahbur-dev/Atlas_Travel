# R2.1 — Outstanding Issues and Owner Approvals

**Date:** 2026-12-08
**Commit:** `b571e75`
**Rule:** nothing in this list was implemented, modified or “helpfully” fixed in this phase.

## 1. Approval-gated defects (unchanged)

| ID | Summary | State at `b571e75` | Why it is untouched |
|---|---|---|---|
| SW-01 | ON_REQUEST pending booking still offers “Pay now”; pay page opens | **OPEN — BLOCKED BY APPROVAL (WP06.2a)** | The service-layer guard (PRE-2A-01) still refuses money movement for ON_REQUEST bookings; the customer-facing action is the part awaiting the owner's WP06.2a decision. No source change. |
| SW-02 | ON_REQUEST departure not visibly distinct in the departure selector | **OPEN — BLOCKED BY APPROVAL (WP06.2a)** | Package detail already shows the ON_REQUEST alert and “Request this departure”; the `<select>` still reads “(N seats left)”. Same gate. |
| SW-08 (A-06-17) | B2B net/reseller pricing not applied | **BLOCKED BY APPROVAL** — policy approved, implementation not authorised | Commercial policy decision; no code, price or API contract changed. |
| SW-13 (A-06-16) | Departure year outside the price book | **BLOCKED BY APPROVAL** — policy approved, implementation not authorised | Same; SW-13a (unpriced departure protection) remains fixed and green. |
| SW-16 | No public agency self-registration | **BLOCKED BY APPROVAL** | Business workflow needs owner sign-off. |
| SW-17 | Reviews and CMS not implemented | **BLOCKED BY APPROVAL** | `apps/reviews/models.py` and `apps/cms/models.py` remain empty by design. |

WP06.2a remains the gate for SW-01 and SW-02. No owner approval was recorded in this phase.

## 2. Newer open findings (documented, not fixed)

| ID | Severity | State |
|---|---|---|
| NEW-02 | Low | Notification preferences still print raw channel/event codes (`email`, `booking.created`, …) in both locales, 28 rows. Confirmed again by reading the unchanged template; not re-photographed this phase. Reconciliation and suggested fix are in `NEW_DEFECT_REGISTER.md`. Open. |
| NEW-03 | Medium | Two identical files **inside one submission** bypass the duplicate pre-check and hit the `sha256` unique constraint (HTTP 500, transaction rolled back). Still open; the cross-submission duplicate path does return the friendly message (verified again). |
| NEW-04 | Low (gap) | No staff UI records a KYC decision; the admin is read-only and `review_agency_submission` is service-only. Verified read-only again; approval executed through the service and re-verified in the portal. Open. |

## 3. Approvals still required before production

| Item | Needed from owner |
|---|---|
| WP06.2a / SW-01 / SW-02 | Decision on ON_REQUEST payment behaviour |
| SW-08, SW-13 | Implementation authorisation (policy already approved) |
| SW-16, SW-17 | Business-workflow approval |
| NEW-03 fix, NEW-04 staff decision UI | Authorisation for a separate change |
| Production deployment, live payments, live email | Credentials and explicit go-ahead |
| Exact-reference hero acceptance | The two original reference illustrations |

## 4. What this phase did not do

No pricing, booking, payment or API contract change. No SW-01/SW-02/SW-08/SW-13/SW-16/SW-17/NEW-02 implementation. No destructive Git operation. No deployment.
