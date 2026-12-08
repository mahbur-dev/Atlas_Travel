# R2.1 — New Defect Register

**Date:** 2026-12-08
**Scope:** defects or gaps discovered during R2.1 verification. Nothing in this register was implemented or fixed in this phase.

## NEW-02 — Notification preference matrix shows raw event codes

**Status:** OPEN — reconciliation only, no fix authorised in R2.1.
**Where it is visible:** Account → Notification preferences (`/en/notifications/preferences/`, `/bn/notifications/preferences/`).

**Affected template (the only one):** `templates/notifications/preferences.html`

```django
<td>{{ row.channel }}</td>
<td>{{ row.event }}</td>
<td><input type="checkbox" name="{{ row.channel }}__{{ row.event }}" ...></td>
```

`templates/notifications/inbox.html` does not print event codes; it shows the notification's own title and body, so it is unaffected. The admin lists (`apps/notifications/admin.py`) also show raw codes, but staff-facing admin columns are outside this defect's customer-facing scope.

**Source of the values:** `apps/notifications/views.py::preferences` builds `rows` from `NotificationChannel.choices` and a hard-coded event list. Both `channel` and `event` are stored and posted as machine codes; no human label is supplied to the template.

**Relevant codes (28 rows = 4 channels × 7 events):**

| Channels | Events |
|---|---|
| `email`, `inapp`, `sms`, `whatsapp` | `booking.created`, `booking.confirmed`, `booking.cancelled`, `payment.pending`, `payment.succeeded`, `refund.initiated`, `refund.completed` |

**Existing translation availability:**

- The table headers are translated (`চ্যানেল`, `ইভেন্ট`, `চালু`).
- No `msgid` exists for any of the seven event codes in `locale/bn/LC_MESSAGES/django.po`; the Bengali page therefore renders the same English codes.
- Of the channel codes, only the string `Email` exists as a `msgid`; `In-app`, `SMS` and `WhatsApp` do not. The raw values (`email`, `inapp`, `sms`, `whatsapp`) are printed regardless, so the `Email` translation is not used here either.

**Language impact:** **both.** English shows dotted machine identifiers (`booking.created`) instead of readable labels; Bengali shows the identical English identifiers because no catalogue entry exists. Confirmed in the browser: the English and Bengali pages render the same first rows (`email | booking.created`, `email | booking.confirmed`, `email | booking.cancelled`) with translated headers.

**Required change (for a future authorised phase, not applied):**

1. Add `gettext_lazy` labels for the four channels and seven events (e.g. in `apps/notifications/models.py` or a label map in the view), keeping the stored values unchanged.
2. Extend each row with `channel_label` and `event_label`; render those in the template while leaving the `name="{{ channel }}__{{ event }}"` field names untouched.
3. Add the Bengali strings to `scripts/bn_ui.py` and regenerate `django.po` / `django.mo`.
4. No migration is expected (display labels only); `makemigrations --check` must confirm.
5. Existing tests, including the SW-05 save-feedback test that posts `email__booking.created`, must continue to pass.

**Evidence:** `qa_artifacts/ui/r2_1/new02-preferences-en.png`, `qa_artifacts/ui/r2_1/new02-preferences-bn.png`.
**Register status:** remains in the remaining-defect register (`reports/MASTER_RECONCILIATION/REMAINING_DEFECT_REGISTER.md`); no code change made.

---

## NEW-03 — Duplicate KYC file bytes in one submission cause HTTP 500

**Status:** OPEN — discovered during SW-15 browser QA; not fixed in this phase.
**Severity:** Medium (server error, no data loss — the transaction rolls back).

**Reproduction:** as an agency owner, open `/en/agency/kyc/`, choose the **same PDF** for both “Trade licence or incorporation certificate” and “Owner identity document”, submit. The response is **HTTP 500** with `IntegrityError at /en/agency/kyc/` in the development debug page.

**Cause:** `apps/agencies/services.py::_attach_document` checks duplicates with

```python
KycDocument.objects.filter(sha256=digest).exclude(submission_id=submission.pk).exists()
```

which intentionally ignores the submission currently being built. Two identical files inside the same submission therefore pass the pre-check, and the second insert violates the unique constraint on `agencies_kycdocument.sha256`. Nothing is persisted: `submit_kyc` wraps the work in `transaction.atomic()`, so the submission and the first document are rolled back.

**Impact:** an agency can trigger an unhandled error page by reusing one file in two slots. No document is stored, no submission is created, and no other agency's data is affected. A production deployment with `DEBUG = False` would show a generic 500 page rather than a traceback.

**Suggested fix for an authorised phase (not applied):** in `_attach_document`, also track digests already seen within the current submission and raise `ValidationError` (“These exact bytes were already submitted for KYC.”), so the portal renders a field message. Alternatively catch `IntegrityError` in `submit_kyc` and convert it to `ValidationError`. Requires a regression test.

**Evidence:** `qa_artifacts/ui/r2_1/sw15-kyc-duplicate-bytes-error.png`; server traceback at `logs/atlas.log` (timestamped 2026-12-08 14:40 UTC).

---

## NEW-04 — No staff UI records a KYC decision

**Status:** OPEN — gap recorded, not implemented in this phase.
**Severity:** Low (operational gap; the decision service is complete and audited).

`KycSubmissionAdmin`, `KycDocumentAdmin` and `KycReviewActionAdmin` are deliberately read-only, and `review_agency_submission` / `review_kyc` are not called from any view, admin action or management command. A compliance reviewer can inspect a submission in the admin, but cannot approve, reject or request more information from the browser; the decision has to be taken through the service layer (shell or a future view).

**Verification impact:** admin review was verified in the browser (read-only record, document metadata without private path/hash), and approval and rejection were executed through `review_agency_submission` as `admin@atlas.local`, with the resulting status and reason then verified in the agency portal. This is recorded honestly rather than described as a browser-driven decision.

**Suggested fix for an authorised phase (not applied):** a staff view or vetted admin action that takes a decision and reason and calls `review_agency_submission`, preserving `require_kyc_reviewer` and the version lock. Out of R2.1 scope (no new feature development).

---

## Carried-over items (unchanged by R2.1)

| ID | Status | Note |
|---|---|---|
| SW-01 / SW-02 | Blocked | WP06.2a not authorised; ON_REQUEST payment UI still offers “Pay now”, service guard blocks money movement (PRE-2A-01 intact). |
| SW-08 (A-06-17) | Policy approved, implementation not authorised | — |
| SW-13 (A-06-16) | Policy approved, implementation not authorised | — |
| SW-16 agency registration | Awaiting owner approval | — |
| SW-17 reviews/CMS | Awaiting owner approval | — |
