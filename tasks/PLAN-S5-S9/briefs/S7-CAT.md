# S7-CAT — MCU capability catalogue (2 families) and toolchain registry

| Field | Value |
|---|---|
| Stage / stream | S7 / D |
| Branch | `task/S7-CAT` from `dev/S7` (cut from `dev/S6`; S7-CAT itself needs nothing from S6) |
| Risk / build / review | low / `builder-light` (Sonnet) / `task-reviewer-light` (Sonnet) · 1.0 d |
| Reserved | ADR-114–115 · OI-271–275 · RC-236–238 · migration 0045 |
| Brief status | DRAFT — needs card D-1 (MCU families); real rows wait for the datasheets |

## Goal
J.2: device capability as knowledge, package type MCU_CATALOGUE (MM-04.09, content owner MOD-10), versioned by device
and **silicon revision** with errata. MM-10.09 toolchain registry: compiler, version, flags, linked to lockfile E
runtime pins where it applies.

## Scope in (sources)
- J.2 entities `mcu_device`, `mcu_silicon_revision` (errata: peripheral, condition, workaround, severity),
  `mcu_package_pin`, `mcu_pin_function`, `mcu_peripheral` (capabilities JSON validated per type), `mcu_clock_tree`,
  `mcu_memory`, `mcu_interconnect` (timer→ADC trigger matrix, comparator→break routing). JSON schema in
  `contracts/schemas/domain/mcu_catalogue.schema.json` (new).
- Provenance on every fact (document, revision, section), spec-fact review lifecycle (Part H). Rows from the owner's
  datasheets only; until then one FIXTURE device per family, labelled FIXTURE, with values marked FIXTURE (no copied or
  invented vendor numbers).
- Loader publishes through the existing package pipeline; `DEVICE_REVISION_UNKNOWN` for an unknown silicon revision.
- `fw.toolchain` registry (name, version, target, flags hash); routes `GET /mcu-devices`, `GET /toolchains`.

## Scope out
Allocation (S7-ALLOC), builds (S7-BUILD), CMSIS-SVD import (later, licence-dependent).

## Files
`packages/mcu/*.json`, `src/peep/knowledge/mcu_catalogue.py`, `src/peep/firmware/{catalogue,toolchain}.py`,
`src/peep/api/routes/firmware.py` (catalogue block), migration 0045, `tests/contracts/test_s7cat_*.py`,
`tests/db/test_s7cat_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 a value without provenance or FIXTURE label | LS-05 | `tests/contracts/test_s7cat_packages.py::test_every_fact_has_source_or_fixture_label` | package files | each fact has a source ref or `FIXTURE` |
| KB-2 errata ignored per silicon revision | LS-21 | `tests/db/test_s7cat_api.py::test_two_silicon_revisions_differ_in_errata` | GET device@rev | errata lists differ as declared |
| KB-3 unknown silicon revision defaulted to latest | LS-10 | `...::test_unknown_silicon_revision_refused` | GET | `DEVICE_REVISION_UNKNOWN` |
| KB-4 capability JSON not validated | LS-12 | `tests/contracts/test_s7cat_packages.py::test_bad_capability_shape_rejected` | loader | schema error |
| KB-5 package hash depends on key order | LS-03 | `...::test_catalogue_hash_stable_under_reorder` | loader | same hash |

## Probes
P1, P2 (capabilities at limits), P6 (republish same version).

## Done when
1. Two families loaded (FIXTURE or real), each with ≥ 2 silicon revisions and one erratum.
2. Five shared tests pass; planted defects KILLED; OD-009 row updated with the owner answer.
