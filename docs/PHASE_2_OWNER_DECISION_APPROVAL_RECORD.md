# Atlas Travel — Phase 2 Owner Decision Approval Record

**Document:** `docs/PHASE_2_OWNER_DECISION_APPROVAL_RECORD.md`
**Date:** 2026-12-14
**Project:** Atlas Travel Marketplace
**Repository:** `mahbur-dev/Atlas_Travel`
**Branch:** `freebuff/ece2a8e4f2c60ec51861a15a`
**Reference HEAD:** `248cd201638d0b2948d155e95dfe7d9f4a327251`
**Status:** OWNER APPROVED — DOCUMENTATION RECORD PENDING
**Scope:** OD-03, OD-07, OD-08

---

## 1. Purpose

This document formally records the owner's explicit approval of three previously pending decisions from:

`docs/PHASE_2_OWNER_DECISION_PACK.md`

These approvals resolve the selected policy questions only.

They do not independently authorize implementation, database changes, migrations, commits, pushes, or merges.

## 2. OD-03 — Requested-room handling policy

**Owner Decision:** APPROVED
**Selected Option:** Option 2

### Approved policy (OD-03)

- Requested rooms will be used as a package discovery eligibility constraint.
- Packages whose fixed party profile does not match the requested room requirement must not silently appear as matching results.
- Unmatched parties must be offered a Request a Quote fallback.
- `QuoteRequest.rooms` may be added as a nullable field under PRE-2A-03.
- No booking, price, or reservation schema changes are authorized under WP06.2a by this decision.
- Arbitrary room-count pricing and package variants remain outside this approval.

### Business rationale (OD-03)

This preserves the fixed party profile approved under A-06-9 while ensuring the customer's requested room count is handled honestly.

### Dependencies (OD-03)

- A-06-9 — previously approved.
- PRE-2A-03 — implementation remains separately gated.
- OD-14 — package variants remain a separate decision.

### Scope boundary (OD-03)

This approval does not authorize arbitrary room pricing, package variants, or unrelated booking lifecycle changes.

---

## 3. OD-07 — Package-owned allotment in discovery capacity

**Owner Decision:** APPROVED
**Selected Option:** Option 1

### Approved policy (OD-07)

- B2C package discovery capacity must include the owning package version's remaining package-owned allotment.
- The existing `sellable_rooms` owner-package capability may be used.
- The package discovery capacity calculation must pass the correct `owner_package_version`.
- Package-owned allotment must not be double-counted against the general inventory pool.
- Existing inventory ownership and reservation rules must remain intact.

### Business rationale (OD-07)

Package-owned allotment represents inventory reserved for that package. Excluding it from discovery would under-report the package's actual sellable capacity.

### Dependencies (OD-07)

- PRE-2A-02.
- OD-08.
- Inventory double-counting technical check T-04.

### Scope boundary (OD-07)

This approval does not authorize changes to agency-owned allotment visibility or unrelated inventory ownership rules.

---

## 4. OD-08 — Agency-owned allotment in B2C discovery

**Owner Decision:** APPROVED
**Selected Option:** Option 2

### Approved policy (OD-08)

- Agency-owned allotment must NOT be included in B2C discovery capacity.
- B2C discovery may use the general pool and approved package-owned allotment.
- Inventory held for B2B resellers must remain excluded from B2C customer-facing availability.
- The implementation must preserve the separation between B2C and B2B inventory channels.

### Business rationale (OD-08)

Agency-owned inventory is reserved for reseller operations. Exposing it to B2C discovery could create inventory conflicts and overselling risks.

### Dependencies (OD-08)

- OD-07 — approved.
- PRE-2A-02.

### Scope boundary (OD-08)

This approval does not authorize changes to B2B agency inventory access or agency booking workflows.

---

## 5. Combined approval summary

| Decision | Approved option | Status |
|---|---|---|
| OD-03 | Option 2 | OWNER APPROVED |
| OD-07 | Option 1 | OWNER APPROVED |
| OD-08 | Option 2 | OWNER APPROVED |

All three decisions are explicitly approved by the project owner.

## 6. Implementation authorization

The following restrictions remain in effect:

1. This document records owner decisions only.
2. No implementation is authorized by this record.
3. PRE-2A-02 and PRE-2A-03 must be checked against their complete prerequisite specifications before implementation.
4. Technical evidence and regression requirements must be preserved.
5. No unrelated refactoring or business-model changes are permitted.
6. No GitHub push or merge into `main` is authorized.
7. Any additional scope requires separate owner approval.

## 7. Required next steps

- Save this approval record after owner review.
- Update the relevant decision register with exact references to this record.
- Reconcile PRE-2A-02 and PRE-2A-03 dependency status.
- Identify any remaining technical blockers.
- Stop and await separate implementation authorization.

---

**Owner approval source:** Explicit approval provided in the project conversation on 2026-12-14.

**Approval statement:**

OD-03 Option 2, OD-07 Option 1, and OD-08 Option 2 are approved by the project owner, subject to the scope boundaries recorded above.