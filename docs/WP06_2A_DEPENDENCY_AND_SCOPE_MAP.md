# WP06.2a Dependency and Scope Map

**Status:** Planning only. No implementation authorized.

## 1. Purpose

This map classifies every remediation item so that WP06.2a is not silently expanded. It separates prerequisite work, implementation work, future enhancements and pending owner decisions.

## 2. Classification legend

| Classification | Meaning |
|---|---|
| WP06.2a prerequisite | Must be complete before WP06.2a implementation starts |
| WP06.2a implementation scope | May be implemented inside WP06.2a after prerequisites |
| Separate prerequisite work package | Required for truthful behaviour, but not part of WP06.2a feature delivery |
| Future enhancement | Approved or proposed for later scope |
| Pending owner decision | Cannot be classified finally until the owner decides |

## 3. Work item register

| ID | Item | Classification | Owner decision required |
|---|---|---|---|
| PRE-2A-01 | `ON_REQUEST` instant-booking rejection | Separate prerequisite work package | Yes |
| PRE-2A-02 | Package allotment in capacity | Separate prerequisite work package | Yes |
| PRE-2A-03 | Requested-room handling | Separate prerequisite work package | Yes |
| PRE-2A-04 | Reference timezone and date boundaries | Separate prerequisite work package | Yes |
| PRE-2A-05 | API contract reconciliation | WP06.2a prerequisite | No |
| WP06.2A-BULK | Bulk availability helper | WP06.2a implementation scope | No |
| WP06.2A-DISC | Package accommodation discovery | WP06.2a implementation scope | No |
| FUTURE-2A-01 | A-06-11 booking controls | Future enhancement | Yes |
| FUTURE-2A-02 | Destination time zones | Future enhancement | Yes |
| FUTURE-2A-03 | Package variants for arbitrary rooms | Future enhancement | Yes |

## 4. Dependency matrix

| Item | Hard dependencies | Can run in parallel with | Blocks |
|---|---|---|---|
| PRE-2A-05 | None | PRE-2A-04 | WP06.2A-DISC |
| PRE-2A-04 | Owner decision OD-04 | PRE-2A-05 | WP06.2A-DISC |
| PRE-2A-01 | Owner decision OD-01 | PRE-2A-02, PRE-2A-03 | WP06.2A-DISC if `ON_REQUEST` is included |
| PRE-2A-02 | Owner decision OD-07 | PRE-2A-01, PRE-2A-03 | WP06.2A-BULK |
| PRE-2A-03 | Owner decision OD-03 and OD-04 | PRE-2A-01, PRE-2A-02 | WP06.2A-DISC if rooms are included |
| WP06.2A-BULK | PRE-2A-02 | PRE-2A-01, PRE-2A-03 after capacity semantics | WP06.2A-DISC |
| WP06.2A-DISC | PRE-2A-01, PRE-2A-02, PRE-2A-03, PRE-2A-04, PRE-2A-05, WP06.2A-BULK | None | WP06.2b and later WPs indirectly |
| FUTURE-2A-01 | Separate gate | All current work | None for WP06.2a |
| FUTURE-2A-02 | Separate gate | All current work | None for WP06.2a |
| FUTURE-2A-03 | Separate gate | All current work | None for WP06.2a |

## 5. What WP06.2a may contain if approved

- Package accommodation discovery read model.
- Bulk availability helper.
- Package-first search and filtering within approved inputs.
- Status and availability display.
- Empty, unavailable and `ON_REQUEST` states.
- English and Bengali labels.
- Responsive browser QA.
- Regression protection for standalone hotel workflows.

## 6. What WP06.2a must not contain

- No booking-state changes.
- No `ON_REQUEST` booking-state transition implementation.
- No A-06-11 controls.
- No package variants or arbitrary room overrides.
- No global timezone change.
- No standalone hotel workflow changes.
- No live inventory integration.
- No WP06.2b, WP06.3 or later work.

## 7. Gate criteria for G2

1. All owner decisions listed in `docs/WP06_2A_OWNER_DECISIONS_REQUIRED.md` are recorded.
2. PRE-2A-01, PRE-2A-02 and PRE-2A-03 are either implemented or explicitly excluded from WP06.2a scope by owner decision.
3. PRE-2A-04 and PRE-2A-05 are complete.
4. Bulk availability query budget is defined and tested.
5. Existing WP06.1 tests remain green.
6. No application code has been changed by planning work.

## 8. Revised implementation order

1. PRE-2A-05 API contract documentation.
2. PRE-2A-04 timezone decision and helper.
3. PRE-2A-01 `ON_REQUEST` gate.
4. PRE-2A-02 package allotment.
5. PRE-2A-03 requested-room handling and quote rooms.
6. WP06.2A-BULK bulk availability.
7. WP06.2A-DISC discovery implementation.
8. Separate gate for FUTURE-2A-01, FUTURE-2A-02 and FUTURE-2A-03.

## 9. Readiness verdict

WP06.2a remains **NOT READY**. The prerequisite set must be completed before implementation. No implementation is authorized by this document.
