# Git and Archive Verification

**Document:** 02/10 of the Master Reconciliation set
**Date:** 2026-12-08

---

## 1. Archive integrity — what the manifest claims vs what exists

The supplied `ATLAS_TRAVEL_MARKETPLACE_FINAL_SHA256SUMS.txt` contains exactly two
lines:

```
b8c7e04bb01dac1458c02069ce9d1bec9634c32e80769e75ee9a12e9a70ddeb5  ATLAS_TRAVEL_MARKETPLACE_FINAL_COMPLETE_2026-12-08.zip
b3f10f69b3ab24fe3692485bfd17d8cea4636f2e44cb20af2ebe603957b972e3  ATLAS_TRAVEL_MARKETPLACE_FINAL_QA_EVIDENCE_2026-12-08.zip
```

Measured in the extracted upload directory:

| Manifest entry | File exists? | Expected SHA-256 | Actual SHA-256 | Verdict |
|---|---|---|---|---|
| `..._COMPLETE_2026-12-08.zip` | **yes** | `b8c7e04b…ddeb5` | `b8c7e04b…ddeb5` | **MATCH** |
| `..._QA_EVIDENCE_2026-12-08.zip` | **no** | `b3f10f69…72e3` | — | **cannot verify (file absent)** |

The archive actually embedded in `ATLAS_TRAVEL.zip` is named
`ATLAS_HERO_FINAL_QA_EVIDENCE_2026-12-08.zip` and hashes to
`a5dc7f14cfcc438092cce494d8d3cecb409b41301c0c6ae3ddd3549d382b164e`.

### 1.1 The discrepancy, stated precisely

Two different things are true at once, and they must not be conflated:

1. **Filename mismatch.** The manifest names a QA archive that is not present.
   The QA archive that *is* present has a different name (`HERO` vs
   `MARKETPLACE_FINAL`).
2. **Digest mismatch.** Even allowing for the rename, the present file's digest
   (`a5dc7f14…`) does **not** equal the manifest's expected digest
   (`b3f10f69…`).

So this is not a pure rename. Renaming
`ATLAS_HERO_FINAL_QA_EVIDENCE_2026-12-08.zip` to the manifest's name would still
fail verification. No rename was performed, no checksum was rewritten, and no
claim is made that the QA archive matches the manifest.

### 1.2 What was done about it

* The source archive verified end-to-end and was used as the authoritative tree.
* The QA evidence archive was **not** used as proof of anything. Its screenshots
  were read as reference material only; every acceptance claim in this delivery
  comes from commands and browser sessions run here (see doc 08).
* A corrected checksum file is published for the **new** delivery archives built
  in this pass (see `DELIVERY_*/SHA256SUMS.txt`). The original manifest is
  preserved unmodified alongside it.

### 1.3 Recommendation to the owner

Regenerate the QA evidence archive from the exact delivery commit and publish a
manifest in which every named file exists and every digest matches. Until then,
the original manifest should not be treated as a valid integrity record for the
QA evidence.

## 2. Git verification

| Item | Result |
|---|---|
| Archive contains `.git/` | **No** |
| Workspace branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| Workspace commits | `f702f06` "Initial cloud project", `6d18651` "Import cloud project files" |
| Documented commit `33ce7a188b0b690e785a024480820734fd1e592e` present | **No** |
| Remote configured | None |
| Secret files in tree | None (`.env` is git-ignored and was created locally for QA only) |

### 2.1 Consequence

The instruction "compare the actual working repository with the uploaded source
archive and stop if they differ" cannot be satisfied in the literal Git sense:
the workspace *is* the archive (extracted), with no prior history to compare
against. What was compared instead was **the archive's own documentation against
the archive's own source code** — which is the reconciliation in doc 04 and doc
05, and which found real, documentable staleness (see doc 05 §2).

## 3. Delivery archive integrity (this pass)

The delivery archives were built from the final working tree after all checks
passed. Their digests are recorded in the delivery `SHA256SUMS.txt` and repeated
in the final report. Previous delivery archives were **not** overwritten: the
originals remain in `upload/` inside this workspace and are untouched.

## 4. Nothing was rewritten

No commit was amended, no branch was reset, no history was rewritten and no
previous archive was deleted. The only Git activity is the import that created
this workspace, plus the commits made for this delivery (if committed).
