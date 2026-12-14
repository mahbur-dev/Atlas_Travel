# cPanel Git deployment preparation — final report

Date: 2026-12-13
Scope: prepare the existing Atlas Travel Marketplace for a cPanel deployment
(Git Version Control + Passenger), move the deployment database to Django's
default SQLite, keep the MySQL path ready, and document backup, restore and a
controlled migration procedure.

This is an infrastructure change. No business rule changed.

---

## 1. What changed

| File | Change |
|---|---|
| `atlas/settings.py` | One `DATABASES` block with an engine switch: `DJANGO_DB_ENGINE=sqlite` (default) or `mysql`. SQLite file path from `DJANGO_DB_PATH`, WAL journal, 30 s busy timeout, `IMMEDIATE` transactions. `_validate_production()` now checks the engine it actually runs: MySQL password rules for MySQL, an explicit non-public database path for SQLite. No Redis means a file cache and inline Celery instead of a crash. Still one settings module. |
| `apps/agencies/services.py` | Two MySQL-only raw `SELECT … FOR UPDATE` statements replaced with `select_for_update()`. Same lock on MySQL, a no-op inside the transaction on SQLite. |
| `passenger_wsgi.py` | New Passenger entry point that hands over to `atlas/wsgi.py`. |
| `.cpanel.yml` | New cPanel deployment tasks: copy code with rsync, exclude `.env`, `db.sqlite3`, media, static, logs, environment; no `--delete`; restart marker. Migrations are deliberately not run here. |
| `scripts/cpanel_post_deploy.sh` | New controlled post-deploy: backup, `check --deploy`, migrations (only with `--yes`), `collectstatic`, permissions for writable storage only, Passenger restart. |
| `scripts/sqlite_backup.py` | New online backup with the SQLite backup API, `PRAGMA integrity_check`, retention. |
| `scripts/sqlite_restore.py` | New restore: verifies the backup, copies the current database aside first, requires `--yes`. |
| `.env.example` | SQLite defaults, MySQL variables kept for the future move, cache and Celery fallbacks. |
| `.gitignore` | Adds `db.sqlite3-wal`, `db.sqlite3-shm`, `backups/`, `.cache/`, `tmp/`. |
| `docs/CPANEL_DEPLOYMENT.md` | New: the 10 deployment steps, Passenger, environment, static/media, migrations, restart, live checks, update workflow, backup and restore, troubleshooting. |
| `docs/SQLITE_TO_MYSQL_MIGRATION.md` | New: compatibility notes, data transfer with `dumpdata`/`loaddata`, verification, rollback. |
| `docs/OPERATIONS.md`, `README.md` | Database, backup, testing and stack sections updated to describe SQLite now and MySQL later. |
| `tests/test_production_settings.py` | 7 new tests: SQLite is the default engine; production refuses a missing, public or nonexistent database path; unknown engine rejected; MySQL production profile still imports. |
| `tests/conftest.py`, `pytest.ini`, 8 test files | Real-thread concurrency tests carry `@pytest.mark.mysql_only`. They are skipped on SQLite with a stated reason and still run on MySQL. |
| `tests/test_agency_onboarding.py`, `tests/test_immutability_archived.py` | Removed two MySQL-only assumptions (`information_schema` metadata, `NOW(6)`) so the same tests check the portable behaviour on both engines. |

---

## 2. Local verification (performed here)

| Check | Command | Result |
|---|---|---|
| Django system checks | `DJANGO_ENV=test manage.py check` | **0 issues** |
| Migration drift | `makemigrations --check --dry-run` | **No changes detected** |
| Fresh SQLite database | `migrate --noinput` on an empty file | **113 tables**, `integrity_check` **ok**, WAL enabled |
| Pending migrations after that | `migrate --check` | **No pending migrations** |
| Full suite, SQLite (deployment engine) | `DJANGO_ENV=test pytest tests/ -q` | **771 passed, 47 skipped, 0 failed** (4 min 52 s) |
| Full suite, MySQL 8.0 (future engine) | `DJANGO_DB_ENGINE=mysql pytest tests/ -q` | **815 passed, 3 skipped, 0 failed** (20 min 32 s) |
| Re-run after the final test-marker edit, MySQL | 5 affected files, MySQL engine | **104 passed** |
| Production configuration | `DJANGO_ENV=prod manage.py check --deploy`, SQLite, no Redis | **26 issues, all `drf_spectacular.W001`; 0 security warnings** |
| Static collection | `collectstatic --noinput` | **270 files copied** |
| Backup | `scripts/sqlite_backup.py` | Copy verified: `integrity_check` ok, 113 tables, single file, journal mode `DELETE` |
| Restore | `scripts/sqlite_restore.py … --yes` | Restored; pre-restore copy written; refusing without `--yes` confirmed |
| Deploy script | `scripts/cpanel_post_deploy.sh` dry run and `--yes` | Backup, checks, migrations, collectstatic, permissions and restart marker all ran |
| Passenger entry point | `python -c "import passenger_wsgi"` | WSGI handler created |
| `.cpanel.yml` | YAML parse | 5 tasks, paths and excludes correct |
| Documentation set | `scripts/verify_docs.py` | **0 problems** (93 files) |

### Why 47 tests skip on SQLite

- 31 tests prove MySQL database triggers and read `information_schema`; they
  are the subject under test and already skipped on other engines.
- 16 tests use real threads to prove row-level locking (one writer wins, the
  other is refused). SQLite locks the whole database, so the second thread gets
  `database table is locked` instead of the domain refusal. They are marked
  `mysql_only`, run on MySQL, and pass there (the 815-passed run above, and the
  104-test MySQL re-run after the last edit).

No test was deleted, and no assertion was weakened to make a run pass.
`tests/test_db_immutability.py` still verifies all 34 triggers on MySQL.

---

## 3. Business rules preserved

- Package-led marketplace, Instant Booking, Request a Quote and ON_REQUEST
  enquiry-only paths unchanged.
- The ON_REQUEST payment guard, availability/pricing authority, booking state
  machine, invoice and refund services and the commerce API are untouched.
- No model, migration, view, serializer, template or route changed.
- The only application-code change is the lock helper: a raw MySQL string became
  the portable ORM call with identical MySQL behaviour.

Evidence: `git diff` shows `apps/agencies/services.py` only; the full MySQL suite
passed, including every concurrency and trigger test.

---

## 4. Not verified here (needs the real cPanel account)

| Item | Why it is open |
|---|---|
| Python version on the account | Django 5.2 needs 3.10 or newer; the host's list is unknown |
| Passenger / LiteSpeed behaviour | Whether it sends `X-Forwarded-Proto`, and how it restarts |
| Application root and URL mapping | The real path and domain |
| Git Version Control clone path and deploy run | Needs the account and a repository remote |
| `.cpanel.yml` execution | Needs a real deploy action |
| `pip install` from the account | Network, wheel availability, compiler-free install of pinned versions |
| AutoSSL / HTTPS and redirect loop | TLS termination is host-specific |
| SMTP mailbox delivery | Real mailbox not available |
| `/static/` and `/media/` symlinks | Symlink permissions on the host |
| File permissions and ownership | Real account user and group |
| Off-account backups and monitoring | Owner infrastructure |

---

## 5. Remaining production blockers

These were already open before this task and are unchanged:

1. Legal policy text and URLs (terms, privacy, refund policy).
2. Live payment gateway credentials — the project still uses the sandbox gateway.
3. WhatsApp Business account, credentials and approved templates.
4. Real photography and content.
5. Production monitoring, log retention and off-account backups.
6. A scheduled task for hold expiry until a Celery worker or cron job exists.

Deployment also needs a decision on Redis. With no Redis the application works
(file cache, inline Celery), but the four scheduled tasks do not run on a timer.

---

## 6. Production domain configuration (2026-12-14)

Approved live domain: `atlastravel.mahburrahman.online`, HTTPS only.

| File | Change |
|---|---|
| `atlas/settings.py` | New `ATLAS_PUBLIC_DOMAIN` (default `atlastravel.mahburrahman.online`) and `ATLAS_PUBLIC_ORIGIN`. In production `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` and `ATLAS_SITE_URL` default to that one host, so a missing variable cannot serve another name. `SECURE_SSL_REDIRECT` defaults to true. `USE_X_FORWARDED_HOST` is set when the proxy header is trusted. `STATIC_URL` and `MEDIA_URL` are now root-absolute (`/static/`, `/media/`); the old relative values resolved under the page path. `_validate_production()` refuses a host list without the approved domain, a CSRF list without its https origin, and an `ATLAS_SITE_URL` that is not exactly that origin (no redirect to another domain). |
| `tests/test_production_settings.py` | New tests: production defaults to the approved domain with no host variables set; the host list, CSRF origin and site URL are refused when they name another domain; static and media URLs are root-absolute; secure cookies and the https redirect are on. |
| `.env.example` | Commented production values for the approved domain. |
| `docs/CPANEL_DEPLOYMENT.md` | New section 0a (domain, DNS, AutoSSL, no other mapped domain), the real domain in the environment block, DNS and CSRF troubleshooting rows, domain-specific live checks. |

Local checks after the change: `manage.py check` 0 issues; a production profile
with no host variables set resolves to the approved domain and passes
`check --deploy` (the only security warning is `security.W021`, HSTS preload,
which stays an explicit owner decision); `tests/test_production_settings.py`
passes; `verify_docs.py` 0 problems.

Observed with the production settings on a migrated local SQLite database and
the real Host header (Django test client, not the live site):

| Check | Result |
|---|---|
| `http://atlastravel.mahburrahman.online/healthz/` | **301** to `https://atlastravel.mahburrahman.online/healthz/` (same host) |
| `https://…/healthz/` | **200** `{"status": "ok", …}` |
| Host `atlastravel.mahburman.online` (typo) | **400** `DisallowedHost` |
| `/en/`, `/en/packages/`, `/admin/login/` | **200** |
| `/accounts/login/` | **302** to `/en/accounts/login/` |
| Canonical tag on `/en/` | `https://atlastravel.mahburrahman.online/en/` |
| `og:image` | `https://atlastravel.mahburrahman.online/static/img/og-default.png` |
| Static references in the page | `/static/…` only; no relative `static/` reference |
| `robots.txt` | `Sitemap: https://atlastravel.mahburrahman.online/sitemap.xml` |
| Full SQLite suite after the change | **759 passed, 65 skipped, 0 failed** (3 min 26 s) |

Not verified: DNS, AutoSSL, LiteSpeed/Passenger, the live site, browser login,
registration, a real booking and admin on the real account. Those need the cPanel
account and are listed as **[hosting]** in the guide.

---

## 7. Statement

Prepared and verified locally; **not deployed**. The application is not claimed
to be live. The cPanel steps in `docs/CPANEL_DEPLOYMENT.md` are marked
**[hosting]** and must be run on the real account, then checked as described
there.
