# R2.1 — Repository and Commit Verification (final state)

**Date:** 2026-12-08
**Workspace:** `/workspace/chats/ece2a8e4f2c60ec51861a15a`
**Branch:** `freebuff/ece2a8e4f2c60ec51861a15a`
**Rule observed:** read-only inspection. No reset, rebase, amend, revert or history rewrite was performed, and nothing was deployed.

## 1. Git state at verification

| Check | Result |
|---|---|
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| HEAD | `b571e75` — “Rebuild the homepage hero as an animated airport scene and flight-network map” |
| `b571e75` present | yes |
| `db08673` present | yes — “Fix seven site-wide defects and add the agency KYC portal” |
| `56c4db2` present | yes — “Add R2.1 delivery verification reports and browser QA evidence” |
| History | `f702f06` → `6d18651` → `db08673` → `56c4db2` → `b571e75` |
| Working tree before this phase | clean apart from three untracked R2.1 delivery archives |

`git diff --stat b571e75 HEAD` produced no output: HEAD is exactly the hero commit.

## 2. What `b571e75` contains

17 paths changed, +512 / −890:

| File | Change |
|---|---|
| `templates/core/_hero_bg.html` | new 355-line partial holding both layered SVG scenes (airport desktop `0 0 800 720`, airport mobile `0 0 400 280`, world map `0 0 600 420`) |
| `templates/core/home.html` | the 746-line inline hero background replaced by `{% include "core/_hero_bg.html" %}`; the six-control search form is untouched |
| `static/css/atlas.css` | hero scene, animation and responsive rules (−208 lines of the previous hero block, new keyframes) |
| `reports/HERO_ANIMATION/HERO_ANIMATION_IMPLEMENTATION_AND_VERIFICATION.md` | implementation and verification record |
| `qa_artifacts/ui/hero/hero5-*.png` (11 files) | browser evidence at eight widths, airport/map close-ups, reduced motion |
| `qa_artifacts/ui/hero/hero-animation.gif` | 721 KB animation recording |

`b571e75` therefore includes every previously authorised change (`db08673` is its direct parent) plus the hero rebuild. It does **not** touch pricing, booking, payment, notifications, agency KYC, accounts or any URL/API contract.

## 3. Worktree after verification

The only additions are this phase's artefacts, all untracked before the closing commit:

- `qa_artifacts/ui/r2_2/` — 25 browser screenshots for this phase
- `qa_artifacts/r2_2/fixtures/`, `qa_artifacts/r2_2/logs/` — synthetic KYC PDFs and the pytest log
- `reports/R2_1_DELIVERY_VERIFICATION/` — this report set
- `DELIVERY/…_R2_2.zip`, `DELIVERY/ATLAS_QA_EVIDENCE_2026-12-08_R2_2.zip`, `DELIVERY/SHA256SUMS_R2_2.txt`

No tracked file was modified to produce them.

## 4. Delivery archives versus HEAD

| Archive | Built at | Contains `b571e75`? |
|---|---|---|
| `…_R2.zip` (523 files) | R2 milestone | no — it predates the hero rebuild |
| `…_R2_1.zip` | 2026-12-08 14:55 | **no** — `unzip -l` contains no `templates/core/_hero_bg.html`; it was sealed before the hero commit |
| `…_R2_2.zip` | this phase | **yes** — built from `git ls-tree -r HEAD` after the closing commit |

The R2.1 archive pair and `SHA256SUMS_R2_1.txt` were left untouched; they remain the verified record of `db08673`. The new R2.2 pair supersedes them for delivery because it is the first archive set that contains the hero implementation.

## 5. Verdict

Repository state **PASS**: the latest commit is `b571e75`, it is reachable, it contains all authorised work, HEAD equals a clean hero commit, no history was rewritten, and the previously sealed archives were correctly identified as older than the hero work.
