# Operations guide

Installation, configuration, database, worker, deployment, backup and testing for
Atlas. This document is the operational companion to `README.md`; the business
rules live in `BUSINESS_RULES.md` and the data model in `DATABASE_DESIGN.md`.

## 1. Prerequisites

| Component | Version used and verified |
| --- | --- |
| Python | 3.12.3 (3.10+ required) |
| Django | 5.2.19 (pinned) |
| Database | SQLite (deployed) or MySQL 8.0 (future) |
| Redis | 7.2.5 (optional; file cache without it) |
| Celery | 5.4.0 (pinned) |
| Browser (QA only) | Playwright Chromium 1194, Lighthouse 13.6.0 |

## 2. Install

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env      # safe placeholders; edit MySQL/Redis values
```

`requirements.txt` is pinned to exact versions. `.env` is git-ignored; only
`.env.example` with placeholders is shipped. Never put a real secret in
`.env.example`, a template or a committed file.

## 3. Database

The deployment uses SQLite, Django's default engine. The file is named by
`DJANGO_DB_PATH` and must sit outside any publicly served directory:

```bash
mkdir -p ~/atlas/data
DJANGO_DB_PATH=~/atlas/data/db.sqlite3
```

Then:

```bash
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo        # idempotent; demo data only
.venv/bin/python manage.py createsuperuser  # or use the seeded admin
```

`migrate` applies `packages.0005_archived_version_immutability` (on top of
`packages.0004_database_immutability_triggers`). On MySQL those migrations
install 34 triggers that freeze published package content; on SQLite they are
no-ops and the Python guards in `apps/packages/immutability.py` apply. That is
the documented difference between the two engines.

For the future MySQL 8.0 move see `docs/SQLITE_TO_MYSQL_MIGRATION.md`. A local
MySQL 8.0 server is still used to check the MySQL code path:

```sql
CREATE DATABASE atlas CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'atlas'@'127.0.0.1' IDENTIFIED BY '<local password>';
GRANT ALL PRIVILEGES ON atlas.* TO 'atlas'@'127.0.0.1';
GRANT ALL PRIVILEGES ON `test_atlas`.* TO 'atlas'@'127.0.0.1';
FLUSH PRIVILEGES;
```

Demo accounts created by `seed_demo` (password `AtlasDemo!2026`): `admin@atlas.local`,
`ops@atlas.local`, `customer@atlas.local`, `agency@atlas.local`. These are demo
credentials for local use only.

## 4. Redis and Celery

Redis backs the Celery broker (database 1) and result backend (database 2), and
the application cache (database 0). With `REDIS_URL` empty — a cPanel account
without Redis — the cache uses `ATLAS_CACHE_DIR` (file cache) and
`CELERY_TASK_ALWAYS_EAGER` defaults to true, so tasks run inline during a
request. Set `CELERY_TASK_ALWAYS_EAGER=false` and start a worker when a real
broker exists.

```bash
.venv/bin/celery -A atlas worker -l info --concurrency=2   # worker
.venv/bin/celery -A atlas beat -l info                     # scheduler
```

Without Redis, schedule the existing outbox task from cron at least once per
minute while keeping `CELERY_TASK_ALWAYS_EAGER=true`:

```bash
.venv/bin/python manage.py shell -c "from apps.notifications.tasks import dispatch_outbox; print(dispatch_outbox())"
```

The beat schedule has four entries:

| Task | Purpose |
| --- | --- |
| `apps.inventory.tasks.expire_holds` | release room holds that were never paid |
| `apps.inventory.tasks.expire_allotments` | release unused agency allotments |
| `apps.bookings.tasks.expire_unpaid_bookings` | cancel bookings past the payment window |
| `apps.notifications.tasks.dispatch_outbox` | send queued transactional email |

All four were executed by a real worker through Redis in the Round 3
verification; see `docs/ROUND3_FINAL_REPORT.md`.

## 5. Static files and application server

```bash
.venv/bin/python manage.py collectstatic --noinput
```

Public and private media paths can be set explicitly for persistent storage:
`DJANGO_MEDIA_ROOT` and `DJANGO_PRIVATE_MEDIA_ROOT`. Keep private documents
outside any public directory and never link them into the document root.

`atlas/wsgi.py` and `atlas/asgi.py` are the deployment entrypoints. The project
does not pin an application server: run it with the WSGI server your platform
provides (for example gunicorn or uWSGI) behind TLS. Development uses
`manage.py runserver`, which is not a production server.

When `DJANGO_ENV=prod`, settings refuse to start with unsafe values: a
non-`https` `ATLAS_SITE_URL`, a `localhost` origin, `DEBUG` on, an empty
`DJANGO_SECRET_KEY`, a short secret, `TOTP_ENCRYPTION_KEY` missing or malformed,
or insecure cookies. That fail-closed behaviour is covered by
`tests/test_production_settings.py`.

## 6. Backup and restore

**SQLite** (safe while the site is running, integrity-checked):

```bash
.venv/bin/python scripts/sqlite_backup.py --keep 14
.venv/bin/python scripts/sqlite_restore.py backups/atlas-YYYYMMDDTHHMMSSZ.sqlite3 --yes
.venv/bin/python manage.py migrate --check   # expect no pending migrations
```

Copy `backups/` off the server daily. A copy on the same disk is not a backup.

Check a backup copy separately from the live database before relying on it:

```bash
cp backups/atlas-YYYYMMDDTHHMMSSZ.sqlite3 /tmp/atlas-integrity-check.sqlite3
.venv/bin/python -c "import sqlite3; c=sqlite3.connect('file:/tmp/atlas-integrity-check.sqlite3?mode=ro', uri=True); print('integrity:', c.execute('PRAGMA integrity_check').fetchone()[0]); print('tables:', c.execute(\"SELECT count(*) FROM sqlite_master WHERE type='table'\").fetchone()[0])"
cp backups/atlas-YYYYMMDDTHHMMSSZ.sqlite3 /tmp/atlas-restore-drill.sqlite3
DJANGO_DB_PATH=/tmp/atlas-restore-drill.sqlite3 .venv/bin/python manage.py migrate --check
```

**MySQL** (after the future move; logical backup, consistent for InnoDB):

```bash
mysqldump --single-transaction --routines --triggers --default-character-set=utf8mb4 \
  -u atlas -p atlas > backup-atlas-$(date +%F).sql
mysql -u atlas -p atlas < backup-atlas-YYYY-MM-DD.sql
MYSQL_DATABASE=atlas .venv/bin/python scripts/trigger_verify.py
```

**Media**: back up `media/` (uploaded hero images, generated invoices and credit
notes) with the same schedule. Customer documents are personal data: store
backups encrypted and restrict access.

**Restore drill**: restore into a scratch database, point `MYSQL_DATABASE` at it,
run `manage.py migrate --check`, `scripts/trigger_verify.py` and the pytest
suite. Do not test restores against the live database.

## 7. Testing

```bash
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python -m pytest -q                      # SQLite (deployment engine)
DJANGO_DB_ENGINE=mysql MYSQL_DATABASE=atlas_test \
  .venv/bin/python -m pytest -q                    # MySQL code path
MYSQL_DATABASE=atlas_audit  .venv/bin/python scripts/live_qa.py    # SEO + Bengali
MYSQL_DATABASE=atlas_final2 .venv/bin/python scripts/trigger_verify.py
```

Browser QA, axe and Lighthouse commands are in `README.md` §4 and
`docs/LIGHTHOUSE_REPORT.md`; they need the browser libraries on `LD_LIBRARY_PATH`
on this image.

## 8. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Access denied for user 'atlas'` after creating a database | the grant was not applied for the new schema | grant on the new schema, `FLUSH PRIVILEGES` |
| `Can't connect to MySQL server ... (Errno 13)` | stale socket path or socket permissions | remove the stale socket, restart MySQL |
| `waiting for dynamic debugging port` from Lighthouse | Chrome libraries not on `LD_LIBRARY_PATH` | export the bundled browser library paths |
| Pytest fails while flushing on MySQL | DELETE triggers block the flush | the suite handles this in `tests/conftest.py`; do not disable triggers in the test database |
| `database is locked` on SQLite | more than one writer | raise `SQLITE_BUSY_TIMEOUT`; plan the MySQL move |
| `PriceBookNotFound` | no active price book covers the segment, currency and travel date | create or extend a price book; the engine intentionally does not guess |
