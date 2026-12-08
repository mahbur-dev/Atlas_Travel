# R2.1 — SW-09 Browser QA: MFA verification session handling

**Date:** 2026-12-08
**Feature under test:** SW-09 — a session whose second factor is already satisfied must not be asked for a code again on refresh, revisit or back navigation.
**Browser:** Chromium (cloud browser), real flows against the running dev server.
**Commit under test:** `db08673`

## 1. Controlled test account

| Property | Value |
|---|---|
| Account | `qa.mfa@atlas.local` |
| Role | `ADMIN`, `is_staff = True` (an MFA-required role, so `MFAEnforcementMiddleware` applies) |
| Password | sandbox demo password |
| Second factor | confirmed RFC-6238 TOTP device (30-second step, 6 digits), enrolled through `confirm_mfa_enrollment` |

Codes were generated from the account's own secret with an independent TOTP implementation inside the browser (WebCrypto HMAC-SHA1), not copied from the server, so the verification path really validated a fresh code.

No security control was disabled for this test. The middleware, the `MFA_SESSION_KEY` gate and replay rejection stayed in force.

## 2. Procedure and results

| # | Step | Expected | Observed | Result |
|---|---|---|---|---|
| 1 | Password login as `qa.mfa@atlas.local` | Redirect to the second factor, not to the app | `302` → `/en/accounts/mfa/verify/?next=/en/dashboard/` | PASS |
| 2 | Verify page rendering | Code field and Verify button | page renders, `input[name=code]` present | PASS |
| 3 | Submit deliberately wrong code `000000` | Refusal, stay on page | 200, alert “That code is not valid. Try the next one.” | PASS |
| 4 | Submit the current valid code | Accepted, redirect to destination | `302` → `/en/dashboard/staff/`, session marked verified | PASS |
| 5 | Re-request `/en/accounts/mfa/verify/?next=/en/dashboard/` directly | Redirect away; no form | 200 at `/en/dashboard/staff/`, `input[name=code]` count = 0 | PASS |
| 6 | Reload the dashboard | Session persists | 200, still authenticated | PASS |
| 7 | Browser Back after success | No return to a code prompt | lands on `/en/dashboard/staff/`, no code field | PASS |
| 8 | Log out, then request the verify endpoint | Unauthenticated users go to login | `/en/accounts/login/?next=/en/accounts/mfa/verify/…` | PASS |
| 9 | Log out, then request a protected page | Redirect to login | `/en/dashboard/staff/` → `/en/accounts/login/?next=/en/dashboard/staff/` | PASS |
| 10 | Confirm logout cleared the session | No account identity in the header | session gone, header shows anonymous state | PASS |

The back-navigation case is the one SW-09 exists for: after a successful verification the history entry for `/accounts/mfa/verify/` re-issues a GET, which now redirects to the intended destination instead of rendering a second “enter a code” form whose submit would imply a new login.

## 3. Evidence

| File | Content |
|---|---|
| `qa_artifacts/ui/r2_1/sw09-verify-1440.png` | Second-factor page after password login |
| `qa_artifacts/ui/r2_1/sw09-verify-error-1440.png` | Invalid-code message, form retained |
| `qa_artifacts/ui/r2_1/sw09-after-success-1440.png` | Post-verification staff dashboard |
| `qa_artifacts/ui/r2_1/sw09-verified-revisit.png` | Direct revisit of the verify endpoint landing on the dashboard |
| `qa_artifacts/ui/r2_1/sw09-session-persist.png` | Reloaded authenticated dashboard |
| `qa_artifacts/ui/r2_1/sw09-unauthorized.png` | Verify endpoint while signed out → login |

## 4. Security observations

- A fresh password authentication still clears `MFA_SESSION_KEY`, so the factor is required once per login.
- The middleware remains deny-by-default for MFA-required roles; the exemption list is unchanged.
- Replay rejection (`last_counter`) remains active: the earlier code cannot be reused in the same step.
- Unauthenticated access to MFA endpoints and to protected pages redirects to login with a `next` parameter; no page content is served.

## 5. Verdict

SW-09 is **verified**: successful verification is not requested again on revisit, refresh or back navigation; session persistence, logout, unauthorised access and the existing protections all behave as designed. No defect found; no code change made in this phase.
