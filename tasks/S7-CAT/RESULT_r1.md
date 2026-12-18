# S7-CAT RESULT r1 (claims, not approval)

Branch `task/S7-CAT` from `dev/S7` (base `3278c2f`); builder-light (Sonnet); risk LOW. Owner answer A-73 (families ST STM32G4
and TI C2000 F28003x; every row FIXTURE until the datasheets of 22 Dec) applied; decisions N-01...N-08 in `DECISIONS.md`.

## 1. What was built (files)

| Part | Files |
|---|---|
| Format | `contracts/schemas/domain/mcu_catalogue.schema.json`; examples `contracts/fixtures/examples/mcu_catalogue/{valid,invalid}` (2 + 5, each invalid with `.why.txt`) |
| Packages (FIXTURE) | `packages/mcu/mcu.st_stm32g4@1.0.0.json`, `packages/mcu/mcu.ti_c2000_f28003x@1.0.0.json`: one device each, 2 silicon revisions (FIXREV-A, FIXREV-B), 3 errata (A: 2, B: 1), 3 peripherals, 3 pins, clock tree, 2 memory regions, 2 interconnect routes |
| Loader (MM-04.09) | `src/peep/knowledge/mcu_catalogue.py` (schema + semantic checks, canonical hash, publish as TENANT package under `peep_wp2`, `python -m peep.knowledge.mcu_catalogue`) |
| Read side (MM-10.01) | `src/peep/firmware/catalogue.py` (`McuCatalogueImpl`: list, get at a silicon revision, resolve) |
| Toolchain (MM-10.09) | `src/peep/firmware/toolchain.py` (`ToolchainRegistryImpl`, `flags_hash`, `runtime_link`, `python -m peep.firmware.toolchain --file`) |
| API | `src/peep/api/routes/firmware.py`, `src/peep/api/models_firmware.py`; routes `GET /mcu-devices`, `GET /mcu-devices/{package_id}/{version}/{device_key}?revision=`, `GET /toolchains[?revision_id=]` |
| Database | migration `0045` (`migrations/versions/0045_s7cat_mcu_toolchain.py`, `migrations/sql/0045_s7cat_mcu_toolchain.sql`, down_revision `0031`): package type MCU_CATALOGUE added to the CHECK (adds to whatever list the constraint holds), schema `fw`, `fw.toolchain` (RLS, insert-only, role `peep_wp10`) |
| Contracts | error code `DEVICE_REVISION_UNKNOWN` (404); `MCU_CATALOGUE` in `lockfile.schema.json` package_type; openapi regenerated |
| Records | ADR-114, ADR-115 (`docs/adr/`), OI-271...275, RC-236...238, OD-009 row (A-73) in `register_data.py`, registers regenerated |
| Tests | `tests/contracts/test_s7cat_packages.py`, `tests/db/test_s7cat_api.py`; `tests/api/test_api_contract.py` ROUTE_MAP (3 lines); `tests/contracts/test_migration_heads.py` (head 0045) |

## 2. Done-when (brief) against evidence

| # | Item | Evidence |
|---|---|---|
| 1 | Two families loaded, each with at least 2 silicon revisions and one erratum | `test_every_family_has_two_silicon_revisions_with_errata_that_differ`; `test_two_families_are_listed_...` (HTTP) |
| 2 | Five shared tests pass | KB-1 `test_every_fact_has_source_or_fixture_label` (+ negative `test_a_fact_or_row_without_provenance_is_refused_everywhere`); KB-2 `test_two_silicon_revisions_differ_in_errata` (2 families); KB-3 `test_unknown_silicon_revision_refused` (8 values) ; KB-4 `test_bad_capability_shape_rejected` (7 shapes); KB-5 `test_catalogue_hash_stable_under_reorder` (+ DB: reordered file is ALREADY_PUBLISHED) |
| 2 | Planted defects KILLED | section 5 |
| 2 | OD-009 row updated | `register_data.py` OD-009 (A-73) |

KB tests were written after the code, not before (the red-first step of the agent definition was not kept in this run);
against the base commit both files fail at collection (ImportError). Their ability to fail is shown by the planted defects.

## 3. Pre-hand-over checks

### 3.1 Author self-check (tasks/README.md items 1-5)
1. Requirements against source text: J.2 (entities, per-type capabilities, provenance and Part H lifecycle) and J.11
   (`fw.toolchain` columns) read; departures are RC-236 (package content instead of tables), RC-237 (toolchain columns),
   RC-238 (section A pin). No requirement of the brief is left as a gap; the CMSIS-SVD import is out of scope (OI-274).
2. Claims of this report checked line by line against the code and test runs of section 4.
3. Every test goes through the public path (loader function, service, HTTP API with PostgreSQL); migration test runs
   alembic from 0031 to head on a database with data.
4. Owner decision A-73 applied word for word: only the two named families; every value FIXTURE; nothing typed from
   memory (values are placeholders such as `FIXTURE-PART-STG4-1`, counts 2 to 8, none a vendor figure).
5. Defect class sweep: "a fact without provenance" swept over every row and fact of both files (test walks all of
   them, deletes each one's `prov` in turn: 47 cases per file); "unknown reference" swept over device peripherals in six
   places (errata, pin functions, clock domains, interconnect from/to); "raw exception from a number the hash refuses"
   found by probe P2 and fixed (see 3.2).

### 3.2 Probes (real output from the tests)
- P1 missing / UNKNOWN: `test_an_unknown_value_is_returned_as_unknown_never_as_a_default` (part number `{unknown: true}`
  reads back `None`; an absent capability is absent, not a number); empty `capabilities` is valid (UNKNOWN); a toolchain
  without `licence_status` or `fixture` is a problem, not a default (`test_toolchain_missing_fields_are_problems_not_defaults`).
- P2 limits: `test_capability_numbers_at_and_beyond_the_limits`: 0, 1, 2**53-1, 1e308, 0.5, -0.0 accepted; 2**53, 10**30,
  NaN, inf, -1 refused. **Defect found:** before the fix, NaN or 2**53 passed the schema and the hash raised a raw
  `CanonicalJsonError` at publication. Fixed in `mcu_catalogue.problems` (a problem with path `$`, PACKAGE_SCHEMA_INVALID);
  the 4 cases fail without the fix (run with the old file: `4 failed, 7 passed`).
- P5 old data: `test_migration_0045_keeps_old_rows_adds_one_type_and_runs_twice` (0031 database with a STANDARD row and a
  CHECK already widened by another stream; after head: row kept, one MCU_CATALOGUE, SYMBOL_LIBRARY kept, bad type refused,
  step run twice with the same result).
- P6 boundaries: wrong tenant (both read routes and `/toolchains?revision_id=`), unknown package / version / device (404),
  republish same version (ALREADY_PUBLISHED, also reordered keys), changed content (PACKAGE_IMMUTABLE), wrong role
  (FORBIDDEN), missing or empty `revision` (422, not a default), unknown revision (DEVICE_REVISION_UNKNOWN, `details.known_revisions`).
- P8 seams: `lockfile.pin_packages` takes the catalogue package; the generated lockfile validates against the schema and
  shows `package_type MCU_CATALOGUE` with the file's hash; `/packages` lists it with `fixture: true`; toolchain image digest
  against a submitted revision's section E (MATCH / MISMATCH / UNKNOWN before submit / NOT_APPLICABLE).
- P3, P4, P7: not applicable (no calculation, no run, no freeze content).

### 3.3 Tests run (local, own area only; the full suite runs in CI on the PR, ADR-091)
- `pytest -q tests/contracts/test_s7cat_packages.py tests/db/test_s7cat_api.py`: `74 passed`
- `pytest -q tests/contracts tests/golden tests/api`: `1494 passed, 1 skipped, 1 failed`. The failure,
  `tests/contracts/test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases`, also fails
  on the base commit `3278c2f` (checked by stash): `tools/dashboard/plan.json` now lists more than S0-S9 phases. It belongs to
  the lead's dashboard file, which this task must not edit.
- `ruff check src tests migrations tools`: `All checks passed!` (pre-commit hook, CI pin)
- `python -m peep.api.openapi --check`: `openapi: up to date`
- Register ID duplicates and ADR file vs register: `tests/contracts/test_registers_in_sync.py` 140 passed (in the run above)
- Migration chain, one head: `tests/contracts/test_migration_heads.py` (head `0045`, chain `0045 -> 0031`)
- Full suite: not run locally (shared machine, instruction of the lead).

### 3.4 LESSONS.md items checked
LS-01 (planted defects, section 5), LS-02 (P2 numbers), LS-03 (hash over canonical JSON, flags hash keeps order and says so),
LS-04 (RLS on `fw.toolchain`, second tenant tests; catalogue read through RLS), LS-05 (J.2 / J.11 line by line, departures
RC-236..238), LS-06 (all new status words PROPOSED; only A-73 is owner-stated), LS-07 (counts: 2 families, 2 revisions,
3 routes, 3 RC, 5 OI, 2 ADR in the register, ADR files, openapi, lockfile schema), LS-08 (hook ruff; tests named in the
commit), LS-09 (Done-when table above), LS-10 (no default revision, no default licence, no default capability), LS-11 (every
number above from a run), LS-12 (invalid input gives PACKAGE_SCHEMA_INVALID with paths; 422 for a missing revision; NaN
fixed), LS-13 (registration `ON CONFLICT DO NOTHING` then reads the stored row; same-identity conflict is PACKAGE_IMMUTABLE;
no second-caller race test: the unique key decides, not tested with two live connections), LS-14 (insert-only is a
privilege and a trigger; tested with the table owner), LS-15 (no screen), LS-16 (migration test with data, twice),
LS-17 (after the NaN fix the neighbours `inf`, `2**53`, `-1` were run), LS-18 (task ID, brief, decisions), LS-19 (revision
and ids are validated by the route: length, UUID), LS-20 (flags at most 500, toolchain texts bounded; list routes paged),
LS-22 (the slowest new test is the section E link test, a few seconds).

## 4. Requirement checklist (J.2 / J.11)

| Source rule | Where | Test |
|---|---|---|
| `mcu_device` vendor, part, family, core, grade, package options, safety features | schema `device`, `family` | schema examples; both files |
| `mcu_silicon_revision` with errata (peripheral, condition, workaround, severity) | schema `silicon_revision`, `erratum` | KB-2 |
| `mcu_package_pin` (number, pad, power/ground, 5V, analog) and `mcu_pin_function` (index, instance, signal) | schema `pin`, `pin_function` | semantic checks |
| `mcu_peripheral` types ADV_TIMER..CRYPTO, capabilities per type | schema `peripheral`, `caps_<TYPE>` (14) | KB-4 |
| `mcu_clock_tree`, `mcu_memory`, `mcu_interconnect` (timer to ADC, comparator to break, DMA request) | schema | semantic checks |
| Provenance document / revision / section; Part H lifecycle | schema `provenance`, `fact_status`; FIXTURE never verified | KB-1; `test_fixture_data_never_claims_a_verified_status` |
| Loader publishes through the package pipeline | `publish_catalogue` -> `wp2.package_version` | publication tests |
| `DEVICE_REVISION_UNKNOWN` for an unknown revision | error catalogue, `McuCatalogueImpl.get_device` | KB-3 |
| `fw.toolchain` (compiler, version, target flags, linker, SDK, analyzers, digest, licence) | migration 0045, `toolchain.py` | toolchain tests |
| Link to lockfile E | `runtime_link`, `GET /toolchains?revision_id=` | section E test |
| CMSIS-SVD import | not built (brief: scope out) | OI-274 |
| Web page per module (A-68) | not built in this task (N-08) | lead to decide |

## 5. Planted defects (each alone in a fresh `git archive` copy of the commit before the NaN fix; first failing test)

| # | Defect | Result | First failing test |
|---|---|---|---|
| 0 | KB-1 value fact no longer requires `prov` (schema) | KILLED | `test_a_fact_or_row_without_provenance_is_refused_everywhere` |
| 1 | KB-2 device read always returns the first revision | KILLED | `test_two_silicon_revisions_differ_in_errata[mcu.st_stm32g4]` |
| 2 | KB-3 unknown revision falls back to the last one | KILLED | `test_unknown_silicon_revision_refused[FIXREV-Z]` |
| 3 | KB-4 ADC capabilities accept any key (schema) | KILLED | `test_bad_capability_shape_rejected[...resolution_bit]` |
| 4 | KB-5 hash over unsorted JSON text | KILLED | `test_catalogue_hash_stable_under_reorder` |
| 5 | erratum peripheral reference not checked | KILLED | `test_semantic_rules_each_have_a_negative_case` |
| 6 | FIXTURE may carry VERIFIED/CHARACTERIZED/APPROVED | KILLED | `test_fixture_data_never_claims_a_verified_status` |
| 7 | changed content under a published version accepted | KILLED | `test_publication_is_idempotent_immutable_checked_and_role_bound` |
| 8 | flags hash over sorted flags | KILLED | `test_toolchain_flags_hash_follows_the_order_of_the_flags` |
| 9 | licence status not checked | KILLED | `test_toolchain_document_problems[...licence_status]` |
| 10 | runtime link says MATCH without a section E digest | KILLED | `test_runtime_link_never_reports_a_match_it_cannot_show` |
| 11 | `fw.toolchain` RLS policy `USING (true)` | KILLED | `test_toolchains_are_tenant_isolated` |
| 12 | insert-only trigger removed | KILLED | `test_toolchain_registration_is_idempotent_ordered_and_insert_only` |
| 13 | migration adds a misspelt package type | KILLED | `test_two_families_are_listed_...` (publication refused by the CHECK) |
| 14 | `revision` query gets a default value | KILLED | `test_a_missing_or_empty_revision_is_a_validation_error_not_a_default` |
| 15 | re-registration with other attributes accepted | KILLED | `test_toolchain_registration_is_idempotent_ordered_and_insert_only` |
| 16 | pin function peripheral reference not checked | KILLED | `test_semantic_rules_each_have_a_negative_case` |
| 17 | package id need not match the family key | KILLED | `test_semantic_rules_each_have_a_negative_case` |
| 18 | unknown revision answered as RESOURCE_NOT_FOUND | KILLED | `test_unknown_silicon_revision_refused[FIXREV-Z]` |
| 19 | foreign revision id not refused in `/toolchains?revision_id=` | KILLED | `test_toolchain_link_to_lockfile_section_e` |

20 planted (5 known bug types, 15 more); 20 KILLED, 0 survived. Harness: a script outside the repository
(`/tmp/s7cat/plant.py`); plant 14 was first written so that it crashed at import, then rewritten to give the parameter a
default and run again (the table shows the second run). The fix after commit 1 (NaN) is shown by its own test failing without it (3.2).

## 6. What was not tested or not built
- Two live connections registering the same toolchain at once (the unique key decides; no concurrency test).
- The real datasheet rows (A-73, 22 Dec): FIXTURE only; OI-272.
- A status such as VERIFIED_FROM_DATASHEET on a sourced row is a claim of the file (OI-271); the valid example uses an invented document name.
- The web page of module MOD-10 (A-68) and the legacy-map alias (A-74): left to the lead (N-08).

## 7. Shared-file edits (merge conflicts to foresee; rule "add, never reorder")
`contracts/errors/error_codes.json` (one code appended), `contracts/openapi/peep-api.v1.json` (regenerate after merge:
`python -m peep.api.openapi --write`), `src/peep/api/app.py` (import `firmware` + one `include_router` line), `tests/api/test_api_contract.py`
ROUTE_MAP (3 lines at the top), `contracts/schemas/domain/lockfile.schema.json` (one enum value), `tests/contracts/test_migration_heads.py`
(head and chain: set to the final head at merge), registers (`register_data.py` rows appended at the end of RECON, ADR, OPEN lists;
OD-009 row changed; generated files regenerate), migration `0045` (down_revision `0031`; the package-type step adds its value
to the CHECK as it finds it, so other streams' types in any order are kept). `tests/db/api_support.py` PACKAGES was not
touched (catalogue files are not topology packages; my tests publish them through `mcu_catalogue`).
