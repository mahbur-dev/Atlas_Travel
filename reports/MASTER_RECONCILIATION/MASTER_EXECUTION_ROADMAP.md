# Master Execution Roadmap

**Document:** 10/10 of the Master Reconciliation set
**Date:** 2026-12-08

---

## 1. Where the project actually stands

| Phase | Scope | State after this pass |
|---|---|---|
| 00 | Planning/architecture docs | COMPLETE (pre-existing) |
| 01 | Foundation, identity, admin shell, i18n | COMPLETE |
| 02 | Geography and inventory | COMPLETE |
| 03 | Package engine and pricing | COMPLETE |
| 04 | Storefront and booking flows | COMPLETE |
| 05 | Commerce/partner completion | COMPLETE (WP-05.1…05.8 per project docs; KYC portal added here) |
| — | Site-wide remediation round | **7 items fixed here**, 5 approval-gated remain |
| 06 | Package-led growth | WP06.1 accepted; WP06.2a onwards not authorized |
| 07 | Analytics/reporting | Not started, not authorized |
| 08 | Launch readiness | Not started, not authorized |

## 2. This pass — delivered

| # | Work | Result |
|---|---|---|
| 1 | Read-only reconciliation | 10 reports in this folder |
| 2 | SW-04 canonical outbound links | fixed + test |
| 3 | SW-05 preference-save confirmation | fixed + test + browser |
| 4 | SW-07 payment heading | fixed + test |
| 5 | SW-09 MFA verify-page routing | fixed + test |
| 6 | SW-11 Bengali package-type label | fixed + 2 tests + browser (no migration) |
| 7 | SW-14 search autocomplete front end | fixed + 2 tests + browser at 390/1440 |
| 8 | SW-15 agency KYC portal | implemented + 6 tests |
| 9 | Full verification | check, no migration drift, 610 passed / 3 skipped, docs verify, i18n 606/606 |
| 10 | Delivery archives | source ZIP, QA ZIP, SHA256SUMS, final report |

## 3. Next steps — in order, each needing the owner first

| Order | Item | Owner action needed |
|---|---|---|
| 1 | **WP06.2a** (SW-01, SW-02) | Authorize the work package; the implementation is specified in doc 05 §3 |
| 2 | **SW-08 / A-06-17** | Authorize; confirm discount storage and rounding |
| 3 | **SW-13 / A-06-16** | Authorize; confirm coverage option |
| 4 | **SW-16** agency registration | Approve the business workflow |
| 5 | **SW-17** reviews + CMS | Approve eligibility, moderation and CMS architecture |
| 6 | **WP06.5** package-first My Trips | Confirm scope (standalone hotel My Trips already exists) |
| 7 | **Production readiness** | Supply hosting target, domain, TLS, secrets, SMTP, gateway keys; then run the deployment guide |

## 4. Definition of "customer-ready" for the current authorized scope

Met in this pass:

* Authorized customer journeys work and were exercised in a browser where changed.
* No dead buttons introduced; the autocomplete is additive and degrades to the
  existing form.
* Bengali presentation is consistent for every new string (606/606 translated).
* Hero preserved: airport and map remain side-by-side; overlay still contains only
  the six approved controls.
* Django checks, migration checks, tests and docs verification pass.
* No secret committed; no API contract changed.

Not met, and therefore not claimed:

* ON_REQUEST payment UI still shows an action the service will refuse (money safe,
  UX wrong) until WP06.2a is authorized.
* Reviews, CMS, public agency registration and analytics do not exist.
* Production deployment, live payments, real email delivery and monitoring were
  not verified.
* No security certification is claimed; only the project's own controls were
  re-verified as intact.

## 5. Standing rules for the next agent

1. Read this set before editing; the project documentation is partly stale (doc 05 §2).
2. Never treat an approval of *policy* as authorization to *implement*.
3. `payments/services.py` ON_REQUEST guard, the immutability triggers, the credit
   ledger and the webhook signature logic are load-bearing: preserve them.
4. Any new customer-facing string needs a Bengali entry and `extract_i18n.py --check --strict`.
5. Any schema change needs a written reason; labels-only should be attempted first
   (SW-11 needed no migration).
6. Rebuild the delivery archives from a clean commit and publish a manifest in
   which every named file exists.
