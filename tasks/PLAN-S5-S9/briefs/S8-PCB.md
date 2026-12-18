# S8-PCB — PCB constraint compiler, report ingestion, manufacturing package, XG-5

| Field | Value |
|---|---|
| Stage / stream | S8 / B |
| Branch | `task/S8-PCB` from `dev/S8` with `dev/S6` (after S6-REVIEW) merged forward |
| Risk / build / review | high / `builder` (Opus) / `task-reviewer` (Opus) · 1.5 d |
| Reserved | ADR-124–125 · OI-296–300 · RC-251–253 · migrations 0054–0055 |
| Brief status | DRAFT — needs card B-4 (creepage source, commutation loops) |

## Goal
MOD-11 (K.1): carry constraints to the board design, ingest DRC/DFM/DFT reports and assemble a verified manufacturing
package. XG-5: the constraint set is compiled from the current design revision and the PCB report references it.

## Scope in (sources)
- K.2 tables `pcb.pcb_design`, `stackup` (materials as spec facts with source), `footprint_map`
  (`FOOTPRINT_PAD_MISMATCH`, T-PCB-02), `constraint_set` (versioned), `placement_intent`, `report` (RECORD),
  `mfg_package`.
- MM-11.03 compiler: net classes from S6-SCH + method outputs (RMS current → copper-width constraint; stale on change,
  T-PCB-05); commutation-loop target from di/dt and V_os with sources (T-PCB-06, OD-10 per card B-4).
- MM-11.04 creepage resolver (K.4, DR-028): inputs only; a rule package encoding the standard's tables with standard,
  edition and clause on every entry, authored from the owner's licensed copy; any UNKNOWN input →
  `CREEPAGE_INPUT_MISSING`, no value exported (T-PCB-01). Until the owner's table arrives the package holds FIXTURE rows
  only, labelled FIXTURE.
- MM-11.05 report ingestion via S6-INTEG; report against an older constraint version → `STALE_CONSTRAINTS` (T-PCB-03).
- MM-11.06 package builder/verifier: manifest with hashes; BOM ≠ RELEASED BOM → `PACKAGE_INCONSISTENT` (T-PCB-04,
  using the S6-BOM PROTOTYPE/RELEASED kinds); hash altered after release → `ARTIFACT_HASH_MISMATCH`, quarantine
  (T-PCB-08); frozen edit → REVISION_FROZEN (T-PCB-07).

## Scope out
Layout, autorouting, Gerber generation (packages are assembled from uploaded files).

## Files
`src/peep/pcb/**`, `packages/rules/creepage_*.json` (FIXTURE until real), routes `pcb.py`, migrations 0054–0055,
`tests/db/test_s8pcb_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 UNKNOWN creepage input gives a distance | LS-10 | `tests/db/test_s8pcb_api.py::test_unknown_pollution_degree_exports_nothing` | compile + export | `CREEPAGE_INPUT_MISSING`; export has no value |
| KB-2 rule entry without standard/edition/clause | LS-05 | `tests/contracts/test_s8pcb_packages.py::test_every_creepage_entry_has_clause` | package | all entries cited or FIXTURE |
| KB-3 interpolation/extrapolation beyond the table | LS-02 | `...::test_working_voltage_above_table_is_out_of_range` | compile | refused, never extrapolated |
| KB-4 stale constraint set accepted | LS-03 | `...::test_report_on_old_constraint_version_is_stale` | ingest DRC | `STALE_CONSTRAINTS` |
| KB-5 package hash check bypass | LS-14 | `...::test_altered_package_file_quarantined` | tamper after release | `ARTIFACT_HASH_MISMATCH` |
| KB-6 unit error in copper weight (oz/µm) | LS-02 | `...::test_copper_weight_conversion` | stack-up PUT | stored in µm with source |
| KB-7 tenant leak | LS-04 | `...::test_second_tenant_cannot_read_pcb` | GET | 404 |

## Probes
P1, P2, P3 (f_sw change → copper width stale), P4, P7 (one creepage lookup by hand from the FIXTURE table), P8.

## Done when
1. T-PCB-01…08 pass; XG-5 check listed in release checks.
2. Seven shared tests pass; planted defects KILLED; DR-028, OD-10 rows from the owner answer.
