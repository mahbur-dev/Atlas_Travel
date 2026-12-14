# Future SQLite → MySQL migration guide

The cPanel deployment runs on SQLite. This guide is the planned move to
MySQL 8.0 when traffic, concurrent writes or reporting need it. **Do not run it
now.** It changes the production database, so it needs a maintenance window and
a tested backup.

Nothing in this guide was executed against a production database. The
compatibility statements come from the code and from the test suite that ran on
both engines in this workspace (see `reports/CPANEL_DEPLOYMENT/FINAL_REPORT.md`).

---

## 1. Why the move is safe to plan

- Every application query goes through the Django ORM. There is no
  SQLite-specific raw SQL in application code, and no MySQL-only query in
  business logic.
- The database-level immutability triggers exist only in migrations
  `packages.0004` and `packages.0005`. Both migrations check
  `schema_editor.connection.vendor`; on SQLite they do nothing, and on MySQL
  they install the 34 triggers. Python guards in
  `apps/packages/immutability.py` protect both engines.
- `JSONField`, `GeneratedField` (`db_persist=True`), `UniqueConstraint`,
  `CheckConstraint`, `BigAutoField` and `DecimalField` are used in portable
  ways. Django 5.2 supports all of them on SQLite and MySQL.
- ISO dates are stored as `YYYY-MM-DD` text on SQLite and as `DATE` on MySQL.
  Django converts both, so date filters behave the same.

What is **not** identical, and needs a check after the move:

| Area | SQLite | MySQL 8 | Effect |
|---|---|---|---|
| Text matching | `LIKE` is case-insensitive for ASCII only | `utf8mb4_0900_ai_ci` is accent- and case-insensitive | Some search results may match more rows on MySQL |
| Collation order | Binary | Case-insensitive | `ORDER BY name` may reorder; add explicit collation if the order matters |
| Concurrency | One writer | Row-level locking | Better under load; `select_for_update` becomes real |
| Triggers | None | 34 immutability triggers | Stricter; confirmed by `tests/test_db_immutability.py` |
| `JSONField` | `TEXT` with a JSON check | native `JSON` | Query features differ; the app treats it as a document |

---

## 2. Before you start

1. Tell the owner and take a maintenance window.
2. Confirm MySQL 8.0 is available, `utf8mb4`, with InnoDB.
3. Confirm the server can install and run the pinned `requirements.txt`
   (`PyMySQL` is already the driver; no compiler is needed).
4. Back up everything that must survive:

   ```bash
   cd ~/repositories/Atlas_Travel
   python scripts/sqlite_backup.py --keep 30
   tar czf backups/media-$(date +%F).tar.gz media private_media
   cp .env backups/env-$(date +%F).bak        # keep the keys, mode 600
   ```

5. Copy the backup and the media archive **off the account**.
6. Keep the old SQLite file untouched until the MySQL site has passed
   verification. It is the rollback.

`PII_ENCRYPTION_KEY` and `TOTP_ENCRYPTION_KEY` must be the **same values** after
the move. Different keys mean existing passport data and MFA enrolments cannot
be decrypted.

---

## 3. Create the MySQL schema

```sql
CREATE DATABASE atlas CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER 'atlas'@'localhost' IDENTIFIED BY '<strong password>';
GRANT ALL PRIVILEGES ON atlas.* TO 'atlas'@'localhost';
FLUSH PRIVILEGES;
```

The application user needs `CREATE TRIGGER` and `DROP TRIGGER` on `atlas.*`;
the privileges above include them.

---

## 4. Point the application at MySQL

Change only these lines in `~/repositories/Atlas_Travel/.env`:

```dotenv
DJANGO_DB_ENGINE=mysql
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DATABASE=atlas
MYSQL_USER=atlas
MYSQL_PASSWORD=<strong password>
```

`DJANGO_DB_PATH` is no longer read. Nothing else in the code changes: the
engine switch in `atlas/settings.py` is the whole difference, and there is no
second settings module.

---

## 5. Build the schema from migrations

Never copy the SQLite file into MySQL and never edit table structure by hand.

```bash
source ~/virtualenv/repositories/Atlas_Travel/3.11/bin/activate
cd ~/repositories/Atlas_Travel
python manage.py migrate --plan
python manage.py migrate --noinput
python manage.py migrate --check
```

The last migration installs the triggers. Verify:

```bash
DJANGO_DB_ENGINE=mysql python scripts/trigger_verify.py
```

---

## 6. Move the data

Keep the site in maintenance mode (stop writes) while you do this.

Dump from SQLite with the **old** configuration:

```bash
DJANGO_DB_ENGINE=sqlite DJANGO_DB_PATH=~/repositories/Atlas_Travel/db.sqlite3 \
  python manage.py dumpdata \
    --natural-foreign --natural-primary \
    --exclude contenttypes --exclude auth.permission \
    --indent 2 --output backups/data-$(date +%F).json
```

Load into MySQL with the **new** configuration:

```bash
python manage.py loaddata backups/data-2026-12-20.json
```

Why those exclusions: `migrate` already creates content types and permissions,
and loading them again produces duplicates. Every other app is transferred,
including users, agencies, packages, bookings, payments, invoices and audit
rows.

Check the row counts before and after:

```bash
# old engine
DJANGO_DB_ENGINE=sqlite python manage.py showmigrations | tail -3
# new engine
python manage.py shell -c "
from django.apps import apps
for model in apps.get_models():
    print(model._meta.label, model.objects.count())
"
```

Compare the two lists. A missing table means a failed load; do not continue.

---

## 7. Verify the MySQL deployment

```bash
python manage.py check --deploy
python manage.py migrate --check
DJANGO_DB_ENGINE=mysql python -m pytest -q
touch tmp/restart.txt
```

Then repeat the browser checks in `docs/CPANEL_DEPLOYMENT.md` §9, and add:

1. Staff login with MFA (decrypts the TOTP secret — proves the key moved).
2. Open a booking that stores passport data (proves the PII key moved).
3. Publish a package version, then confirm the admin refuses to edit a
   published version (the trigger is active).
4. Create a booking under two parallel requests (row locking now applies).

---

## 8. Cut over and roll back

Cut over: remove maintenance mode, then run `touch tmp/restart.txt`.

Roll back (any time before the old SQLite file is deleted):

```dotenv
DJANGO_DB_ENGINE=sqlite
DJANGO_DB_PATH=/home/mahburra/repositories/Atlas_Travel/db.sqlite3
```

restart Passenger, and re-enter any data created on MySQL after the cutover.

Keep the SQLite file for at least one full business cycle after a successful
move. Delete it only after an off-account backup exists.

---

## 9. After the move

- Update `docs/CPANEL_DEPLOYMENT.md` and `README.md` to describe MySQL.
- Change the backup procedure to `mysqldump --single-transaction --routines
  --triggers`.
- Keep `DJANGO_DB_ENGINE=mysql` in `.env`; the code needs no change.
- Re-run `scripts/trigger_verify.py` after every restore.
