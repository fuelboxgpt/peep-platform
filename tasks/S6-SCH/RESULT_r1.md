# S6-SCH — result report, round 1 (builder; claims, not approval)

Branch `task/S6-SCH` (from `dev/S6` = `3278c2f`). Builder: `builder` agent (Opus). Brief: `TASK_BRIEF.md`; owner answers
and builder proposals: `DECISIONS.md` (A-72, A-75, A-69; S6SCH-N-01…N-19, all PROPOSED).

## 1. What is built

| Area | Files |
|---|---|
| Migrations | `migrations/sql/0041_s6sch_pin_map.sql` (comp.pin_map, comp.footprint, package type SYMBOL_LIBRARY), `0042_s6sch_schematic.sql` (role `peep_sch`, owner value SCH, schema `sch` with the 15 CONTENT tables of I.3 + `isolation_barrier`, RECORD tables `erc_result`, `erc_finding`, `scaffold`, five registry kinds, the scaffold citation guard on `wp2.trace_link`); wrappers `migrations/versions/0041…`, `0042…` (0041 revises 0031) |
| MM-09.01 repository, 09.03 refdes, 09.04 connectivity | `src/peep/schematic/service.py` |
| MM-09.02 symbol library (knowledge) | `src/peep/knowledge/symbol_library.py`, `contracts/schemas/domain/symbol_library.schema.json` (+ examples), `packages/symbols/sym.fixture@1.0.0.json` (FIXTURE) |
| Pin maps and footprints (OI-150, I-13) | `src/peep/components/pinmap.py` |
| MM-09.05 SC-01…SC-10, XG-1 | `src/peep/schematic/checks.py` |
| MM-09.06 ERC ingestion (A-75) | `src/peep/schematic/erc.py` |
| MM-09.08 scaffold (DR-021) | `src/peep/schematic/scaffold.py` |
| MM-09.09 cross-probe | `src/peep/schematic/crossprobe.py` |
| Revision content, copy, section A, XG-1 at freeze | `src/peep/schematic/revision_port.py`; hooks in `src/peep/revision/content.py`, `service.py`, `lockfile.py`; WP4A read functions appended to `src/peep/design_model/revision_port.py` |
| API (32 NEW routes) | `src/peep/api/routes/schematic.py`, `models_schematic.py`, `app.py`; OpenAPI regenerated |
| Read-only page (A-68) | `ui/src/pages/Schematic.tsx` (`#/revisions/{id}/schematic`), route/App/api/Variant link |
| Records | `DECISIONS.md`, this file; register DR-021, DR-022 APPROVED (A-72), OI-150 CLOSED, ADR-110 PROPOSED, RC-029 consequence; `docs/adr/DR-021.md`, `DR-022.md`, `ADR-110-…md`; `docs/architecture/src/I_schematic.md` status words |

## 2. Done-when (brief) and requirement checklist

| Item | Source | Implementing | Test | State |
|---|---|---|---|---|
| T-SCH-05 PIN_MAP_MISMATCH | I.12, I.5 | `pinmap.pin_map_problems`, `service.pin_map_check`, FK `symbol_instance_pin_map_fkey` | `test_tsch05_…` | met |
| T-SCH-06 SC-06 | I.12, I.7 | `checks.sc06` | `test_gate_net_reference_other_isolation_group_is_sc06` | met |
| T-SCH-07 SC-04 / NET_REALISATION_MISMATCH | I.12, I.5 | `checks.sc04` | `test_tsch07_…` | met |
| T-SCH-08 ASSIGNMENT_MISMATCH | I.12, I.5 | `service.assignment_check`, `checks.sc05` | `test_tsch08_…` | met |
| T-SCH-09 cross-probe "where linked" | I.12, I.9 | `crossprobe.py` | `test_tsch09_…` | met; BOM/MCU/firmware links NOT_AVAILABLE until S6-BOMSCH / S7-ALLOC (N-10) |
| T-SCH-10 scaffold not evidence | I.12, I.10 | `scaffold.py`, trigger `sch.tr_scaffold_not_evidence` | `test_scaffold_cannot_be_cited` | met |
| T-SCH-11 REVISION_FROZEN | I.12, I.11 | `service.editable` + tr3 | `test_tsch11_…` | met |
| Seven shared tests pass; planted defects KILLED | brief | — | §4 | met (X-10 survives by design, §4) |
| DR-021, DR-022 rows from the owner answer; OI-150 closed with tests | brief | register | `tests/contracts/test_registers_in_sync.py` | met |
| I.3 tables `sch.electrical_design` … `sch.sync_snapshot` | I.3 | 0042 | KB-2, KB-5 | met; `assembly_item_id` as text `assembly_ref` (N-18) |
| Registry kinds ELECTRICAL_DESIGN, SCH_NET, SYMBOL_INSTANCE | brief | 0042 | KB-2 (copy) | met (+ ERC_RESULT, SCH_SCAFFOLD RECORD) |
| I.2 pin electrical types (normative set) | I.2 | CHECK + schema enum | schema examples | met |
| SC-01…SC-10; ERC PASS = no rule fired (L0) | I.7 | `checks.py` | `test_clean_design_passes…`, `test_rules_sc01…`, KB-3, KB-7, T-SCH-07 | met; SC-07 hook NOT_EVALUATED (N-06) |
| ERC ingestion with tool version; ARTIFACT_HASH_MISMATCH | I.7, I.9, A-75 | `erc.py` | `test_erc_report_…` (2) | met |
| XG-1 as a freeze check (PROTOTYPE) | brief, P_traceability | `checks.xg1_findings`, `revision/service.py` | `test_xg1_is_reported_at_working_freeze_and_blocks_release` | met as N-07 (no PROTOTYPE class exists) |
| I.4 hierarchy, sheets | I.4 | `add_block`, `add_block_instance`; `sch.sheet` table | — | **block routes not tested**; no sheet route (table only) |
| I.11 schematic review item | I.11 | the PH-05 review service takes any registry subject | — | **not tested** in this package |
| I.1 performance "20,000-pin design … < 60 s" | I.1 | — | — | **not measured** (import is S6-KICAD); `GET /electrical-designs/{id}` is not paged (LS-20) |
| I-15 import_native, accept_sync, export_native; T-SCH-01…04, 12 | I.9 | — | — | out of scope (S6-KICAD / S6-INTEG, brief "Scope out") |

## 3. Pre-hand-over checks

**Author self-check (tasks/README.md 1–5).** (1) Every brief row checked against I.1–I.12 and P XG-1; departures are
N-rows. (2) Claims in this file checked against the code and the test run below. (3) Every test goes through the HTTP
API or the service against PostgreSQL; database rules are also tried directly as the module role. (4) A-72, A-75, A-69
applied as written (DECISIONS.md table). (5) Sweep: the defect class "UNKNOWN treated as pass" swept across the ten
rules (each reads UNKNOWN as a finding); "status word copies" swept (I_schematic.md, RC-029, register rows).

**Shared tests first.** The seven shared tests run against the base commit `3278c2f` with only the test file added
fail at collection (`ModuleNotFoundError: peep.knowledge.symbol_library`): "1 error during collection".

**Probes.**

| Probe | Real output (through the API) |
|---|---|
| P1 UNKNOWN input | domain without voltage class: SC-10 finding `severity UNKNOWN`, "net AUX_5V: the voltage class of domain AUX is UNKNOWN"; reference net without isolation group: SC-06 `UNKNOWN` (tests KB-7, KB-3); ERC report without `kicad_version`: `422 ERC_REPORT_INVALID` "kicad_version (the tool version) is missing or empty" |
| P3 change after the fact | net DC_P realising `sys/inverter[1]#P`; after the DC-link port binding: `topology_net_current: false`, SC-04 "net DC_P realises sys/inverter[1]#P, now merged into sys#pos[dclink-1-DC_2W] (realisation stale)", XG-1 fails; setting the path again clears it (`test_realisation_goes_stale…`) |
| P6 API boundaries | other tenant `404 RESOURCE_NOT_FOUND` / `404 REVISION_NOT_FOUND`; IN_REVIEW `409 REVISION_NOT_EDITABLE` "revision … is IN_REVIEW"; FROZEN `409 REVISION_FROZEN`; stale If-Match `409 REVISION_CONFLICT`; duplicates `409 RESOURCE_EXISTS`; AI actor `STATUS_NOT_PERMITTED` |
| P8 seams | assignment ⇄ symbol: `422 ASSIGNMENT_MISMATCH` "sys/inverter[1]/leg[A]/S_hi is assigned component revision aca8…; the symbol uses 6df9…", re-assignment later → SC-05 ASSIGNMENT_MISMATCH finding; topology net ⇄ sch net: T-SCH-07 and P3; lockfile: `sym.fixture@1.0.0` in section A after submit |
| P5/LS-16 migration on data | database at 0031 with a tenant and a DRAFT revision, upgraded to 0042: "version 0042", entity kinds 23 → 28, revision kept DRAFT, role `peep_sch` NOLOGIN, no BYPASSRLS |

**Planted-bug check** (`git archive HEAD | tar -x -C /tmp/plant-<n>`, one single-line change each, the named test with
`-x`; script outside the repository).

| # | Plant | Result | First failing test |
|---|---|---|---|
| KB-1a | service pre-check of a pin already on a net removed | KILLED | test_pin_cannot_join_two_nets |
| KB-1b | `net_member` PK widened by `net_id` | KILLED | test_pin_cannot_join_two_nets |
| KB-2a | electrical designs left out of the content serialisation | KILLED | test_schematic_edit_changes_hash_and_copies |
| KB-2b | schematic rows not copied to the child draft | KILLED | test_schematic_edit_changes_hash_and_copies |
| KB-3 | SC-06 group comparison disabled | KILLED | test_gate_net_reference_other_isolation_group_is_sc06 |
| KB-4 | EVIDENCED_BY dropped from the citation guard | KILLED | test_scaffold_cannot_be_cited |
| KB-5 | RLS not enabled on `sch.net` | KILLED | test_second_tenant_cannot_read_design |
| KB-6 | refdes allocator counts instead of taking the maximum | KILLED | ~~test_concurrent_refdes_allocation_unique~~ **corrected in round 2 (PR-S6-SCH-008): first failing test is `test_refdes_units_and_conflicts`; the concurrency test is killed by the lock removal (R08 / RESULT_r2 K6-R08)** |
| KB-7 | SC-10 net-class condition inverted | KILLED | test_hv_net_without_class_is_sc10 |
| X-1 | SC-04 split threshold > 2 | KILLED | test_tsch07_… |
| X-2 | SC-01 driver threshold > 2 | KILLED | test_rules_sc01_… |
| X-3 | ERC exclusions fire | KILLED | test_erc_report_ingested_… |
| X-4 | assignment check inverted | KILLED | test_tsch08_… |
| X-5 | pin-map check of extra pins removed | KILLED | test_tsch05_… |
| X-6 | stale realisation (merge) not detected | KILLED | test_realisation_goes_stale_… |
| X-7 | XG-1 "vice versa" on LV instead of HV nets | KILLED | test_xg1_is_reported_… |
| X-8 | SC-02 every POWER_IN counted as driven | KILLED | test_rules_sc01_… |
| X-9 | ERC sha256 comparison disabled | KILLED | test_erc_report_refusals |
| X-10 | service `require_draft` removed | SURVIVED | — the database trigger tr3 gives the same REVISION_FROZEN / REVISION_NOT_EDITABLE through the same path, so no public answer differs; the other layer is planted as X-11 |
| X-11 | tr3 on `sch.net` as RECORD instead of CONTENT | KILLED | test_tsch11_… |

**Tests run** (2 shared cores, so only the area's files; the full suite runs in CI on the PR, ADR-091):

* `ruff check src tests migrations tools` — All checks passed (pre-commit hook).
* `pytest -q tests/db/test_s6sch_api.py` — 21 passed in 31.5 s.
* `pytest -q tests/contracts tests/golden` — 1100 passed, 1 skipped, 1 failed:
  `tests/contracts/test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` — it
  fails the same way on the base commit `3278c2f` (dashboard plan phase list, `PH-05` at index 6; not touched here).
* `pytest -q tests/api` (with contracts/golden and this file) — 516 passed.
* Neighbours of the WP2 hooks: `tests/db/test_revision.py test_hardening.py test_s3comp_api.py test_baseline.py
  test_wp05_001_wt1_core.py` — 234 passed in 251 s.
* `python -m peep.api.openapi --check` — up to date. `ui`: `tsc --noEmit`, `eslint .` clean; `vitest run` 221 passed.
* Migration chain: one head 0042 (`tests/contracts/test_migration_heads.py`); register IDs only from the reserved block
  (ADR-110); `build_registers.py` regenerated.

**LESSONS self-check.** LS-01 (planted, §4), LS-02 (NaN/inf v_nom and a non-positive working voltage are refused by the service and the request schema; not covered by a test), LS-03 (serialisation
by name/path, sorted, no row UUIDs, RECORDs excluded; copy equal), LS-04 (second tenant, KB-5), LS-05 (departures as
N-rows), LS-06 (APPROVED only for A-72 items), LS-07 (status sweep), LS-08 (tests named in the commit), LS-09 (§2),
LS-10 (UNKNOWN never a pass), LS-11 (this file against the runs), LS-12 (inputs validated, catalogued codes),
LS-13 (refdes race, revision row lock), LS-14 (pin-on-two-nets, scaffold citation, pin map FK in service and DB),
LS-15 (page tested with stale, empty and refused data), LS-16 (migration on data), LS-19 (page renders text only),
LS-20 (ERC 10 MB / 20 000 violations; design read not paged — stated), LS-22 (file runs in ~32 s).

## 4. Open items for the lead

1. S6-INTEG hook-up of ERC ingestion once both packages are on `dev/S6` (N-09).
2. Merge-time: re-chain 0041's `down_revision` to the `dev/S6` head and update `test_migration_heads.py`; the CHECK
   widenings in 0041/0042 append their value, so order does not matter (N-02).
3. Not tested here: block/hierarchy routes, schematic review through the PH-05 review service, 20 000-pin performance.
