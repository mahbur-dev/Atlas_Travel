# Round 3 final report

Date: 2026-12-02. Branch `freebuff/896e1c0ba7768433881cbbf3`. This report
covers the Round-3 completion commit and the final audit-remediation commit on
top of `d5484b8`. Phase 04: **COMPLETED**. Phase 05: **NOT STARTED**.
Production readiness: **NOT CLAIMED**.

## 1. Status summary

| Area | Status | Basis |
| --- | --- | --- |
| Bengali catalogue content | VERIFIED FIXED | 100% of seeded destinations, hotels, room types, packages and itinerary days render in Bengali |
| Language switching | VERIFIED FIXED | real POST to `/i18n/setlang/` redirects to the Bengali URL and the session renders Bengali |
| English fallback | VERIFIED FIXED | a blank Bengali field renders the English value on the Bengali page |
| Canonical URLs and hreflang | VERIFIED FIXED | live responses carry self-canonical URLs and reciprocal `en`/`bn`/`x-default` alternates |
| Sitemap | VERIFIED FIXED | 24 URLs (12 public paths × en/bn), 72 xhtml alternates, canonical host, no private paths |
| robots.txt | VERIFIED FIXED | private paths disallowed, `/quotes/request/` allowed, sitemap referenced |
| Open Graph and JSON-LD | VERIFIED FIXED | present on every page; no invented ratings |
| Accessibility (axe) | VERIFIED FIXED | 0 serious or critical violations across 26 views |
| Accessibility (Lighthouse) | VERIFIED FIXED | 100 on all five audited pages |
| Lighthouse performance | PARTIALLY FIXED | 86–90 on a development server; production serving not measured |
| Browser journeys | VERIFIED FIXED | 32 of 32 journeys, 212 assertions, five viewports, 0 overflow, 0 console errors |
| MySQL immutability triggers | VERIFIED FIXED | 34 triggers installed on a from-zero database, 26 of 26 raw-SQL checks pass; PUBLISHED and ARCHIVED children are both frozen |
| ARCHIVED-version immutability | VERIFIED FIXED | Python guards and MySQL triggers freeze ARCHIVED versions, children, cost sheet, components and pricing; archiving remains allowed, unarchive/republish is refused |
| Seed idempotency | VERIFIED FIXED | two runs produce identical counts |
| Regression suite | VERIFIED FIXED | 292 passed, 0 failed, 0 skipped |
| TOTP encryption and rotation | VERIFIED FIXED | 37 security tests, including legacy migration and log redaction |
| Redis and Celery | VERIFIED FIXED | worker connected and executed all four scheduled tasks |
| Pricing policy approval | NOT VERIFIED | awaiting owner sign-off, `docs/PRICING_POLICY_APPROVAL.md` |
| Production readiness | NOT VERIFIED | TLS, live secrets, real email, monitoring out of scope |

## 2. Verification matrix

| Check | Command | Result |
| --- | --- | --- |
| System check | `manage.py check` | no issues |
| Migration drift | `makemigrations --check --dry-run` | no changes |
| Pending migrations | `migrate --check` | none |
| Tests | `pytest -q` | 292 passed in 199.61 s |
| Security subset | `pytest tests/test_totp_encryption.py tests/test_totp_key_management.py tests/test_security.py` | 37 passed |
| From-zero migrate | `manage.py migrate` on `atlas_final2` | OK, `packages.0005` applied |
| Triggers | `scripts/trigger_verify.py` | 26 of 26, 34 triggers |
| Live SEO + Bengali | `scripts/live_qa.py` on `atlas_audit` | 12 of 12; sitemap 24 URLs / 72 alternates |
| axe | `scripts/a11y_audit.py` | 0 serious/critical |
| Browser QA | `scripts/browser_qa.py` | 32 of 32, 212 assertions |
| Lighthouse | 5 pages, Lighthouse 13.6.0 | a11y 100, BP 100, SEO 100, perf 86–90 |
| Redis | `redis.Redis().ping()` | true, version 7.2.5 |
| Celery | worker + four `delay()` calls | all succeeded, `0` errors |

## 3. Defects fixed

| # | Defect | Root cause | Fix |
| --- | --- | --- | --- |
| 1 | 14 pricing/immutability tests failed at the start of the round | price-book fixtures pinned to the calendar year while departures are "today + N days" | rolling validity window in the fixtures |
| 2 | Robots policy allowed the staff dashboard and quote detail pages | path list not updated when routes were added | allow `/quotes/request/`, disallow `/dashboard/` and `/quotes/` |
| 3 | Lighthouse accessibility 96 | footer links below the WCAG 2.2 target size | footer link target sizing in `static/css/atlas.css` |
| 4 | `seed_demo` printed 4 destinations and 7 hotels | it counted lookup-dictionary keys | it now reports stored rows |
| 5 | Two browser journeys failed on the login field | session leak between journeys | `_login_page()` logs out and retries |
| 6 | Browser QA search URLs pointed at a non-existent `/search/` route | stale audit configuration | real `/hotels/?q=` and `/destinations/?q=` URLs |
| 7 | Muted text and the amber CTA were below 4.5:1 contrast | colour tokens chosen for looks | darker tokens in `static/css/atlas.css` |
| 8 | Seven production-settings tests failed when the archive was extracted into a clean directory | the tests inherited `SESSION_COOKIE_SECURE=false` and `CSRF_COOKIE_SECURE=false` from the ambient `.env`, so settings failed on that check before reaching the one under test | the production test baseline now sets both cookies explicitly; 292 tests pass in both trees |
| 9 | ARCHIVED versions were not frozen consistently: the parent trigger covered PUBLISHED and ARCHIVED, but child triggers and Python guards checked PUBLISHED only | the archived state was added to the parent policy without propagating it to children | one `IMMUTABLE_VERSION_STATUSES` policy, migration `packages.0005_archived_version_immutability`, archived-aware querysets/bulk paths/admin and `PackageVersion.archive()`; 30 ORM cases and 6 direct-SQL cases pass |
| 10 | Sitemap evidence disagreed (52 URLs/156 alternates in docs vs 24/72 in live QA) | the docs had used the `atlas_r3` database after browser QA published extra packages | measured the actual HTTP output on the cleanly seeded `atlas_audit` database (12 paths × en/bn = 24 URLs, 72 alternates) and updated every report |

## 4. Deliverables

| Item | Name |
| --- | --- |
| Complete source archive | `atlas-travel-marketplace-complete-final.zip` |
| QA evidence archive | `atlas-travel-marketplace-qa-evidence.zip` |
| Checksums | matching `.sha256` files next to each archive |

The source archive contains the complete Django project: applications,
templates, static assets, migrations, management commands, tests, scripts,
documentation, `requirements.txt`, `.env.example` with placeholders only, and the
Bengali catalogue. It excludes virtual environments, `node_modules`, caches,
compiled Python, runtime logs, screenshots, generated customer documents, local
database dumps, real secrets and previously produced archives.

## 5. Fresh installation verification

The delivered archive is extracted into a clean directory and verified there, not
only in the development tree. The procedure, executed against the delivered archive:

1. extract the archive into an empty directory;
2. create a new virtual environment and `pip install -r requirements.txt`;
3. create an empty MySQL database, grant the application user;
4. `manage.py migrate`, then `manage.py seed_demo`;
5. `manage.py check`, `makemigrations --check`, the full pytest suite;
6. `scripts/trigger_verify.py` for the 34 triggers;
7. start the server on a spare port and smoke-test the public pages, sitemap,
   robots and the Bengali catalogue.

Results from the extracted copy: pinned dependencies installed cleanly, Django
5.2.19 imported, migrations reached `packages.0005`, seeding reported 2
destinations / 3 hotels / 2 packages, system check clean, no migration drift,
26 of 26 trigger checks passed, and every smoke-tested URL returned 200 with
Bengali content, a 24-URL / 72-alternate sitemap and the allow/Disallow rules
present.

The first extraction run failed seven production-settings tests; that defect is
row 8 in §3 and was fixed before the archive was rebuilt.

The transcript, command output and artefacts are stored in
`artifacts/qa/fresh-install/` inside the QA evidence archive.

### Post-delivery audit remediation (2026-12-02)

Two findings from an independent review of the delivered source were fixed
before this final delivery:

1. **ARCHIVED versions are now immutable everywhere.** The parent version trigger
   already froze PUBLISHED and ARCHIVED rows, but the child triggers and Python
   guards only checked PUBLISHED. `apps/packages/immutability.py` now defines one
   policy (`IMMUTABLE_VERSION_STATUSES = ("PUBLISHED", "ARCHIVED")`) used by
   every version child, cost sheet, cost component, pricing row and queryset/bulk
   path. Migration `packages.0005_archived_version_immutability` replaces the
   triggers, `PackageVersion.archive()` is the only PUBLISHED → ARCHIVED
   transition, and ARCHIVED → DRAFT/PUBLISHED is refused in Python and MySQL.
   Tests: 30 ORM cases in `tests/test_immutability_archived.py` plus 6 direct-SQL
   cases in `tests/test_db_immutability.py`; departures and merchandising flags
   remain writable by design.
2. **Sitemap evidence is internally consistent.** The previously documented
   52 URLs / 156 alternates came from `atlas_r3` after browser QA had published
   extra packages. The final measurement on the cleanly migrated and seeded
   `atlas_audit` database is **12 public paths × en/bn = 24 URL entries**, each
   with **3 alternates = 72**, and every report and the fresh-install transcript
   now use that measured result.

## 6. Remaining limitations

Sandbox-only payments, deliberately mutable departures, no human screen-reader
walkthrough, development-server performance figures, no load test, no production
deployment verification, and pricing that awaits owner approval. The complete
list with reasons and impact is `docs/KNOWN_LIMITATIONS.md`.

## 7. Reproduction

Every command used in this report is listed in `docs/QA_REPORT.md` §9 and
`docs/OPERATIONS.md` §7. No result in this report was estimated.
