# B2C Customer Portal — Remaining Gaps

Date: 10 December 2026
This list is limited to the B2C customer portal. Items outside the approved scope were not built.

## 1. Blocking for a public launch

| Gap | Impact | Owner action |
|---|---|---|
| Terms of Service and Privacy Policy pages have no approved content. The signup consent checkbox points to a destination without real legal text. | Customers cannot give informed consent; the checkbox is not legally meaningful. | Supply approved legal text and the final URLs; then wire the links. No text was invented. |
| No production database, domain, TLS or deploy was used or changed. | The verification was local and sandbox only. | Schedule a release with the normal production checklist. |
| Real e-mail delivery was not exercised; verification and reset links were read from the server log. | Deliverability, bounce handling and branding are unverified. | Test with the production mail provider. |

## 2. Deliberately not built (out of scope)

- Account deletion, e-mail address change and data export.
- Reviews and ratings.
- Any change to pricing, payment rules, refunds, cancellation penalties or snapshots.
- Any change to B2B pricing, agency workflows/KYC, reseller flows, SW-08 or SW-13.
- Legal text of any kind.
- A second authentication system: the portal reuses the existing User model, signup/login/logout, verification, reset, MFA, session policy and ownership rules.

## 3. Known limitations and residual risk

1. **Currency preference is display-only.** It is saved but does not convert or re-price anything. Prices and booking snapshots stay in the booking currency. A customer who selects USD still sees BDT amounts.
2. **Timezone preference is display-only.** It changes rendered times on the dashboard and My Trips, but stored timestamps and business-date boundaries do not change. The choice list is a short fixed list; an existing saved zone outside the list stays selectable.
3. **`must_change_password` API policy (corrected).** A flagged user is blocked from non-allow-listed `/api/` endpoints with HTTP 403 `PASSWORD_CHANGE_REQUIRED` by both the middleware and the DRF permission, using the shared exact-prefix allow list `MUST_CHANGE_PASSWORD_API_ALLOWED_PREFIXES`. Allow-listed endpoints (login, token refresh, logout, password reset/change, email verify, register, health, schema/docs) stay reachable. No further change needed unless the product wants the allow list narrowed.
4. **Duplicate e-mail on signup returns a generic message.** This reduces account enumeration but does not remove it completely (timing and other flows may still reveal information). A full anti-enumeration design needs rate limits and monitoring.
5. **My Trips pagination and status filter (corrected).** Independent pagination per group (`upcoming_page`, `pending_page`, `completed_page`, `cancelled_page`) and legacy `?page=` compatibility are implemented; the `?status=` filter is also implemented. Remaining risk: the page loads all of a customer's bookings into memory to group them (see item 9), and automated test coverage for the pagination parameters was added in the next completion phase.
6. **Web logout revokes API tokens.** Any signed-in API client of the same user is signed out too. This is intended, but it should be stated in customer-facing help.
7. **No account activity or session list.** Customers cannot see or revoke individual web sessions.
8. **Notification channel `sms` and `whatsapp` may not have a delivery provider.** The preferences are stored and displayed, but actual delivery depends on existing infrastructure.
9. **Dashboard loads all of a customer's bookings to compute groups and counts.** This is fine at current volume; a very large account would benefit from aggregate queries.
10. **No browser-level automated regression.** The 40 screenshots are evidence for this pass, not a repeatable test suite. Django-level tests cover behaviour, not rendering. Playwright is a dependency, but the browser binaries could not be installed in this environment (missing system libraries), so browser tests were not added or run here.
11. **No accessibility audit.** Focus order, contrast and screen-reader labels were not tested in this pass.
12. **QA artefacts remain in the working tree.** `qa_artifacts/b2c_portal/`, the older `qa_artifacts/` files and `logs/` are untracked and were not committed.
13. **Two QA users remain** (`qa.customer.1796843040364@atlas.local` and a temporary `portal.qa3.*` signup). They exist only in the local development database.

## 4. Recommended next steps

1. Obtain approved Terms and Privacy content, then link the signup consent and footer pages.
2. (Completed) `must_change_password` blocks non-allow-listed API endpoints via the shared exact-prefix allow list.
3. (Completed) My Trips has independent per-group pagination plus legacy `?page=` and `?status=` filtering.
4. Run a keyboard and screen-reader audit on the portal pages at 390 px and 1440 px.
5. Add a scheduled test that follows a verification link end to end with the real mail provider in staging.
6. Remove or archive the local QA users and screenshots before any repository cleanup.
