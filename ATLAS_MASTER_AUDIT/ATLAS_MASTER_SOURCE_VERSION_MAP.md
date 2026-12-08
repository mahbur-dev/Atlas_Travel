# ATLAS MASTER PROJECT — SOURCE VERSION MAP

**Audit date:** 2026-12-06
**Baseline commit (HEAD):** `3f4561eb04a318375cd1544da888d268874a159f`
**Branch:** `freebuff/896e1c0ba7768433881cbbf3`

---

## 1. Commit timeline (from `git log --oneline --all`)

| Commit | Subject | Phase/WP |
|---|---|---|
| `39bc59a` | Initial cloud project | bootstrap |
| `a2107c9` | Import cloud project files | bootstrap |
| `4b657f2` | Ship Phases 01–04 with passing storefront, booking and B2B journeys | Phase 01–04 |
| `8d810f8` | Remediate independent audit findings A–G | audit remediation |
| `95f8fee` | Close round-2 audit gaps in immutability and production security | round-2 |
| `e52973e` | Complete Round 3: Bengali catalogue, SEO, accessibility and QA evidence | round-3 |
| `d5484b8` | Make production-settings tests independent of the developer .env | hardening |
| `3004180` | Freeze archived package versions exactly like published ones | immutability |
| `5bfc24d` | Add the Phase 05 execution plan and record gate G0 as not granted | Phase 05 planning |
| `1b0a37c` | Add the Phase 05 readiness audit and planning set | Phase 05 planning |
| `8ab8a29` | Encrypt identity documents at rest and remove plaintext PII (WP-05.1) | WP-05.1 |
| `41fe3cd` | Implement the booking state machine (WP-05.2) and front-desk stay actions | WP-05.2 |
| `9ce9ef2` | Record WP-05.2 acceptance evidence in the phase documentation | WP-05.2 |
| `9a953fb` | Implement WP-05.3 agency onboarding, KYC and the immutable credit ledger | WP-05.3 |
| `bb94361` | Fix WP-05.3 audit findings | WP-05.3 |
| `eafb72a` | Implement the WP-05.4 commerce API v1 | WP-05.4 |
| `c821bc4` | Fix the WP-05.4 audit findings | WP-05.4 |
| `c166b73` | Document the WP-05.4 audit remediation | WP-05.4 |
| `bbd0dcf` | WP-05.4 final browser audit remediation | WP-05.4 |
| `d791d5b` | Implement WP-05.5 booking voucher and document delivery | WP-05.5 |
| `f516dd7` | Record WP-05.5 implementation commit hash | WP-05.5 |
| `9dd828f` | Add WP-05.5 scope reconciliation and gap audit report | WP-05.5 |
| `d413277` | Implement WP-05.6 notification system | WP-05.6 |
| `26c30e0` | Finalize WP-05.6 QA delivery artifacts | WP-05.6 |
| `4cb8c5f` | Close Phase 05: WP-05.7 audit/query budgets and WP-05.8 documentation reconciliation | Phase 05 close |
| `dc1f61b` | WP06.1: unified discovery and search (destinations, packages, hotels) | WP06.1 |
| `9df6956` | WP06.1: add SHA256 checksums for source and QA evidence zips | WP06.1 |
| `d979d9c` | WP06.1 QA: isolate J7 agency fixtures and clear OpenAPI errors | WP06.1 QA |
| `ab051a2` | WP06.1: record final QA results and checksums | WP06.1 |
| `4ef0e6b` | WP06.1: rebuild source archive without QA artifacts | WP06.1 |
| `03dc264` | WP06.1: trim source archive to source and docs | WP06.1 (accepted HEAD) |
| `2f86c5c` | Phase 06: reconcile planning with package-led business model | Phase 06 planning |
| `2090e2f` | Phase 06: record owner approval of package-led decisions | Phase 06 planning |
| `469d8f3` | Phase 06: preserve WP06.1 acceptance evidence verbatim | Phase 06 planning |
| `f5022ce` | Phase 06: specify WP06.2a package accommodation discovery | WP06.2a spec |
| `ce3b948` | Add WP06.2a pre-implementation remediation planning docs | WP06.2a remediation |
| `9636194` | WP06.2a: final owner decision register reconciliation (docs only) | WP06.2a |
| `9bf4063` | WP06.2a: final archive compliance correction (docs only) | WP06.2a |
| `3f4561e` | WP06.2a: final archive compliance correction (docs only) | HEAD |

---

## 2. Source archive → commit/branch mapping

| Archive | HEAD commit (embedded) | Branch | Standalone? | Notes |
|---|---|---|---|---|
| `atlas-phase05-final-source.zip` | `3f4561e` | `freebuff/896e1c0ba7768433881cbbf3` | No (worktree) | 38 deltas vs HEAD (15 modified, 23 deleted) = trimmed delivery |
| `atlas-phase05-final-audit-source.zip` | `3f4561e` | same | No (worktree) | 79 deltas (24 modified, 55 deleted) = trimmed audit delivery |
| `atlas-phase05-wp055-source.zip` | none (no .git) | n/a | Yes | Standalone snapshot from WP-05.5 era; represents mid-Phase-05 state |
| `atlas-phase05-wp056-source.zip` | `3f4561e` | same | No (worktree) | 48 deltas (15 modified, 33 deleted); bundles prior zips |
| `atlas-wp061-source.zip` | `3f4561e` | same | No (worktree) | 22 deltas (8 modified, 14 deleted) = trimmed WP06.1 delivery |

All worktree-based source archives point at the same HEAD commit (`3f4561e`) and the same branch. They are **delivery trims**, not separate implementations: their `.git` is a file pointing to `/workspace/repo.git/worktrees/896e1c0ba7768433881cbbf3`, and their working-tree deltas consist solely of deletions/modifications consistent with removing QA artifacts and regenerating docs. No conflicting implementation evidence was found.

---

## 3. Source version lineage

1. **Earliest known baseline:** `4b657f2` — "Ship Phases 01–04" (Phases 01–04 implemented).
2. **Phase 05 frozen baseline:** `4cb8c5f` — Phase 05 closed (WP-05.1..05.8 verified). This is the last commit at which Phase 05 was complete and accepted.
3. **WP06.1 implementation:** `dc1f61b` (unified discovery) → `03dc264` (accepted HEAD). WP06.1 is accepted and frozen at `03dc264`.
4. **Phase 06 planning baseline:** `2f86c5c` → `2090e2f` → `469d8f3` (owner approval of package-led decisions A-06-8..A-06-15).
5. **WP06.2a specification:** `f5022ce` (spec) → `ce3b948` (remediation plan) → `9636194` (final decision register) → `9bf4063` → `3f4561e` (final compliance correction). Documentation only throughout.

---

## 4. Conflict assessment

| Potential conflict | Resolution | Evidence |
|---|---|---|
| Multiple source zips with different file counts | Delivery trims of the same HEAD; no divergent code | Worktree `.git` pointers; identical HEAD; deletion-only deltas |
| `atlas-phase05-wp055-source.zip` has no git | Standalone snapshot from WP-05.5 era; not a conflict with later zips | No `.git`; README/docs reflect mid-Phase-05 state |
| WP06.2a planning archives overlap (technical spec, remediation, final register, compliance correction) | Later archives are reconciliations of earlier ones; final authority is current repo `docs/` at HEAD + `atlas-wp062a-final-compliance-correction.zip` | MANIFEST.txt in each; commit references |
| `atlas-phase05-wp056-source.zip` nests prior zips | Nested copies are identical artifacts, not new versions | File listing |

**No conflicting implementation (code) was identified.** All source-level evidence points to a single linear commit history on `freebuff/896e1c0ba7768433881cbbf3`. The only variance is delivery packaging (trimming QA artifacts), which is documented and expected.

---

## 5. Missing / not established

- A complete, runnable, self-contained project archive (with `.venv`, MySQL data, Redis) is **not** available; all source archives are trimmed. Reconstruction of a runnable baseline requires the current working tree + dependency installation + MySQL/Redis setup (documented in `README.md` §3).
- The earliest bootstrap commits (`39bc59a`, `a2107c9`) predate the Phase 01–04 delivery; their content is only available via the current tree's history, not as a separate source archive.
- No separate archive captures the WP-05.1..WP-05.4 intermediate states; only the WP-05.5 snapshot and the Phase 05 final state exist as source archives.

---

## 6. Authoritative baseline recommendation

**Authoritative source baseline: current repository working tree at HEAD `3f4561e`** (branch `freebuff/896e1c0ba7768433881cbbf3`), which contains all accepted implementation through WP06.1 plus all WP06.2a planning documentation. No merge of conflicting code is required. Reconstruction is not blocked at the source level; the remaining blockers are documentation/decision-level (see `ATLAS_MASTER_RECONSTRUCTION_READINESS.md`).