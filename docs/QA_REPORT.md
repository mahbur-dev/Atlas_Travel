# QA Report — Round 3 and final audit remediation (2026-12-02)

Every number below was produced by a command executed in this round against the
current working tree, on the branch `freebuff/896e1c0ba7768433881cbbf3`, with
the final audit-remediation commit on top of `d5484b8`. Raw evidence is in `artifacts/qa/` and is shipped separately in
`atlas-travel-marketplace-qa-evidence.zip`.

## 1. Environment

| Item | Value |
| --- | --- |
| Python / Django | 3.12.3 / 5.2.19 (`.venv-fresh`, installed from `requirements.txt`) |
| MySQL | 8.0 on port 3306 |
| Redis | 7.2.5 |
| Celery | 5.4.0 |
| Node / Lighthouse | 24.22.1 / 13.6.0 |
| axe-core | 4.14.1 |
| Playwright Chromium | 1194 |
| Databases | `atlas_r3` (browser QA), `atlas_audit` (clean seeded, live audits and sitemap), `atlas_final2` (from-zero install), `test_atlas_audit` (pytest) |

## 2. Automated checks

| Check | Command | Result |
| --- | --- | --- |
| Django system check | `manage.py check` | no issues |
| Migration drift | `makemigrations --check --dry-run` | no changes detected |
| Pending migrations | `migrate --check` | none |
| Test suite | `pytest -q` | **292 passed, 0 failed, 0 skipped in 199.61 s** |
| TOTP and security subset | `pytest tests/test_totp_encryption.py tests/test_totp_key_management.py tests/test_security.py` | **37 passed** |
| Immutability triggers | `scripts/trigger_verify.py` on the release database | **26 of 26 checks pass**, 34 triggers (PUBLISHED and ARCHIVED) |
| Live SEO and Bengali audit | `scripts/live_qa.py` on `atlas_audit` | **12 of 12 checks pass**, sitemap 24 URLs / 72 alternates |
| axe accessibility | `scripts/a11y_audit.py` | 26 page views, 0 violations, 0 serious/critical |

## 3. Browser QA by viewport

| Viewport | Journeys | Passed | Screens | Max overflow |
| --- | --- | --- | --- | --- |
| 360 × 800 | 6 | 6 | 24 | 0 px |
| 390 × 844 | 6 | 6 | 24 | 0 px |
| 768 × 1024 | 6 | 6 | 24 | 0 px |
| 1024 × 768 | 6 | 6 | 24 | 0 px |
| 1440 × 900 | 8 (includes J1 and J2 authoring) | 8 | 34 | 0 px |
| **Total** | **32** | **32** | **130** | **0 px** |

Assertions: 212, all passed. Console errors: 0. Duration: 5 minutes 2 seconds
(17:02:35 to 17:07:37 UTC).

## 4. Journeys

| Journey | Scope |
| --- | --- |
| J1 admin creates property | destination, hotel, room type, inventory night through the admin |
| J2 admin creates and publishes package | package, version, itinerary, cost sheet, pricing, publish gate, departure |
| J3 customer searches package | search, filter and detail at every viewport |
| J4 package booking | party selection, payment, sandbox gateway, confirmation |
| J5 hotel booking | search, room review, payment, confirmation, cancellation |
| J6 quote to booking | quote request, agency proposal, acceptance into a booking |
| J7 agency B2B booking | agency login, agency price, B2B booking, confirmation |
| J8 admin verification | bookings, payments, refunds, documents, inventory reservations |

## 5. MySQL, Redis and Celery

| Check | Result |
| --- | --- |
| From-zero migrate | OK on `atlas_final2` and `atlas_release_final`, `packages.0005` applied |
| Triggers | 34 present |
| Seed idempotency | two runs, identical counts |
| Raw-SQL freeze | 26/26 checks: 19 blocked paths blocked (including ARCHIVED children, cost sheet, components and pricing), allowed paths allowed, readiness gate refuses incomplete drafts |
| Redis | `PING` true, version 7.2.5 |
| Celery worker | connected to `redis://127.0.0.1:6379/1`, ready |
| Beat tasks | all four executed by the worker, results `0`, no errors |

## 6. Lighthouse

| Page | Performance | Accessibility | Best practices | SEO |
| --- | --- | --- | --- | --- |
| `/en/` | 88 | 100 | 100 | 100 |
| `/bn/` | 86 | 100 | 100 | 100 |
| `/en/packages/` | 88 | 100 | 100 | 100 |
| package detail | 89 | 100 | 100 | 100 |
| `/en/hotels/` | 90 | 100 | 100 | 100 |

## 7. Defects found and fixed in this round

| # | Defect | Root cause | Fix | Verification |
| --- | --- | --- | --- | --- |
| 1 | 14 pricing and immutability tests failed | price-book fixtures pinned to the current calendar year while departures are "today + N days" | rolling validity window in the fixtures | targeted rerun 70 passed, full suite 292 passed |
| 2 | `robots.txt` allowed crawling the staff dashboard and quote detail pages, contradicting the sitemap | path list never updated after routes were added | allow `/quotes/request/`, disallow `/dashboard/` and `/quotes/` | live check + `tests/test_seo.py` |
| 3 | Lighthouse accessibility 96 on all pages | footer link lists below WCAG 2.2 target size | footer link padding and 24 px minimum target | Lighthouse re-run scores 100 |
| 4 | `seed_demo` printed 4 destinations and 7 hotels | it reported lookup-dictionary sizes, not rows | report stored row counts | seed output now matches the database |
| 5 | Two browser journeys failed on `#id_username` | a signed-in session leaked between journeys | `_login_page()` logs out and retries | 32 of 32 journeys pass |
| 6 | Seven production-settings tests failed in a fresh extraction of the archive (not in the development tree) | the tests inherited `SESSION_COOKIE_SECURE=false` and `CSRF_COOKIE_SECURE=false` from the ambient `.env`, so the first validation fired before the one under test | the test baseline sets both cookies explicitly | 20 of 20 in that file, 292 total, in both the development tree and the extracted copy |

| 7 | ARCHIVED package versions were frozen by the version trigger but their children, cost sheet, components and pricing were only guarded for PUBLISHED | the child triggers and the Python guards used `status = 'PUBLISHED'` while the parent trigger already covered both states | one `IMMUTABLE_VERSION_STATUSES` policy in `apps/packages/immutability.py`, migration `packages.0005_archived_version_immutability`, archived-aware admin and an `archive()` domain method | 30 ORM tests (`tests/test_immutability_archived.py`) and 6 direct-SQL tests (`tests/test_db_immutability.py`), all passing |
| 8 | Sitemap numbers disagreed across documents (52 URLs/156 alternates vs 24/72) | the larger numbers had been taken from `atlas_r3` after browser QA had published extra packages; the final live audit used a cleanly seeded database | counts re-measured from the actual HTTP response on `atlas_audit`: 12 public paths × en/bn = 24 URLs, 3 alternates each = 72; every report now uses that measurement | live QA, sitemap XML parse and `tests/test_seo.py` |

The earlier session leak and the axe audit targets that pointed at a
non-existent `/search/` route were fixed in the same Round 3 work and are
confirmed by the final runs above.

## 8. What was not verified

* No live payment gateway; payments remain sandbox.
* No human screen-reader walkthrough.
* No load test; performance figures come from a development server.
* No production deployment: TLS, live secrets, real email delivery and
  monitoring were not exercised.
* `mysqldump`/`mysql` restore commands are documented but were not executed on
  this image, whose MySQL client binary is unusable.

## 9. Reproduce

```bash
DJANGO_ENV=test .venv-fresh/bin/python -m pytest -q
MYSQL_DATABASE=atlas_final2 .venv-fresh/bin/python scripts/trigger_verify.py
MYSQL_DATABASE=atlas_audit QA_BASE_URL=http://127.0.0.1:8000 \
  .venv-fresh/bin/python scripts/live_qa.py
```

The browser, axe and Lighthouse commands are listed in `README.md` §4 and
`docs/LIGHTHOUSE_REPORT.md`.

---

# QA Report — Round 2 (2026-11-30)

Kept for history. Round 2 measured 200 tests, 32 of 32 browser journeys and 212
assertions with no Lighthouse run, before the Bengali catalogue, live SEO audit
and accessibility reports existed.
