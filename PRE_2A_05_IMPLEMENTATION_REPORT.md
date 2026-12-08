# PRE-2A-05 — API Contract Reconciliation — Implementation Report

**Project:** Atlas — International Travel Package Marketplace
**Work item:** PRE-2A-05 (WP06.2a prerequisite, reclassified from OD-10)
**Authorization:** Owner message "ATLAS — PRE-2A-05 Implementation Authorization" (2026-12-06)
**Status:** COMPLETE — documentation and contract-test change only
**Report date:** 2026-12-06

---

## 1. Commits

| Item | Value |
|---|---|
| Starting commit (HEAD at authorization) | `cca972f10c48d8e0b82fdb91e4ffd930afb1ce67` |
| Branch | `freebuff/896e1c0ba7768433881cbbf3` |
| Implementation commit | Recorded in `ATLAS_PRE_2A_05_SHA256SUMS.txt` (written after the commit) |
| Commit message | `PRE-2A-05: reconcile API contract documentation with the implementation` |

The commit hash and the archive checksums are written to
`ATLAS_PRE_2A_05_SHA256SUMS.txt` after the commit, because a document cannot
contain the hash of the commit that introduces it. The archives below are built
from that commit, so their contents include this report and every file listed
in §4.

## 2. Requirement as authorized

From `docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` §3, the exit condition for
PRE-2A-05 is:

> Documentation corrected; implemented vs documented parameters/body fields
> listed; contract tests pass.

Decision register §5 records the boundary: "Correct documentation now; add
filters only with implementation and tests (additive, under a separate gate)."
Owner decision required: **No**. Technical evidence: **T-06**.

## 3. What was wrong (verified, not assumed)

| Defect | Evidence before the change |
|---|---|
| Package list filters documented but not implemented | `docs/API_CONTRACTS.md` §3.3 promised `country`, `price_min`, `price_max`, `star_rating`, `departure_from`, `departure_to`, `pax` for packages; `apps/packages/api_views.py` passes only `q`, `destination`, `theme`/`package_type`, `duration_min`, `duration_max`, `ordering`/`sort` |
| Package price body documented but not accepted | §6.1 named `children_ages[]`, `infants`, `addon_ids[]`; `PackagePriceRequestSerializer` accepts `departure_date`, `adults`, `children`, `parties`, `coupon_code`, `currency` |
| Package price response documented inaccurately | §6.1 example showed `pax.infants`, `package_lines[].label`, `addon_lines`, `fx_rate`, `totals.base_grand_total`; none are returned |
| Hotel parameters documented but not implemented on the list endpoint | `check_in`, `check_out`, `adults`, `rooms`, `children_ages`, `meal_plan`, `refundable` are ignored by `GET /hotels` |
| Hotel price body documented but not accepted | `children_ages[]`, `extra_beds`, `market` are ignored; `room_type_public_id`/`meal_plan_code` aliases were undocumented |
| Hotel calendar path parameter misnamed | documented `{room_type_id}`; the view takes the room type's `public_id` |
| False schema-drift claim | §10 claimed CI fails when the committed OpenAPI snapshot drifts; no such test exists, and the snapshot is stale |

## 4. Files added, modified, deleted

| File | Change |
|---|---|
| `docs/API_CONTRACTS.md` | Modified: version 1.3; new §0.1; §3.3 rewritten per endpoint with implemented and planned parameter lists; §6.1 package/list/detail/availability/price rows corrected; package and hotel price response examples replaced with the implemented shapes; hotel calendar path corrected; §10 schema-drift and Swagger-path claims corrected |
| `docs/API_CONTRACT_RECONCILIATION.md` | **Added**: T-06 evidence — implemented vs documented tables per endpoint, method, decisions, deferred items, limitations, T-06 acceptance |
| `tests/test_api_contract.py` | Modified: 7 contract tests added; module-scoped autouse fixture resets throttle counters before each test so the module's documented request volume does not collide with the `search`/`quote` windows |
| `docs/CHANGELOG.md` | Modified: revision 1.15 entry |
| `PRE_2A_05_IMPLEMENTATION_REPORT.md` | **Added**: this report |

Deleted: none. No source, model, migration, serializer, service, view, template,
setting, dependency or fixture was changed.

## 5. Implementation summary

1. Read every endpoint and serializer in the reconciliation scope and generated
   the OpenAPI 3.1 schema from the code as a second oracle.
2. Rewrote `docs/API_CONTRACTS.md` §3.3 into per-endpoint sections that state the
   implemented parameters, their behaviour and their aliases, and that name
   planned-but-unimplemented parameters explicitly as ignored. Nothing was
   deleted from the capability plan; the misleading claims became explicit
   "not implemented" statements.
3. Corrected the price request bodies, the price response examples, the hotel
   availability parameters and the hotel calendar path to the implemented
   shapes.
4. Recorded the precise implemented-versus-documented list in
   `docs/API_CONTRACT_RECONCILIATION.md` (T-06).
5. Added contract tests that read `docs/API_CONTRACTS.md` and assert it equals
   the implementation:
   - documented package parameter lists == expected sets, and each implemented
     package filter demonstrably filters;
   - documented-as-planned package filters are ignored (200, unfiltered total);
   - documented package price body == serializer fields == generated OpenAPI
     component properties;
   - documented package price response example key sets == rendered payload;
   - documented-as-unaccepted price fields (`children_ages`, `infants`,
     `addon_ids`) do not change `pax` or totals;
   - documented hotel parameter lists == expected sets; implemented filters
     filter and planned ones are ignored;
   - documented hotel price body == expected set, and `extra_beds`, `market`,
     `children_ages`, `infants` do not change totals.
6. Corrected the false "CI enforces schema drift" claim and recorded the stale
   `docs/openapi-wp054.yaml` snapshot (346 diff lines, missing
   `/api/v1/search/autocomplete/`) as a known limitation with regeneration
   deferred.

## 6. Test commands and actual results

Environment: Python 3.12.3, MySQL 8.0 (server running on 127.0.0.1:3306), Redis
running. Dependencies installed from the existing `requirements.txt` (no
version changes, no lockfile edits).

| Command | Result |
|---|---|
| `.venv/bin/python -m pytest tests/test_api_contract.py -q` | **17 passed** (10 pre-existing + 7 new) |
| `DJANGO_ENV=test .venv/bin/python -m pytest -q` | **542 passed, 3 skipped** in 108.51s |
| `.venv/bin/python -m pytest -q` (without `DJANGO_ENV=test`) | Not a valid QA invocation — see §7 |

The 3 skips are the pre-existing skips of the baseline suite (unchanged).
542 = 535 pre-existing passing tests + 7 new contract tests.

## 7. Environment finding (not a defect in this change)

Running the suite **without** `DJANGO_ENV=test` produces rate-limit failures:
`.env` sets `DJANGO_ENV=dev`, so `IS_TEST` is false, the production throttle
table (`quote: 5/day`, `search: 30/min`) applies, and API-heavy modules receive
`429 RATE_LIMITED` ("expected available in 86360 seconds"). Under the same
conditions four TOTP tests fail with
`ImproperlyConfigured: TOTP_ENCRYPTION_KEY is required outside development/test`.

With `DJANGO_ENV=test` — the invocation the project's QA evidence uses — the
whole suite is green. This is a test-invocation requirement, not a regression:
no throttle, TOTP or security code was touched by this work.

## 8. Django and migration checks

| Command | Result |
|---|---|
| `manage.py check` | `System check identified no issues (0 silenced).` |
| `manage.py makemigrations --check --dry-run` | `No changes detected` |
| `manage.py check --deploy` | Exit 0, 33 warnings — all pre-existing development-configuration warnings (`DEBUG=True`, no HSTS/SSL redirect, short `SECRET_KEY`, non-secure session/CSRF cookies, `X_FRAME_OPTIONS`) plus `drf_spectacular.W001` enum-naming warnings. Settings were not modified by this work |
| `scripts/verify_docs.py` | 58 files, 20858 lines, **0 problems** |
| `git diff --check` | Clean |

## 9. Database-dependent limitations

- All test results above were executed against **MySQL 8.0**, not SQLite; the
  project has a single MySQL configuration and the server was running for every
  run reported here.
- The skipped tests were not re-examined in this task; they are the same 3 skips
  recorded at the baseline.
- No browser QA was run: PRE-2A-05 changes no page, view or template, and the
  work package's evidence requirement is T-06 (contract), not T-07 (browser).

## 10. Business-rule regression

PRE-2A-05 changes documentation and tests only, so no runtime rule changed.

| Rule | Status |
|---|---|
| Package-led marketplace; complete packages are the primary product | Unchanged |
| Instant Booking and Request a Quote both supported | Unchanged |
| `ON_REQUEST` is never instant-bookable (A-06-10) | Unchanged. The instant-booking defect is still open as **PRE-2A-01** and was deliberately not touched |
| Admin-published availability and pricing authoritative | Unchanged |
| Supplier confirmation stays an internal process | Unchanged |
| No GDS / airline / channel-manager integration | Unchanged |
| Standalone hotel discovery and booking preserved | Unchanged (hotel parameters were documented, not altered) |
| Activities remain package inclusions/add-ons | Unchanged |
| Security, payment, KYC and customer-data protections | Unchanged (no code touched; full suite green) |

## 11. Acceptance criteria checklist

| PRE-2A-05 exit condition | Result |
|---|---|
| Documentation corrected | ✅ `docs/API_CONTRACTS.md` revision 1.3 |
| Implemented vs documented parameters listed | ✅ reconciliation doc §4, §7, §8, §10 |
| Implemented vs documented body fields listed | ✅ reconciliation doc §5, §9 |
| Contract tests pass | ✅ 17 passed in `tests/test_api_contract.py` |
| No owner decision required | ✅ per decision register §5 |
| No undocumented filter implemented | ✅ per authorized boundary |
| No application code changed | ✅ docs, tests and reports only |
| Existing tests remain green | ✅ 542 passed, 3 skipped |
| Working tree clean after commit | ✅ tracked tree clean; delivery archives untracked as in the previous phase |

## 12. Deliverables and checksums

| Artifact | SHA-256 |
|---|---|
| `ATLAS_TRAVEL_MASTER_PROJECT.zip` | Recorded in `ATLAS_PRE_2A_05_SHA256SUMS.txt` |
| `ATLAS_TRAVEL_MASTER_QA_EVIDENCE.zip` | Recorded in `ATLAS_PRE_2A_05_SHA256SUMS.txt` |

The source archive is built from the final commit with `git archive`, so it
contains no `.git` directory or worktree pointer, no `.env`, no virtualenv, no
caches, no logs and no previous archives. This fixes the 63-byte `.git` pointer
packaging defect recorded in `ATLAS_MASTER_FINAL_ACCEPTANCE_CORRECTION.md`.

## 13. Remaining blockers and risks

| Item | Status |
|---|---|
| PRE-2A-01 `ON_REQUEST` instant-booking gate | **BLOCKED** pending OD-01, OD-02, OD-06 (owner decisions) |
| PRE-2A-02 package allotment in capacity | BLOCKED pending OD-07, OD-08 |
| PRE-2A-03 requested-room handling | BLOCKED pending OD-03 |
| PRE-2A-04 reference timezone | BLOCKED pending OD-04, OD-05 |
| WP06.2A-DISC | Blocked by PRE-2A-01..05 and WP06.2A-BULK; G2 not authorized |
| Planned package filters (`price_min`, `price_max`, `country`, `star_rating`, `departure_from`, `departure_to`, `pax`) | Documented as not implemented; implementation belongs to WP06.2A-DISC under a separate additive change |
| `ordering=price_asc` does not order by price | Documented; real price ordering belongs to WP06.2A-DISC |
| `docs/openapi-wp054.yaml` is stale; no drift gate | Documented in `API_CONTRACTS.md` §10 and reconciliation doc §11; deferred |
| Child ages, add-on pricing, hotel `extra_beds`/`market` inputs | Not accepted by the API; documented; separate pricing work package |
| QA invocation must use `DJANGO_ENV=test` | Documented in §7; a Makefile/CI default would prevent repeats (not changed here) |

## 14. Explicitly not done

- No PRE-2A-01, PRE-2A-02, PRE-2A-03, PRE-2A-04 or WP06.2a implementation.
- No UI redesign, no refactoring, no new dependency.
- No deployment, no production service connection.
- No invented owner decision.
- No regenerated OpenAPI snapshot and no schema-drift gate.

**STOP — PRE-2A-05 complete. Wait for owner review before PRE-2A-04.**
