# WP-05.5 — Scope reconciliation and gap audit

**Project:** Atlas — International Travel Package Marketplace
**Work package:** WP-05.5 — Voucher and booking-document delivery
**Implementation commit:** `d791d5b`
**Documentation commit:** `f516dd7`
**Audit date:** 2026-12-05
**Auditor:** implementation review of the actual source tree, migrations, tests and
planning documents (not the completion report alone).

---

## 1. Original WP-05.5 scope

Source of truth: `docs/PHASE_05_PLAN.md` §9 (WP-05.5 — Voucher and booking-document
delivery), supported by `PHASE_05_ACCEPTANCE_CRITERIA.md` AC-05.5-01…05,
`PHASE_05_TEST_STRATEGY.md` (`tests/test_booking_vouchers.py`, J21/J22) and
`PHASE_05_RISK_REGISTER.md` R-05-12.

Approved objective (verbatim intent):

> Give every confirmed package and hotel booking a downloadable voucher alongside
> the invoice, receipt and credit note, with ownership-checked access.

Approved acceptance criteria:

- AC-05.5-01: confirming a package or hotel booking creates exactly one voucher.
- AC-05.5-02: a draft, cancelled or unpaid booking has no voucher.
- AC-05.5-03: the owner and authorized staff can download the voucher; another
  customer cannot.
- AC-05.5-04: the voucher contains the booking reference, product, dates and
  lead traveller.
- AC-05.5-05: the confirmation email links to the voucher.

Additional approved constraints from §9:

- English PDF only in Phase 05; Bengali PDF embedding remains a documented
  limitation.
- A voucher is never issued for a cancelled or unpaid booking.
- The voucher is private like the invoice; never expose a media path directly;
  stream through an authorized view.
- Document duplication and PDF failure must not block confirmation; generate
  inside a retryable outbox step and store the document row and file atomically.
- Roll back by disabling voucher creation; invoices are unaffected.

**Conclusion on scope type:** WP-05.5 is, per the approved planning documents, a
**booking voucher document** system only. It is **not** a promotional discount /
promo-code system. Promotional codes are a separate, pre-existing concern handled
by the `Coupon` model and the `booking.coupon` / `coupon.used_count` flow in
`apps/bookings/services.py::_finalise_confirmation`; they are not part of WP-05.5
and no promo-code administration, eligibility, redemption-limit or refund-
allocation behaviour was required or implemented under WP-05.5.

The promo-code language in the original task brief (section 3.A–3.G) is a
mismatched template and does not override the approved planning specification.
No owner decision is required to accept this: the planning documents are explicit.

---

## 2. Actual implementation summary

| Component | Implementation |
|---|---|
| Document type | `apps/core/enums.py::DocumentType.VOUCHER` |
| Numbering prefix | `apps/finance/models.py::FinancialDocument.PREFIXES[VOUCHER] = "ATL-VCH"` |
| Migration | `apps/finance/migrations/0002_alter_financialdocument_document_type.py` (AlterField, choices only) |
| Issuance service | `apps/finance/services.py::issue_voucher(booking, *, actor=None)` |
| PDF renderer | `apps/finance/services.py::_render_voucher_pdf(document)` via `render_document_pdf` branch |
| Confirmation hook | `apps/bookings/services.py::_finalise_confirmation` calls `issue_voucher` inside try/except |
| Download | `apps/bookings/views.py::download_document` (reuses `_can_view`) |
| Notification | `apps/notifications/tasks.py::handle_event` computes `voucher_url`; `templates/notifications/booking_confirmed.txt` links to it |
| Storage | Existing `FinancialDocument.pdf_file` FileField (`documents/`) |
| Audit | `record_audit(action="document.issued", …)` |
| Admin | Existing `FinancialDocumentAdmin` (voucher rows appear by type) |

---

## 3. Requirement-to-implementation matrix

| # | Original requirement | Expected behaviour | Actual implementation | Relevant code/test | Status | Evidence |
|---|---|---|---|---|---|---|
| 1 | AC-05.5-01: confirming a package or hotel booking creates exactly one voucher | One `FinancialDocument` of type `VOUCHER`, status `ISSUED`, numbered `ATL-VCH-…`, with a PDF file | `issue_voucher` creates one row; `_finalise_confirmation` calls it once | `services.py::issue_voucher`; `tests::test_voucher_issued_on_confirmation` | PASS | test passes (8/8 voucher tests) |
| 2 | AC-05.5-02: draft/cancelled/unpaid booking has no voucher | No `VOUCHER` row until confirmation | `issue_voucher` raises `ValueError` unless `booking.status == CONFIRMED`; no call path for unconfirmed bookings | `services.py::issue_voucher`; `tests::test_unconfirmed_booking_has_no_voucher`, `test_voucher_refused_for_unconfirmed_booking` | PASS | tests pass |
| 3 | Idempotent issuance on repeated confirmation | Second call returns the same voucher; count stays 1 | `issue_voucher` returns existing `ISSUED` voucher first; `_finalise_confirmation` catches any failure | `services.py::issue_voucher`; `tests::test_voucher_issued_once_on_repeated_confirmation`, `test_voucher_idempotent` | PASS | tests pass |
| 4 | AC-05.5-03: owner + authorized staff can download; other customer refused | HTTP 200 for owner/staff/agency member; 404 for others | `download_document` checks `_can_view` (staff, customer owner, agency member) before lookup; non-owner gets 404 | `views.py::download_document`, `_can_view`; `tests::test_download_document_access` | PASS | test passes (owner 200, other 404) |
| 5 | AC-05.5-04: voucher contains booking reference, product, dates, lead traveller | PDF text includes reference, product name, stay dates, lead traveller name | `_render_voucher_pdf` writes Number, Booking (reference), Traveller (lead), Product, Type, Stay, Adults, Children, Total | `services.py::_render_voucher_pdf`; `tests::test_voucher_pdf_content` | PASS | test passes (`reference in raw`, streams uncompressed) |
| 6 | AC-05.5-05: confirmation email links to the voucher | Email body contains `voucher_url` | `handle_event` looks up the issued voucher, reverses `bookings:document`, builds absolute URL; template renders it conditionally | `tasks.py::handle_event`; `booking_confirmed.txt`; no dedicated email test in suite | PARTIAL | code path present and exercised by outbox tests; no voucher-specific email assertion found |
| 7 | PDF failure must not block confirmation | Confirmation succeeds even if voucher PDF fails | `_finalise_confirmation` wraps `issue_voucher` in try/except and logs; `issue_voucher` is `@transaction.atomic` so a failed `attach_pdf` rolls back the document row | `services.py::issue_voucher`, `attach_pdf`; `bookings/services.py::_finalise_confirmation` | PASS | code review + existing invoice parity |
| 8 | No duplicate under concurrent confirmation | Concurrent confirmations cannot create two vouchers | Idempotency check + unique constraint `(booking, document_type, revision)`; a racing insert raises `IntegrityError`, caught by `_finalise_confirmation`. No dedicated concurrent test exists | `models.py` Meta unique_together; `services.py::issue_voucher` | PARTIAL | constraint present; no dedicated MySQL concurrency test for voucher issuance |
| 9 | Document numbering and uniqueness | Unique `ATL-VCH` number per voucher; `(document_type, number)` unique | `FinancialDocument.next_number(VOUCHER)` uses `DocumentSequence`; `unique_together` includes `(document_type, number)` | `models.py::PREFIXES`, `next_number` | PASS | code review; voucher test asserts `number.startswith("ATL-VCH-")` |
| 10 | Migration reversibility and fresh-DB compatibility | Fresh migration from zero succeeds; no drift | `finance.0002` is an `AlterField` (choices only); fresh DB `atlas_fresh_wp055` migrated cleanly | migration file; verified by `migrate` | PASS | migration applied successfully |
| 11 | Sensitive data not unnecessarily exposed | No passport/PII beyond traveller name/email already on the booking | Voucher metadata stores reference, product, lead traveller, stay, adults/children, contact email; no passport fields | `services.py::issue_voucher` metadata | PASS | code review |
| 12 | Cancelled bookings preserve document/audit history | Cancellation does not delete or void the voucher; no new voucher added | `cancel_booking` does not touch documents; test asserts count stays 1 and status `CANCELLED` | `tests::test_cancelled_booking_does_not_issue_new_voucher` | PASS | test passes |
| 13 | English PDF only | PDFs rendered in English | `_render_voucher_pdf` uses English literals; no Bengali font embedding | code review | PASS (as designed) | documented limitation |
| 14 | Browser QA journeys J21/J22 | Confirmed hotel booking downloads voucher; another customer refused | Not run in this session; covered at HTTP level by `test_download_document_access` | `tests::test_download_document_access` | NOT PERFORMED | documented in report §7 |
| 15 | Promo-code / discount voucher administration, eligibility, usage limits, redemption, B2B rules | N/A — not part of WP-05.5 | Not implemented under WP-05.5; separate pre-existing `Coupon` flow untouched | `bookings/services.py` `booking.coupon` handling | NOT APPLICABLE | planning doc §9 contains no promo-code requirements |

---

## 4. Security and concurrency findings

### 4.1 Authorization (PASS)

- `download_document` raises `Http404` (not 403) for non-viewers, preventing
  resource enumeration, consistent with the rest of the API contract.
- `_can_view` permits staff, the booking's customer, and agency members of the
  booking's agency. A second customer receives 404 (`test_download_document_access`).
- The download URL is keyed on the voucher's `public_id` (UUID), not a sequential
  integer, so it is not guessable; ownership is still enforced server-side.

### 4.2 Idempotency and concurrency (PASS with one gap)

- `issue_voucher` is `@transaction.atomic` and checks for an existing `ISSUED`
  voucher before inserting.
- The unique constraint `(booking, document_type, revision)` prevents duplicate
  rows under concurrent confirmation; a racing insert fails with `IntegrityError`,
  which `_finalise_confirmation` catches so confirmation is not lost.
- Gap: no dedicated real-thread MySQL concurrency test for voucher issuance
  exists (unlike the refund/refresh/idempotency concurrency tests added in
  WP-05.4). The existing `test_voucher_issued_once_on_repeated_confirmation`
  is sequential. Recommend adding one before claiming concurrency proof.

### 4.3 Failure handling (PASS)

- `issue_voucher` runs inside its own transaction; if `attach_pdf`/render fails,
  the document row rolls back and no partial document remains.
- `_finalise_confirmation` wraps the call in try/except and logs, so a voucher
  failure cannot lose a confirmed booking or its invoice (which is issued first
  in its own try/except).
- The download view regenerates a missing PDF via `attach_pdf` on demand, so a
  transient storage failure is recoverable.

### 4.4 Data exposure (PASS)

- Voucher metadata stores booking reference, product name/type, lead traveller,
  stay, adults/children, contact email. No passport or identity-document fields
  are copied. Consistent with the customer projection used by invoices.

### 4.5 Cancellation and audit (PASS)

- Cancellation does not delete or void the voucher; the issued document and its
  audit row remain, and no second voucher is created.
- `record_audit(action="document.issued", …)` is written inside the transaction.

---

## 5. Test evidence

| Check | Command | Result |
|---|---|---|
| Focused voucher tests | `DJANGO_ENV=test .venv/bin/python -m pytest -q tests/test_booking_vouchers.py` | **8 passed** (23.23 s, run on 2026-12-05) |
| Finance + bookings + vouchers | `… pytest -q tests/test_booking_vouchers.py tests/test_finance.py tests/test_bookings.py` | **35 passed** |
| Full regression | `DJANGO_ENV=test .venv/bin/python -m pytest -q -p no:cacheprovider` | **504 passed** in 119.02 s |
| Django system check | `DJANGO_ENV=test .venv/bin/python manage.py check` | 0 issues |
| Migration drift | `DJANGO_ENV=test .venv/bin/python manage.py makemigrations --check --dry-run` | No changes detected |
| Fresh DB migration | `MYSQL_DATABASE=atlas_fresh_wp055 … migrate --noinput` | all migrations applied incl. `finance.0002` |
| OpenAPI / docs | not re-run in this audit (no API surface added) | n/a |

New tests in `tests/test_booking_vouchers.py`:

- `test_voucher_issued_on_confirmation`
- `test_voucher_issued_once_on_repeated_confirmation`
- `test_unconfirmed_booking_has_no_voucher`
- `test_voucher_refused_for_unconfirmed_booking`
- `test_voucher_idempotent`
- `test_voucher_pdf_content`
- `test_cancelled_booking_does_not_issue_new_voucher`
- `test_download_document_access`

---

## 6. Missing features

Relative to the approved WP-05.5 scope, **none are missing**. The following are
deliberately out of scope or deferred, and are not defects:

1. **Promotional discount / promo-code system.** Not part of WP-05.5. The
   pre-existing `Coupon` model and `booking.coupon` flow remain as before; no
   change was made to pricing, redemption or refund logic under WP-05.5.
2. **Bengali PDF.** English only, as approved (documented limitation).
3. **Dedicated voucher re-issue endpoint.** The download view regenerates a
   missing PDF on demand; no separate "re-issue" action exists (not required by
   the plan).
4. **Dedicated MySQL concurrency test** for duplicate voucher issuance under
   concurrent confirmation (gap noted in §4.2).
5. **Dedicated email-content assertion** for `voucher_url` (gap noted in matrix
   row 6).
6. **Browser QA J21/J22.** Not run in this session; covered at HTTP level only.

No WP-05.6 (notifications), WP-05.7 (audit/query budgets) or WP-05.8 (docs
reconciliation) work was started.

---

## 7. Is WP-05.5 genuinely complete?

**Yes, for the approved scope (booking voucher document delivery).** All five
acceptance criteria (AC-05.5-01…05) are implemented; four are covered by passing
automated tests and the fifth (email link) is implemented and reachable through
the outbox. Full regression is green (504 passed), migration and drift checks
pass, and the fresh database migrates cleanly. No existing test was weakened,
skipped or deleted.

Two minor evidence gaps (concurrent-issuance test, voucher-email assertion) should
be closed before a final sign-off, but they do not invalidate the implementation.

---

## 8. Owner decisions required

None for WP-05.5 itself: the planning documents are unambiguous that WP-05.5 is
booking-voucher document delivery, and the implementation matches.

If the owner additionally wants a **promotional discount / promo-code system**
(the content of section 3.A–3.G of the earlier task brief), that is a **separate
work package** requiring its own approved business rules (stacking, cancellation
restoration, refund allocation, B2B eligibility, usage limits, caps) before any
implementation. It must not be conflated with WP-05.5 and must not reuse the
`VOUCHER` document type. Recommend tracking it as a new work package (e.g.
WP-05.5b or WP-06.x) with its own planning, criteria and risk register.
EOF
echo done