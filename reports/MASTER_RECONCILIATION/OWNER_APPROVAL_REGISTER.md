# Owner Approval Register

**Document:** 07/10 of the Master Reconciliation set
**Date:** 2026-12-08

---

## 1. What was done under existing authorization

| Work | Basis for authorization |
|---|---|
| SW-04 canonical outbound links | Phase 03 "customer-facing UX corrections" — no gate stated; defect fix |
| SW-05 preference-save feedback | Phase 03 — no gate stated |
| SW-07 payment heading | Phase 03 — no gate stated |
| SW-09 MFA routing | Phase 03 — no gate stated, explicitly "without weakening authentication" |
| SW-11 Bengali `INTERNATIONAL` | Phase 05 — "correct the untranslated label"; labels-only, and in the end **no migration was required** |
| SW-14 autocomplete front end | Phase 04 — "Frontend work" listed in full; backend reused, not rebuilt |
| SW-15 KYC portal submission | Phase 06 — "Implement the missing authorized onboarding workflow" (SW-15); SW-16 deliberately excluded |

## 2. What was **not** done because it needs the owner

| Item | Gate | What the owner must provide | Consequence today |
|---|---|---|---|
| **SW-01 / SW-02** ON_REQUEST UI + payment journey | WP06.2a is separately gated; the prompt forbids treating project completion as G2 authorization | An explicit authorization for WP06.2a (or a decision that the UI gap is acceptable) | Money is safe (service guard), but a pending ON_REQUEST booking still shows "Pay now" and the pay page opens; the selected departure still says "(N seats left)" |
| **SW-08** B2B net pricing (A-06-17) | Policy approved; implementation recorded as NOT AUTHORISED | Authorization to change commercial calculation | Agency prices remain on the existing price-book logic |
| **SW-13** future-year price coverage (A-06-16) | Policy approved; implementation NOT AUTHORISED | Authorization + the chosen option | Existing books unchanged; SW-13a UI protection already prevents misleading prices |
| **SW-16** public agency registration | New business workflow | Approval of the workflow (verification, approval chain, credit policy) | Agencies are created by an administrator; the service `apply_agency` already exists |
| **SW-17** Reviews and CMS | New scope + unresolved policies (eligibility, moderation, CMS architecture) | Approved policies and architecture | `apps/reviews` and `apps/cms` remain empty scaffolds |
| **Deployment** | Explicit owner authorization | Hosting target, domain, TLS, production secrets, live email/payment credentials | Configuration is documented; nothing was deployed |
| **Live payments** | External credentials | A gateway account and keys | Sandbox integration is complete and tested |
| **KYC retention period** | A-4: policy support approved, period not | An approved retention period | Deletion stays disabled by design (`RetentionPolicy` refuses to activate without a period) |

## 3. Open decisions the agent deliberately did not invent

1. Whether an ON_REQUEST pending booking should also be cancellable from the same
   page when the pay action is hidden (WP06.2a scope).
2. Whether notification preference rows should show human event labels (NEW-02).
3. B2B discount storage (per agency vs global) and rounding for SW-08.
4. Whether agency registration is self-service or invitation-only (both service
   paths exist: `apply_agency`, `create_invitation`).
5. Review eligibility (completed booking only?) and moderation (pre- or
   post-publication).

## 4. Credentials status

| Integration | Status |
|---|---|
| Payment gateway | **Sandbox only.** No live adapter, no live keys, nothing invented |
| Email | Console backend in development; SMTP settings documented; no provider key supplied |
| SMS | Not implemented; no provider selected |
| Storage | Local private storage for KYC; no cloud bucket configured |
| Database | Local MySQL 8.0.46 with development credentials |

No secret, token or password was written into the repository. `.env` is
git-ignored and was created locally from `.env.example` only to run QA.
