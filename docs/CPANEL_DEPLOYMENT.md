# cPanel deployment guide — Atlas Travel Marketplace

This guide deploys the existing Django project to a cPanel account with
**Git Version Control** and **Setup Python App** (Phusion Passenger).
It uses the SQLite database that the project now runs on.

**Production domain:** `atlastravel.mahburrahman.online` (HTTPS only, no
redirect to any other domain).

Nothing in this guide has been run on the owner's cPanel account. Every step
that needs the real account is marked **[hosting]**. Everything else was
checked in this workspace (see `reports/CPANEL_DEPLOYMENT/FINAL_REPORT.md`).

---

## 0a. The production domain

The owner approved one hostname:

| Item | Value |
|---|---|
| Public domain | `atlastravel.mahburrahman.online` |
| Origin (scheme + host) | `https://atlastravel.mahburrahman.online` |
| Host Django answers for | `atlastravel.mahburrahman.online` |
| CSRF trusted origin | `https://atlastravel.mahburrahman.online` |
| Canonical site URL | `https://atlastravel.mahburrahman.online` |

Do **not** add `atlastravel.mahburman.online` (one `r` fewer). It is a different
hostname: DNS and the TLS certificate would not cover it, and Django would
refuse the request with `DisallowedHost`. Django derives the three values above
from `ATLAS_PUBLIC_DOMAIN` (default `atlastravel.mahburrahman.online`) when they
are not set, and production refuses to start if they do not match the approved
domain.

Needed on the account **[hosting]**:

1. The domain points at the account: an `A` record for
   `atlastravel.mahburrahman.online` to the server IP, or the cPanel DNS zone
   that the host manages.
2. AutoSSL issued a certificate for that exact name (SSL/TLS Status shows it
   as valid, not as a warning).
3. The Python application's URL in **Setup Python App** is that domain, and no
   other domain or subdomain is mapped to the same document root.

The application never redirects to another domain. `SECURE_SSL_REDIRECT` sends
`http://` requests to the same host over `https://`, and that is the only
redirect it makes.

---

## 0. What the account needs

| Requirement | Why | Check on the account |
|---|---|---|
| cPanel with **Setup Python App** | Runs Django through Passenger | Tools → Setup Python App |
| **Python 3.10 or newer** | Django 5.2 supports 3.10–3.13 | The Python version list in Setup Python App |
| cPanel **Git Version Control** | Pulls this repository and runs `.cpanel.yml` | Tools → Git Version Control |
| **Terminal** or SSH | Runs `pip`, `manage.py`, the deploy script | cPanel → Terminal |
| About 300 MB disk | Virtual environment, wheels, static files | Disk usage |
| A domain with **AutoSSL** | HTTPS-only cookies in production | SSL/TLS Status |

> If Setup Python App offers only Python 3.9 or older, **stop**. Django 5.2 does
> not run there. Ask the host to enable a newer version.

---

## 1. Decide the paths

Use one layout for every later step. The confirmed account user is `mahburra`
and the domain is `atlastravel.mahburrahman.online`.

```
/home/mahburra/repositories/Atlas_Travel/            application root (NOT public_html)
  .env                             production secrets, mode 600
  db.sqlite3                       production database, mode 640
  backups/                         database backups
  media/                           public uploads
  private_media/                   KYC and proof documents (never web-served)
  staticfiles/                     collectstatic output
  tmp/restart.txt                  restarts Passenger
  passenger_wsgi.py                Passenger entry point
/home/mahburra/public_html/      document root
  static -> /home/mahburra/repositories/Atlas_Travel/staticfiles
  media  -> /home/mahburra/repositories/Atlas_Travel/media
```

Rules that the rest of this guide depends on:

- The application root is **outside** `public_html`. Django settings refuse a
  production database path under `public_html`, `public`, `www`, `htdocs`,
  `static` or `media`.
- `private_media/` is **never** linked into `public_html`. It is read only
  through signed links in the application.
- The database file is never committed. `.gitignore` already excludes
  `db.sqlite3`, `.env`, `media/`, `private_media/`, `staticfiles/` and logs.

---

## 2. Create the Python application  **[hosting]**

1. cPanel → **Setup Python App** → **Create Application**.
2. Fill in:

   | Field | Value |
   |---|---|
   | Python version | 3.10 or newer, the newest offered |
   | Application root | `repositories/Atlas_Travel` (this becomes `/home/mahburra/repositories/Atlas_Travel`) |
   | Application URL | `atlastravel.mahburrahman.online` |
   | Application startup file | `passenger_wsgi.py` |
   | Application Entry point | `application` |

3. Create it. cPanel writes a `passenger_wsgi.py` into the application root.
   The repository ships the correct one; after the first deploy (step 3) make
   sure the file in `/home/mahburra/repositories/Atlas_Travel` matches the repository version:

   ```python
   import os, sys
   BASE_DIR = os.path.dirname(os.path.abspath(__file__))
   if BASE_DIR not in sys.path:
       sys.path.insert(0, BASE_DIR)
   os.environ.setdefault("DJANGO_SETTINGS_MODULE", "atlas.settings")
   from atlas.wsgi import application
   ```

4. cPanel shows a **"Enter to the virtual environment"** command. It looks like:

   ```
   source /home/mahburra/virtualenv/repositories/Atlas_Travel/3.11/bin/activate && cd /home/mahburra/repositories/Atlas_Travel
   ```

   Keep that path. It is `ATLAS_VENV` in later steps. The virtual environment
   lives **outside** the application root, so a Git deployment cannot overwrite
   it.

---

## 3. Connect the Git repository  **[hosting]**

1. cPanel → **Git Version Control** → **Create**.
2. Choose **Clone a Repository**.
3. Set:

   | Field | Value |
   |---|---|
   | Clone URL | the repository URL (`https://github.com/…/atlas-travel-marketplace.git`) |
   | Repository Path | `/home/mahburra/repositories/Atlas_Travel` |
   | Repository Name | `Atlas_Travel` |
   | Branch | `main` |

   This is the confirmed production repository and application path. `.cpanel.yml`
   excludes `.env`, `db.sqlite3`, `media/`, `private_media/`, `staticfiles/`,
   `.venv/`, `.cache/`, `logs/` and other server-only data, and uses no
   `--delete`, so a deployment cannot remove the database or uploads.

4. If the repository is private, create a deploy key in cPanel and add the
   public key to the repository's **Settings → Deploy keys** (read-only).
   Never put a personal access token in a file.

5. Confirm `.cpanel.yml` uses the confirmed path (already set in the
   repository):

   ```yaml
   - export APP_PATH=/home/mahburra/repositories/Atlas_Travel
   ```

   Do not change it to another path, and do not add `--delete` to the rsync
   command.

6. cPanel → Git Version Control → the repository → **Pull or Deploy** →
   **Deploy HEAD Commit** (the first time, run **Update from Remote** first).

`.cpanel.yml` copies code only. It excludes `.env`, `db.sqlite3`, `media/`,
`private_media/`, `staticfiles/`, `.venv/`, `.cache/`, `logs/`, `qa_artifacts/`,
`DELIVERY/` and `*.zip`, and it uses no `--delete` flag. A deployment therefore
cannot remove the production database or user uploads.

---

## 4. Create the environment file  **[hosting]**

The file is `/home/mahburra/repositories/Atlas_Travel/.env`. It is read by `atlas/settings.py`
and it is never committed.

```bash
cd /home/mahburra/repositories/Atlas_Travel
cp .env.example .env
chmod 600 .env
```

Generate the three secrets on the server, not on a laptop:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(64))"                  # DJANGO_SECRET_KEY
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # TOTP_ENCRYPTION_KEY
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # PII_ENCRYPTION_KEY
```

Then set these values. The first block is the minimum for `DJANGO_ENV=prod`;
production refuses to start if any of it is missing or unsafe.

```dotenv
DJANGO_ENV=prod
DJANGO_DEBUG=false
DJANGO_SECRET_KEY=<64+ random characters>
ATLAS_PUBLIC_DOMAIN=atlastravel.mahburrahman.online
DJANGO_ALLOWED_HOSTS=atlastravel.mahburrahman.online
DJANGO_CSRF_TRUSTED_ORIGINS=https://atlastravel.mahburrahman.online
ATLAS_SITE_URL=https://atlastravel.mahburrahman.online

# Database: SQLite, file outside the document root
DJANGO_DB_ENGINE=sqlite
DJANGO_DB_PATH=/home/mahburra/repositories/Atlas_Travel/db.sqlite3
SQLITE_BUSY_TIMEOUT=30
DJANGO_MEDIA_ROOT=/home/mahburra/repositories/Atlas_Travel/media
DJANGO_PRIVATE_MEDIA_ROOT=/home/mahburra/repositories/Atlas_Travel/private_media

# HTTPS / cookies
SESSION_COOKIE_SECURE=true
CSRF_COOKIE_SECURE=true
DJANGO_SECURE_SSL_REDIRECT=true
DJANGO_SECURE_HSTS_SECONDS=31536000
DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS=true
DJANGO_TRUST_PROXY_SSL_HEADER=true
DJANGO_TRUSTED_PROXIES=127.0.0.1,::1

# Encryption keys
TOTP_ENCRYPTION_KEY=<Fernet key>
PII_ENCRYPTION_KEY=<Fernet key>

# Email: a real SMTP mailbox on the account
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=mail.atlastravel.mahburrahman.online
EMAIL_PORT=587
EMAIL_USE_TLS=true
EMAIL_HOST_USER=no-reply@atlastravel.mahburrahman.online
EMAIL_HOST_PASSWORD=<mailbox password>
DEFAULT_FROM_EMAIL=Atlas <no-reply@atlastravel.mahburrahman.online>

# No Redis on the account: file cache, inline Celery
REDIS_URL=
CELERY_TASK_ALWAYS_EAGER=true
ATLAS_CACHE_DIR=/home/mahburra/repositories/Atlas_Travel/.cache

# SSLCommerz sandbox: enable only after adding sandbox store credentials
# PAYMENT_GATEWAY=sslcommerz
# SSLCOMMERZ_MODE=sandbox
# SSLCOMMERZ_STORE_ID=<sandbox store id>
# SSLCOMMERZ_STORE_PASSWORD=<sandbox store password>
# SSLCOMMERZ_TIMEOUT_SECONDS=15

# Leave off until the WhatsApp Business account exists
WHATSAPP_ENABLED=False
```

Notes:

- **The domain.** The four values above must name
  `atlastravel.mahburrahman.online` exactly. `ALLOWED_HOSTS`, the CSRF origin and
  `ATLAS_SITE_URL` are checked at startup: a typo, a `www.` host or a different
  domain stops the application with `ImproperlyConfigured` instead of serving the
  wrong name. You may leave `ATLAS_PUBLIC_DOMAIN`, `DJANGO_ALLOWED_HOSTS`,
  `DJANGO_CSRF_TRUSTED_ORIGINS` and `ATLAS_SITE_URL` out of `.env` completely:
  production then uses the approved domain for all of them.
- **Static and media URLs.** Django serves them from `/static/` and `/media/`.
  Both are absolute paths, so they work from every page depth. The symlinks in
  step 6 make LiteSpeed serve the files directly; Python does not stream them.
- **HTTPS detection.** cPanel usually terminates TLS in LiteSpeed and passes
  `X-Forwarded-Proto`. If the site loops between http and https, set
  `DJANGO_SECURE_SSL_REDIRECT=false` and `DJANGO_SECURE_HSTS_SECONDS=0` for the
  first boot, confirm the site loads over https, then turn both back on.
  Enabling HSTS before HTTPS works locks users out for a year.
- **Redis.** With `REDIS_URL` empty the cache is a file cache and Celery runs
  tasks inline. Hold expiry and unpaid-booking expiry then run during a
  request, not on a timer. That is acceptable for a small launch. A scheduled
  task is better; see `docs/OPERATIONS.md` §4.
- **Email.** The console backend is refused in production. Use the mailbox on
  the hosting account.

---

## 5. Install dependencies  **[hosting]**

```bash
source /home/mahburra/virtualenv/repositories/Atlas_Travel/3.11/bin/activate
cd /home/mahburra/repositories/Atlas_Travel
pip install --upgrade pip
pip install -r requirements.txt
python -c "import django; print(django.get_version())"     # expect 5.2.19
```

`PyMySQL` is the MySQL driver and is installed already, so no compiler or
`mysqlclient` headers are needed. Install the test tools only if you want to
run the suite on the server.

---

## 6. Static files and media links  **[hosting]**

```bash
cd /home/mahburra/repositories/Atlas_Travel
python manage.py collectstatic --noinput
mkdir -p media private_media
chmod 755 media private_media staticfiles
```

Link the two public directories into the document root:

```bash
cd /home/mahburra/public_html
ln -sfn /home/mahburra/repositories/Atlas_Travel/staticfiles static
ln -sfn /home/mahburra/repositories/Atlas_Travel/media media
```

Do **not** create a link for `private_media`. It must not be reachable by URL.

If the host disables symlinks, ask support for an alias, or serve the files
through the domain's document root with `Alias` entries. Uploaded files and
collected static files are both regenerable; the database and `.env` are not.

---

## 7. Apply migrations safely  **[hosting]**

```bash
source /home/mahburra/virtualenv/repositories/Atlas_Travel/3.11/bin/activate
cd /home/mahburra/repositories/Atlas_Travel
python scripts/sqlite_backup.py --keep 10      # backup first, always
python manage.py migrate --plan                # read what will run
python manage.py migrate --noinput
python manage.py migrate --check               # expect no pending migrations
```

The first migration run creates `db.sqlite3`. Later runs apply only new
migrations. `scripts/cpanel_post_deploy.sh --yes` runs the backup, the
deployment checks, the migrations, `collectstatic` and the Passenger restart in
that order, and stops if the backup fails.

**Never** delete `db.sqlite3` to "start clean" on a live site, and never run
`git clean -fdx` or `rsync --delete` in the application root.

Create the first administrator after the first migration:

```bash
python manage.py createsuperuser
# or load the demo catalogue (development data only):
# python manage.py seed_demo
```

Do not run `seed_demo` on a live site that already holds real data.

---

## 8. Restart the application  **[hosting]**

```bash
cd /home/mahburra/repositories/Atlas_Travel
mkdir -p tmp
touch tmp/restart.txt
```

Passenger restarts on the next request. You can also press **Restart** in
Setup Python App.

---

## 9. Verify the live site  **[hosting]**

```bash
curl -sS https://atlastravel.mahburrahman.online/healthz/   # {"status": "ok", ...}
curl -sS https://atlastravel.mahburrahman.online/readyz/    # database, cache, broker
curl -sSI https://atlastravel.mahburrahman.online/          # 200, Strict-Transport-Security
curl -sSI http://atlastravel.mahburrahman.online/           # 301 to the same host, https
curl -sS https://atlastravel.mahburrahman.online/robots.txt # Sitemap uses this host
curl -sS https://atlastravel.mahburrahman.online/sitemap.xml | head
```

Then in a browser:

1. Home page renders, the hero airport and world map animate, and the search
   overlay has exactly Destination, Check-in, Check-out, Adults, Children and
   **Search hotels**.
2. A search returns results; a hotel and a package detail page open.
3. `/admin/` loads and a staff login works (with MFA enrolment).
4. `/en/` and `/bn/` both render; the language switch works.
5. A test booking on a sandbox payment completes, and an ON_REQUEST departure
   still shows an enquiry path with no payment button.
6. Upload an image in the admin and confirm it is served from `/media/`.
7. Confirm `https://atlas.example.com/db.sqlite3` returns **404**, and
   `https://atlas.example.com/private_media/` returns **404**.
8. `logs/atlas.log` has no tracebacks.

Keep `/healthz/` and `/readyz/` on an uptime monitor.

---

## 10. Update workflow

For every later change:

1. Merge to `main` locally and push (normal push; never force-push).
2. cPanel → Git Version Control → **Update from Remote**.
3. **Deploy HEAD Commit**. Code is copied; the database, `.env` and uploads are
   untouched.
4. SSH → `cd ~/repositories/Atlas_Travel && ./scripts/cpanel_post_deploy.sh --yes`.
5. Run the checks in step 9.

If a release is bad, redeploy the previous commit from Git Version Control
(**Deploy a specific commit**), then restore the database only if the release
changed the schema: `python scripts/sqlite_restore.py backups/<file> --yes`.

---

## 11. Backup and restore

Backup (safe while the site is running):

```bash
cd /home/mahburra/repositories/Atlas_Travel
python scripts/sqlite_backup.py --keep 14
```

Backups are written to `backups/atlas-YYYYMMDDTHHMMSSZ.sqlite3` and are
integrity-checked. Copy them off the account (cPanel → Backup, or `scp`) on a
daily schedule; a backup that lives only on the same disk is not a backup.

Restore:

```bash
python scripts/sqlite_restore.py backups/atlas-20261213T120000Z.sqlite3 --yes
python manage.py migrate --check
touch tmp/restart.txt
```

The restore script checks the backup first and copies the current database
aside before overwriting it.

Also back up `media/` and `private_media/`. They hold customer documents:
encrypt those copies and restrict access.

---

## 12. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| 500 on every page, `ImproperlyConfigured` in the log | A required production variable is missing or unsafe | Read the message; it names the variable |
| `no such table` | Migrations were never applied | Step 7 |
| Static files 404 | `collectstatic` not run, or the symlink is missing | Step 6 |
| `database is locked` under load | Many writers on SQLite | Raise `SQLITE_BUSY_TIMEOUT`; plan the MySQL move |
| Redirect loop between http and https | Proxy header not trusted, or trusted when it is not sent | Toggle `DJANGO_TRUST_PROXY_SSL_HEADER` / `DJANGO_SECURE_SSL_REDIRECT` |
| `CSRF verification failed` | `DJANGO_CSRF_TRUSTED_ORIGINS` lacks the exact https origin | Add the origin, restart |
| Login works, then the session is lost | Secure cookies over plain http | Use https only, or set the cookie flags false temporarily |
| Passenger logs `ModuleNotFoundError: atlas` | Wrong application root or startup file | App root must contain `manage.py` |
| `DisallowedHost` for the real domain | `DJANGO_ALLOWED_HOSTS` names another host | Set it to `atlastravel.mahburrahman.online` |
| `CSRF verification failed` on login | Origin is not in `DJANGO_CSRF_TRUSTED_ORIGINS` | Add `https://atlastravel.mahburrahman.online` |
| Certificate name mismatch | AutoSSL issued for another name | Reissue for `atlastravel.mahburrahman.online` |

Logs: `~/repositories/Atlas_Travel/logs/atlas.log` and cPanel → Metrics → **Errors**.

---

## 13. What this guide does not cover

These need the owner or the host and were not verified here:

- The real cPanel account, its Python version and Passenger version.
- DNS, AutoSSL issuance and the domain's HTTPS setup.
- The real SMTP mailbox.
- Live SSLCommerz credentials and activation. The SSLCommerz sandbox adapter is implemented, but live payments are not activated; see [`docs/SSLCOMMERZ_INTEGRATION.md`](SSLCOMMERZ_INTEGRATION.md).
- WhatsApp Business credentials and approved templates.
- Legal policy text and URLs (terms, privacy, refund policy).
- Off-account backup storage and monitoring.
- The future MySQL move: see `docs/SQLITE_TO_MYSQL_MIGRATION.md`.
