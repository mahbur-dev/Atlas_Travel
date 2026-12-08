# Project Baseline — Atlas Travel Marketplace

**Document:** 01/10 of the Master Reconciliation set
**Date:** 2026-12-08
**Author:** Freebuff AI (implementation agent)
**Mode:** Read-only inspection first, then authorized implementation

---

## 1. What was actually supplied

| Artefact | Present | Size | SHA-256 |
|---|---|---|---|
| `ATLAS_TRAVEL.zip` (outer upload) | yes | 82,810,243 B | `26895b37b5b70b444c080c4d5fe9f5bfc6d585e029171a68be5da1832b6dc3e0` |
| `ATLAS_TRAVEL_MARKETPLACE_FINAL_COMPLETE_2026-12-08.zip` | yes | 3,428,192 B | `b8c7e04bb01dac1458c02069ce9d1bec9634c32e80769e75ee9a12e9a70ddeb5` |
| `ATLAS_HERO_FINAL_QA_EVIDENCE_2026-12-08.zip` | yes | 79,434,902 B | `a5dc7f14cfcc438092cce494d8d3cecb409b41301c0c6ae3ddd3549d382b164e` |
| `ATLAS_TRAVEL_MARKETPLACE_FINAL_QA_EVIDENCE_2026-12-08.zip` (named in the manifest) | **absent** | — | — |

The source archive was extracted into the working tree. That extraction is the
authoritative project; nothing was rebuilt, renamed or re-architected.

## 2. Environment actually used for every claim in this set

| Component | Version / value | How established |
|---|---|---|
| OS | Ubuntu 24.04.5 LTS | `/etc/os-release` |
| Python | 3.12.3 | `python3 --version`, project venv |
| Django | 5.2.19 | installed from `requirements.txt` |
| Database | MySQL **8.0.46** (InnoDB, utf8mb4) | server started from packaged binaries in the user prefix; `SELECT VERSION()` |
| Cache/queue broker | Redis 7.0.15 | `redis-cli ping` → `PONG` |
| Test DB | `atlas_test` | pytest-django, real MySQL schema |
| Node/browser | Cloud browser (Playwright-backed) | used for the journeys in doc 08 |

No system package manager rights were available (no `sudo`), so MySQL and Redis
were installed from distribution packages extracted into a user-owned prefix and
run as the workspace user. This is an environment workaround, not a project
change; `requirements.txt` and `atlas/settings.py` are untouched by it.

## 3. Repository state

| Item | Actual |
|---|---|
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| HEAD | `6d18651f3aa6e13f5f83217ee71712afeec77808` — "Import cloud project files" |
| Previous commit | `f702f06fa46a6463bdd2d1c06e35016c9766e25e` — "Initial cloud project" |
| Remote | none configured in this workspace |
| Commits before import | none — the archive contains **no `.git` directory** |
| Untracked at start | the entire project (all files were new to this workspace) |

### 3.1 The documented commit cannot be verified here

The prompt and several project reports reference commit
`33ce7a188b0b690e785a024480820734fd1e592e`. That commit **does not exist in this
workspace**: the uploaded source archive has no Git metadata, so the workspace
history is only the two import commits above. The relationship between the
documented commit and this tree therefore **cannot be established from Git
history** and is reported as unverified rather than assumed.

What can be said from source inspection: the tree contains the work those reports
describe — the PRE-2A-01 `ON_REQUEST` guard and its regression tests, the hero v4
animation stages, the 2026-12-08 SW-13a price-coverage protection, and the
`fc767a6` site-wide fixes (SW-12, SW-06, SW-10, SW-03). The source is consistent
with the *newest* reports, not with the older ones that still list PRE-2A-01 as
unresolved.

## 4. Scale of the project

| Measure | Value |
|---|---|
| Python modules under `apps/` + `atlas/` | 251 |
| Django apps | 17 (`accounts, agencies, bookings, cms, core, destinations, experiences, finance, hotels, inventory, notifications, packages, payments, pricing, quotes, reviews, transport`) |
| Templates | 37 |
| Migration modules | 53 |
| Test files | 47 at baseline (49 after this pass) |
| Static assets | 10 files (Bootstrap/HTMX/Alpine vendor + `atlas.css`, `atlas.js`, admin CSS) |
| Locale | `locale/bn/LC_MESSAGES/django.po` + compiled `.mo` |
| Documentation | 90 Markdown files, 26,968 lines |

## 5. Checks run on the untouched source (baseline)

| Command | Result |
|---|---|
| `DJANGO_ENV=test python manage.py check` | **System check identified no issues (0 silenced).** |
| `DJANGO_ENV=test python manage.py makemigrations --check --dry-run` | **No changes detected** |
| `DJANGO_ENV=test pytest -q` | **595 passed, 3 skipped** in 280.28 s |
| `python scripts/verify_docs.py` | 90 files, 0 problems |
| `python scripts/extract_i18n.py --check --strict` | 587 strings, 587 translated |

The three skips are the project's own pre-existing skips; none was added or
removed by this pass.

## 6. Baseline verdict

The uploaded source is a working Django 5.2 / MySQL 8 application with a green
test suite, clean checks, no migration drift and full Bengali coverage of its
catalogue. It is **not** an empty scaffold and was not treated as one. All work in
this pass is additive and targeted; no module was rebuilt or replaced.
