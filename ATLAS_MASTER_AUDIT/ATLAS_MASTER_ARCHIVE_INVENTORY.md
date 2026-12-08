# ATLAS MASTER PROJECT — ARCHIVE INVENTORY

**Audit date:** 2026-12-06
**Project:** Atlas Travel Marketplace (Django 5.2 LTS / MySQL 8.0 modular monolith)
**Workspace branch:** `freebuff/896e1c0ba7768433881cbbf3`
**Baseline commit (HEAD):** `3f4561eb04a318375cd1544da888d268874a159f`
**Scope:** Audit and reconstruction planning only. No implementation, no source changes.

---

## 1. Summary

| Category | Count |
|---|---|
| Total ZIP archives inspected | 17 |
| Source archives | 5 |
| QA evidence archives | 6 |
| Planning / documentation archives | 6 |
| All archives integrity (`unzip -t`) | 17 / 17 OK |

Source archives: `atlas-phase05-final-source.zip`, `atlas-phase05-final-audit-source.zip`, `atlas-phase05-wp055-source.zip`, `atlas-phase05-wp056-source.zip`, `atlas-wp061-source.zip`.

QA evidence archives: `atlas-phase05-final-qa-evidence.zip`, `atlas-phase05-final-audit-qa-evidence.zip`, `atlas-phase05-wp055-qa-evidence.zip`, `atlas-phase05-wp056-qa-evidence.zip`, `atlas-wp061-qa-evidence.zip`, plus `atlas-phase05-wp056-source.zip` (bundles prior QA zips — see §3).

Planning archives: `atlas-phase06-planning-baseline.zip`, `atlas-phase06-business-model-reconciliation.zip`, `atlas-phase06-planning-owner-approval.zip`, `atlas-wp062a-technical-specification.zip`, `atlas-wp062a-remediation-plan.zip`, `atlas-wp062a-final-decision-register.zip`, `atlas-wp062a-final-compliance-correction.zip`.

---

## 2. Archive inventory table

| # | Filename | SHA256 | Files | Classification | Phase/WP | Commit/branch evidence | Complete project? |
|---|---|---|---|---|---|---|---|
| 1 | `atlas-phase05-final-source.zip` | `f3d8cfd4b0587054709b7ef88a5f4f69400ad3956fa04729ce7911ef4d4e5c19` | 877 | Source (trimmed) | Phase 05 final (WP05.1–05.8) | HEAD `3f4561e` (worktree, 38 deltas vs HEAD) | Partial (trimmed QA artifacts) |
| 2 | `atlas-phase05-final-audit-source.zip` | `cae4e2214c6460587ce976c89b82768b992daaf8cf732e669d5c4928b589e590` | 730 | Source (trimmed) | Phase 05 final audit | HEAD `3f4561e` (worktree, 79 deltas) | Partial (trimmed) |
| 3 | `atlas-phase05-wp055-source.zip` | `f470712baccfa8a1d1f7d148b893d73414ddf007aedf6df83d47dfdf06ee31f9` | 394 | Source | WP-05.5 (voucher/document delivery) | Standalone (no .git); Phase 05 mid | Partial |
| 4 | `atlas-phase05-wp056-source.zip` | `751bd5a7d294ca26d95038d700191bd20b01205d24cbbe997dc1c95037baf27a` | 876 | Source + bundled zips | WP-05.6 (notifications) | HEAD `3f4561e` (48 deltas) | Partial (bundles prior zips) |
| 5 | `atlas-wp061-source.zip` | `a78a6ad6cf9c5b0fa2cd8b9cb028da337d1b239609fb9e600121fa04ea999f68` | 442 | Source | WP06.1 (unified discovery) | HEAD `3f4561e` (22 deltas) | Partial (trimmed) |
| 6 | `atlas-phase05-final-qa-evidence.zip` | `8ccc93a1eb63a6036110d97623748f91288fa632cbc9c5900c43ca890b67409c` | 453 | QA evidence | Phase 05 final | n/a (artifacts) | Partial (evidence only) |
| 7 | `atlas-phase05-final-audit-qa-evidence.zip` | `4ad99dea95563cc6daabf34b10e4451485cb8ed4b6abb82ff226460c66bfb53e` | 17 | QA evidence | Phase 05 final audit | n/a | Partial (evidence only) |
| 8 | `atlas-phase05-wp055-qa-evidence.zip` | `a0eb9cdf6fbce40477e3addc093a15b513bacb933aa8c870dbdebc23978e4280` | 4 | QA evidence | WP-05.5 | n/a | Partial (evidence only) |
| 9 | `atlas-phase05-wp056-qa-evidence.zip` | `76fc12ab6d0e70482800a13bc47e08f578c60e780c4fe7a6931220f17d935d10` | 455 | QA evidence | WP-05.6 | n/a | Partial (evidence only) |
| 10 | `atlas-wp061-qa-evidence.zip` | `41c997b80d110312c43ff589f2698e3ff49ef3885ceba9700e03fc7b401a4606` | 137 | QA evidence | WP06.1 | n/a | Partial (evidence only) |
| 11 | `atlas-phase06-planning-baseline.zip` | `416ba494c25bd41af72c302dcd46639b30877fef7eb7dec948bf774e16a12f46` | 7 | Planning | Phase 06 planning baseline | commit `4cb8c5f` | Partial (docs only) |
| 12 | `atlas-phase06-business-model-reconciliation.zip` | `e42a3dc12de146a407e131fe18cdd4116826101bf85957dbbd99ae8a0a0121a0` | 9 | Planning | Phase 06 reconciliation | commits `03dc264`→`2f86c5c` | Partial (docs only) |
| 13 | `atlas-phase06-planning-owner-approval.zip` | `415c59e7fe041a285c6a38fb7ee034b32db7ac9c389127effdc4bc28d2dcc296` | 15 | Planning | Phase 06 owner approval | commits `03dc264`→`469d8f3` | Partial (docs only) |
| 14 | `atlas-wp062a-technical-specification.zip` | `e983dd35dac557f812b717aae2a51068e7c53b55b398175af033ed8c797444d5` | 7 | Planning | WP06.2a spec | commit `f5022ce` | Partial (docs only) |
| 15 | `atlas-wp062a-remediation-plan.zip` | `c1f75987403d9c98b819ed1d29d99ce720b758ca9c18d45dde906371df78b8dd` | 10 | Planning | WP06.2a remediation | commit `ce3b948` | Partial (docs only) |
| 16 | `atlas-wp062a-final-decision-register.zip` | `aaef19acf5522d1f8749264429f1895bbb7c6327fd77d316c7cf19b2b051d830` | 13 | Planning | WP06.2a final register | commit `29c8ff0` (planning) | Partial (docs only) |
| 17 | `atlas-wp062a-final-compliance-correction.zip` | `52e5a6aa872accd932599dccc236b0dc61914276da35702050a37520805bffb5` | 13 | Planning | WP06.2a compliance correction | commits `ce3b948`+reconciliation | Partial (docs only) |

---

## 3. Duplicate / conflicting paths observed

- `atlas-phase05-wp056-source.zip` bundles `atlas-phase05-final-audit-source.zip` and `atlas-phase05-final-audit-qa-evidence.zip` plus their `.sha256` files inside its tree. This is a nested delivery, not a separate project version. It is recorded as a source archive but its nested zips are the same artifacts listed separately (items 1–2, 6–7). Do not treat the nested copies as independent versions.
- `atlas-phase05-final-source.zip` and `atlas-phase05-final-audit-source.zip` are worktrees of the same HEAD (`3f4561e`) with different trimmed file sets (38 vs 79 deletions). They are not conflicting implementations; they are delivery trims (QA artifacts removed). See `ATLAS_MASTER_SOURCE_VERSION_MAP.md`.
- `atlas-phase05-wp055-source.zip` has no `.git` and is a standalone snapshot from the WP-05.5 era (Phase 05 mid). It is the only archive representing an earlier commit-era state directly.
- WP06.2a planning archives (items 14–17) contain overlapping document sets at different reconciliation stages. The final authority is the current repo's `docs/` (HEAD `3f4561e`) plus `atlas-wp062a-final-compliance-correction.zip`. See `ATLAS_MASTER_WP_COMPLETION_MATRIX.md`.

---

## 4. Archive integrity

All 17 archives pass `unzip -t` (exit 0). SHA256 values computed with `sha256sum` on 2026-12-06 and recorded above. Where a companion `.sha256` file exists, the recorded value matches the computed value (verified during this audit). Companion `.sha256` files exist for items 1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 15, 17; items 5, 10, 13, 14, 16 have no companion checksum file in the workspace (checksums recorded in their MANIFEST.txt where present).

---

## 5. Classification rules applied

- **Source archive**: contains application code (`apps/`, `atlas/`, `manage.py`, `tests/`) and/or docs.
- **QA evidence archive**: contains only `artifacts/`, screenshots, logs, test reports; no application code.
- **Planning archive**: contains only `docs/` and `scripts/verify_docs.py`; no application code, models, migrations, APIs, templates, settings or database records.

No archive is a complete, self-contained, runnable project (all source archives are trimmed of QA artifacts and/or omit `.venv`/MySQL data). The authoritative working source is the current repository working tree at HEAD `3f4561e`.