# ATLAS TRAVEL — PHASE 1 REPORT
## Baseline Correction & Design Foundation

**Project:** Atlas — International Travel Package Marketplace
**Document:** `docs/PHASE_1_REPORT.md`
**Date:** 2026-12-14
**Phase:** Phase 1
**Status:** Complete — awaiting owner review. No commit or push made.

---

## 1. Executive summary

Phase 1 keeps the 24+ uncommitted redesign changes, finishes them safely, and lays the
design foundation. No business logic, API contract, model or migration changed. Hero V5
structure preserved. All 759 tests pass (65 skipped) without `DJANGO_ENV`. Two new
specifications were written (customer KYC, design foundation). Owner blockers are recorded,
not resolved.

## 2. Baseline checkpoint (preserved)

- Workspace/repository root: `/workspace/chats/ece2a8e4f2c60ec51861a15a`
- Branch: `freebuff/ece2a8e4f2c60ec51861a15a`
- HEAD: `5887946c7cdcdc8cbdef2f9e296d87e92a6f8f0e`
- Tag: `phase1-baseline` -> same commit
- Uncommitted changes: 28 entries (22 tracked modified + 6 untracked paths = 13 files)
- Checkpoint artifacts:
  - `qa_artifacts/phase1/baseline-tracked.patch` (binary-inclusive, `git diff --binary HEAD`)
  - `qa_artifacts/phase1/baseline-untracked.tar`
  - `qa_artifacts/phase1/baseline-checkpoint-report.md`
- Verification: clean worktree restore reproduced all 28 entries byte-for-byte.
- No commit or push. No reset/stash/clean performed.

## 3. Work completed

### 3.1 Keep and finish the redesign changes
All 22 tracked modifications and 13 untracked files are retained and finished (see §5).
No redesign change was reverted.

### 3.2 Three redesign-related test failures fixed
- Bengali translations: +130 entries in `scripts/bn_ui.py`, regenerated
  `locale/bn/LC_MESSAGES/django.po`/`.mo`; 1085/1085 translated, strict check passes.
- Auth pages wrapped in `<div class="atlas-auth-page">`; body_class block removed from
  `templates/auth/login.html` and `templates/auth/signup.html`.
- Agency KYC "already under review" condition corrected in `templates/agencies/kyc.html`.

### 3.3 Test isolation
- `atlas/settings.py`: `IS_TEST = DJANGO_ENV == "test" or "pytest" in sys.modules`.
- `tests/conftest.py`: autouse `isolated_cache` fixture clears caches per test.
- Production throttling unchanged.

### 3.4 Responsive header
- `static/css/atlas-ui.css` and `templates/base.html`: short brand on phones (<=419.98 px),
  footer brand wraps, account nav one horizontal scroll row on phones, section heads wrap,
  drawer `aria-current`.

### 3.5 About and Contact
- `apps/core/views.py`, `apps/core/forms.py`, `apps/core/urls.py`,
  `templates/core/about.html`, `templates/core/contact.html`: validated form, accessible
  errors/success, EN/BN translations, no invented company facts.

### 3.6 Customer KYC specification (specification only, no implementation)
- `docs/CUSTOMER_KYC_SPEC.md`: reuse agency KYC architecture, secure private storage,
  pending/approved/rejected states, real admin rejection reasons, unauthorized verification
  prevention. Agency KYC preserved.

### 3.7 Design foundation
- `docs/ATLAS_DESIGN_FOUNDATION.md`: two-layer CSS system documented.
- Original `ATLAS_DESIGN_SYSTEM_SPEC.md` retained.

## 4. Tests run

| Command | Result |
|---|---|
| `extract_i18n.py --check` | 1085 strings, 1085 translated, 0 missing |
| `pytest tests/test_bengali.py` | 10 passed |
| `pytest tests/test_agency_kyc_portal.py` | 6 passed |
| `pytest tests/test_site_wide_qa_fixes.py tests/test_security.py` | 26 passed |
| Full suite (no `DJANGO_ENV`) | 759 passed, 65 skipped, 0 failed (233.22 s) |
| `manage.py check` | 0 issues |
| `makemigrations --check --dry-run` | No changes detected |
| `git diff --check` | clean |

No tests were weakened. No security control was weakened.

## 5. Browser verification

Dev server: `0.0.0.0:3000`, preview host
`pv-ece2a8e4f2c6-a37l-b2a35ab0-eb5f-469b-9ec7-eff2590f638e.freebuff.site`.

- Cache disabled (`Network.setCacheDisabled`).
- No horizontal overflow (scrollWidth == innerWidth) on public pages at 320 px viewport;
  off-canvas drawer false positives excluded.
- Short brand shows on phones (320 px): `.atlas-brand-name` display none,
  `.atlas-brand-short` display block (verified via computed style).
- No console errors on captured pages.
- Screenshots saved:
  - `qa_artifacts/phase1/header-home-*.png` (360/390/430/768/1024/1280/1440/1920)
  - `qa_artifacts/phase1/about-360-full.png`
  - `qa_artifacts/phase1/contact-390-full.png`
  - `qa_artifacts/phase1/dashboard-390-full.png`, `dashboard-fixed-390.png`
  - `qa_artifacts/phase1/profile-360-full.png`
  - `qa_artifacts/phase1/header-fixed-home-360/390/430.png`
  - `qa_artifacts/phase1/phase1-verify-about-320.png` (this pass)

## 6. Owner blockers (not resolved in Phase 1)

1. Customer KYC approved identity-document set (B1).
2. Customer KYC staff review UI decision (B2) — shared with agency KYC.
3. Retention period approval (B3) — deletion stays disabled.
4. Customer KYC trigger policy and value threshold (B4).
5. Data-subject export/delete handling for KYC documents (B5).
6. Registered company name, registration number, address, founding year, team size,
   office locations, trade licences, IATA/ATAB membership numbers, insurance details,
   approved brand story, photography and press assets (About page).
7. Legal page content and URLs (no invented policies).
8. Live payment gateway credentials (out of scope this phase).
9. WhatsApp/phone support credentials (support via contact form + verified email only).

## 7. Exit criteria checklist

- [x] Baseline checkpoint verified and preserved.
- [x] Redesign changes retained; no revert.
- [x] Three redesign test failures fixed.
- [x] Test isolation fixed; full suite green without `DJANGO_ENV`.
- [x] Responsive header fixed and verified.
- [x] About and Contact completed with real backend.
- [x] Customer KYC spec + security assessment written.
- [x] Design foundation updated.
- [x] Focused tests run and passing.
- [x] Browser verification performed, screenshots saved.
- [x] No commit or push.
- [x] No final delivery ZIP.
- [x] Hero V5 structure preserved.
- [x] Business rules preserved (package-led marketplace, instant booking, request a
      quote, ON_REQUEST enquiry-only and never payable, admin-controlled
      availability/pricing, package-first My Trips, existing API contracts).

## 8. Next phase (not started)

Phase 1 is complete. Implementation of customer KYC, legal pages and any further
redesign work awaits owner resolution of the blockers in §6.

## 9. Final verification pass (Phase 1 acceptance)

Run date: 2026-12-14. No code changed in this pass; checks only.

### 9.1 Full Django test suite

Command (exact):
```
REDIS_URL= CELERY_BROKER_URL= CELERY_RESULT_BACKEND= DJANGO_ENV=test .venv/bin/python -m pytest -q
```
Working directory: `/workspace/chats/ece2a8e4f2c60ec51861a15a`
Result: **759 passed, 65 skipped, 0 failed** in **224.06 s** (0:03:44).
Exit code: 0. No failing tests; no investigation required.

### 9.2 Re-run checks

| Command | Result | Exit |
|---|---|---|
| `.venv/bin/python manage.py check` | System check identified no issues (0 silenced). | 0 |
| `.venv/bin/python manage.py makemigrations --check --dry-run` | No changes detected | 0 |
| `git diff --check` | (no output) | 0 |
| `.venv/bin/python scripts/extract_i18n.py --check` | 1085 strings, 1085 translated | 0 |
| `.venv/bin/python scripts/extract_i18n.py --check --strict` | 1085 strings, 1085 translated | 0 |

### 9.3 Baseline changes intact

All 22 tracked modified files from the original baseline remain modified and unchanged
in count:
`apps/core/context_processors.py`, `apps/core/urls.py`, `apps/core/views.py`,
`atlas/settings.py`, `locale/bn/LC_MESSAGES/django.mo`, `locale/bn/LC_MESSAGES/django.po`,
`scripts/bn_ui.py`, `static/css/atlas.css`, `static/js/atlas.js`,
`templates/agencies/kyc.html`, `templates/auth/account_settings.html`,
`templates/auth/login.html`, `templates/auth/profile.html`, `templates/auth/signup.html`,
`templates/base.html`, `templates/bookings/my_bookings.html`,
`templates/core/dashboard.html`, `templates/core/home.html`,
`templates/notifications/inbox.html`, `templates/notifications/preferences.html`,
`templates/quotes/my_quotes.html`, `tests/conftest.py`.

All 6 original untracked baseline paths remain present:
`apps/core/forms.py`, `static/css/atlas-ui.css`, `static/img/travel/` (8 files),
`templates/core/about.html`, `templates/core/contact.html`,
`templates/partials/_account_nav.html`.

Plus 3 Phase 1 documents: `docs/ATLAS_DESIGN_FOUNDATION.md`,
`docs/CUSTOMER_KYC_SPEC.md`, `docs/PHASE_1_REPORT.md`.

Checkpoint artifacts present: `qa_artifacts/phase1/baseline-tracked.patch`,
`baseline-untracked.tar`, `baseline-checkpoint-report.md`, tag `phase1-baseline`.

### 9.4 Hero V5 unchanged and active

- Restoration commit `90e8abc` ("Restore the approved Hero V5 airport and world map
  hero") is an ancestor of HEAD.
- `templates/core/home.html` includes `core/_hero_bg.html` (Hero V5 implementation).
- `templates/core/_hero_bg.html` is tracked and unmodified (not in the modified list).
- `static/css/atlas.css` contains the "Hero V5: approved airport + world map (restored)"
  block. `static/css/atlas-ui.css` notes "Hero V5 overlay refinements (structure
  preserved)".
- No change to Hero V5 in Phase 1.

### 9.5 Git status (final)

- Branch: `freebuff/ece2a8e4f2c60ec51861a15a`
- HEAD: `5887946c7cdcdc8cbdef2f9e296d87e92a6f8f0e` (unchanged)
- Tag `phase1-baseline`: `5887946c7cdcdc8cbdef2f9e296d87e92a6f8f0e` (unchanged)
- Tracked modified: 22. Untracked: 16 (6 baseline paths + 3 docs + 8 images collapsed
  into the paths above, counted as files).
- No commit, push, reset, stash, or destructive cleanup performed in Phase 1.
- Stash list: empty. No new commits beyond `5887946`.

### 9.6 Remaining owner blockers

1. Customer KYC approved identity-document set (B1).
2. Customer KYC staff review UI decision (B2).
3. Retention period approval (B3).
4. Customer KYC trigger policy and value threshold (B4).
5. Data-subject export/delete handling for KYC documents (B5).
6. Company facts for the About page (B6).
7. Legal page content and URLs (B7).
8. Live payment gateway credentials (out of scope this phase) (B8).
9. WhatsApp/phone support credentials (B9).

### 9.7 Conclusion

All Phase 1 exit criteria met. Full suite green (759 passed / 65 skipped / 0 failed).
All re-run checks pass. All 22 baseline tracked changes and 6 baseline untracked paths
remain intact. Hero V5 remains unchanged and active. No commit or push made. Customer
KYC not implemented. Phase 1 stops here for owner review.
## 10. Push attempt (owner-authorized)

### 10.1 Local commit (created)
- Commit hash: `3c942006a5997e4de6387ff87533e32ee32fdbe3`
- Message: `Complete Phase 1 design foundation and baseline corrections`
- Files included: 34 (22 tracked modified + 12 new). See §10.3.
- Excluded (kept local): `static/img/travel/*.jpg` (4 unreferenced source originals,
  ~7 MB), `qa_artifacts/` (gitignored), SQLite DBs, secrets, media, runtime artifacts.

### 10.2 Push result
- Remote: `git@github.com:mahbur-dev/Atlas_Travel.git` (SSH).
- Target branch: `freebuff/ece2a8e4f2c60ec51861a15a` (does not yet exist on remote;
  remote currently has only `main` at `90e8abc0de2143aa0abd5c8c6e6bacdf533d14d3`).
- **SSH authentication failed:** `git@github.com: Permission denied (publickey).`
  No SSH key is configured in this environment (`~/.ssh` contains only `known_hosts`).
  `git ls-remote origin` also fails with the same error.
- Per the approved procedure, the push was stopped on SSH failure. No force push,
  reset, rebase, stash, or destructive recovery was attempted.
- A GitHub app is connected as `mahbur-dev` (account `github_rock-heller`) and could
  commit/push without SSH if authorized. Awaiting owner confirmation to proceed via
  that app, or provision of an SSH key / personal access token.

### 10.3 Files included in the commit (34)
Tracked modified (22):
`apps/core/context_processors.py`, `apps/core/urls.py`, `apps/core/views.py`,
`atlas/settings.py`, `locale/bn/LC_MESSAGES/django.mo`, `locale/bn/LC_MESSAGES/django.po`,
`scripts/bn_ui.py`, `static/css/atlas.css`, `static/js/atlas.js`,
`templates/agencies/kyc.html`, `templates/auth/account_settings.html`,
`templates/auth/login.html`, `templates/auth/profile.html`, `templates/auth/signup.html`,
`templates/base.html`, `templates/bookings/my_bookings.html`,
`templates/core/dashboard.html`, `templates/core/home.html`,
`templates/notifications/inbox.html`, `templates/notifications/preferences.html`,
`templates/quotes/my_quotes.html`, `tests/conftest.py`.

New (12):
`apps/core/forms.py`, `docs/ATLAS_DESIGN_FOUNDATION.md`, `docs/CUSTOMER_KYC_SPEC.md`,
`docs/PHASE_1_REPORT.md`, `static/css/atlas-ui.css`,
`static/img/travel/city.webp`, `static/img/travel/coast.webp`,
`static/img/travel/heritage.webp`, `static/img/travel/hills.webp`,
`templates/core/about.html`, `templates/core/contact.html`,
`templates/partials/_account_nav.html`.

### 10.4 Verification (final)
- Full suite: `REDIS_URL= CELERY_BROKER_URL= CELERY_RESULT_BACKEND= DJANGO_ENV=test .venv/bin/python -m pytest -q`
  → 759 passed, 65 skipped, 0 failed, 216.19 s.
- `manage.py check` → 0 issues.
- `makemigrations --check --dry-run` → No changes detected.
- `git diff --check` → clean.
- `scripts/extract_i18n.py --check` (and `--strict`) → 1085 strings, 1085 translated.
- Hero V5: commit `90e8abc` ancestor of HEAD; `home.html` includes `_hero_bg.html`;
  unchanged in Phase 1.

### 10.5 Final local Git status
- Branch: `freebuff/ece2a8e4f2c60ec51861a15a`
- HEAD: `3c942006a5997e4de6387ff87533e32ee32fdbe3`
- Working tree: clean except 4 untracked `.jpg` (excluded).
- Stash list: empty. No destructive operations performed.

### 10.6 Remaining owner blockers
B1–B9 as listed in §6 (customer KYC document set, staff review UI, retention,
trigger policy, data-subject rights, company facts, legal content/URLs, live payment
gateway credentials, WhatsApp/phone support credentials), plus the push-method decision
(SSH key / PAT / GitHub app authorization).
