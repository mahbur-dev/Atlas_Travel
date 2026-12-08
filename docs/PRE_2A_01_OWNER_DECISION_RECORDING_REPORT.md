# PRE-2A-01 — Owner Decision Recording Report

**Project:** Atlas — International Travel Package Marketplace
**Work item:** PRE-2A-01 — `ON_REQUEST` instant-booking gate (WP06.2a prerequisite)
**Document:** PRE-2A-01-ODRR
**Task type:** Documentation only
**Owner approval date:** 2026-12-07
**Implementation authorization:** NOT GRANTED
**Deployment authorization:** NOT GRANTED

---

## 1. Repository baseline

| Field | Value |
|---|---|
| Repository root | `/workspace/chats/896e1c0ba7768433881cbbf3` |
| Branch | `freebuff/896e1c0ba7768433881cbbf3` |
| Starting HEAD | `3f9dd7dd4371dcb7f137d6d2470d210aa953f3c4` |
| Expected starting HEAD | `3f9dd7dd4371dcb7f137d6d2470d210aa953f3c4` — **matched** |
| Starting working tree | Clean for tracked files. Untracked only: `ATLAS_PRE_2A_04_SHA256SUMS.txt`, `ATLAS_PRE_2A_05_SHA256SUMS.txt`, `ATLAS_TRAVEL_MASTER_PROJECT.zip`, `ATLAS_TRAVEL_MASTER_QA_EVIDENCE.zip`, `BACKUP_PRE_CLEANUP_2026-12-06/` |

No reset, overwrite or discard was performed. Every pre-existing record was
preserved; the approvals were recorded as new dated sections and addenda.

## 2. Owner-approved decisions recorded

Approval authority: project owner (owner authorization message dated 2026-12-07).
No personal signature is recorded. The approved wording is reproduced verbatim in
`docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 (detail blocks) and §11, and in
`docs/PHASE_06_OWNER_DECISIONS.md` §6.

| ID | Decision | Final status |
|---|---|---|
| OD-01 | `ON_REQUEST` implementation boundary | **APPROVED 2026-12-07** |
| OD-02 | Existing pending `ON_REQUEST` bookings | **APPROVED 2026-12-07** |
| OD-06 | Payment guard for `ON_REQUEST` | **APPROVED 2026-12-07** |
| Q8 | Scope confirmation | **APPROVED 2026-12-07** |

Recorded substance, in brief:

- **OD-01** — PRE-2A-01 is a separate prerequisite; the defect is fixed by one
  central service-level guard; `ON_REQUEST` is not instant-bookable;
  `is_bookable` means *instantly bookable*; rejections return `409 Conflict` with
  a stable machine-readable code and a quote/enquiry URL; no
  `PENDING_CONFIRMATION` state; A-06-10 is not reopened; the incorrect
  "Book now" CTA is corrected **inside** PRE-2A-01; the complete enquiry-only
  presentation may remain WP06.2a's.
- **OD-02** — preserve all existing pending records (customer **and** agency);
  no automatic cancellation, confirmation, repricing or quote conversion; no
  mutation of existing records in PRE-2A-01; data audit and staff review may
  identify records, but any remediation needs a separate explicit owner decision.
- **OD-06** — block `start_payment` for pending `ON_REQUEST` bookings at the
  payment-start boundary; no payment-flow redesign; existing paid or partially
  processed bookings preserved for manual review; no automatic refund,
  confirmation or cancellation; no change for unrelated booking types.
- **Q8** — no new booking state, no schema change, no migration, no payment
  architecture redesign, no automatic mutation of existing records, no unrelated
  lifecycle change, no PRE-2A-02/PRE-2A-03 expansion, no WP06.2a implementation;
  implementation needs a separate subsequent authorization. The "Book now" CTA
  correction is explicitly inside PRE-2A-01.

## 3. Files changed

| File | Change |
|---|---|
| `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` | §4 rows OD-01/OD-02/OD-06 flipped to **APPROVED 2026-12-07**; new approved detail blocks for OD-01, OD-02, OD-06 and Q8; dated pointer added to the pre-approval OD-01 detail; header date/verdict and §11 approval record updated; §12 verdict addendum |
| `docs/PHASE_06_OWNER_DECISIONS.md` | Header status line updated; new §6 acknowledging the OD-01/OD-02/OD-06 and Q8 approvals with verbatim wording; dated historical note about the earlier PRE-2A-04 sentence |
| `docs/PRE_2A_01_OWNER_DECISION_BRIEF.md` | Status and date updated; new §2.6 with the approved wording; §7 marked answered with new §7.1 answer table; closing line updated |
| `docs/PRE_2A_01_IMPLEMENTATION_READINESS.md` | Status/Verdict updated to READY FOR SEPARATE IMPLEMENTATION AUTHORIZATION (implementation not authorized); dated pointer in §1; new §11 addendum resolving §10 blockers and confirming the change set incl. the CTA |
| `docs/PRE_2A_01_DEPENDENCY_AND_SCOPE.md` | Status/date updated; scope table gains the CTA and `409` rows; §2 dependencies marked APPROVED/Satisfied (incl. Q8); change set gains the template/CTA row; completion condition 1 marked satisfied and condition 7 added; closing line updated |
| `docs/WP06_2A_IMPLEMENTATION_READINESS.md` | New §11 status addendum dated 2026-12-07 (§1–§10 preserved) |
| `docs/PRE_2A_01_OWNER_DECISION_RECORDING_REPORT.md` | This report (new) |

Preserved unchanged and not reopened: A-06-1, A-06-6..A-06-15 (including
A-06-10), OD-04/OD-05 and their detail blocks, all historical assessment
sections, and the earlier planning documents listed in §7 below.

No OD identifier was created, renamed or retired.

## 4. Readiness verdict

| Item | Status |
|---|---|
| OD-01 | APPROVED 2026-12-07 |
| OD-02 | APPROVED 2026-12-07 |
| OD-06 | APPROVED 2026-12-07 |
| Q8 (scope) | APPROVED 2026-12-07 |
| PRE-2A-01 readiness | **READY FOR SEPARATE IMPLEMENTATION AUTHORIZATION** |
| PRE-2A-01 implementation | **NOT YET AUTHORIZED** |
| PRE-2A-01 implemented / complete | **No** |
| PRE-2A-02 / PRE-2A-03 | Blocked — OD-07/OD-08 and OD-03 still PENDING |
| WP06.2a / G2 | **NOT AUTHORIZED / NOT READY** |

No owner decision blocking PRE-2A-01 remains outstanding. The production
`ON_REQUEST` booking count is still unknown; OD-02 item 8 permits an audit and
staff review to identify records without mutating them, so this is an operational
input, not a blocker.

## 5. Verification performed

| Check | Command | Result |
|---|---|---|
| Documentation integrity | `python scripts/verify_docs.py` | see §5.1 |
| Whitespace / conflict check | `git diff --check` | clean |
| Changed tracked files | `git diff --name-only` | documentation only (§3) |
| Approval consistency | `grep` across the four authoritative documents | OD-01, OD-02, OD-06, Q8 = APPROVED 2026-12-07 in the register and Phase 06 record; consistent references in the three PRE-2A-01 documents and the WP06.2a readiness addendum |
| A-06-10 preserved | record inspection | still APPROVED 2026-12-05, wording unchanged |
| Application code, models, migrations, serializers, APIs, services, views, templates, settings | `git diff --name-only` | **no application file changed** |

### 5.1 Results

| Check | Output |
|---|---|
| `python3 scripts/verify_docs.py` | `files: 65`, **`PROBLEMS: 0`** (exit 0). (The line and word totals grow with this report itself, so they are not quoted here.) |
| `git diff --check` | no output (exit 0) — no whitespace errors, no conflict markers |
| `git diff --name-only`, filtered to exclude `docs/` paths | no matches — **every changed tracked file is under `docs/`** |
| `git diff --stat` (before commit) | 6 files, 413 insertions, 25 deletions; the new report file added on top |
| Removed-lines audit (diff with zero context, deletions only) | only the deliberately superseded lines: the Phase 06 status line, the register date/verdict lines, the three OD rows, and the "remaining decision set" row — each replaced with an updated version. No A-06 approval, no OD-04/OD-05 record and no historical section was removed |
| Approval consistency | OD-01, OD-02, OD-06 and Q8 read **APPROVED 2026-12-07** in the register (§4, §11) and the Phase 06 record (§6), with matching status in all three PRE-2A-01 documents and the WP06.2a readiness addendum |
| A-06-10 | unchanged: still `APPROVED 2026-12-05`, "Request a Quote / Admin confirmation is mandatory for `ON_REQUEST`"; OD-01 item 8 restates that it is not reopened |

Note on tooling: the workspace checkpoint did not restore `.venv/`, so
`scripts/verify_docs.py` (stdlib only) was run with the system `python3`. No
dependency was installed or upgraded.

## 6. Commit

| Field | Value |
|---|---|
| Recording commit | `6e708ee5f90a7d9ebb54aa66b6ea01a73269be15` — "Record owner approval of OD-01, OD-02 and OD-06 for PRE-2A-01" (7 files changed, 557 insertions, 25 deletions) |
| Branch | `freebuff/896e1c0ba7768433881cbbf3` |
| Final HEAD | The branch HEAD at handover, reported in the owner's completion summary. This report cannot contain the hash of the commit that adds it, so the recording commit hash above identifies the documentation change set; the only later commit is the documentation-only update that pins these two fields, and it changes no other content. |
| Tracked working tree | Clean after the recording commit and the hash-pinning commit |
| Pushed | No |

## 7. Explicit confirmations

- **No application code changed.** No Python file, model, migration, serializer,
  API, service, view, template or setting was modified.
- **No migration created or applied**, and no database contents changed.
- **No booking or payment behaviour changed.**
- **No data remediation performed.**
- **Nothing deployed.**
- **No historical evidence or previous decision record removed.** All earlier
  text is intact; the changes are dated sections, addenda and status fields.
- **PRE-2A-01 implementation remains unauthorized.** Readiness is not
  authorization, and no implementation was started.
- **PRE-2A-02, PRE-2A-03 and WP06.2a remain unauthorized.**

## 8. Stop condition

Documentation recording is complete. **STOP — WAIT FOR THE OWNER'S SEPARATE
IMPLEMENTATION AUTHORIZATION.** No implementation begins automatically, even
though the readiness verdict is READY.

**END OF PRE-2A-01 OWNER DECISION RECORDING REPORT.**
