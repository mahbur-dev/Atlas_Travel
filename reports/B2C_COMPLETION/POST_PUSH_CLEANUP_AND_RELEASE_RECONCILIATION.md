# Atlas Travel — Post-Push Cleanup & Release Reconciliation

Date: 2026-12-13
Repository: https://github.com/mahbur-dev/Atlas_Travel
Branch: `main`
Base commit at push: `0f0039c56205553f7bc3c0c9f15c299561be01a9`
This cleanup report is committed in a normal child commit of `0f0039c`. No force-push and no history rewrite was used.

## 1. HEAD verification

- Local HEAD and remote `main` were both `0f0039c56205553f7bc3c0c9f15c299561be01a9` before this cleanup.
- Ancestry is linear: `freebuff-base` → phase commits → `c486bdb` (Phase 03D-C) → `0f0039c` (Finalize Atlas B2C release candidate).
- Working tree was clean (0 changes) before cleanup.

## 2. Reconciliation against `ddd489a`

`ddd489a88b0b690e785a024480820734fd1e592e` is absent from this repository.

Evidence:

- `git cat-file -t ddd489a…` → object not found.
- `git log --all --oneline` → no commit with that prefix.
- The target remote was empty before the push (size 0, no branches).
- The local history has always been the linear chain listed above.

Therefore the named commit cannot be an ancestor and cannot be compared for equivalence. The release candidate is the latest verified local state, `c486bdb` plus the completed working-tree changes committed as `0f0039c`.

## 3. Hero V5 status (important finding)

Hero V5 was implemented in commit `b571e75` ("Rebuild the homepage hero as an animated airport scene and flight-network map"). `b571e75` **is** an ancestor of `0f0039c`.

However, Hero V5 is **not active** in the current release candidate:

- `0f0039c` rewrote `templates/core/home.html`: it removed the `atlas-hero-premium` class and the `{% include "core/_hero_bg.html" %}` line, and introduced a new editorial hero (`.atlas-hero`, `.atlas-hero-inner`, `.atlas-hero-cover`, `partials/_plate.html`).
- `0f0039c` removed the `.atlas-hero-premium` and `.atlas-hero-bg` CSS from `static/css/atlas.css`. `grep -c "atlas-hero-bg" static/css/atlas.css` now returns 0.
- `templates/core/_hero_bg.html` still exists in the tree but no template includes it (orphaned).
- The Hero V5 QA evidence still exists: `qa_artifacts/ui/hero/hero5-*.png` and `hero-animation.gif`.

Conclusion: the animated Hero V5 layout was deliberately replaced by the editorial homepage hero in the final B2C commit. The current release does **not** contain the Hero V5 layout. This is reported as a discrepancy, not as equivalence. Owner decision needed: keep the editorial hero (current) or restore Hero V5.

## 4. Repository cleanup

Removed in this commit (17 tracked files):

- Obsolete delivery archives, replaced by the new final source and QA ZIPs:
  - `ATLAS_TRAVEL.zip` (82.8 MB)
  - `upload/ATLAS_HERO_FINAL_QA_EVIDENCE_2026-12-08.zip` (79.4 MB)
  - `upload/ATLAS_TRAVEL_MARKETPLACE_FINAL_COMPLETE_2026-12-08.zip`
  - `DELIVERY/ATLAS_QA_EVIDENCE_2026-12-08_R2.zip`
  - `DELIVERY/ATLAS_TRAVEL_MARKETPLACE_FINAL_COMPLETE_2026-12-08_R2.zip`
- Stale checksum files for those archives:
  - `upload/ATLAS_TRAVEL_MARKETPLACE_FINAL_SHA256SUMS.txt`
  - `DELIVERY/SHA256SUMS.txt`
- Exact-duplicate screenshots under `DELIVERY/qa_evidence/screenshots/` (SHA-256 identical to copies in `qa_artifacts/`):
  - `autocomplete-bn-390.png`, `autocomplete-en-1440.png`
  - `hero3-1024.png`, `hero3-1280.png`, `hero3-1440.png`, `hero3-1920.png`, `hero3-360.png`, `hero3-390.png`, `hero3-430.png`, `hero3-768.png`

Retained on purpose:

- All source, migrations, templates, static assets, tests, configuration examples and documentation.
- `reports/` history, including the release-candidate report.
- `DELIVERY/qa_evidence/MASTER_RECONCILIATION/*.md` (historical reconciliation documents).
- `qa_artifacts/` evidence, including `ui/hero/hero4-*` (pre-change) and `ui/hero/hero5-*` (Hero V5), phase 03B/03C/03D screenshots, R2.1/R2.2 screenshots and QA fixtures.
- `templates/core/_hero_bg.html` (Hero V5 implementation, kept until the owner decides its fate).

No Git history was rewritten. No tracked source was deleted.

## 5. Test results

- Full Django suite (`DJANGO_ENV=test`): **789 passed, 21 skipped** in 356.11 s.
  - 18 skips are `tests/test_browser_b2c.py` because Chromium cannot start after the workspace restore (Playwright browser cache is absent). These are skips, not failures.
  - 3 skips are pre-existing.
- Focused business-rule suite: **174 passed** in 127.53 s
  (`test_on_request_gate`, `test_unpriced_departure`, `test_bookings`, `test_booking_transitions`, `test_payments`, `test_api_payments`, `test_api_bookings`, `test_pricing`, `test_pricing_precedence`, `test_phase03c_itinerary`, `test_production_settings`, `test_security`).
- `manage.py check`: no issues.
- `makemigrations --check --dry-run`: no changes detected.

## 6. Business rules verified

- ON_REQUEST is never instant-bookable. One central guard raises `DepartureOnRequest` before any hold or booking row is created (`apps/bookings/services.py`).
- ON_REQUEST payment is refused for pending bookings (`apps/payments/services.py`, OD-06).
- Package-led booking, pricing precedence, cancellation and payment guards are covered by the passing tests above.
- Payment remains sandbox-only. No live gateway was used and no live payment was verified.

## 7. Security review

- No `.env`, private keys, certificates, database dumps or `.git-credentials` are tracked on `main`.
- `.env.example` contains development placeholders only.
- GitHub secret scanning push protection is enabled on the repository and did not block the push.
- The temporary deploy key used for the push was deleted from the repository after the push.

## 8. Release ZIPs

The final source ZIP and QA evidence ZIP are generated from the cleanup commit (HEAD), not from the pre-cleanup tree.
Their SHA-256 checksums are written to `ATLAS_TRAVEL_SHA256SUMS_<shortsha>.txt` next to the archives and are reported in the delivery message.

## 9. Blockers and limits

- Owner decision required on Hero V5 versus the editorial hero.
- Approved legal text and URLs, Meta WhatsApp credentials/templates, live payment gateway, production hosting/TLS/database/Redis/SMTP/backups, real content and photography remain outstanding (see `B2C_RELEASE_CANDIDATE_REPORT.md`).
- No production deployment, live payment, real email delivery or real WhatsApp delivery was performed or claimed.
- The 18 browser regression tests could not run in this restored workspace; they passed in the earlier full run before the restore.
