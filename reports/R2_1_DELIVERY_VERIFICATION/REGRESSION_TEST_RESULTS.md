# R2.1 — Regression Test Results (final state)

**Date:** 2026-12-08
**Commit under test:** `b571e75`
**Environment:** Linux container, Python 3.12 (`./.venv`), MySQL 8.0 on `127.0.0.1:3306`, Redis 7 on `127.0.0.1:6379`.

No application source, template, migration, locale file or test was modified during this phase. The commands below were executed against the checked-out `b571e75` tree; the output shown is the real output.

## 1. Django system check

```bash
DJANGO_ENV=test .venv/bin/python manage.py check
```

```
System check identified no issues (0 silenced).
```

Exit status 0.

## 2. Migration drift

```bash
DJANGO_ENV=test .venv/bin/python manage.py makemigrations --check --dry-run
```

```
No changes detected
```

Exit status 0. The hero commit added no model or field, so this is expected and confirms no schema drift.

## 3. Full automated test suite

```bash
DJANGO_ENV=test .venv/bin/python -m pytest -q
```

```
610 passed, 3 skipped in 221.73s (0:03:41)
```

Exit status 0. Counts are identical to the `db08673` run (610 passed / 3 skipped); the hero change is presentation-only and adds no tests. The three skips are the pre-existing environment-dependent skips. Log: `qa_artifacts/r2_2/logs/pytest_r2_2.log`.

## 4. Documentation verification

```bash
.venv/bin/python scripts/verify_docs.py
```

```
files      : 90
lines      : 26968
words      : 223538
PROBLEMS   : 0
```

Exit status 0.

## 5. Bengali catalogue

```bash
.venv/bin/python scripts/extract_i18n.py --check --strict
```

```
601 strings, 601 translated
```

Exit status 0 under `--strict`: 100 % coverage. The extractor set is five strings smaller than the 606 reported for `db08673`, consistent with the hero markup rebuild replacing the previous hero block; every string it extracts is still translated. No `.po`/`.mo` file was regenerated or edited in this phase.

## 6. Browser checks in this phase

| Area | Result | Report |
|---|---|---|
| Hero: animation, routes, pins, 4 widths, reduced motion | PASS (exact-reference acceptance open) | `HERO_ANIMATION_VERIFICATION.md` |
| SW-07 payment heading, EN/BN, 1440/390 | PASS | `BROWSER_QA_RESULTS.md` |
| SW-09 MFA verify, invalid code, session persistence, back, signed-out | PASS | `BROWSER_QA_RESULTS.md` |
| SW-15 KYC submit, validation, admin review, approval, privacy | PASS (NEW-03/NEW-04 remain open) | `BROWSER_QA_RESULTS.md` |
| Home search submit (`q/check_in/check_out/adults/children` → `/en/hotels/`) | PASS | `HERO_ANIMATION_VERIFICATION.md` |

Browser checks ran against the development database, not the test database, and are not counted in the 610 tests.

## 7. Not run

- No production deployment, live payment gateway, or outbound email (no credentials/authorisation).
- No load, performance or formal accessibility audit.
- No mobile touch-target measurement.
- No test written for NEW-03 or NEW-04 (no fix authorised).

## 8. Verdict

All four required regression commands pass on `b571e75`: checks clean, no migration drift, **610 passed / 3 skipped**, documentation verification 0 problems, Bengali catalogue 100 % translated. **PASS.**
