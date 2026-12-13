"""Production settings must fail closed, not fall back to development values."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parent.parent


def _base_env() -> dict[str, str]:
    env = {
        key: value for key, value in os.environ.items()
        if not key.startswith(("DJANGO_", "MYSQL_", "TOTP_", "PII_", "EMAIL_", "ATLAS_"))
    }
    env.update({
        "DJANGO_ENV": "prod",
        "ATLAS_SKIP_DOTENV": "1",
        "DJANGO_SECRET_KEY": "prod-secret-" + "x" * 60,
        "DJANGO_ALLOWED_HOSTS": "atlas.example.com",
        # cPanel deployment: SQLite file outside the document root.
        "DJANGO_DB_ENGINE": "sqlite",
        "DJANGO_DB_PATH": str(Path(tempfile.gettempdir()) / "atlas-prod-check.sqlite3"),
        "DJANGO_CSRF_TRUSTED_ORIGINS": "https://atlas.example.com",
        "DJANGO_SECURE_SSL_REDIRECT": "true",
        "DJANGO_SECURE_HSTS_SECONDS": "31536000",
        "DJANGO_TRUST_PROXY_SSL_HEADER": "true",
        "DJANGO_TRUSTED_PROXIES": "10.0.0.10",
        "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "TOTP_ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "PII_ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "ATLAS_SITE_URL": "https://atlas.example.com",
        # Set explicitly: these two names are not filtered above, so without
        # them the child process inherits whatever the developer's .env holds
        # and a fresh install (whose .env.example is development-safe) fails
        # before reaching the assertion under test.
        "SESSION_COOKIE_SECURE": "true",
        "CSRF_COOKIE_SECURE": "true",
    })
    return env


def _import_settings(env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c",
         "import atlas.settings as s; print(s.DEBUG, s.SESSION_COOKIE_SECURE, s.SECURE_HSTS_SECONDS)"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=60,
    )


def test_complete_production_configuration_imports():
    result = _import_settings(_base_env())
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["False", "True", "31536000"]


@pytest.mark.parametrize("overrides,fragment", [
    ({"DJANGO_SECRET_KEY": ""}, "DJANGO_SECRET_KEY is required"),
    ({"DJANGO_SECRET_KEY": "insecure-dev-key"}, "known development value"),
    ({"DJANGO_SECRET_KEY": "short"}, "at least 50 characters"),
    ({"DJANGO_DEBUG": "true"}, "DJANGO_DEBUG must be false"),
    ({"DJANGO_ALLOWED_HOSTS": ""}, "DJANGO_ALLOWED_HOSTS must be set"),
    ({"DJANGO_ALLOWED_HOSTS": "*"}, "Wildcard"),
    ({"DJANGO_DB_ENGINE": "mysql", "MYSQL_PASSWORD": "atlas_local_dev"}, "MYSQL_PASSWORD"),
    ({"DJANGO_CSRF_TRUSTED_ORIGINS": ""}, "CSRF_TRUSTED_ORIGINS"),
    ({"DJANGO_CSRF_TRUSTED_ORIGINS": "http://atlas.example.com"}, "https://"),
    ({"TOTP_ENCRYPTION_KEY": ""}, "TOTP_ENCRYPTION_KEY"),
    ({"PII_ENCRYPTION_KEY": ""}, "PII_ENCRYPTION_KEY"),
    ({"PII_ENCRYPTION_KEY": "not-a-fernet-key"}, "PII_ENCRYPTION_KEY"),
    ({"PII_ENCRYPTION_KEY": "an-insecure-development-key"}, "known development value"),
    ({"DJANGO_SECURE_HSTS_SECONDS": "0"}, "HSTS_SECONDS must be at least"),
    ({"DJANGO_SECURE_SSL_REDIRECT": "false"}, "HSTS cannot be enabled"),
    ({"EMAIL_BACKEND": "django.core.mail.backends.console.EmailBackend"}, "real EMAIL_BACKEND"),
    ({"SESSION_COOKIE_SECURE": "false"}, "SESSION_COOKIE_SECURE"),
    ({"DJANGO_TRUST_PROXY_SSL_HEADER": ""}, "DJANGO_TRUST_PROXY_SSL_HEADER"),
    ({"ATLAS_SITE_URL": ""}, "ATLAS_SITE_URL must be the canonical"),
    ({"ATLAS_SITE_URL": "http://atlas.example.com"}, "ATLAS_SITE_URL must be the canonical"),
    ({"ATLAS_SITE_URL": "https://localhost:8443"}, "must not point at localhost"),
])
def test_unsafe_production_configuration_fails(overrides, fragment):
    env = _base_env()
    env.update(overrides)
    result = _import_settings(env)
    assert result.returncode != 0
    assert fragment in result.stderr


def test_unknown_environment_is_rejected():
    env = _base_env()
    env["DJANGO_ENV"] = "staging"
    result = _import_settings(env)
    assert result.returncode != 0
    assert "DJANGO_ENV must be one of" in result.stderr


# ---------------------------------------------------------------------------
# Database engine selection (cPanel: SQLite, future: MySQL)
# ---------------------------------------------------------------------------
def test_sqlite_is_the_default_engine():
    env = _base_env()
    env.pop("DJANGO_DB_ENGINE", None)
    env["DJANGO_ENV"] = "dev"
    result = subprocess.run(
        [sys.executable, "-c",
         "import atlas.settings as s; print(s.DATABASES['default']['ENGINE'])"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "django.db.backends.sqlite3"


@pytest.mark.parametrize("overrides,fragment", [
    ({"DJANGO_DB_PATH": ""}, "DJANGO_DB_PATH must be set"),
    ({"DJANGO_DB_PATH": "/home/atlas/public_html/db.sqlite3"},
     "publicly served directory"),
    ({"DJANGO_DB_PATH": "/home/atlas/public/db.sqlite3"},
     "publicly served directory"),
    ({"DJANGO_DB_PATH": str(Path(ROOT) / "static" / "db.sqlite3")},
     "publicly served directory"),
    ({"DJANGO_DB_PATH": "/nonexistent-directory-atlas/db.sqlite3"},
     "existing directory"),
])
def test_unsafe_sqlite_configuration_fails(overrides, fragment):
    env = _base_env()
    env.update(overrides)
    result = _import_settings(env)
    assert result.returncode != 0
    assert fragment in result.stderr


def test_unknown_database_engine_is_rejected():
    env = _base_env()
    env["DJANGO_DB_ENGINE"] = "postgres"
    result = _import_settings(env)
    assert result.returncode != 0
    assert "DJANGO_DB_ENGINE must be one of" in result.stderr


def test_mysql_production_configuration_imports():
    env = _base_env()
    env.update({
        "DJANGO_DB_ENGINE": "mysql",
        "MYSQL_PASSWORD": "ProductionDbPass!2026",
        "MYSQL_HOST": "127.0.0.1",
        "MYSQL_DATABASE": "atlas",
        "MYSQL_USER": "atlas",
    })
    result = _import_settings(env)
    assert result.returncode == 0, result.stderr
