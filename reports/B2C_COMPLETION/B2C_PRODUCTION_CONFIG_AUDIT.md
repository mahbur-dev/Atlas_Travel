# B2C production configuration audit

Date: 2026-12-11
Scope: every warning from `manage.py check --deploy`, the settings that cause
them, and whether each one blocks launch.

## Method

Two runs were compared.

1. Development configuration: `DJANGO_ENV=dev manage.py check --deploy`
   (uses the defaults in `.env`). This is the run that produced the earlier
   "33 warnings" note.
2. Isolated production-like configuration: a throwaway shell script in `/tmp`
   sets every variable `atlas/settings.py::_validate_production` requires, with
   freshly generated secret, TOTP and PII keys, `DJANGO_ENV=prod`, and
   `ATLAS_SKIP_DOTENV=1` so the development `.env` cannot leak in. No value was
   written to the repository.

```
DJANGO_ENV=prod ATLAS_SKIP_DOTENV=1 \
DJANGO_SECRET_KEY=<generated, 80 chars> DJANGO_DEBUG=false \
DJANGO_ALLOWED_HOSTS=www.atlas.example,atlas.example \
DJANGO_CSRF_TRUSTED_ORIGINS=https://www.atlas.example,https://atlas.example \
DJANGO_SECURE_SSL_REDIRECT=true DJANGO_SECURE_HSTS_SECONDS=31536000 \
SESSION_COOKIE_SECURE=true CSRF_COOKIE_SECURE=true \
ATLAS_SITE_URL=https://www.atlas.example MYSQL_PASSWORD=<non-dev> \
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend \
TOTP_ENCRYPTION_KEY=<generated> PII_ENCRYPTION_KEY=<generated> \
.venv/bin/python manage.py check --deploy
```

## Result

| Run | Security warnings | Schema-documentation warnings | Total |
|---|---|---|---|
| Development (`DJANGO_ENV=dev`) | 7 | 25 | 32 |
| Production-like (`DJANGO_ENV=prod`) | **0** | 26 | 26 |

No security setting was weakened to reach this. Every zero above comes from
supplying the value the setting already documents.

## The seven development warnings, one by one

| # | Warning | Setting | Real production blocker? | Disposition |
|---|---|---|---|---|
| 1 | `security.W004` | `SECURE_HSTS_SECONDS` is 0 | Only if HTTPS is live | Not a code defect. `_validate_production` requires an explicit value and refuses HSTS without HTTPS redirect. Owner supplies the value after TLS works. |
| 2 | `security.W008` | `SECURE_SSL_REDIRECT` is false | Only if HTTPS is live | Same: production refuses to start without the explicit `true`. |
| 3 | `security.W009` | `SECRET_KEY` is the development default | Yes, if left unset | Production refuses a missing, short, known or `insecure` key. Owner generates one. |
| 4 | `security.W012` | `SESSION_COOKIE_SECURE` false | Yes, if left unset | Production refuses a non-secure session cookie. |
| 5 | `security.W016` | `CSRF_COOKIE_SECURE` false | Yes, if left unset | Production refuses a non-secure CSRF cookie. |
| 6 | `security.W018` | `DEBUG` is true | Yes, if left on | Production refuses `DJANGO_DEBUG=true`. |
| 7 | `security.W019` | `X_FRAME_OPTIONS` is `SAMEORIGIN` | Yes — this one was real everywhere | **Fixed in code**: `X_FRAME_OPTIONS = "DENY"` when `DJANGO_ENV=prod` (development keeps `SAMEORIGIN` for local tooling). Nothing in the storefront, portal or admin is framed. |

Warnings 1–6 exist only because the development profile is deliberately
relaxed. The isolated production run shows the code path that production
actually takes, and that path produces none of them.

## The 26 production-mode warnings

All 26 are `drf_spectacular.W001`. They affect the generated OpenAPI document
(`/api/schema/`), not request handling, authentication, authorisation,
payments or the customer website. None is a launch blocker.

| Group | Count | What it is | Disposition |
|---|---|---|---|
| Serializer method field without a type hint | 23 | `SerializerMethodField` getters such as `get_agency`, `get_from_price`, `get_hotel` have no return annotation, so the schema defaults the field to `string` | Documentation accuracy only. Fix later with `@extend_schema_field`; no runtime effect. |
| `PaymentStatusEnum` used by more than one field set | 1 | Two serializers expose the same choice set under different component names | Add `ENUM_NAME_OVERRIDES`. Documentation only. |
| `locale` choice-set name collision | 1 | Resolved by drf-spectacular as `Locale2a0Enum` | Add `ENUM_NAME_OVERRIDES`. Documentation only. |
| `status` choice-set name collision | 1 | Resolved by drf-spectacular as `Status48bEnum` | Add `ENUM_NAME_OVERRIDES`. Documentation only. |

These were not silenced. Silencing `drf_spectacular.W001` would also hide a real
schema break later, so the warnings stay visible until the annotations exist.

## Environment values the operator must supply

Nothing below may be committed. All of them are read in `atlas/settings.py`.

| Variable | Why | Example shape (not a real value) |
|---|---|---|
| `DJANGO_ENV=prod` | Selects production validation | `prod` |
| `DJANGO_SECRET_KEY` | Signing, sessions, tokens. Must be ≥50 chars and random | `openssl rand -base64 64` |
| `DJANGO_DEBUG=false` | Never debug in production | `false` |
| `DJANGO_ALLOWED_HOSTS` | Host header allow-list, no wildcard | `www.example.com,example.com` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | HTTPS origins only | `https://www.example.com` |
| `DJANGO_SECURE_SSL_REDIRECT=true` | Force HTTPS | `true` |
| `DJANGO_SECURE_HSTS_SECONDS` | ≥3600, only after HTTPS works | `31536000` |
| `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS`, `DJANGO_SECURE_HSTS_PRELOAD` | HSTS scope | `true` |
| `DJANGO_TRUST_PROXY_SSL_HEADER=true`, `DJANGO_TRUSTED_PROXIES` | Trust the proxy's `X-Forwarded-Proto` only from known peers | `10.0.0.2` |
| `SESSION_COOKIE_SECURE=true`, `CSRF_COOKIE_SECURE=true` | Secure cookies | `true` |
| `ATLAS_SITE_URL` | Canonical origin for canonical tags, hreflang, sitemap, robots | `https://www.example.com` |
| `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD` | Database. Password must not be a known development value | — |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Cache, broker, results | — |
| `EMAIL_BACKEND`, `DEFAULT_FROM_EMAIL` | A real SMTP backend; console and locmem backends are refused | `django.core.mail.backends.smtp.EmailBackend` |
| `TOTP_ENCRYPTION_KEY` | Encrypts MFA secrets | Fernet key |
| `PII_ENCRYPTION_KEY`, `PII_ENCRYPTION_KEY_OLD` | Encrypts passport/identity fields | Fernet key |
| `WHATSAPP_ENABLED`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_WEBHOOK_VERIFY_TOKEN`, `WHATSAPP_AUTH_TEMPLATE` | WhatsApp Cloud API. Leave `WHATSAPP_ENABLED=False` until the number, the templates and the token exist | — |

## Conclusion

- Code readiness for production settings: **PASS**. The production profile
  starts and reports no security warning.
- Remaining warnings: **not blocking**. They are OpenAPI annotations.
- Production hosting readiness: **BLOCKED** on the table above. This audit
  proves the settings contract, not that any server exists.
