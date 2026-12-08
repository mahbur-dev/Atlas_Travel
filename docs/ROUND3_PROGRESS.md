# Round 3 progress log

Date: 2026-12-02. Branch `freebuff/896e1c0ba7768433881cbbf3`, based on `95f8fee`.

Statuses used in this log: **VERIFIED FIXED**, **PARTIALLY FIXED**, **NOT FIXED**,
**NOT VERIFIED**. A status is only VERIFIED FIXED when the command that proves it
was executed in this round and its output is in `artifacts/qa/`.

## 1. Environment recovered after the runner restart

The previous session ended when the cloud sandbox hit its resource limit; MySQL,
Redis, the Django development server and the browser QA run were all killed.
Recovery steps, all executed here:

| Step | Command | Result |
| --- | --- | --- |
| Clear stale sockets and PIDs | `rm -f ~/atlas-infra/{mysql.sock,mysql.sock.lock,mysqld.pid,redis.pid,devserver.pid,browser_qa.pid}` | done |
| Start MySQL and Redis | `bash scripts/dev_infra_setup.sh start` | mysqld on 3306, redis on 6379 |
| Confirm databases | PyMySQL over the unix socket | `atlas`, `atlas_fresh`, `atlas_fresh2`, `atlas_r3`, `atlas_final`, 34 triggers each in the seeded ones |
| Virtualenv | `.venv-fresh/bin/python` | Python 3.12.3, Django 5.2.19 |
| Development server | `MYSQL_DATABASE=atlas_r3 manage.py runserver 0.0.0.0:8000 --noreload` | `/en/` returns 200 |

The development server used for the final audits was restarted against
`atlas_audit`, a database that contains only seeded demo data, so no browser-QA
fixture could inflate or distort the Bengali coverage numbers.

## 2. Browser QA (32 journeys, five viewports)

The previous run failed twice with `TimeoutError` on `#id_username` because a
signed-in session from an earlier journey leaked into the next login page. The
fix (`_login_page()` in `scripts/browser_qa.py`) loads the login URL, and if the
existing session redirects away it logs out and retries once.

Final run: **VERIFIED FIXED**.

| Metric | Result |
| --- | --- |
| Journeys | 32 run, 32 passed, 0 failed |
| Assertions | 212, 0 failed |
| Screenshots | 130 |
| Maximum horizontal overflow | 0 px |
| Console errors | 0 |
| Viewports | 360, 390, 768, 1024, 1440 |
| Journeys per viewport | 6 at 360/390/768/1024, 8 at 1440 (J1 and J2 are authoring journeys, run once at desktop) |

Report: `artifacts/qa/browser-qa-report.json`.

## 3. Lighthouse

Five pages measured with Lighthouse 13.6.0 in headless Chromium against the
running server. Scores below are the recorded values, not estimates.

| Page | Performance | Accessibility | Best practices | SEO |
| --- | --- | --- | --- | --- |
| `/en/` | 88 | 100 | 100 | 100 |
| `/bn/` | 86 | 100 | 100 | 100 |
| `/en/packages/` | 88 | 100 | 100 | 100 |
| `/en/packages/bangkok-ayutthaya-five-days/` | 86 | 100 | 100 | 100 |
| `/en/hotels/` | 90 | 100 | 100 | 100 |

The first pass scored accessibility 96 on every page: the footer link lists were
smaller than the WCAG 2.2 target size. The CSS fix in `static/css/atlas.css`
gives every footer link a 24 px minimum target; the re-run scores 100.

## 4. Bengali catalogue and language switching

A new script, `scripts/live_qa.py`, requests the running server over HTTP and
asserts what the browser receives. Final run: 12 of 12 checks pass.

| Check | Evidence |
| --- | --- |
| Bengali package page renders the Bengali name and Bengali itinerary day | `artifacts/qa/live/live-qa.md` |
| Bengali destination page renders the Bengali name and summary | same |
| Bengali hotel page renders the Bengali hotel name and room type | same |
| Blank Bengali field falls back to English | destination name temporarily blanked, page rendered the English name, field restored |
| Language switch POST redirects to the Bengali URL and the session then renders Bengali | `/i18n/setlang/` → `/bn/packages/` with a real CSRF token |
| Seeded catalogue coverage | destinations 2/2, hotels 3/3, room types 4/4, packages 2/2 = 100% |

Translation memory: 458 Bengali strings (interface 257, travel 134, system 67),
all 458 extracted into `locale/bn/LC_MESSAGES/django.po`.

## 5. SEO verified on real responses

| Item | Result |
| --- | --- |
| Canonical URL on English and Bengali pages | self-referential, language-prefixed, query string stripped |
| hreflang | `en`, `bn` and `x-default` on every page, reciprocal |
| Sitemap | 24 URL entries (12 public paths × en/bn), 72 xhtml alternates, canonical host only, no private paths |
| robots.txt | sitemap reference plus private `Disallow` rules |
| Open Graph and Twitter cards | present with absolute URLs |
| JSON-LD | `TravelAgency` on home, `Product` with BDT offer and `BreadcrumbList` on package pages, no invented ratings |
| Private pages | `noindex,nofollow` on login |

One real defect was found and fixed: `robots.txt` did not disallow the staff
dashboard (`/dashboard/`) or the quote detail/accept routes (`/quotes/`), while
the sitemap advertises `/quotes/request/`. The policy now allows
`/quotes/request/` explicitly and disallows the rest. `tests/test_seo.py` was
extended to lock the new rules in.

## 6. Regression suite

`DJANGO_ENV=test .venv-fresh/bin/python -m pytest -q`: **292 passed, 0 failed,
0 skipped in 77.37 s**.

The first run of the round failed 14 pricing and immutability tests. Root cause:
the price-book fixtures were pinned to the current calendar year
(`date(year, 1, 1)` to `date(year, 12, 31)`) while departures are built as
"today + N days". On 2026-12-02 those departures fall in 2027, outside every
fixture book, so `select_price_book` correctly raised `PriceBookNotFound`. The
application behaviour was right; the fixtures were time bombs. They now use a
rolling window (today − 365 days to today + 730 days), and no assertion was
weakened.

Other checks in the same pass: `manage.py check` clean, `makemigrations --check`
no changes, `migrate --check` clean.

## 7. Fresh MySQL install, triggers, seed idempotency

A brand-new database `atlas_final2` was created, granted to the application user,
migrated from zero (including
`packages.0005_archived_version_immutability`) and seeded twice.

| Check | Result |
| --- | --- |
| Migrations from zero | OK, `packages.0005` applied |
| Triggers after migrate | 34 |
| Seed run 1 and run 2 | identical counts: 2 destinations, 3 hotels, 4 room types, 2 packages, 2 versions, 9 itinerary days, 4 users, 2 published versions |
| Direct-SQL trigger verification | 26 of 26 checks pass |

`seed_demo` also printed misleading counts ("4 destinations, 7 hotels") because
it reported the size of internal lookup dictionaries. It now reports stored row
counts, which match the database.

## 8. Redis and Celery

| Check | Result |
| --- | --- |
| Redis | 7.2.5, `PING` true |
| Celery worker | 5.4.0 connected to `redis://127.0.0.1:6379/1`, ready |
| Beat schedule | four entries: `inventory.expire_holds`, `inventory.expire_allotments`, `bookings.expire_unpaid`, `notifications.dispatch_outbox` |
| Real task execution | all four dispatched through the broker and executed by the worker, results `0`, zero worker errors |

## 9. TOTP and authentication security

`pytest tests/test_totp_encryption.py tests/test_totp_key_management.py
tests/test_security.py`: **37 passed**. The suite covers authenticated
encryption, refusal to decrypt with the wrong key, key rotation with a retained
old key, malformed keys failing at startup, legacy plaintext migration (including
dry run), undecryptable rows failing closed with recovery codes still working,
and a log-redaction test that asserts no secret material reaches the logs.

## 10. Accessibility

axe-core 4.14.1 across 26 English and Bengali page views with the rules
`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`: **0 serious or critical violations**,
manual checks all pass. Combined with Lighthouse accessibility 100 on all five
audited pages and the WCAG 2.2 target-size fix.

## 11. Remaining work and limits

Phase 05 has not been started. Payment remains a sandbox gateway. Production
readiness is not claimed: TLS, secrets management, real email delivery and
operational monitoring are outside what this environment can verify. See
`docs/KNOWN_LIMITATIONS.md` and `docs/PRICING_POLICY_APPROVAL.md`.
