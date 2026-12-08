# Missing Feature Work Package Map

**Document ID:** QA-MAP-001
**Status:** Planning only — nothing implemented. F-7 and F-8 (the pricing work) were owner-approved on 2026-12-08; implementation is not authorised.
**Date:** 2026-12-08
**Baseline:** commit `fc767a6` on `d12c0f8`
**Related:** [remaining defect register](ATLAS_SITE_WIDE_REMAINING_DEFECT_REGISTER.md) · [audit completion matrix](ATLAS_FULL_WEBSITE_AUDIT_COMPLETION_MATRIX.md)

---

## 1. Purpose and classification rules

The audit found capabilities that do not exist. They are not all the same kind of
problem, and they must not be parked in one "missing features" bucket:

| Classification | Meaning | Treatment |
|---|---|---|
| **Defect in existing functionality** | A shipped surface behaves wrongly | Fix in the owning work package; already itemised in the defect register (SW-01…SW-13a) |
| **Incomplete workflow** | Part of a workflow exists and the rest is absent, so the workflow cannot complete | Finish the workflow in the phase that owns it |
| **Genuinely new feature** | Nothing exists; the product never claimed it | Scope, estimate and schedule as new work |
| **Blocked by owner decision** | The work is small but changes commercial or customer-facing behaviour | Needs an explicit owner answer before code |
| **Approved — implementation pending** | The owner has answered the policy question; no code or data has changed | Needs a separate execution instruction |

Only the last three kinds appear below. Defects are deliberately excluded here and
stay in the defect register, so the two lists do not double-count.

## 2. Summary map

| # | Capability | Classification | Evidence of current state | Decision needed | Proposed WP |
|---|---|---|---|---|---|
| F-1 | Search autocomplete frontend integration | **Incomplete workflow** (corrected 2026-12-08) | Backend exists: `GET /api/v1/search/autocomplete/` (`apps/core/api_search.py`), 2-character minimum, max 8 suggestions, tested. Frontend missing: `templates/core/search.html` posts a plain form and no script calls the endpoint | Yes — dropdown behaviour and result ranking | WP10.1 |
| F-2 | Agency KYC submission | **Incomplete workflow** | Portal shows KYC status and tokenised document download; no upload/submit route, form or template; `docs/PHASE_05_PLAN.md` J15 expects an upload step | Yes — document types, retention, reviewer | WP10.2 |
| F-3 | Public agency registration | **Incomplete workflow** | Agencies are created by an administrator in `/admin/agencies/agency/`; no public route, form or template | Yes — self-serve vs invite-only is a commercial choice | WP10.2 |
| F-4 | Reviews and moderation | Genuinely new feature | `apps/reviews` exists as an empty scaffold (empty `models.py`, `admin.py`, `services.py`; no URLs, no templates) | Yes — who may review, moderation model | WP10.3 |
| F-5 | CMS pages and content management | Genuinely new feature | `apps/cms` exists as an empty scaffold; no models, URLs or templates; no About/Contact/Terms/Privacy routes in any URLconf | Yes — which pages are legally required | WP10.3 |
| F-6 | Static/legal pages (About, Contact, Terms, Privacy) | Genuinely new feature | No route exists in `config/urls.py` or any app URLconf; the footer links only catalogue and account surfaces | Yes — content owner and legal review | WP10.3 |
| F-7 | Price-book coverage tooling | Approved 2026-12-08 — implementation pending | No coverage report, no warning when a departure has no book, no scheduled activation (see the SW-13 brief) | Answered — A-06-16 | WP07.4 |
| F-8 | B2B price basis and guardrails | Approved 2026-12-08 — implementation pending | Only a floor is enforced; no upper bound against the B2C list price (see the SW-08 brief) | Answered — A-06-17 (formula); upper-bound guard NOT approved | WP07.5 |

## 3. Capability notes

### F-1 — Search autocomplete frontend integration (incomplete workflow)

**Corrected 2026-12-08.** The earlier record said no endpoint existed. That was
wrong; the split is now:

| Layer | State | Evidence |
|---|---|---|
| Backend endpoint | **EXISTS** | `apps/core/api_search.py` `AutocompleteAPIView`; route `path("search/autocomplete/", …)` in `apps/core/api_urls.py`; `apps/core/search.py` `autocomplete_suggestions` |
| Response contract | **EXISTS** | `{"data": [{"kind", "name", "slug", "url"}], "meta": {"count"}}`; kinds are destination, package and hotel |
| Rules | **EXISTS** | `MIN_AUTOCOMPLETE_CHARS = 2`, `AUTOCOMPLETE_LIMIT = 8`; prefix matches rank before substring matches, then featured, then name; only active destinations, published packages and active hotels |
| Access control | **EXISTS** | `AllowAny`, no authentication, `WindowedScopedRateThrottle` with the `search` scope (30/min production, 1000/min test) |
| Automated tests | **EXISTS** | `tests/test_unified_search.py` — minimum length, suggestions returned, maximum eight |
| Customer-facing wiring | **MISSING** | `templates/core/search.html` renders a plain GET form with a submit button; `static/js/atlas.js` contains no autocomplete code and no template fetches the endpoint |
| Browser QA of suggestions | **NOT PERFORMED** | Nothing renders suggestions, so there is nothing to exercise |

- **Remaining work:** a frontend integration only — debounced fetch, suggestion list
  with keyboard navigation and an accessible empty state, reuse of the existing
  `search` throttle, Bengali labels, and a browser pass. No backend, serializer,
  route or permission change is required.
- **What must not change:** the response contract, the 2-character minimum, the
  8-suggestion cap, the `search` throttle scope, and the rule that only public
  catalogue rows are returned (no cost, margin or supplier data — BR-PRC-30).
- **Classification:** incomplete workflow, not a missing feature and not a defect in
  shipped code — the endpoint works; the UI was never connected to it.

### F-2 — Agency KYC submission (incomplete workflow)

- **Today:** the portal reports a KYC state and can serve a tokenised document
  download. There is no upload control, no submit route, no reviewer queue and no
  audit trail for a submitted document.
- **Why it is "incomplete" rather than "new":** the review side exists (agency
  approval, verification status), and the phase plan expects the applicant to upload.
  The workflow starts and stops.
- **What "done" needs:** upload with type/size limits and virus scanning posture,
  document type list, retention and deletion policy, reviewer UI with approve/reject
  and reason, customer-visible status, and audit events. Security review required
  (`SECURITY.md` — identity documents are sensitive personal data).
- **Dependency:** owner decision on which documents are mandatory for a Bangladeshi
  agency and how long they are retained.

### F-3 — Public agency registration (incomplete workflow)

- **Today:** an administrator creates the agency, its owner user and its credit
  settings. There is no public "become a partner" route.
- **Why it is "incomplete":** the approval and verification machinery already exists;
  only the front door is missing.
- **What "done" needs:** a public form, e-mail verification, a pending agency record
  that cannot book or see net rates until approved, spam/abuse controls, and an
  approval queue in admin.
- **Dependency:** commercial decision — self-serve application vs invitation only.
  Also a decision on whether applications create a real `Agency` row or a separate
  application entity (the latter avoids polluting agency reporting with unapproved
  records).

### F-4 — Reviews and moderation (new feature)

- **Today:** `apps/reviews` is an empty scaffold. No model, no route, no template, no
  admin registration. Package pages show no rating and no review list.
- **What "done" needs:** a review model tied to a completed booking (to prevent
  unverified reviews), moderation states, a rating aggregate that is denormalised or
  computed safely, photo handling if wanted, reporting/abuse flow, and Bengali copy.
- **Dependency:** policy decision on verified-only reviews and on moderation latency.
  A rating also affects SEO and structured data (`AggregateRating`), so it must not
  ship before moderation exists.

### F-5 / F-6 — CMS pages and legal pages (new feature)

- **Today:** `apps/cms` is an empty scaffold, and no About, Contact, Terms or Privacy
  route exists anywhere in the URLconf.
- **Why it matters commercially:** Terms of Service and Privacy Policy are normally
  required before taking payments from the public; the checkout currently proceeds
  without a linked policy page. This is a launch-readiness gap, not a bug in shipped
  code.
- **What "done" needs:** a page model with bilingual body, slug routing, admin
  editing, draft/publish, SEO fields, and at minimum Terms, Privacy, About and
  Contact. Legal text must be supplied and reviewed by the owner; it must not be
  generated.
- **Dependency:** owner supplies the legal text and names the responsible person for
  the Contact page.

### F-7 / F-8 — Pricing coverage and B2B pricing (approved 2026-12-08, not implemented)

- Described in full in the SW-13 and SW-08 briefs. The owner approved the policy on
  2026-12-08: coverage is created by Admin publication (Option A), a seeder guardrail
  detects recurrence (Option B), an unpriced departure must not present a fallback
  price or Book CTA, and B2B net is `B2C list × (1 − configured discount)`.
- **Implementation status: NOT STARTED.** No book, seed value, price, template or
  pricing code was changed. Both items need a separate execution instruction.
- The upper-bound B2B guard discussed in the SW-08 brief was **not** approved and is
  not implied by A-06-17.

## 4. Sequencing proposal

| Order | Work | Why this order |
|---|---|---|
| 1 | WP06.2a (SW-01) | Already-approved scope; stops offering a payment that cannot complete |
| 2 | WP07.4 / WP07.5 (pricing) | Unblocks 2027 sales and the agency channel; policy is approved, implementation still needs its own instruction |
| 3 | F-6 legal pages | Needed before public payments; content is the long pole, so start the owner early |
| 4 | WP08.1–WP08.3 (UI polish batch) | Cheap, visible, no policy dependency |
| 5 | WP09.1 (choice-label i18n) | Labels-only migration; schedule with any other migration |
| 6 | F-2 / F-3 (agency onboarding) | One workflow; needs policy on documents and self-serve |
| 7 | F-1 (autocomplete frontend) | Backend is already done and tested; only the UI integration remains, so it is cheap whenever it is scheduled |
| 8 | F-4 (reviews) / F-5 (CMS) | Largest; needs moderation policy and content operations |

## 5. What is explicitly not proposed here

- No feature in this map is implemented, stubbed, scaffolded or migrated by this
  document.
- No placeholder route, empty template or "coming soon" page was added.
- No legal text, price, review policy or KYC document list is invented; each is left
  as an owner input.
- Reviews are not "enabled" by exposing an empty scaffold, and CMS is not "done" by
  registering empty models.

## 6. Scope of this document

Planning and classification only. It records what does not exist, what kind of gap it
is, and which work package should own it once the owner approves. It authorises no
implementation.
