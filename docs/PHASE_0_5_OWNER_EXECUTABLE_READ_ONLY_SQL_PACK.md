# Phase 0.5 — Owner-Executable Read-Only Evidence Pack (SQLite / Django default)

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: eca93141aeb9b7862a3cb8c3565e2d02159c2b97
Change control: READ-ONLY preparation. No source, model, migration, test or database change. No production execution.

## 1. Purpose

This pack gives the owner safe, read-only steps to run against the production database configured as Django `DATABASES["default"]`. Production is confirmed to use SQLite3. The pack uses only SQLite-compatible syntax and Django's default connection. It does not assume MySQL, MariaDB or phpMyAdmin.

## 2. Database target and safety rules

- Production database evidence collection must inspect only the database configured as Django `DATABASES["default"]`.
- Do not assume SQLite, MySQL or MariaDB from local settings. The actual default Django database is the only target.
- Do not create another connection or use a hardcoded database path.
- Do not read or modify `.env` or production configuration.
- Use read-only access only. No writes, migrations, imports, deletions or deployment.
- If direct production access is unavailable, use the Django default-connection procedure in section 4.
- Prefer aggregate counts. Do not return customer personal data.
- If a table or column is missing, report it. Do not change schema.
- Never expose credentials, connection strings or customer personal data.

## 3. Tables and columns used

All names come from the current Django models and migrations. Django creates foreign-key columns with an `_id` suffix.

- `bookings_booking` (Booking model):
  - `id`, `reference`, `product_type`, `is_custom`
  - `package_version_id`, `quote_id`, `hotel_id`
  - `activity_id`, `experience_session_id`, `transport_service_id`, `guide_id`
  - `departure_id`, `created_at`
- `bookings_pricesnapshot` (PriceSnapshot model): `booking_id`, `product_type`, and the new product reference FKs.
- `django_migrations`: `id`, `app`, `name`, `applied`.

## 4. Read-only procedure using Django's configured default connection

Run this on the production server, inside the project directory, without changing configuration. It uses `django.db.connection` (the default database). It performs only SELECT-equivalent reads.

```bash
python manage.py shell -c "
from django.db import connection
cur = connection.cursor()
def q(sql):
    cur.execute(sql)
    return cur.fetchall()
print('ENGINE:', connection.vendor)
print('VERSION:', q('SELECT sqlite_version() AS v;'))
print('BOOKINGS:', q('SELECT COUNT(*) FROM bookings_booking;'))
print('PRODUCT_TYPE:', q('SELECT product_type, COUNT(*) FROM bookings_booking GROUP BY product_type;'))
print('HOTEL_MISSING_HOTEL:', q(\"SELECT COUNT(*) FROM bookings_booking WHERE product_type='HOTEL' AND hotel_id IS NULL;\"))
print('HOTEL_WITH_QUOTE:', q(\"SELECT COUNT(*) FROM bookings_booking WHERE product_type='HOTEL' AND quote_id IS NOT NULL;\"))
print('HOTEL_CUSTOM_TRUE:', q(\"SELECT COUNT(*) FROM bookings_booking WHERE product_type='HOTEL' AND is_custom=1;\"))
print('PACKAGE_WITH_HOTEL:', q(\"SELECT COUNT(*) FROM bookings_booking WHERE product_type='PACKAGE' AND hotel_id IS NOT NULL;\"))
print('HOTEL_TOTAL:', q(\"SELECT COUNT(*) FROM bookings_booking WHERE product_type='HOTEL';\"))
print('PACKAGE_TOTAL:', q(\"SELECT COUNT(*) FROM bookings_booking WHERE product_type='PACKAGE';\"))
print('BAD_PRODUCT_TYPE:', q(\"SELECT product_type, COUNT(*) FROM bookings_booking WHERE product_type IS NULL OR product_type NOT IN ('PACKAGE','HOTEL','ACTIVITY','EXPERIENCE','TRANSFER','GUIDE','EXCURSION') GROUP BY product_type;\"))
print('NEW_FIELDS:', q('SELECT SUM(activity_id IS NOT NULL), SUM(experience_session_id IS NOT NULL), SUM(transport_service_id IS NOT NULL), SUM(guide_id IS NOT NULL), SUM(departure_id IS NOT NULL) FROM bookings_booking;'))
print('STRICT_VIOLATIONS:', q(\"SELECT SUM(product_type='HOTEL' AND hotel_id IS NULL), SUM(product_type='HOTEL' AND quote_id IS NOT NULL), SUM(product_type='HOTEL' AND is_custom=1), SUM(product_type='PACKAGE' AND hotel_id IS NOT NULL) FROM bookings_booking;\"))
print('MIGRATIONS:', q(\"SELECT app, name, applied FROM django_migrations ORDER BY app, name;\"))
"
```

This command reads only. It does not migrate, write or change configuration. It uses the default Django connection and does not hardcode a database path.

If you cannot run a shell on production, use the SQLite queries in section 5 via the SQLite client against the configured default database file, without guessing its path. Determine the path from Django settings at runtime only.

## 5. SQLite read-only queries

Run these in order. Engine and version:

```sql
SELECT sqlite_version() AS db_version;
```

Note: `PRAGMA user_version` is not the SQLite engine version. It is a user-defined integer stored in the database header. Do not use it to report the engine version.

Total Booking count:

```sql
SELECT COUNT(*) AS total_bookings FROM bookings_booking;
```

Booking product_type distribution:

```sql
SELECT product_type, COUNT(*) AS cnt
FROM bookings_booking
GROUP BY product_type
ORDER BY product_type;
```

HOTEL rows with hotel_id IS NULL (Gap 1):

```sql
SELECT COUNT(*) AS hotel_missing_hotel
FROM bookings_booking
WHERE product_type = 'HOTEL' AND hotel_id IS NULL;
```

HOTEL rows with quote_id IS NOT NULL (Gap 2):

```sql
SELECT COUNT(*) AS hotel_with_quote
FROM bookings_booking
WHERE product_type = 'HOTEL' AND quote_id IS NOT NULL;
```

HOTEL rows with is_custom = 1 (Gap 3):

```sql
SELECT COUNT(*) AS hotel_custom_true
FROM bookings_booking
WHERE product_type = 'HOTEL' AND is_custom = 1;
```

PACKAGE rows with hotel_id IS NOT NULL (Gap 4):

```sql
SELECT COUNT(*) AS package_with_hotel
FROM bookings_booking
WHERE product_type = 'PACKAGE' AND hotel_id IS NOT NULL;
```

HOTEL total rows:

```sql
SELECT COUNT(*) AS hotel_total
FROM bookings_booking
WHERE product_type = 'HOTEL';
```

PACKAGE total rows:

```sql
SELECT COUNT(*) AS package_total
FROM bookings_booking
WHERE product_type = 'PACKAGE';
```

NULL or unexpected product_type values:

```sql
SELECT product_type, COUNT(*) AS cnt
FROM bookings_booking
WHERE product_type IS NULL
   OR product_type NOT IN ('PACKAGE','HOTEL','ACTIVITY','EXPERIENCE','TRANSFER','GUIDE','EXCURSION')
GROUP BY product_type;
```

New product-reference field usage (all rows):

```sql
SELECT
  SUM(CASE WHEN activity_id IS NOT NULL THEN 1 ELSE 0 END) AS activity_set,
  SUM(CASE WHEN experience_session_id IS NOT NULL THEN 1 ELSE 0 END) AS experience_set,
  SUM(CASE WHEN transport_service_id IS NOT NULL THEN 1 ELSE 0 END) AS transport_set,
  SUM(CASE WHEN guide_id IS NOT NULL THEN 1 ELSE 0 END) AS guide_set,
  SUM(CASE WHEN departure_id IS NOT NULL THEN 1 ELSE 0 END) AS departure_set
FROM bookings_booking;
```

Strict Revision 4 §B.2 violation counts (summary):

```sql
SELECT
  SUM(CASE WHEN product_type='HOTEL' AND hotel_id IS NULL THEN 1 ELSE 0 END) AS v_hotel_missing_hotel,
  SUM(CASE WHEN product_type='HOTEL' AND quote_id IS NOT NULL THEN 1 ELSE 0 END) AS v_hotel_with_quote,
  SUM(CASE WHEN product_type='HOTEL' AND is_custom=1 THEN 1 ELSE 0 END) AS v_hotel_custom_true,
  SUM(CASE WHEN product_type='PACKAGE' AND hotel_id IS NOT NULL THEN 1 ELSE 0 END) AS v_package_with_hotel
FROM bookings_booking;
```

Q13 — Violating row counts by gap (aggregate only). Aggregate counts are sufficient for the initial owner evidence collection. Return only counts, never row-level identifiers or customer data:

```sql
SELECT
  SUM(CASE WHEN product_type='HOTEL' AND hotel_id IS NULL THEN 1 ELSE 0 END) AS hotel_missing_hotel,
  SUM(CASE WHEN product_type='HOTEL' AND quote_id IS NOT NULL THEN 1 ELSE 0 END) AS hotel_with_quote,
  SUM(CASE WHEN product_type='HOTEL' AND is_custom=1 THEN 1 ELSE 0 END) AS hotel_custom_true,
  SUM(CASE WHEN product_type='PACKAGE' AND hotel_id IS NOT NULL THEN 1 ELSE 0 END) AS package_with_hotel
FROM bookings_booking;
```

Detailed row-level investigation (non-sensitive identifiers only) requires separate owner approval. Run such a query only if a count above is greater than zero and the owner approves it. Never return contact_name, contact_email, contact_phone or traveler data.

PriceSnapshot product_type distribution:

```sql
SELECT product_type, COUNT(*) AS cnt
FROM bookings_pricesnapshot
GROUP BY product_type
ORDER BY product_type;
```

PriceSnapshot new product-reference usage:

```sql
SELECT
  SUM(CASE WHEN activity_id IS NOT NULL THEN 1 ELSE 0 END) AS activity_set,
  SUM(CASE WHEN experience_session_id IS NOT NULL THEN 1 ELSE 0 END) AS experience_set,
  SUM(CASE WHEN transport_service_id IS NOT NULL THEN 1 ELSE 0 END) AS transport_set,
  SUM(CASE WHEN guide_id IS NOT NULL THEN 1 ELSE 0 END) AS guide_set
FROM bookings_pricesnapshot;
```

Applied migration records (all apps):

```sql
SELECT app, name, applied
FROM django_migrations
ORDER BY app, name;
```

Applied migration records (bookings app only):

```sql
SELECT name, applied
FROM django_migrations
WHERE app = 'bookings'
ORDER BY name;
```

Expected Phase 0.5 migrations present:

```sql
SELECT app, name, applied
FROM django_migrations
WHERE app IN ('bookings','experiences','inventory','pricing','transport')
  AND name LIKE '%000%'
ORDER BY app, name;
```

Table list (SQLite):

```sql
SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;
```

Column list for bookings_booking (SQLite):

```sql
PRAGMA table_info(bookings_booking);
```

Row counts for key tables (robust, per table). Do not run one UNION query. A missing table makes the whole query fail. First check which tables exist, then count each existing table with its own query. Report any missing table as missing. Do not attempt any schema change.

Step 1 — Check table existence:

```sql
SELECT name
FROM sqlite_master
WHERE type='table'
  AND name IN (
    'bookings_booking',
    'bookings_pricesnapshot',
    'bookings_bookingroom',
    'bookings_bookingtraveler',
    'bookings_bookingstatushistory',
    'django_migrations'
  )
ORDER BY name;
```

Step 2 — Run only the count queries for tables that Step 1 returned. Run each statement on its own:

```sql
SELECT COUNT(*) AS cnt FROM bookings_booking;
SELECT COUNT(*) AS cnt FROM bookings_pricesnapshot;
SELECT COUNT(*) AS cnt FROM bookings_bookingroom;
SELECT COUNT(*) AS cnt FROM bookings_bookingtraveler;
SELECT COUNT(*) AS cnt FROM bookings_bookingstatushistory;
SELECT COUNT(*) AS cnt FROM django_migrations;
```

Step 3 — List any expected table that Step 1 did not return as MISSING. If a table is missing, stop and report it. Do not create or alter it.

## 6. Backup metadata checklist (no filesystem changes)

The owner should inspect existing backups without modifying them. Report:

- Backup filename (basename only).
- Timestamp (file modification time).
- Size (bytes or MB).
- Permissions.
- Whether a restore drill has been completed on a separate disposable environment.
- Whether a documented restore procedure exists.
- Whether rollback ownership is documented.

Do not create, move, overwrite or delete any backup. Do not claim a backup is restorable unless a restore drill has actually been completed.

## 7. What to return

Return only:

- Engine and version.
- Aggregate counts from the queries above.
- Migration records (app, name, applied).
- Table list and column list if requested.
- Backup metadata from section 6.
- Any missing table or column.

Do not return customer names, emails, phone numbers, passport data or payment information.

## 8. How results update status

- F-04 can move from BLOCKED only if all four gap counts and the strict violation counts are collected from production data and owner decisions D-1 to D-4 are recorded.
- F-06 can move from BLOCKED only if engine/version, migration state, row counts, backup metadata and restore-drill evidence are collected.
- No status change occurs until the owner returns evidence and records decisions.

## 10. Owner-executable read-only command (copy-paste)

Run this inside the cPanel production Django environment, in the project directory. It uses Django's default connection only. It creates no files and changes no data. Replace nothing; paste as-is.

```bash
cd /home/mahburra/repositories/Atlas_Travel
python manage.py shell <<'PY'
from django.db import connection

def tables():
    with connection.cursor() as c:
        c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        return {r[0] for r in c.fetchall()}

def cols(t):
    with connection.cursor() as c:
        c.execute(f"PRAGMA table_info({t})")
        return {r[1] for r in c.fetchall()}

def q(sql):
    try:
        with connection.cursor() as c:
            c.execute(sql)
            return c.fetchall()
    except Exception as e:
        return [('ERROR', str(e))]

T = tables()
print('=== F-04 / F-06 PRODUCTION SQLITE EVIDENCE (READ-ONLY) ===')
print('ENGINE:', connection.vendor)
print('SQLITE_VERSION:', q('SELECT sqlite_version()')[0][0])
print('TABLES:', sorted(T))

need = ['bookings_booking','bookings_pricesnapshot','django_migrations']
missing = [t for t in need if t not in T]
print('MISSING_TABLES:', missing if missing else 'NONE')

if 'bookings_booking' in T:
    bc = cols('bookings_booking')
    print('BOOKING_COLUMNS:', sorted(bc))
    required = {'product_type','is_custom','hotel_id','quote_id','package_version_id',
                'activity_id','experience_session_id','transport_service_id','guide_id','departure_id'}
    print('MISSING_BOOKING_COLUMNS:', sorted(required - bc) if (required - bc) else 'NONE')
    print('TOTAL_BOOKINGS:', q('SELECT COUNT(*) FROM bookings_booking')[0][0])
    print('PRODUCT_TYPE_DISTRIBUTION:', q('SELECT product_type, COUNT(*) FROM bookings_booking GROUP BY product_type ORDER BY product_type'))
    print('HOTEL_TOTAL:', q("SELECT COUNT(*) FROM bookings_booking WHERE product_type='HOTEL'")[0][0])
    print('PACKAGE_TOTAL:', q("SELECT COUNT(*) FROM bookings_booking WHERE product_type='PACKAGE'")[0][0])
    print('HOTEL_MISSING_HOTEL:', q("SELECT COUNT(*) FROM bookings_booking WHERE product_type='HOTEL' AND hotel_id IS NULL")[0][0])
    print('HOTEL_WITH_QUOTE:', q("SELECT COUNT(*) FROM bookings_booking WHERE product_type='HOTEL' AND quote_id IS NOT NULL")[0][0])
    print('HOTEL_CUSTOM_TRUE:', q("SELECT COUNT(*) FROM bookings_booking WHERE product_type='HOTEL' AND is_custom=1")[0][0])
    print('PACKAGE_WITH_HOTEL:', q("SELECT COUNT(*) FROM bookings_booking WHERE product_type='PACKAGE' AND hotel_id IS NOT NULL")[0][0])
    print('BAD_PRODUCT_TYPE:', q("SELECT product_type, COUNT(*) FROM bookings_booking WHERE product_type IS NULL OR product_type NOT IN ('PACKAGE','HOTEL','ACTIVITY','EXPERIENCE','TRANSFER','GUIDE','EXCURSION') GROUP BY product_type"))
    print('STRICT_VIOLATIONS:', q("SELECT SUM(product_type='HOTEL' AND hotel_id IS NULL), SUM(product_type='HOTEL' AND quote_id IS NOT NULL), SUM(product_type='HOTEL' AND is_custom=1), SUM(product_type='PACKAGE' AND hotel_id IS NOT NULL) FROM bookings_booking")[0])
    print('NEW_FIELDS:', q('SELECT SUM(activity_id IS NOT NULL), SUM(experience_session_id IS NOT NULL), SUM(transport_service_id IS NOT NULL), SUM(guide_id IS NOT NULL), SUM(departure_id IS NOT NULL) FROM bookings_booking')[0])
else:
    print('BOOKINGS_TABLE_MISSING')

if 'bookings_pricesnapshot' in T:
    print('PRICESNAPSHOT_DISTRIBUTION:', q('SELECT product_type, COUNT(*) FROM bookings_pricesnapshot GROUP BY product_type ORDER BY product_type'))
else:
    print('PRICESNAPSHOT_TABLE_MISSING')

if 'django_migrations' in T:
    print('MIGRATIONS:', q("SELECT app, name, applied FROM django_migrations ORDER BY app, name"))
    print('BOOKINGS_MIGRATIONS:', q("SELECT name, applied FROM django_migrations WHERE app='bookings' ORDER BY name"))
else:
    print('MIGRATIONS_TABLE_MISSING')
print('=== END EVIDENCE ===')
print('NOTE: Backup metadata (filename basename, size, timestamp, permissions, restore drill) must be collected separately by the owner without exposing paths or secrets.')
PY
```

Expected output (sensitive values excluded):
- ENGINE and SQLITE_VERSION.
- TABLES and any MISSING_TABLES / MISSING_BOOKING_COLUMNS.
- TOTAL_BOOKINGS and PRODUCT_TYPE_DISTRIBUTION.
- HOTEL_TOTAL, PACKAGE_TOTAL.
- The four gap counts: HOTEL_MISSING_HOTEL, HOTEL_WITH_QUOTE, HOTEL_CUSTOM_TRUE, PACKAGE_WITH_HOTEL.
- BAD_PRODUCT_TYPE list (if any).
- STRICT_VIOLATIONS tuple.
- NEW_FIELDS tuple.
- PRICESNAPSHOT_DISTRIBUTION.
- MIGRATIONS and BOOKINGS_MIGRATIONS lists.
- A note that backup metadata is collected separately.

What the owner must return:
1. The full output above (aggregate counts only).
2. Backup metadata: filename basename, size, timestamp, permissions, and whether a restore drill has been completed on a separate disposable SQLite database.
3. Decisions D-1 to D-4 and E-1 to E-4 from docs/PHASE_0_5_COMPLETION_ACTION_PLAN.md.

Safety:
- The command reads only. It does not write, migrate, import, delete or deploy.
- It uses Django's default connection and does not hardcode a database path.
- It does not read or print .env, credentials, secrets or customer data.
- It does not claim any backup restore drill passed; that requires separate owner evidence.

## 9. Confirmation

- This document contains only SELECT and read-only metadata statements.
- No production query was executed by this task.
- No source, model, migration, test or `.env` file was changed.
- No commit, push or deployment was performed.