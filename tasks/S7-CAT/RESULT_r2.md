# S7-CAT — result of fix round 1 (r2)

Branch `task/S7-CAT`, answers to `REV-S7-CAT-R1.md`. New owner answers recorded in `DECISIONS.md`: **A-76** (build the
MOD-10 read-only page now) and **A-77** (N-01 approved: J.2 entities stay inside the catalogue package JSON; RC-236 text
updated to APPROVED, registers rebuilt; ADR-114 status line names A-76/A-77).

## Finding by finding

| Finding | Status | Test (file `tests/db/test_s7cat_api.py` unless said) | Re-planted defect |
|---|---|---|---|
| FND-001 MAJOR, no page (A-68) | FIXED (A-76): `ui/src/pages/McuCatalogue.tsx`, route `#/mcu-catalogue`, nav link; devices per family, device at one revision with its errata, peripherals, memory, toolchains; FIXTURE badges; UNKNOWN shown as UNKNOWN | `ui/src/mcucatalogue.test.tsx` (3 tests: route; list, errata of one revision, FIXTURE, UNKNOWN; empty and refused) | route removed KILLED (route test); fixture badge removed KILLED; wrong revision requested KILLED; errata hidden KILLED; UNKNOWN shown as a value SURVIVED the first test version (counts used `>=`), test pinned to exact text, then KILLED |
| FND-002 MINOR, NUL / untranslatable text | FIXED: `untranslatable()` in `firmware/toolchain.py` (NUL and unpaired surrogates, in every text, key and nested value) used by `_problems` and by `knowledge/mcu_catalogue.problems` | `test_a_text_the_database_cannot_store_is_a_catalogued_refusal_not_a_raw_error` (6 toolchain fields, NUL and surrogate, plus a catalogue file) | check removed in toolchain KILLED; in catalogue KILLED; surrogate part removed KILLED |
| FND-003 MINOR, shared tests / two callers (LS-13) | FIXED: two-thread tests with a barrier. They found a real defect: two callers publishing one catalogue at once gave the loser a raw unique violation shown as PACKAGE_IMMUTABLE (about half of the runs; the reviewer's probe did not hit it). Fixed in `publish_catalogue` (`ON CONFLICT DO NOTHING RETURNING`, then read the stored row: ALREADY_PUBLISHED for same content, PACKAGE_IMMUTABLE only for other content) | `test_two_callers_registering_the_same_toolchain_at_once_get_one_row`, `test_two_callers_publishing_the_same_catalogue_at_once_get_one_row` (5 rounds) | ON CONFLICT removed in `register` KILLED; ON CONFLICT removed in publish KILLED; the old publish code fails the new test 2 of 2 runs |
| FND-004 MINOR, M8 survived | FIXED: a SYSTEM and a tenant row of the same id and version (private database) | `test_the_tenants_own_package_hides_a_system_one_of_the_same_id_and_version` (list, device read, resolve, and another tenant sees SYSTEM) | list ORDER BY flipped KILLED (M8); device-read ORDER BY flipped KILLED |
| FND-005 OBS, FORCE RLS untested | TESTED: peep_wp10 is not the owner and the admin of the test database is a superuser (bypasses RLS), so a behavioural owner test cannot show the difference; the test reads `pg_class.relforcerowsecurity` | `test_fw_toolchain_forces_row_level_security_so_that_the_owner_is_bound_too` | FORCE line removed KILLED (M9) |
| FND-006 OBS, memory-like numbers | Not changed: FIXTURE-labelled, replaced when the real rows arrive on 22 Dec (OI-272). New UI test data use 1111 | — | — |
| FND-007 OBS, head test rechain | Lead action at merge (migration 0045 on 0031 is unchanged) | — | — |
| FND-008 OBS, no compiler pin in section E | Unchanged; OI-275 stays the record, owner decides later | — | — |

Other planted single-line defects (all alone in a fresh `git archive` copy): 13 in total, 12 KILLED at the first try, 1
SURVIVED then KILLED (UNKNOWN as value). Results are in the right-hand column above.

## Pre-hand-over checks
- Author self-check 1–5 of `tasks/README.md`: done; the answers of A-76 and A-77 are walked against Done-when (the lesson of round 1).
- Lessons checked: LS-01 (tests fail without the fix: planted), LS-04 (both rows of the N-30 ordering), LS-05/LS-09 (owner answers walked against the done list), LS-12 (NUL), LS-13 (two callers; found a real race), LS-06 (N-01 APPROVED only because A-77 says so; everything else stays PROPOSED).
- Probes: P6 (two callers) found the publish race, fixed; P1 (NUL) found by the reviewer, fixed.
- Tests run: `pytest -q tests/db/test_s7cat_api.py tests/contracts/test_s7cat_packages.py`: **79 passed**.
  `pytest -q tests/contracts tests/golden`: **1 failed, 1153 passed, 1 skipped** (the known `test_orchestrator` real-plan test, also failing on the base commit).
  UI: `tsc --noEmit` clean, `eslint .` clean, `vitest run`: **Test Files 9 passed, Tests 221 passed**.
  `ruff check src tests migrations tools`: All checks passed. `python -m peep.api.openapi --check`: up to date (no API change). Register IDs: no duplicates. No new migration (head unchanged).
- The full suite is not run locally (ADR-091); CI runs it.

## Shared-file edits added in this round
`ui/src/route.ts`, `ui/src/App.tsx`, `ui/src/api.ts` (appended block at the end), `docs/architecture/registers/register_data.py` (RC-236 text only) and its generated files (`PEEP_Registers.xlsx`, `csv/Reconciliation.csv`, `src/Y_appendix_A.md`), `docs/adr/ADR-114`. No openapi, error-code, migration or plan.json change. `src/peep/knowledge/mcu_catalogue.py` and `src/peep/firmware/toolchain.py` are S7-CAT's own.

## Round-2 MINOR fixes (lead, 2026-12-18, after REV-S7-CAT-R2 ACCEPT_WITH_OBSERVATIONS)

| Finding | Fix | Test | Re-plant |
|---|---|---|---|
| FND-009 NUL in read-route path/query → raw DataError | `McuCatalogueImpl.get_device` refuses untranslatable text as RESOURCE_NOT_FOUND before SQL | `test_a_nul_in_a_device_read_path_is_not_found_not_a_raw_error` | old `catalogue.py` restored: test FAILED (1 failed) |
| FND-010 publish race test catches by chance | 15 rounds instead of 5 | `test_two_callers_publishing_the_same_catalogue_at_once_get_one_row` | — |
| FND-011, FND-012, FND-013 (OBS) | accepted as observations; no change | — | — |

Tests: `pytest -q tests/db/test_s7cat_api.py tests/contracts/test_s7cat_packages.py` 80 passed; ruff clean. OpenAPI unchanged.
LESSONS candidate (R2): a fix for LS-12 covers every path carrying user text into SQL, read routes included.
