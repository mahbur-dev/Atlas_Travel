# R2.1 — Regression Test Results

**Date:** 2026-12-08
**Commit under test:** `db08673af5fd5cf9429eab22f129dff124506a3b`
**Environment:** Linux container, Python 3.12 virtualenv `.venv`, MySQL 8.0.46 on 127.0.0.1:3306 (database `atlas_test`), Redis 7.0.15 on 127.0.0.1:6379.
**Note on code state:** no application source, template, migration, locale or test file was modified during R2.1. All results below therefore describe the same tree that the R2 archives contain.

Every command below was executed; the output shown is the real output.

## 1. Django system check

```bash
DJANGO_ENV=test python manage.py check
```

```
System check identified no issues (0 silenced).
```

## 2. Migration drift

```bash
DJANGO_ENV=test python manage.py makemigrations --check --dry-run
```

```
No changes detected
```

Exit status 0. No migration was created or modified in this phase; the R2 claim that SW-11 needed no schema change still holds.

## 3. Full test suite

```bash
DJANGO_ENV=test pytest -q
```

```
610 passed, 3 skipped in 250.10s (0:04:10)
```

The run was executed detached because it exceeds the command timeout; the log is `DELIVERY/qa_evidence_r2_1/logs/pytest-r2_1.log` in the QA archive.

Counts match the R2 delivery exactly (610 passed / 3 skipped), which is expected: no code changed. The three skips are the pre-existing environment-dependent skips, not new exclusions.

## 4. Documentation verification

```bash
python scripts/verify_docs.py
```

```
files      : 90
lines      : 26968
words      : 223538
PROBLEMS   : 0
```

The checker scans its configured document set (the project documentation and the master reconciliation reports) and reports the same 90 files and 0 problems after this phase's reports were added; the new `reports/R2_1_DELIVERY_VERIFICATION/` folder is outside that configured set and therefore does not change the count.

## 5. Bengali catalogue (read-only check)

```bash
python scripts/extract_i18n.py --check --strict
```

```
606 strings, 606 translated
```

Exit status 0 under `--strict`. No `.po`/`.mo` file was regenerated in this phase.

## 6. Browser verification performed in this phase

| Area | Result | Report |
|---|---|---|
| SW-07 payment heading (EN/BN, 1440/390) | PASS | `SW07_BROWSER_QA.md` |
| SW-09 MFA session, refresh, back, logout, unauthorised | PASS | `SW09_BROWSER_QA.md` |
| SW-15 KYC submit/validate/status/review/privacy | PASS with findings NEW-03, NEW-04 | `SW15_KYC_BROWSER_QA.md` |
| Hero layout at 8 widths, boarding/takeoff, map routes, reduced motion | PASS | `HERO_FINAL_EVIDENCE.md` |
| Notification preferences raw codes | Defect confirmed, documented only | `NEW_DEFECT_REGISTER.md` |

Browser checks were run against the development database, not the test database. They do not replace the automated suite and are not counted in the 610 tests.

## 7. Not run in this phase

- No production deployment, no live payment, no outbound email — no credentials or authorisation.
- No load, performance or accessibility audit beyond the hero geometry and reduced-motion checks.
- No mobile touch-target measurement.
- No test was written for NEW-03 or NEW-04 (no fix authorised).

## 8. Verdict

All four required regression commands succeed on the unchanged tree. The R2 implementation remains green: **610 passed, 3 skipped**, checks clean, no migration drift, documentation verification clean, Bengali catalogue complete.
