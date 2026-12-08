# ATLAS MASTER PROJECT — CONFLICT AND MISSING FILES

**Audit date:** 2026-12-06
**Baseline commit:** `3f4561eb04a318375cd1544da888d268874a159f`

---

## 1. Conflicts identified

| Potential conflict | Finding | Resolution |
|---|---|---|
| Multiple source zips with different file counts | Delivery trims of the same HEAD; no divergent code | Not a conflict; documented trims |
| `atlas-phase05-final-source.zip` vs `atlas-phase05-final-audit-source.zip` | Same HEAD, different trimmed sets (38 vs 79 deltas) | Same implementation; audit trim removes more QA artifacts |
| WP06.2a planning archives (4 versions) | Reconciliation stages; later supersedes earlier | Final authority = current repo `docs/` at HEAD + `atlas-wp062a-final-compliance-correction.zip` |
| OD-03/OD-09/OD-12/OD-13 overlap | Consolidated into OD-03 | OD-09/12/13 retired as aliases |
| OD-10 (prerequisite without owner decision in map vs pending in register) | Reclassified as PRE-2A-05 | No owner decision required |
| Q-2A-05/08/10 ambiguity | Assigned OD-15/16/17 | New authoritative OD IDs |
| PRE-2A-03 dependency on OD-04 | Removed; depends on OD-03 only | Reconciled |

No conflicting implementation (code) was found. All source archives share HEAD `3f4561e`.

## 2. Missing archives / evidence

- No self-contained runnable project archive (no `.venv`, MySQL data, Redis). Reconstruction requires local setup per README §3.
- No intermediate source archives for WP-05.1..WP-05.4 (only WP-05.5 snapshot + Phase 05 final).
- No separate archive for earliest bootstrap commits (`39bc59a`, `a2107c9`).
- `atlas-phase05-wp055-source.zip` has no `.git` (standalone snapshot); origin commit not recorded in archive.
- Companion `.sha256` files missing for: `atlas-wp061-source.zip`, `atlas-wp061-qa-evidence.zip`, `atlas-phase06-planning-owner-approval.zip`, `atlas-wp062a-technical-specification.zip`, `atlas-wp062a-final-decision-register.zip` (checksums available in MANIFEST.txt where present).
- `atlas-phase05-wp056-source.zip` nests prior zips; nested copies are identical artifacts (not new versions) — do not double-count.

## 3. Missing implementation (not conflicts)

See `ATLAS_MASTER_TECHNICAL_GAP_REPORT.md` §3. All listed items are pending/unauthorized, not missing due to loss.

## 4. Missing browser/test evidence

- WP-05.4 browser QA not run (no HTML page).
- Production deployment not verified (none requested).
- Live payment gateway E2E not verified (sandbox only).
- WP06.2a journeys not implemented (not authorized).

## 5. Not fabricated

No missing source, approval or test evidence has been fabricated. All entries above are derived from supplied archives, repo history, and existing docs. Where evidence is absent, it is reported as missing/unknown rather than invented.