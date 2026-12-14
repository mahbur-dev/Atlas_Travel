#!/usr/bin/env bash
# Controlled post-deployment steps for the Atlas cPanel application.
#
# Run this by hand from the application root AFTER cPanel Git Version Control
# has copied the new code (docs/CPANEL_DEPLOYMENT.md, steps 6 to 9):
#
#   cd ~/repositories/Atlas_Travel
#   ./scripts/cpanel_post_deploy.sh --yes
#
# It never deletes the database, media or uploads. It backs up the SQLite
# database first and stops if the backup fails.
set -euo pipefail

APP_ROOT="${ATLAS_APP_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
cd "$APP_ROOT"

confirm="no"
for arg in "$@"; do
  case "$arg" in
    --yes) confirm="yes" ;;
    --help|-h)
      sed -n '2,14p' "$0"
      exit 0
      ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

# --- pick the interpreter ---------------------------------------------------
if [[ -n "${ATLAS_VENV:-}" && -x "${ATLAS_VENV}/bin/python" ]]; then
  PYTHON="${ATLAS_VENV}/bin/python"
elif [[ -x "${APP_ROOT}/.venv/bin/python" ]]; then
  PYTHON="${APP_ROOT}/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON="$(command -v python3)"
else
  echo "FAILED: no Python interpreter found. Set ATLAS_VENV." >&2
  exit 1
fi

echo "Application root: $APP_ROOT"
echo "Interpreter:      $PYTHON"
echo "Django env:       ${DJANGO_ENV:-<from .env>}"

if [[ ! -f .env ]]; then
  echo "FAILED: .env is missing in $APP_ROOT. Create it before deploying." >&2
  exit 1
fi

if [[ "${DJANGO_ENV:-prod}" != "prod" ]]; then
  echo "WARNING: DJANGO_ENV=${DJANGO_ENV}. Production expects DJANGO_ENV=prod in .env."
fi

# --- 1. backup before any schema change ------------------------------------
echo "==> Backing up the SQLite database"
"$PYTHON" scripts/sqlite_backup.py --keep 10

# --- 2. code and configuration sanity -------------------------------------
echo "==> Django deployment checks"
"$PYTHON" manage.py check --deploy

# --- 3. schema -------------------------------------------------------------
if [[ "${DJANGO_DB_ENGINE:-sqlite}" == "mysql" ]]; then
  echo "==> MySQL engine selected: migrations are documented in docs/SQLITE_TO_MYSQL_MIGRATION.md"
fi

if [[ "$confirm" == "yes" ]]; then
  echo "==> Applying migrations"
  "$PYTHON" manage.py migrate --noinput
else
  echo "==> Dry run: migrations NOT applied (re-run with --yes)"
  "$PYTHON" manage.py migrate --plan
fi

# --- 4. static files -------------------------------------------------------
echo "==> Collecting static files"
"$PYTHON" manage.py collectstatic --noinput

# --- 5. permissions for writable storage only ------------------------------
# Source files keep their repository permissions: a blanket chmod would strip
# manage.py's executable bit and show up as a Git change after every deploy.
echo "==> File permissions"
chmod 600 .env 2>/dev/null || true
for dir in media private_media staticfiles logs .cache; do
  [[ -d "$dir" ]] && chmod 755 "$dir"
done
if [[ -f "${DJANGO_DB_PATH:-db.sqlite3}" ]]; then
  chmod 640 "${DJANGO_DB_PATH:-db.sqlite3}" 2>/dev/null || true
fi

# --- 6. restart Passenger -------------------------------------------------
echo "==> Restarting the Passenger application"
mkdir -p tmp
touch tmp/restart.txt

echo
echo "Deployment steps finished."
echo "Now open the site and check /healthz/ and /readyz/ (docs/CPANEL_DEPLOYMENT.md, step 10)."
