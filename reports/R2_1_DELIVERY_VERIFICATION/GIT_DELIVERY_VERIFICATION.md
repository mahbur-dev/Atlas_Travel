# R2.1 — Git and Delivery Archive Verification

**Date:** 2026-12-08
**Workspace:** `/workspace/chats/ece2a8e4f2c60ec51861a15a`
**Branch:** `freebuff/ece2a8e4f2c60ec51861a15a`
**HEAD:** `db08673af5fd5cf9429eab22f129dff124506a3b` — “Fix seven site-wide defects and add the agency KYC portal”
**Method:** read-only inspection of Git metadata, SHA-256 digests, `unzip -t`, and a file-by-file byte comparison of the extracted archive against `git ls-tree -r HEAD`.

Nothing in this phase modified the R2 delivery. The R2 archives and manifest are unchanged; the new R2.1 archives are separate files.

## 1. Git state

| Check | Result |
|---|---|
| Current branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| HEAD commit | `db08673af5fd5cf9429eab22f129dff124506a3b` |
| Worktree at start of verification | clean (only the untracked local `.env` and regenerated QA artefacts, both excluded from archives) |
| Commit `db08673` present in history | yes |
| History depth | 3 commits: `f702f06` → `6d18651` → `db08673` |

`db08673` is the milestone commit and, because the project was imported into Git as a whole, it carries the complete tree (550 tracked paths, 377 of them under `apps/`, `templates/`, `static/`, `tests/`, `scripts/`, `locale/`). The seven remediation changes and the KYC portal are therefore identified by file, not by a diff against a previous feature commit:

- `apps/accounts/services.py` (SW-04 link origin)
- `apps/notifications/views.py` (SW-05 save confirmation)
- `templates/bookings/pay.html` (SW-07 heading)
- `apps/accounts/views.py` (SW-09 verified-session redirect)
- `apps/packages/models.py` (SW-11 translatable labels; no migration required)
- `templates/core/search.html`, `static/js/atlas.js`, `static/css/atlas.css` (SW-14 autocomplete)
- `apps/agencies/forms.py`, `apps/agencies/views.py`, `apps/agencies/urls.py`, `templates/agencies/kyc.html`, `templates/agencies/dashboard.html` (SW-15)
- `tests/test_sw_remediation.py`, `tests/test_agency_kyc_portal.py`, `scripts/bn_ui.py`, `locale/bn/LC_MESSAGES/django.{po,mo}`, `README.md`

No unrelated source changes were found outside this set plus the audit/report documentation.

## 2. Source archive

**File:** `DELIVERY/ATLAS_TRAVEL_MARKETPLACE_FINAL_COMPLETE_2026-12-08_R2.zip`

| Check | Result |
|---|---|
| SHA-256 recorded in `DELIVERY/SHA256SUMS.txt` | `88847f6d11d2b6e260cd06dc037ee3e541e68045ca31b8692a7336b2ff92cd33` |
| SHA-256 recomputed now | `88847f6d11d2b6e260cd06dc037ee3e541e68045ca31b8692a7336b2ff92cd33` — **match** |
| `unzip -t` | no errors |
| Files in archive | 523 |
| Files byte-compared against `git ls-tree -r HEAD` | 523 |
| Files differing from HEAD | **0** |
| `.env`, `.env.*`, `.venv/`, `.git/`, `__pycache__`, `*.pyc` present | **none** |

**Excluded tracked paths (28).** `git ls-tree HEAD` lists 551 files; the archive contains 523. The 28 omissions are deliberate and are the only tracked paths absent:

- `DELIVERY/` (26 paths): the R2 zip pair, `SHA256SUMS.txt` and the 21-file `qa_evidence/` tree — delivery artefacts, not source.
- `ATLAS_TRAVEL.zip` (1): the original imported source archive.
- `upload/` (3): legacy delivery bundles from earlier phases.

No source file, template, migration, test or locale file is missing from the archive.

## 3. QA evidence archive

**File:** `DELIVERY/ATLAS_QA_EVIDENCE_2026-12-08_R2.zip`

| Check | Result |
|---|---|
| SHA-256 recorded | `bd7a634f1b632576c8e28dc1ab46d8d60924879ce644a8bd6a2f1b4ae80039d7` |
| SHA-256 recomputed | `bd7a634f1b632576c8e28dc1ab46d8d60924879ce644a8bd6a2f1b4ae80039d7` — **match** |
| `unzip -t` | no errors |
| Contents | `pytest-baseline-595.log`, `pytest-final-610.log`, the ten `MASTER_RECONCILIATION/` reports, two autocomplete screenshots and eight `hero3-*` screenshots |

The QA archive belongs to the same milestone: its test logs describe the run whose results are reported for `db08673`, and its reports name the same commit. It does **not** contain the `hero4-*` / `anim2-*` captures; this phase adds those in the new R2.1 archive rather than rewriting the R2 one.

## 4. Limitations

- The source archive was not rebuilt, so its manifest date and contents remain those of the R2 delivery. R2.1 evidence lives in new, separate archives.
- Git history is shallow (three commits), so “actual changed files” cannot be expressed as a diff for the milestone; the archive-versus-HEAD comparison is the authoritative content check.
- The archives record SHA-256 only. No signature was produced.

## 5. Verdict

The R2 source archive is the exact content of `db08673`, contains no secrets, virtualenv or Git metadata, extracts cleanly, matches its recorded digest, and ships no unrelated files. The QA archive matches its digest and is consistent with the same commit. Delivery integrity: **PASS**.
