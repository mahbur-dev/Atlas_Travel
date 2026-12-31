"""Atlas Django settings — one consolidated module for every environment.

Environment selection is done by ``DJANGO_ENV`` (dev | test | prod). Secrets come
from the environment (``.env`` in development); nothing sensitive is committed.

This project deliberately keeps a *single* settings module: environment-specific
behaviour is expressed as small, explicit branches below instead of split
settings packages. That keeps the deployment surface auditable in one place.
"""
from __future__ import annotations

import os
import sys
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
if not os.environ.get("ATLAS_SKIP_DOTENV"):
    load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


DJANGO_ENV = os.environ.get("DJANGO_ENV", "dev").strip().lower()
#: The suite always runs with the test configuration, even when the operator
#: forgets ``DJANGO_ENV=test``. Without this, a development run uses the file
#: cache, and throttle counters survive in ``.cache/`` from one test process to
#: the next: API tests then fail with 429 depending on what ran before them.
IS_TEST = DJANGO_ENV == "test" or "pytest" in sys.modules
IS_DEV = DJANGO_ENV == "dev"
IS_PROD = DJANGO_ENV == "prod"
if DJANGO_ENV not in {"dev", "test", "prod"}:
    raise ImproperlyConfigured("DJANGO_ENV must be one of: dev, test, prod.")

#: Values that must never reach production.
KNOWN_DEV_SECRET_KEYS = {
    "insecure-dev-key", "changeme", "change-me", "secret", "django-insecure",
    "django-insecure-change-me", "atlas-dev-secret",
}
KNOWN_DEV_DB_PASSWORDS = {"atlas_local_dev", "atlas", "password", "changeme", "secret"}

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "insecure-dev-key")
DEBUG = env_bool("DJANGO_DEBUG", IS_DEV)

#: The owner-approved public hostname. It is not a secret: it is the address the
#: site is served from, and cPanel/AutoSSL use the same name. Do not add variant
#: spellings here: a host that is not the real domain fails DNS and TLS.
ATLAS_PUBLIC_DOMAIN = os.environ.get(
    "ATLAS_PUBLIC_DOMAIN", "atlastravel.mahburrahman.online"
).strip().lower()
ATLAS_PUBLIC_ORIGIN = f"https://{ATLAS_PUBLIC_DOMAIN}"

#: Production answers for the approved domain only, so a missing variable can
#: never make Django serve a foreign Host header. Development keeps local names.
ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1,0.0.0.0,[::1]" if not IS_PROD else ATLAS_PUBLIC_DOMAIN,
)
if IS_DEV and env_bool("DJANGO_ALLOW_ALL_HOSTS", False):
    ALLOWED_HOSTS = ["*"]
CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS", "" if not IS_PROD else ATLAS_PUBLIC_ORIGIN
)

#: Canonical public origin used by canonical tags, hreflang, the sitemap,
#: robots.txt, Open Graph metadata and outbound e-mail links. Never derived from
#: the request host, so a proxy or a local test run cannot change it.
ATLAS_SITE_URL = os.environ.get(
    "ATLAS_SITE_URL", "http://localhost:8000" if not IS_PROD else ATLAS_PUBLIC_ORIGIN
).rstrip("/")

# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
DJANGO_APPS = [
    "jazzmin",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "drf_spectacular",
]

LOCAL_APPS = [
    "apps.core",
    "apps.accounts",
    "apps.agencies",
    "apps.destinations",
    "apps.hotels",
    "apps.inventory",
    "apps.transport",
    "apps.experiences",
    "apps.packages",
    "apps.pricing",
    "apps.quotes",
    "apps.bookings",
    "apps.payments",
    "apps.finance",
    "apps.notifications",
    "apps.cms",
    "apps.reviews",
    "apps.community",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.accounts.middleware.MFAEnforcementMiddleware",
    "apps.accounts.middleware.MustChangePasswordMiddleware",
    "apps.accounts.session_policy.SessionPolicyMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.RequestIDMiddleware",
    "apps.core.middleware.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "atlas.urls"
WSGI_APPLICATION = "atlas.wsgi.application"
ASGI_APPLICATION = "atlas.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.i18n",
                "apps.core.context_processors.atlas_context",
            ],
        },
    },
]

# ---------------------------------------------------------------------------
# Database — SQLite now, MySQL 8.0 when the deployment moves
# ---------------------------------------------------------------------------
#: ``sqlite`` is the engine of the cPanel deployment. ``mysql`` is kept for the
#: future move; every application query goes through the ORM, so the engine is a
#: deployment choice and not an application one. Never add a second settings
#: module for this: the switch below is the whole difference.
DB_ENGINE = os.environ.get("DJANGO_DB_ENGINE", "sqlite").strip().lower()

if DB_ENGINE == "sqlite":
    # The database file lives outside the document root. On cPanel the
    # application root is already outside ``public_html``; DJANGO_DB_PATH makes
    # that explicit and lets the operator put the file on persistent storage.
    DB_PATH = Path(
        os.environ.get("DJANGO_DB_PATH", str(BASE_DIR / "db.sqlite3"))
    ).expanduser()
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": DB_PATH,
            "OPTIONS": {
                # Wait for a competing writer instead of failing at once.
                "timeout": int(os.environ.get("SQLITE_BUSY_TIMEOUT", "30")),
                # Take the write lock at BEGIN: fewer "database is locked"
                # upgrades under Passenger's threads.
                "transaction_mode": "IMMEDIATE",
                # WAL survives on the file, so the pragma is cheap to repeat.
                "init_command": (
                    "PRAGMA journal_mode=WAL;"
                    "PRAGMA synchronous=FULL;"
                    "PRAGMA foreign_keys=ON;"
                    "PRAGMA busy_timeout=30000;"
                ),
            },
            "CONN_MAX_AGE": 60,
        }
    }
elif DB_ENGINE == "mysql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.environ.get("MYSQL_DATABASE", "atlas"),
            "USER": os.environ.get("MYSQL_USER", "atlas"),
            "PASSWORD": os.environ.get("MYSQL_PASSWORD", "atlas_local_dev"),
            "HOST": os.environ.get("MYSQL_HOST", "127.0.0.1"),
            "PORT": os.environ.get("MYSQL_PORT", "3306"),
            "OPTIONS": {
                "charset": "utf8mb4",
                "init_command": os.environ.get(
                    "MYSQL_INIT_COMMAND",
                    "SET sql_mode='STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION'",
                ),
                "isolation_level": "read committed",
            },
            "CONN_MAX_AGE": 60,
            "TEST": {
                "NAME": os.environ.get("MYSQL_TEST_DATABASE", "atlas_test"),
                "CHARSET": os.environ.get("MYSQL_CHARSET", "utf8mb4"),
                "COLLATION": os.environ.get(
                    "MYSQL_COLLATION", "utf8mb4_0900_ai_ci"
                ),
            },
        }
    }
else:
    raise ImproperlyConfigured("DJANGO_DB_ENGINE must be one of: sqlite, mysql.")
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"
# One backend only: a second ModelBackend would let a login bypass the throttling
# and lockout enforced by EmailBackend (it authenticates by USERNAME_FIELD=email).
AUTHENTICATION_BACKENDS = ["apps.accounts.backends.EmailBackend"]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:dashboard"
LOGOUT_REDIRECT_URL = "core:home"

# Argon2id is the preferred hasher (SECURITY.md §3). Django upgrades an existing
# PBKDF2/MD5 hash transparently the first time a user signs in successfully.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------------------------------------------------------
# Sessions, cookies and transport security
# ---------------------------------------------------------------------------
SESSION_ENGINE = (
    "django.contrib.sessions.backends.db" if IS_TEST
    else "django.contrib.sessions.backends.cached_db"
)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
# Global fallback; per-role idle expiry is applied at login by
# apps.accounts.session_policy (staff 8 h, customers 30 days).
SESSION_COOKIE_AGE = int(os.environ.get("SESSION_COOKIE_AGE", 60 * 60 * 12))
SESSION_EXPIRE_AT_BROWSER_CLOSE = env_bool("SESSION_EXPIRE_AT_BROWSER_CLOSE", False)
SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", not DEBUG)
CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", not DEBUG)
CSRF_COOKIE_HTTPONLY = False  # HTMX reads the token from the DOM
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
# Nothing in the storefront, the portal or the admin is framed. Production
# refuses all framing (clickjacking, security.W019); development keeps
# SAMEORIGIN so local tooling can embed pages.
X_FRAME_OPTIONS = "DENY" if IS_PROD else "SAMEORIGIN"

# TLS is normally terminated by the proxy. Only trust its forwarding header when
# the deployment explicitly says the proxy is trusted (SECURITY.md §3).
# cPanel terminates TLS in LiteSpeed/Passenger and forwards the original host
# and scheme. Trust them only when the deployment opts in.
if env_bool("DJANGO_TRUST_PROXY_SSL_HEADER", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_X_FORWARDED_HOST = True
# Production is HTTPS only by default: one domain, one scheme, no open redirect.
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", IS_PROD)
# HSTS is never switched on implicitly: production must opt in explicitly after
# HTTPS is known to work (see _validate_production).
SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", 0))
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("DJANGO_SECURE_HSTS_PRELOAD", False)

# Password-reset links are single-use and time-limited (Django default 3 days is
# too long for Atlas). 30 minutes matches SECURITY.md §3.
PASSWORD_RESET_TIMEOUT = int(os.environ.get("PASSWORD_RESET_TIMEOUT", 60 * 30))

# ---------------------------------------------------------------------------
# Internationalization — English + Bengali
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("bn", "বাংলা")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static and media
# ---------------------------------------------------------------------------
# Both prefixes start with a slash: a relative "static/" resolves against the
# current path, so /en/packages/x/ would look for /en/packages/x/static/...
# cPanel serves these two paths from symlinks in public_html (step 6 of
# docs/CPANEL_DEPLOYMENT.md). Private media is never served by URL.
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(
    os.environ.get("DJANGO_MEDIA_ROOT", str(BASE_DIR / "media"))
).expanduser()
# Private KYC/proof documents live outside the web root and are never served
# by the web server; access goes through signed, short-lived links only.
PRIVATE_MEDIA_ROOT = Path(
    os.environ.get("DJANGO_PRIVATE_MEDIA_ROOT", str(BASE_DIR / "private_media"))
).expanduser()

# Uploaded files: images and PDFs only, size-capped.
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
ATLAS_MAX_IMAGE_BYTES = 4 * 1024 * 1024
ATLAS_ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
ATLAS_ALLOWED_DOCUMENT_TYPES = {"application/pdf"}
ATLAS_MAX_DOCUMENT_BYTES = int(os.environ.get("ATLAS_MAX_DOCUMENT_BYTES", 8 * 1024 * 1024))

# ---------------------------------------------------------------------------
# Cache, Redis and Celery
# ---------------------------------------------------------------------------
REDIS_URL = os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0")
#: A shared cPanel account usually has no Redis service. With no REDIS_URL the
#: cache falls back to a file cache in the application directory (never the
#: document root) and Celery runs its tasks inline instead of queueing them.
#: Both choices are explicit and documented in docs/CPANEL_DEPLOYMENT.md.
if IS_TEST:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
elif REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
            "KEY_PREFIX": "atlas",
            "TIMEOUT": 300,
        }
    }
else:
    CACHE_DIR = Path(
        os.environ.get("ATLAS_CACHE_DIR", str(BASE_DIR / ".cache"))
    ).expanduser()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
            "LOCATION": str(CACHE_DIR),
            "KEY_PREFIX": "atlas",
            "TIMEOUT": 300,
        }
    }

CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://127.0.0.1:6379/1")
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://127.0.0.1:6379/2")
CELERY_TASK_ALWAYS_EAGER = env_bool(
    "CELERY_TASK_ALWAYS_EAGER", IS_TEST or not REDIS_URL
)
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 300
CELERY_BEAT_SCHEDULE = {
    "inventory.expire_holds": {
        "task": "apps.inventory.tasks.expire_holds",
        "schedule": 60.0,
    },
    "inventory.expire_allotments": {
        "task": "apps.inventory.tasks.expire_allotments",
        "schedule": 3600.0,
    },
    "bookings.expire_unpaid": {
        "task": "apps.bookings.tasks.expire_unpaid_bookings",
        "schedule": 300.0,
    },
    "notifications.dispatch_outbox": {
        "task": "apps.notifications.tasks.dispatch_outbox",
        "schedule": 60.0,
    },
}

# ---------------------------------------------------------------------------
# DRF
# ---------------------------------------------------------------------------
#: The documented contract rates (§5). They live outside ``REST_FRAMEWORK`` so a
#: regression test can parse every one of them (an unparseable rate crashed
#: requests outside tests, which is why only the raised test ceiling hid it).
CONTRACT_THROTTLE_RATES = {
    "auth": "5/15min", "register": "3/hour", "booking": "10/hour",
    "payment": "10/hour", "quote": "5/day", "search": "30/min",
    "webhook": "120/min",
}
CONTRACT_THROTTLE_RATES_TEST = {
    "auth": "1000/min", "register": "1000/hour", "booking": "1000/hour",
    "payment": "1000/hour", "quote": "1000/day", "search": "1000/min",
    "webhook": "1000/min",
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.core.authentication.AtlasTokenAuthentication",
        "apps.core.authentication.SameOriginSessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "apps.core.exceptions.atlas_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": [
        # Accepts the contract's explicit windows ("5/15min"); DRF's own
        # ScopedRateThrottle only parses a single-letter period and raised
        # KeyError on every scoped request outside the test settings.
        "apps.core.throttling.WindowedScopedRateThrottle",
    ],
    # Contract rates (§5). Tests raise the ceiling so ordinary API tests do not
    # trip a throttle; the rate-limit test overrides them explicitly.
    "DEFAULT_THROTTLE_RATES": CONTRACT_THROTTLE_RATES_TEST if IS_TEST
    else CONTRACT_THROTTLE_RATES,
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

# ---------------------------------------------------------------------------
# OpenAPI 3.1 (drf-spectacular 0.28.0 — Django 5.2 / DRF 3.15 compatible)
# ---------------------------------------------------------------------------
SPECTACULAR_SETTINGS = {
    "TITLE": "Atlas Travel Marketplace — Commerce API",
    "DESCRIPTION": (
        "Versioned commerce API for destinations, packages, hotels, quotes, "
        "bookings, payments, refunds and the agency (B2B) portal.\n\n"
        "Authentication: `Authorization: Bearer <access_token>` from "
        "`POST /api/v1/auth/login/`, or a same-origin Django session.\n\n"
        "Money is always a decimal string with a sibling `currency`.\n\n"
        "Every money-creating POST requires an `Idempotency-Key` header."
    ),
    "VERSION": "1.0.0",
    #: drf-spectacular 0.28 supports OpenAPI 3.1 alongside its 3.0.3 default.
    "OAS_VERSION": "3.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SORT_OPERATIONS": False,
    "SCHEMA_PATH_PREFIX": r"^/api/v1",
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
    "SERVE_AUTHENTICATION": [],
    "SWAGGER_UI_SETTINGS": {"deepLinking": True, "persistAuthorization": True},
    "TAGS": [
        {"name": "auth", "description": "Registration, token and account security"},
        {"name": "catalogue", "description": "Destinations, packages and hotels"},
        {"name": "pricing", "description": "Server-authoritative price quotes"},
        {"name": "bookings", "description": "Booking creation, status and cancellation"},
        {"name": "payments", "description": "Payment initiation, status and webhooks"},
        {"name": "refunds", "description": "Refund requests and status"},
        {"name": "quotes", "description": "Quote requests and offers"},
        {"name": "partner", "description": "Agency (B2B) commerce"},
    ],
}

# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------
if IS_TEST:
    EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
else:
    EMAIL_BACKEND = os.environ.get(
        "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
    )
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "Atlas <no-reply@atlas.local>")
# SMTP connection details. Required for the SMTP backend in production; the
# console backend used in development ignores them.
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "25"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", False)
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", False)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {name} {request_id} {message}",
            "style": "{",
        },
        "simple": {"format": "{levelname} {asctime} {name} {message}", "style": "{"},
    },
    "filters": {
        "request_id": {"()": "apps.core.logging.RequestIDFilter"},
        "pii": {"()": "apps.core.logging.PIIFilter"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose" if DEBUG else "simple",
            "filters": ["pii", "request_id"],
        },
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "atlas.log"),
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 3,
            "formatter": "simple",
            "filters": ["pii", "request_id"],
        },
    },
    "root": {"handlers": ["console", "file"], "level": "INFO"},
    "loggers": {
        "django.db.backends": {"level": "WARNING", "handlers": ["console"], "propagate": False},
        "atlas": {"level": "DEBUG" if DEBUG else "INFO", "handlers": ["console", "file"],
                  "propagate": False},
    },
}

# ---------------------------------------------------------------------------
# Atlas business configuration defaults
# Every value here is overridable at runtime through core.SiteSetting, which the
# admin edits; these are only the initial values (Rev 1.2 §15).
# ---------------------------------------------------------------------------
ATLAS = {
    "BRAND": os.environ.get("ATLAS_BRAND", "Atlas Travel Marketplace"),
    "SUPPORT_EMAIL": os.environ.get("ATLAS_SUPPORT_EMAIL", "support@atlas.local"),
    "DEFAULT_CURRENCY": os.environ.get("DEFAULT_CURRENCY", "BDT"),
    "FX_SOURCE_DEFAULT": "MANUAL",
    "CHECKOUT_HOLD_MINUTES": int(os.environ.get("CHECKOUT_HOLD_MINUTES", "20")),
    "PAYMENT_WINDOW_HOURS": int(os.environ.get("PAYMENT_WINDOW_HOURS", "24")),
    "PAYMENT_HOLD_EXTENSION_MINUTES": 30,
    "PAYMENT_HOLD_MAX_EXTENSIONS": 2,
    "HOLD_EXPIRY_SWEEP_SECONDS": 60,
    "MARGIN_WARN_PCT": Decimal("8.00"),
    "MARGIN_BLOCK_PCT": Decimal("0.00"),
    "ALLOTMENT_RELEASE_DAYS": 21,
    "CHILD_AGE_MAX": 11,
    "INFANT_AGE_MAX": 1,
    "FISCAL_YEAR_START_MONTH": 7,
    #: Guest checkout is deferred: booking views require an authenticated,
    #: email-verified customer. The previous "allowed" claim was never implemented
    #: (audit round 2, finding 5); see BUSINESS_RULES.md BR-BKG-13.
    "ALLOW_GUEST_CHECKOUT": False,
    "PAYMENT_GATEWAY": os.environ.get("PAYMENT_GATEWAY", "sandbox"),
    "PACKAGE_CANCEL_TIERS": [
        {"days_before": 30, "penalty_pct": "10.00"},
        {"days_before": 15, "penalty_pct": "30.00"},
        {"days_before": 7, "penalty_pct": "50.00"},
        {"days_before": 0, "penalty_pct": "100.00"},
    ],
    "HOTEL_CANCEL_POLICY_DEFAULT": [
        {"days_before": 7, "penalty_pct": "0.00"},
        {"days_before": 3, "penalty_pct": "50.00"},
        {"days_before": 0, "penalty_pct": "100.00"},
    ],
    "HOTEL_TAX_ON": "STAY_SUBTOTAL",
    "HOTEL_TAX_PCT": Decimal("5.00"),
    "SERVICE_FEE": Decimal("500.00"),
    "AGENCY_BILLING_MODES": ["RESELLER", "AGENT"],

    # -- security policy (SECURITY.md §3) ---------------------------------
    #: Roles that must present a TOTP second factor. Every staff role plus the
    #: two agency roles with financial authority (OWNER, FINANCE).
    "MFA_ENFORCED": env_bool("MFA_ENFORCED", True),
    "MFA_ISSUER": os.environ.get("MFA_ISSUER", "Atlas Travel Marketplace"),
    "MFA_VERIFY_WINDOW": int(os.environ.get("MFA_VERIFY_WINDOW", "1")),
    "MFA_RECOVERY_CODE_COUNT": 8,
    "EMAIL_VERIFICATION_ENFORCED": env_bool("EMAIL_VERIFICATION_ENFORCED", True),
    "EMAIL_VERIFICATION_TTL_HOURS": int(os.environ.get("EMAIL_VERIFICATION_TTL_HOURS", "48")),
    "LOGIN_MAX_FAILURES": int(os.environ.get("LOGIN_MAX_FAILURES", "5")),
    "LOGIN_LOCKOUT_MINUTES": int(os.environ.get("LOGIN_LOCKOUT_MINUTES", "15")),
    "LOGIN_IP_MAX_FAILURES": int(os.environ.get("LOGIN_IP_MAX_FAILURES", "20")),
    "LOGIN_IP_WINDOW_MINUTES": int(os.environ.get("LOGIN_IP_WINDOW_MINUTES", "15")),
    #: Only honour X-Forwarded-For when the immediate peer is one of these.
    "TRUSTED_PROXIES": env_list("DJANGO_TRUSTED_PROXIES", "127.0.0.1,::1"),

    # -- session policy (SECURITY.md §3) ----------------------------------
    "STAFF_SESSION_IDLE_SECONDS": int(os.environ.get("STAFF_SESSION_IDLE_SECONDS", 8 * 3600)),
    "STAFF_SESSION_ABSOLUTE_SECONDS": int(
        os.environ.get("STAFF_SESSION_ABSOLUTE_SECONDS", 12 * 3600)
    ),
    "CUSTOMER_SESSION_IDLE_SECONDS": int(
        os.environ.get("CUSTOMER_SESSION_IDLE_SECONDS", 30 * 86400)
    ),

    # -- Commerce API (WP-05.4) -------------------------------------------
    "API_ACCESS_TTL_SECONDS": int(os.environ.get("API_ACCESS_TTL_SECONDS", "3600")),
    "API_REFRESH_TTL_DAYS": int(os.environ.get("API_REFRESH_TTL_DAYS", "7")),
    "API_WEBHOOK_TOLERANCE_SECONDS": int(
        os.environ.get("API_WEBHOOK_TOLERANCE_SECONDS", "300")
    ),
    "MAX_HOTEL_NIGHTS": int(os.environ.get("MAX_HOTEL_NIGHTS", "30")),
    # WhatsApp Business Platform (Cloud API). Disabled by default: no provider
    # account or credential exists yet, so the transport runs in dry-run mode
    # once ENABLED is true and no ACCESS_TOKEN is present.
    "WHATSAPP": {
        "ENABLED": env_bool("WHATSAPP_ENABLED", False),
        "API_VERSION": os.environ.get("WHATSAPP_API_VERSION", "v23.0"),
        "PHONE_NUMBER_ID": os.environ.get("WHATSAPP_PHONE_NUMBER_ID", ""),
        "BUSINESS_ACCOUNT_ID": os.environ.get("WHATSAPP_BUSINESS_ACCOUNT_ID", ""),
        "ACCESS_TOKEN": os.environ.get("WHATSAPP_ACCESS_TOKEN", ""),
        "APP_SECRET": os.environ.get("WHATSAPP_APP_SECRET", ""),
        "WEBHOOK_VERIFY_TOKEN": os.environ.get("WHATSAPP_WEBHOOK_VERIFY_TOKEN", ""),
        "SUPPORT_NUMBER": os.environ.get("WHATSAPP_SUPPORT_NUMBER", ""),
        "DEFAULT_COUNTRY_CODE": os.environ.get("WHATSAPP_DEFAULT_COUNTRY_CODE", "880"),
        "AUTH_TEMPLATE": os.environ.get("WHATSAPP_AUTH_TEMPLATE", "atlas_verification_code"),
        "CONSENT_VERSION": os.environ.get("WHATSAPP_CONSENT_VERSION", "2026-12"),
        "OTP_TTL_SECONDS": int(os.environ.get("WHATSAPP_OTP_TTL_SECONDS", "300")),
        "OTP_MAX_ATTEMPTS": int(os.environ.get("WHATSAPP_OTP_MAX_ATTEMPTS", "5")),
        "OTP_RESEND_SECONDS": int(os.environ.get("WHATSAPP_OTP_RESEND_SECONDS", "60")),
        "OTP_MAX_PER_DAY": int(os.environ.get("WHATSAPP_OTP_MAX_PER_DAY", "10")),
    },
    # SSLCommerz hosted checkout. Sandbox is the default; live mode must be
    # enabled explicitly by the deployment after provider approval.
    "SSLCOMMERZ": {
        "MODE": os.environ.get("SSLCOMMERZ_MODE", "sandbox").strip().lower(),
        "STORE_ID": os.environ.get("SSLCOMMERZ_STORE_ID", ""),
        "STORE_PASSWORD": os.environ.get("SSLCOMMERZ_STORE_PASSWORD", ""),
        "TIMEOUT_SECONDS": int(os.environ.get("SSLCOMMERZ_TIMEOUT_SECONDS", "15")),
        "CALLBACK_RATE_LIMIT": os.environ.get(
            "SSLCOMMERZ_CALLBACK_RATE", "120/min"
        ),
        "IPN_RATE_LIMIT": os.environ.get("SSLCOMMERZ_IPN_RATE", "120/min"),
    },
    "SANDBOX_SECRET": os.environ.get("SANDBOX_SECRET", "dev-sandbox-secret"),
    # Legal documents. Empty until the owner supplies approved text and a URL.
    # The templates only render a link when a value is present, so the site
    # never shows a dead or invented policy page.
    "TERMS_URL": os.environ.get("ATLAS_TERMS_URL", ""),
    "PRIVACY_URL": os.environ.get("ATLAS_PRIVACY_URL", ""),
    "REFUND_POLICY_URL": os.environ.get("ATLAS_REFUND_POLICY_URL", ""),
}

# ---------------------------------------------------------------------------
# Production fail-safe validation
# ---------------------------------------------------------------------------
def _validate_production() -> None:
    """Refuse to start with development or incomplete security configuration."""
    raw_secret = os.environ.get("DJANGO_SECRET_KEY", "").strip()
    if not raw_secret:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY is required when DJANGO_ENV=prod.")
    if raw_secret.lower() in KNOWN_DEV_SECRET_KEYS or "insecure" in raw_secret.lower():
        raise ImproperlyConfigured("DJANGO_SECRET_KEY is a known development value.")
    if len(raw_secret) < 50:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be at least 50 characters in production."
        )

    if env_bool("DJANGO_DEBUG", False):
        raise ImproperlyConfigured("DJANGO_DEBUG must be false when DJANGO_ENV=prod.")

    if not ALLOWED_HOSTS:
        raise ImproperlyConfigured(
            f"DJANGO_ALLOWED_HOSTS must list the approved domain {ATLAS_PUBLIC_DOMAIN}."
        )
    if "*" in ALLOWED_HOSTS:
        raise ImproperlyConfigured("Wildcard DJANGO_ALLOWED_HOSTS is not allowed in production.")
    if ATLAS_PUBLIC_DOMAIN not in ALLOWED_HOSTS:
        raise ImproperlyConfigured(
            f"DJANGO_ALLOWED_HOSTS must include the approved domain {ATLAS_PUBLIC_DOMAIN}."
        )

    if DB_ENGINE == "mysql":
        db_password = os.environ.get("MYSQL_PASSWORD", "").strip()
        if not db_password or db_password in KNOWN_DEV_DB_PASSWORDS:
            raise ImproperlyConfigured(
                "MYSQL_PASSWORD must be a non-development value in production."
            )
    else:
        # The SQLite file must be named explicitly and must not sit under a
        # public directory, where the web server would serve it as a download.
        raw_path = os.environ.get("DJANGO_DB_PATH", "").strip()
        if not raw_path:
            raise ImproperlyConfigured(
                "DJANGO_DB_PATH must be set explicitly in production (SQLite engine)."
            )
        resolved = Path(raw_path).expanduser().resolve()
        public_parts = {"public_html", "public", "www", "htdocs", "static", "media"}
        public_roots = [Path(p).resolve() for p in (STATIC_ROOT, MEDIA_ROOT, PRIVATE_MEDIA_ROOT)]
        if any(part in public_parts for part in resolved.parts):
            raise ImproperlyConfigured(
                "DJANGO_DB_PATH must not be under a publicly served directory."
            )
        if any(resolved == root or root in resolved.parents for root in public_roots):
            raise ImproperlyConfigured(
                "DJANGO_DB_PATH must not be inside static or media storage."
            )
        if not resolved.parent.is_dir():
            raise ImproperlyConfigured(
                "DJANGO_DB_PATH must point into an existing directory."
            )

    # Private documents must never overlap public media or static storage, and
    # neither media root may sit under a publicly served directory.
    web_public_parts = {"public_html", "public", "www", "htdocs"}
    media_roots = {
        "DJANGO_MEDIA_ROOT": Path(MEDIA_ROOT).expanduser().resolve(),
        "DJANGO_PRIVATE_MEDIA_ROOT": Path(PRIVATE_MEDIA_ROOT).expanduser().resolve(),
    }
    for name, path in media_roots.items():
        if any(part.lower() in web_public_parts for part in path.parts):
            raise ImproperlyConfigured(
                f"{name} must not be under a publicly served directory."
            )
    private_media = media_roots["DJANGO_PRIVATE_MEDIA_ROOT"]
    protected_roots = [
        media_roots["DJANGO_MEDIA_ROOT"],
        Path(STATIC_ROOT).expanduser().resolve(),
        *(Path(p).expanduser().resolve() for p in STATICFILES_DIRS),
    ]
    if any(private_media == root or root in private_media.parents
           for root in protected_roots):
        raise ImproperlyConfigured(
            "DJANGO_PRIVATE_MEDIA_ROOT must not equal or sit inside "
            "MEDIA_ROOT, STATIC_ROOT or STATICFILES_DIRS."
        )

    if not CSRF_TRUSTED_ORIGINS:
        raise ImproperlyConfigured(
            "DJANGO_CSRF_TRUSTED_ORIGINS must list the production HTTPS origins."
        )
    if any(not origin.startswith("https://") for origin in CSRF_TRUSTED_ORIGINS):
        raise ImproperlyConfigured("Every CSRF trusted origin must use https:// in production.")
    if ATLAS_PUBLIC_ORIGIN not in CSRF_TRUSTED_ORIGINS:
        raise ImproperlyConfigured(
            f"DJANGO_CSRF_TRUSTED_ORIGINS must include {ATLAS_PUBLIC_ORIGIN}."
        )

    for name in (
        "DJANGO_SECURE_HSTS_SECONDS",
        "DJANGO_TRUST_PROXY_SSL_HEADER",
        "EMAIL_BACKEND",
        "TOTP_ENCRYPTION_KEY",
        "PII_ENCRYPTION_KEY",
    ):
        if not os.environ.get(name, "").strip():
            raise ImproperlyConfigured(f"{name} must be set explicitly in production.")

    # Identity-document encryption must use a real, distinct Fernet key; the
    # development key is derived from DJANGO_SECRET_KEY and is refused here.
    import base64 as _base64
    import hashlib as _hashlib

    from cryptography.fernet import Fernet as _Fernet

    pii_key = os.environ.get("PII_ENCRYPTION_KEY", "").strip()
    dev_pii_key = _base64.urlsafe_b64encode(
        _hashlib.sha256(f"atlas-pii-dev:{raw_secret}".encode()).digest()
    ).decode()
    if pii_key == dev_pii_key or "insecure" in pii_key.lower():
        raise ImproperlyConfigured(
            "PII_ENCRYPTION_KEY is a known development value."
        )
    for _name in ("PII_ENCRYPTION_KEY", "PII_ENCRYPTION_KEY_OLD"):
        _value = os.environ.get(_name, "").strip()
        if not _value:
            continue
        try:
            _Fernet(_value.encode())
        except (ValueError, TypeError) as exc:
            raise ImproperlyConfigured(
                f"{_name} must be a url-safe base64-encoded 32-byte Fernet key."
            ) from exc

    # TOTP keys use the same Fernet format; validate them here so a malformed
    # key fails at startup instead of at the first MFA login.
    for _name in ("TOTP_ENCRYPTION_KEY", "TOTP_ENCRYPTION_KEY_OLD"):
        _value = os.environ.get(_name, "").strip()
        if not _value:
            continue
        try:
            _Fernet(_value.encode())
        except (ValueError, TypeError) as exc:
            raise ImproperlyConfigured(
                f"{_name} must be a url-safe base64-encoded 32-byte Fernet key."
            ) from exc

    if not SESSION_COOKIE_SECURE or not CSRF_COOKIE_SECURE:
        raise ImproperlyConfigured(
            "SESSION_COOKIE_SECURE and CSRF_COOKIE_SECURE must be true in production."
        )

    if not ATLAS_SITE_URL.startswith("https://"):
        raise ImproperlyConfigured(
            "ATLAS_SITE_URL must be the canonical https:// origin in production."
        )
    if "localhost" in ATLAS_SITE_URL or "127.0.0.1" in ATLAS_SITE_URL:
        raise ImproperlyConfigured(
            "ATLAS_SITE_URL must not point at localhost in production."
        )
    # One canonical origin and no redirect to another domain: canonical tags,
    # the sitemap, robot rules and e-mail links all use this value.
    if ATLAS_SITE_URL != ATLAS_PUBLIC_ORIGIN:
        raise ImproperlyConfigured(
            f"ATLAS_SITE_URL must equal the canonical origin {ATLAS_PUBLIC_ORIGIN}."
        )

    # Read the effective values, not the environment: HTTPS redirect is on by
    # default in production, and the two settings must agree.
    ssl_redirect = SECURE_SSL_REDIRECT
    hsts = SECURE_HSTS_SECONDS
    if ssl_redirect and hsts < 3600:
        raise ImproperlyConfigured(
            "DJANGO_SECURE_HSTS_SECONDS must be at least 3600 when HTTPS redirect is enabled."
        )
    if not ssl_redirect and hsts:
        raise ImproperlyConfigured(
            "HSTS cannot be enabled without DJANGO_SECURE_SSL_REDIRECT=true."
        )
    if env_bool("DJANGO_TRUST_PROXY_SSL_HEADER", False) and not os.environ.get(
        "DJANGO_TRUSTED_PROXIES", ""
    ).strip():
        raise ImproperlyConfigured(
            "DJANGO_TRUSTED_PROXIES must be set when trusting the proxy SSL header."
        )
    if EMAIL_BACKEND in {
        "django.core.mail.backends.console.EmailBackend",
        "django.core.mail.backends.locmem.EmailBackend",
        "django.core.mail.backends.dummy.EmailBackend",
    }:
        raise ImproperlyConfigured("A real EMAIL_BACKEND is required in production.")

    gateway_code = str(ATLAS.get("PAYMENT_GATEWAY", "sandbox")).strip().lower()
    if gateway_code == "sslcommerz":
        ssl_cfg = ATLAS.get("SSLCOMMERZ", {})
        if str(ssl_cfg.get("MODE", "sandbox")).strip().lower() not in {"sandbox", "live"}:
            raise ImproperlyConfigured("SSLCOMMERZ_MODE must be sandbox or live.")
        if (not str(ssl_cfg.get("STORE_ID", "")).strip()
                or not str(ssl_cfg.get("STORE_PASSWORD", "")).strip()):
            raise ImproperlyConfigured(
                "SSLCOMMERZ_STORE_ID and SSLCOMMERZ_STORE_PASSWORD are required "
                "when PAYMENT_GATEWAY=sslcommerz."
            )


if IS_PROD:
    _validate_production()

# ---------------------------------------------------------------------------
# Jazzmin admin
# ---------------------------------------------------------------------------
JAZZMIN_SETTINGS = {
    "site_title": "Atlas Admin",
    "site_header": "Atlas Travel Marketplace",
    "site_brand": "Atlas",
    "site_logo": None,
    "welcome_sign": "Atlas operations console",
    "copyright": "Atlas Travel Marketplace",
    "search_model": ["accounts.User", "hotels.Hotel", "packages.Package"],
    "user_avatar": None,
    "topmenu_links": [
        {"name": "Dashboard", "url": "admin:index", "permissions": ["auth.view_user"]},
        {"name": "Storefront", "url": "/", "new_window": True},
        {"name": "Health", "url": "/healthz/", "new_window": True},
    ],
    "show_sidebar": True,
    "navigation_expanded": False,
    "hide_apps": [],
    "hide_models": [],
    "order_with_respect_to": [
        "accounts", "agencies", "destinations", "hotels", "inventory",
        "transport", "experiences", "packages", "pricing", "quotes",
        "bookings", "payments", "finance", "notifications", "cms", "reviews", "core",
    ],
    "icons": {
        "accounts": "fas fa-users",
        "accounts.user": "fas fa-user",
        "agencies": "fas fa-handshake",
        "destinations": "fas fa-map-marked-alt",
        "hotels": "fas fa-hotel",
        "hotels.hotel": "fas fa-building",
        "hotels.roomtype": "fas fa-bed",
        "inventory": "fas fa-warehouse",
        "inventory.roominventoryday": "fas fa-calendar-alt",
        "inventory.inventoryhold": "fas fa-hourglass-half",
        "transport": "fas fa-bus",
        "experiences": "fas fa-hiking",
        "packages": "fas fa-suitcase-rolling",
        "pricing": "fas fa-tags",
        "pricing.packagecostsheet": "fas fa-calculator",
        "pricing.pricingsnapshot": "fas fa-receipt",
        "quotes": "fas fa-file-invoice",
        "bookings": "fas fa-clipboard-check",
        "payments": "fas fa-credit-card",
        "finance": "fas fa-file-invoice-dollar",
        "notifications": "fas fa-bell",
        "cms": "fas fa-newspaper",
        "reviews": "fas fa-star",
        "core": "fas fa-cogs",
        "core.sitesetting": "fas fa-sliders-h",
        "core.auditevent": "fas fa-history",
    },
    "default_icon_parents": "fas fa-chevron-circle-right",
    "default_icon_children": "fas fa-circle",
    "related_modal_active": False,
    "custom_css": "css/admin.css",
    "use_google_fonts_cdn": False,
    "show_ui_builder": False,
    "changeform_format": "horizontal_tabs",
    "changeform_format_overrides": {
        "accounts.user": "collapsible",
        "auth.group": "vertical_tabs",
    },
}

JAZZMIN_UI_TWEAKS = {
    "navbar_small_text": False,
    "footer_small_text": True,
    "body_small_text": False,
    "brand_small_text": False,
    "brand_colour": "navbar-dark",
    "accent": "accent-teal",
    "navbar": "navbar-dark",
    "no_navbar_border": True,
    "navbar_fixed": True,
    "layout_boxed": False,
    "footer_fixed": False,
    "sidebar_fixed": True,
    "sidebar": "sidebar-dark-teal",
    "sidebar_nav_small_text": False,
    "sidebar_disable_expand": False,
    "sidebar_nav_child_indent": True,
    "sidebar_nav_compact_style": False,
    "sidebar_nav_legacy_style": False,
    "sidebar_nav_flat_style": False,
    "theme": "default",
    "default_theme_mode": "light",
    "button_classes": {
        "primary": "btn-primary",
        "secondary": "btn-outline-secondary",
        "info": "btn-info",
        "warning": "btn-warning",
        "danger": "btn-danger",
        "success": "btn-success",
    },
}

if IS_DEV:
    INTERNAL_IPS = ["127.0.0.1", "::1"]
