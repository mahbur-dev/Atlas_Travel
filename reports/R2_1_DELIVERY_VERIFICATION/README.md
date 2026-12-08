# R2.1 Delivery Verification — report index

This folder holds the delivery-verification and QA-closure record. Two verification passes exist, both preserved:

## Final pass — commit `b571e75` (current)

| File | Contents |
|---|---|
| `REPOSITORY_AND_COMMIT_VERIFICATION.md` | branch, HEAD, commit content, worktree, archive-versus-HEAD comparison |
| `HERO_ANIMATION_VERIFICATION.md` | hero animation, routes, pins, responsive layout, reduced motion, reference-image status |
| `BROWSER_QA_RESULTS.md` | SW-07, SW-09, SW-15 real-browser results and document privacy |
| `REGRESSION_TEST_RESULTS.md` | check, migrations, 610-test suite, documentation and Bengali verification (current run) |
| `OUTSTANDING_ISSUES_AND_APPROVALS.md` | SW-01/02/08/13/16/17, NEW-02/03/04, owner gates |
| `CUSTOMER_DELIVERY_READINESS.md` | UAT and delivery assessment, packages, next steps |

## Earlier pass — commit `db08673`

These were written for the milestone commit before the hero rebuild and remain as the record of that pass. `SW07_BROWSER_QA.md`, `SW09_BROWSER_QA.md`, `SW15_KYC_BROWSER_QA.md`, `HERO_FINAL_EVIDENCE.md`, `NEW_DEFECT_REGISTER.md` and `GIT_DELIVERY_VERIFICATION.md` describe `db08673`. `REGRESSION_TEST_RESULTS.md` has been replaced with the current `b571e75` run; the earlier figures are quoted inside the current report.

The R2.1 archives (`…_R2_1.zip`, `ATLAS_QA_EVIDENCE_2026-12-08_R2_1.zip`, `SHA256SUMS_R2_1.txt`) were built at 14:55 before `b571e75` and do **not** contain the hero implementation. The R2.2 archives are the first delivery set that contains it.
