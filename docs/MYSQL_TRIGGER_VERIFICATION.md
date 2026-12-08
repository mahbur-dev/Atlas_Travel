# MySQL immutability trigger verification

Measured 2026-12-02 on `atlas_release_final`, the database created from zero by
the extracted release archive (the same 26 checks also pass on `atlas_final2`),
migrated and
seeded in this round. Evidence: `artifacts/qa/db/trigger-verification.json` and
`artifacts/qa/db/trigger-verification.md`.

## 1. What is installed

Migration `packages.0005_archived_version_immutability` creates **34 triggers**
across 12 tables. It supersedes the PUBLISHED-only child checks in
`packages.0004_database_immutability_triggers`; both migrations drop and recreate
triggers by name, so a fresh database, an upgraded database and a retried
migration end in the same state. A version and every record it owns are frozen
in **both** immutable states, PUBLISHED and ARCHIVED.

| Table | Triggers |
| --- | --- |
| `packages_package` | 2 |
| `packages_package_destinations` | 2 |
| `packages_packageversion` | 3 |
| `packages_packageday` | 3 |
| `packages_packagepricing` | 3 |
| `packages_packagecostsheet` | 3 |
| `packages_packagecostcomponent` | 3 |
| `packages_packagehotelcomponent` | 3 |
| `packages_packagetransportcomponent` | 3 |
| `packages_packageactivitycomponent` | 3 |
| `packages_packagemealcomponent` | 3 |
| `packages_packageguidecomponent` | 3 |

## 2. Enforcement results

The verifier issues raw SQL through PyMySQL, which bypasses the ORM entirely, and
classifies each statement as blocked or allowed.

| Check | Expected | Outcome |
| --- | --- | --- |
| Published package: content UPDATE refused | blocked | PASS — blocked |
| Published package: DELETE refused | blocked | PASS — blocked |
| Published package: merchandising UPDATE allowed | allowed | PASS — allowed |
| Published version: composition UPDATE refused | blocked | PASS — blocked |
| Published version: status back to DRAFT refused | blocked | PASS — blocked |
| Published version: DELETE refused | blocked | PASS — blocked |
| Published version: itinerary day INSERT refused | blocked | PASS — blocked |
| Published version: itinerary day UPDATE refused | blocked | PASS — blocked |
| Published version: itinerary day DELETE refused | blocked | PASS — blocked |
| Published version: pricing UPDATE refused | blocked | PASS — blocked |
| Package destination set INSERT against a published package | blocked | PASS — blocked |
| Departures intentionally mutable (documented) | allowed | PASS — allowed |
| Seed publish workflow produced published versions | allowed | PASS — published, `published_at` set |
| Draft package created | allowed | PASS |
| Draft version edited | allowed | PASS |
| Publication gate refuses an incomplete draft | blocked by readiness | PASS — `ValidationError` listing the missing days, cost sheet and accommodation |
| ORM refuses a content edit after publish | blocked | PASS — refused as designed |
| Archived version: composition UPDATE refused | blocked | PASS — blocked |
| Archived version: status back to DRAFT refused | blocked | PASS — blocked |
| Archived version: DELETE refused | blocked | PASS — blocked |
| Archived version: itinerary day INSERT refused | blocked | PASS — blocked |
| Archived version: itinerary day UPDATE refused | blocked | PASS — blocked |
| Archived version: itinerary day DELETE refused | blocked | PASS — blocked |
| Archived version: cost sheet UPDATE refused | blocked | PASS — blocked |
| Archived version: cost component UPDATE refused | blocked | PASS — blocked |
| Archived version: pricing UPDATE refused | blocked | PASS — blocked |
| Archived package: merchandising UPDATE allowed | allowed | PASS — allowed |

**Result: 26 of 26 checks pass, exit code 0, 34 triggers present.**

## 3. Why departures are mutable

A departure carries the operational seat count and status. Confirming, cancelling
or selling seats must update that row after publication, so departures are
deliberately excluded from the freeze. This is a documented business decision,
not an oversight: a published package's *composition and price* are frozen, its
*departure counters* are not.

## 4. Test interaction

DELETE triggers would break Django's `TransactionTestCase` flush. The pytest
suite drops and recreates the triggers around teardown in `tests/conftest.py`,
and the enforcement itself is proven separately in
`tests/test_db_immutability.py` and `tests/test_immutability_round2.py`. That is
why the trigger behaviour is verified by raw SQL rather than only through the
ORM.

## 5. Reproduce

```
MYSQL_DATABASE=atlas_final2 .venv-fresh/bin/python scripts/trigger_verify.py
```

Any non-zero exit, or a line that is not `PASS`, means the freeze is not
enforced.
