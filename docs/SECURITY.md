# Security Architecture

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** SEC-001
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning
**Version:** 1.1
**Last updated:** 2026-11-27
**Revision:** 1.1 — adds cost/margin confidentiality and room inventory integrity controls
**Related:** `ARCHITECTURE.md` §13, `BUSINESS_RULES.md` §8–§10, `ROLES_PERMISSIONS.md`, `API_CONTRACTS.md` §8

---

## 0a. Implementation status (remediation, 2026-11-30; round 2 2026-11-30)

This section records what the code actually does. It supersedes earlier
"planned" wording where the two differ.

**Implemented and tested**

| Control | Implementation | Evidence |
|---|---|---|
| Password hashing | Django `Argon2PasswordHasher` first in `PASSWORD_HASHERS`; legacy PBKDF2 hashes are upgraded on the next successful sign-in | `tests/test_security.py::test_new_passwords_are_argon2id`, `test_legacy_pbkdf2_hash_is_upgraded_on_login` |
| MFA (TOTP) | RFC 6238 TOTP (SHA-1, 6 digits, 30 s), ±1 step window, replay rejection by counter, 8 single-use SHA-256-hashed recovery codes. Secrets are encrypted at rest with Fernet; `raw_secret` only exists in memory | `apps/accounts/totp.py`, `apps/accounts/crypto.py`, `tests/test_security.py`, `tests/test_totp_encryption.py` |
| MFA enforcement | Middleware blocks every page for staff roles and agency OWNER/FINANCE until the session is verified; unenrolled users are forced to setup | `apps/accounts/middleware.py`, `test_middleware_forces_enrollment_for_staff` |
| Email verification | Selector + hashed single-use secret, 48 h TTL, resend from profile, booking gate in the service layer | `apps/accounts/services.py`, `test_verification_token_is_single_use_and_marks_the_user`, `test_unverified_user_cannot_book` |
| Login throttling | 5 failures / 15 min per account with 15→30→60 min escalation; 20 failures / 15 min per IP; generic error messages; all attempts audited in `LoginAttempt` | `apps/accounts/backends.py`, `apps/accounts/throttle.py`, three throttling tests |
| Proxy trust | `X-Forwarded-For` is used only when the immediate peer is in `DJANGO_TRUSTED_PROXIES`; rightmost untrusted hop wins | `test_forwarded_for_is_ignored_from_an_untrusted_peer` |
| Sessions / transport | HttpOnly + SameSite=Lax cookies, `Secure` on when `DEBUG=false`; staff/agency-finance 8 h idle + 12 h absolute, customers 30 days idle (set per session at login and enforced by middleware); 30 min reset timeout; CSRF; CSP/HSTS/referrer configurable | `atlas/settings.py`, `apps/accounts/session_policy.py`, `tests/test_session_and_guest.py` |
| Production startup | `DJANGO_ENV=prod` refuses to import with a missing/known dev secret, missing hosts, dev DB password, non-HTTPS CSRF origin, missing TOTP key, unsafe HSTS/redirect combination, console email or insecure cookies | `atlas/settings.py::_validate_production`, `tests/test_production_settings.py` |

**Not implemented / residual risk (do not claim otherwise)**

- No WebAuthn/passkeys and no SMS fallback. Recovery is via single-use codes or
  the shell break-glass path in `README.md` §9.
- The TOTP encryption key is held in the process environment; production should
  source it from a secret manager/KMS. Key rotation is supported through
  `TOTP_ENCRYPTION_KEY_OLD` + `manage.py encrypt_totp_secrets` (see §3a).
- Guest checkout is intentionally **disabled** (`ALLOW_GUEST_CHECKOUT=False`);
  every booking requires an authenticated, email-verified account. There is no
  claim-by-reference flow.
- Throttling is lockout-based, not `sleep()`-based: deliberate delays inside a
  request are a denial-of-service amplifier.
- Email verification is enforced for booking creation, but an operator can set
  `EMAIL_VERIFICATION_ENFORCED=false`; that is a documented policy switch.
- Password breach-list (HIBP) checks are not performed.
- The CSP is conservative but still allows inline styles/scripts required by the
  current templates; a nonce-based CSP is future work.

**Open readiness defects found on 2026-12-03.** The implementation does not yet
match §6.1: passport numbers are plain `CharField` values in `accounts` and
`bookings`, the booking admin shows the raw value, and there is no KYC document
model or private document storage. `Booking.set_status()` also accepts any status,
so the transition rules in §4 are not enforced. Agency credit is not checked when a
booking is created. These are open Phase 05 defects (`PHASE_05_AUDIT.md` §3–§5),
not completed controls. There is no PII-scrubbing log filter either; only the
request-id filter exists.

## 0b. TOTP key management

- `TOTP_ENCRYPTION_KEY` is a urlsafe-base64 32-byte Fernet key. Generate one with
  `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
  and store it in the deployment secret manager.
- `TOTP_ENCRYPTION_KEY_OLD` (optional) lets the application decrypt rows written
  with the previous key during a rotation window.
- Rotate: set the new key as primary, keep the old key as `_OLD`, deploy, run
  `manage.py encrypt_totp_secrets`, verify, then remove `_OLD`.
- Existing plaintext base32 rows are readable and are migrated by
  `manage.py encrypt_totp_secrets` (or on the device's next save).
- `manage.py encrypt_totp_secrets --dry-run` reports what would change without
  writing. The command never prints secret material.
- Losing every key makes existing TOTP enrolments unrecoverable; affected users
  must be reset with the shell break-glass command, which deletes the factor.

## 1. Scope and assets

**Assets ranked by impact if compromised.**

| Rank | Asset | Impact |
|---|---|---|
| 1 | Payment records and ledger | Financial loss, fraud, audit failure |
| 2 | Traveller PII (passport, DOB, medical notes) | Identity theft, legal liability |
| 3 | Agency pricing and ledgers | Commercial damage, cross-tenant breach |
| 4 | Booking integrity (capacity, price) | Revenue loss, customer harm |
| 5 | Staff accounts | Full platform compromise |
| 6 | Content and SEO | Reputation, traffic loss |

**Trust boundaries.** Browser ↔ application (untrusted), gateway ↔ webhooks (signature
verified), agency users ↔ tenant data (authenticated but scoped), staff ↔ admin (highest
privilege, MFA required).

---

## 2. Threat model (STRIDE)

| Threat | Scenario | Control |
|---|---|---|
| **Spoofing** | Credential stuffing on customer login | Argon2 hashing, rate limiting, account lockout, optional MFA |
| Spoofing | Forged payment webhook | HMAC signature verification over the raw body, timestamp window |
| **Tampering** | Client edits price or booking amount in the request | Server recomputes; `input_hash` comparison; amounts read-only in the UI |
| Tampering | Client sends another agency's `agency_id` | Scope derived from membership only; client-supplied ids ignored |
| **Repudiation** | "I never agreed to that cancellation" | Append-only audit trail with actor, IP, before/after values |
| **Information disclosure** | Enumerating `/bookings/{id}` | UUID public ids; 404 (not 403) for out-of-scope rows |
| Information disclosure | Passport numbers in admin lists or exports | Field-level encryption, masking, permission-gated export |
| Information disclosure | Private KYC documents via public URL | Private bucket, signed short-lived URLs, ownership check |
| **Denial of service** | Search or quote endpoint flooding | Per-scope throttles, query budgets, caching |
| DoS | Oversell race exhausting capacity | Row locks, holds, CHECK constraints |
| **Elevation of privilege** | `is_staff` treated as authorization | Explicit permission checks everywhere; no `is_staff` shortcuts |
| Elevation | IDOR on traveller or document endpoints | Object-level checks in selectors; tests per endpoint |

---

## 3. Authentication

| Control | Requirement |
|---|---|
| Password storage | Argon2id (Django default hasher), never reversible |
| Password policy | Minimum 10 characters; block the top 10,000 common passwords; no forced composition rules |
| Login identifier | Email, unique and case-insensitive |
| Brute force | 5 failed attempts → 15-minute lock per account; IP-based throttle in parallel |
| Enumeration | Login and reset always return the same message and timing profile |
| Password reset | Single-use token, 30-minute expiry, invalidated on password change |
| Email verification | Required before booking creation (authenticated customers only; guest checkout disabled) |
| MFA | **Mandatory for staff** (TOTP), optional for customers, required for agency OWNER/FINANCE |
| Session lifetime | Staff/agency-finance 8 hours idle / 12 hours absolute; customers 30 days idle; reset tokens 30 minutes. Implemented per session at login; the absolute cap is enforced by `SessionPolicyMiddleware`. |
| Session invalidation | On password change, role change, agency suspension, or explicit logout-all |
| Concurrent sessions | Allowed, but visible in account settings with revoke |

---

## 4. Authorisation

Three layers, all mandatory (`ROLES_PERMISSIONS.md` §1):

1. **Role** — Django groups and permissions, never `is_staff` checks.
2. **Object scope** — selectors require an actor; agency scope comes from membership.
3. **State guards** — services reject illegal transitions regardless of role.

**Deny by default.** A new endpoint without an explicit permission class fails closed (test
enforced). Admin models require explicit `has_*_permission` implementations for sensitive
models.

---

## 5. Web application protections

### 5.1 CSRF

- Django CSRF middleware enabled globally; `CSRF_TRUSTED_ORIGINS` explicit per environment.
- Every HTMX mutation sends `X-CSRFToken`; the token is refreshed on login.
- Webhooks are exempt but signature-verified — never exempt without verification.

### 5.2 XSS

- Django autoescaping on; `|safe` is forbidden except on output of the constrained rich-text
  renderer (allow-list of tags and attributes, no inline styles or scripts).
- Content Security Policy: `default-src 'self'`, no `unsafe-inline` for scripts (nonce for the
  few inline bootstrap values), explicit `img-src`/`font-src` allowances.
- User-generated content (reviews, enquiry messages) is escaped and rendered as text.
- File uploads cannot be served as HTML: `X-Content-Type-Options: nosniff`, download
  disposition for documents.

### 5.3 Clickjacking and transport

| Header | Value |
|---|---|
| `X-Frame-Options` | `DENY` (admin and account), `SAMEORIGIN` where embeds are needed |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains; preload` |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | Disable geolocation, microphone, camera unless needed |
| `Content-Security-Policy` | As above, report-only first, then enforced |

### 5.4 SQL injection

Django ORM and parameterized queries only. Raw SQL requires review, must use parameters, and
is limited to reporting queries in `analytics`.

### 5.5 Open redirect and SSRF

- Redirect targets validated against an allow-list of internal paths.
- No user-supplied URL is ever fetched server-side (no image import from arbitrary URLs).

---

## 6. File uploads and media

| Control | Requirement |
|---|---|
| Size limit | 5 MB images, 10 MB documents (configurable) |
| Type validation | Extension allow-list **plus** content sniffing (magic bytes), not the client MIME |
| Image processing | Re-encode through Pillow to strip EXIF and embedded payloads |
| Storage | Public media in a public bucket; KYC, proofs and documents in a **private** bucket |
| Access | Private files served only through a signed URL with a short expiry, after an ownership check |
| Filenames | Randomised storage keys; original name stored as metadata only |
| Serving | Never executed, never served from the application origin as HTML |
| Antivirus | Optional hook for a scanner; documented as an integration point, not assumed |

### 6.1 PII encryption

| Field | Protection |
|---|---|
| `passport_number`, `medical_notes` | Encrypted at rest with a key from the environment (Fernet/AES-GCM via a custom field) |
| Bank details on agency profile | Encrypted; masked in UI after entry |
| Passwords | Argon2 hash (not encryption) |
| Backups | Encrypted at rest |
| Logs | PII never logged; a scrubbing filter redacts patterns for passport and card numbers |

Encryption keys are versioned to allow rotation without data loss.

---

## 7. Payment security

| Control | Requirement |
|---|---|
| Amount authority | The server computes the amount; the client never sends an amount to charge |
| Verification | Only gateway-verified or finance-verified payments count (`BOOKING_WORKFLOW.md` §7) |
| Webhook signature | HMAC over the raw body, secret from the environment, 5-minute replay window |
| Webhook idempotency | Unique `(provider, event_id)`; duplicates acknowledged and ignored |
| Amount mismatch | Rejected, flagged, never confirmed |
| Card data | **Never** stored, logged or transmitted through Atlas servers; the gateway hosts the form |
| Manual proofs | Required file, finance-only verification, duplicate-reference detection |
| Refund control | Requester ≠ approver; refund ≤ payment; gateway reference recorded |
| Reconciliation | Hourly task compares pending payments with the provider; daily ledger balance check |
| Fraud signals | Velocity per email/IP, mismatched payer name, repeated failed attempts, new account + high value |

---

## 8. Secrets and configuration

| Rule | Detail |
|---|---|
| Storage | Environment variables only; never in the repository, database or client bundles |
| `.env` handling | `.env.example` documents keys with placeholder values; `.env` is git-ignored |
| Rotation | Gateway keys, email credentials and encryption keys are rotatable; documented procedure |
| Access | Production secrets available only to the deployment environment, not to developers |
| Logging | Secrets are never logged; a startup check fails fast if a required secret is missing |
| Third-party keys | Scoped to the minimum permission (e.g. email send-only) |

---

## 9. Database security and integrity

| Control | Requirement |
|---|---|
| Least privilege | The application user has DML on application tables only; no `GRANT`, no `FILE`, no `SUPER` |
| Migrations | Run by a separate user with DDL rights |
| Audit table | `AuditEvent` has no `UPDATE`/`DELETE` grant to the application user in production |
| Encryption | Storage-level encryption at rest; TLS in transit (`REQUIRE SSL` for the app user) |
| Backups | Automated, encrypted, off-host; **restore tested monthly** |
| RPO / RTO | 15 minutes / 4 hours |
| Immutability | Published-version child tables get `BEFORE UPDATE`/`BEFORE DELETE` triggers in production hardening |
| PII minimization | Only fields needed for travel are stored; no card data, no national ID copies beyond KYC |
| Replica access | Read replicas are read-only and scoped to reporting |

**Why triggers in addition to service guards.** A migration, a shell session or a future
developer can bypass the service layer. The database is the last line of defense for the
immutability rules that protect financial history.

---

### 9.1 Room inventory integrity (BD-01)

The room ledger is a financial control as much as an inventory one: an inflated `total_rooms`
sells a room that does not exist, and a deflated one hides sellable stock.

| Control | Detail |
|---|---|
| Write path | Counters change only through `inventory.services`, inside the reservation transaction |
| Permission | `inventory.manage_room_inventory` for totals/blocks; not granted to general staff |
| Reason required | Every stock correction and block records a reason; the service refuses without one |
| Constraint | `held + sold + blocked <= total` at the database, so a bug cannot oversell |
| Audit | `AuditEvent` with before/after on every counter change, plus `RoomInventoryBlock` history |
| Reconciliation | Nightly comparison against `RoomReservation`; drift alerts before any repair |
| Privilege separation | Application DB user has no `ALTER`/`TRUNCATE` on inventory tables in production |

A manual `UPDATE` on `room_inventory_day` outside the service is treated as an incident, not
a shortcut: it is the fastest way to create an unexplainable overbooking.

### 9.2 Cost, margin and supplier-rate confidentiality (BD-02)

Cost data is commercially sensitive: it reveals supplier contracts and negotiating position.
It is protected as confidential business information, not merely hidden in the UI.

| Control | Detail |
|---|---|
| Serializer allow-lists | Customer, public and agency serializers enumerate fields explicitly; cost keys are absent, not merely undocumented |
| Contract tests | Every external endpoint asserts the absence of `cost_*`, `margin_*`, `final_cost_total`, `expected_gross_profit` |
| Permission gate | Cost views require `pricing.view_cost_breakdown`; the URL returns 403 without it |
| Agency exclusion | No agency role, including `AGENCY_FINANCE`, may read Atlas cost or margin |
| PDFs and exports | Invoice and voucher templates render from a customer projection that has no cost fields |
| Logs | Cost values are excluded from application logs and error reports; only ids are logged |
| Audit | Every cost view by a staff user above the configured sensitivity threshold is logged |
| Override trail | `PricingOverrideLog` is append-only with mandatory reason, actor, timestamp and IP |

**Threat modelled.** An agency principal with portal access screenshots a cost figure and uses
it to demand a lower net rate, or a departing employee exports the cost base. Both are
prevented by absence of the data in the API rather than by policy alone.

---

## 10. Logging, monitoring and audit

| Stream | Content | Retention |
|---|---|---|
| Application log | Structured JSON, request id, no PII | 30 days |
| Security log | Failed logins, permission denials, signature failures, rate-limit hits | 1 year |
| Audit log (`AuditEvent`) | Business and financial mutations with before/after | 2+ years |
| Access log | HTTP requests, status, latency | 30 days |
| Error tracking | Sentry-compatible, PII scrubbed | 90 days |

**Alerts (must exist before launch):**

- Payment verification queue older than 2 hours.
- Ledger imbalance detected.
- Spike in 403/404 on partner endpoints (possible probing).
- Webhook signature failures above threshold.
- Failed login spike per IP or account.
- Booking confirmation with unverified payment (should be impossible — alert is a tripwire).
- Error rate above 1% for 5 minutes.
- Disk, database connections, queue depth.

---

## 11. Abuse prevention

| Vector | Control |
|---|---|
| Login brute force | Per-account lockout + per-IP throttle |
| Registration spam | Email verification, disposable-domain block list, rate limit |
| Quote spam | Rate limit, optional CAPTCHA on repeated submissions, moderation queue |
| Search scraping | Throttle, result caps, no bulk export endpoint |
| Price scraping | Reasonable throttles; no aggressive blocking that harms real users |
| Coupon brute force | Rate limit on coupon validation, opaque error messages |
| File upload abuse | Size/type limits, rate limit, storage quota per account |
| Denial of service | Reverse proxy limits, per-endpoint throttles, cached public pages |

---

## 12. Data privacy

| Concern | Approach |
|---|---|
| Lawful basis | Booking fulfilment (contract), consent for marketing |
| Data minimization | Collect only what travel requires; medical notes optional |
| Access | Customers can view and correct their data in the dashboard |
| Deletion | Account deletion anonymizes PII while retaining financial records (legal obligation) |
| Export | Self-service export of own bookings and profile |
| Retention | Bookings/payments 7 years; analytics 400 days; login attempts 90 days; audit 2 years |
| Third parties | Only contracted processors; no PII sent to analytics |
| Consent | Cookie consent gates non-essential scripts; marketing opt-in is explicit and revocable |
| Children | Bookings for minors are made by an adult; no accounts for under-18s |

---

## 13. Dependency and supply chain

| Control | Requirement |
|---|---|
| Pinning | Locked versions for all dependencies |
| Auditing | `pip-audit` (or equivalent) in CI; high/critical findings block release |
| Updates | Monthly review; security patches within 7 days of disclosure |
| Source | PyPI only, no direct URLs or Git dependencies without review |
| Frontend assets | Vendored or built locally; no CDN script without SRI and review |
| Licence check | No copyleft dependency in the deployed application without approval |

---

## 14. Infrastructure hardening (documented for later phases)

Not deployed in Phase 00. When deployment begins:

- Admin panel on a separate hostname or path with IP allow-listing and MFA.
- TLS everywhere, HSTS preload, modern cipher suites.
- Database and Redis not exposed publicly; private network only.
- Object storage buckets private by default; public bucket only for marketing media.
- Least-privilege service accounts per component.
- Automated OS and dependency patching.
- Centralised logs with tamper-evident retention.

---

## 15. Incident response

| Stage | Action |
|---|---|
| Detect | Alert or report to support |
| Triage | Classify: data breach, financial, availability, or abuse |
| Contain | Revoke sessions, rotate keys, disable the affected endpoint, block the source |
| Eradicate | Patch, migrate, verify |
| Recover | Restore from backup if needed; verify ledger and capacity consistency |
| Review | Post-incident write-up within 5 business days; update this document |

**Breach notification.** Financial and PII incidents are escalated to the business owner
immediately; regulatory notification obligations are decided by the owner with legal advice.

---

## 16. Security testing plan

| Type | Cadence | Gate |
|---|---|---|
| Permission matrix tests | Every commit | Required |
| Cross-tenant access tests | Every commit | Required |
| Unverified-payment negative tests | Every commit | Required |
| Dependency audit | Every build | Required |
| CSRF/XSS spot tests | Per phase | Required |
| Upload validation tests | Per phase | Required |
| Manual penetration test | Before public launch and annually | Required |
| Rate-limit verification | Per phase | Required |
| Backup restore drill | Monthly | Required |

Details of test implementation are in `TESTING_STRATEGY.md` §8.

---

## 17. Security checklist per phase

| Phase | Must be true |
|---|---|
| 01 Foundation | Custom user model, Argon2, permission scaffolding, secret handling, secure headers, CI audit |
| 02 Geography/Inventory | Upload validation, admin permissions, audit events on catalogue changes |
| 03 Packages/Pricing | Publish guards, immutability triggers, price-floor guard, cost/margin never exposed |
| 04 Storefront | CSRF on HTMX, CSP, XSS escaping, rate limits, no PII in cache keys |
| 05 Booking/Payments | Verification guards, webhook signature + idempotency, ledger balance check, encryption of PII |
| 06 B2B | Tenant isolation tests, agency approval flow, credit-limit guard, document access control |
| 07 CMS/Reviews | Moderation, rich-text allow-list, media privacy |
| 08 Hardening | Penetration test, backup restore drill, alerting verified, incident runbook |
