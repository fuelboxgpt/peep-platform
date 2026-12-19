# S6-SCH — Electrical design repository, semantic checks, scaffold, cross-probe

| Field | Value |
|---|---|
| Stage / stream | S6 / C |
| Branch | `task/S6-SCH` from `dev/S6` |
| Risk / build / review | high / `builder` (Opus) / `task-reviewer` (Opus) · 1.8 d |
| Reserved | ADR-110–111 · OI-261–265 · RC-230–232 · migrations 0041–0042 |
| Brief status | Owner decisions answered: C-1 (A-72), G-4 (A-69), C-2 (A-75); see `DECISIONS.md` |

## Goal
The canonical electrical design model of Part I as CONTENT of the design revision, with the PEEP semantic checks, ERC
ingestion, scaffold generation (scaffolds only) and the cross-probe index. The KiCad sync is S6-KICAD.

## Scope in (sources)
- I.3 tables `sch.electrical_design` … `sch.sync_snapshot` (sync tables created here, used by S6-KICAD); registry kinds
  ELECTRICAL_DESIGN, SYMBOL_INSTANCE, SCH_NET.
- MM-09.02 symbol library as knowledge package type SYMBOL_LIBRARY (FIXTURE symbols only); `comp.pin_map`,
  `comp.footprint` (OI-150) owned here; PIN_MAP_MISMATCH (T-SCH-05).
- MM-09.03 refdes allocator (unique per design); MM-09.04 connectivity/netlist; I.5 topology-net realisation
  (`topology_net_id`, REALISES) and ASSIGNMENT_MISMATCH (T-SCH-08).
- MM-09.05 SC-01…SC-10 (I.7); SC-07 is a hook filled by S7-ALLOC; T-SCH-06, -07. ERC PASS = "no rule fired" (L0).
- MM-09.06 ERC ingestion of a `kicad-cli sch erc` JSON report (file through S6-INTEG), tool version recorded.
- MM-09.08 scaffold (I.10, DR-021): artefact GENERATED, not citable as evidence (`EVIDENCE_NOT_REVIEWED`, T-SCH-10).
- MM-09.09 cross-probe (T-SCH-09: topology path, BOM line via port, MCU pin/firmware signal "where linked").
- Frozen revision → REVISION_FROZEN (T-SCH-11). XG-1 check (SC-04 on policy nets) as a freeze check for PROTOTYPE.

## Scope out
KiCad file parsing and 3-way sync (S6-KICAD); MCU pin data (S7); layout.

## Files
`src/peep/schematic/**`, `src/peep/components/pinmap.py`, `src/peep/knowledge/symbol_library.py`,
`src/peep/api/routes/schematic.py`, migrations 0041–0042, `packages/symbols/*` (FIXTURE), `tests/db/test_s6sch_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 a pin on two nets | LS-14 | `tests/db/test_s6sch_api.py::test_pin_cannot_join_two_nets` | API add member twice | refused by DB PK and service |
| KB-2 schematic not in revision hash / child copy | LS-03 | `...::test_schematic_edit_changes_hash_and_copies` | edit, freeze, child draft | hash differs; copy equal |
| KB-3 isolation crossing missed (SC-03/SC-06) | LS-02 | `...::test_gate_net_reference_other_isolation_group_is_sc06` | API check run | SC-06 finding names the net |
| KB-4 scaffold citable as evidence | LS-14 | `...::test_scaffold_cannot_be_cited` | link scaffold as evidence | `EVIDENCE_NOT_REVIEWED` |
| KB-5 cross-tenant symbol/net read | LS-04 | `...::test_second_tenant_cannot_read_design` | GET as tenant 2 | 404 |
| KB-6 refdes race | LS-13 | `...::test_concurrent_refdes_allocation_unique` | two parallel allocations | distinct refdes |
| KB-7 missing creepage inputs pass SC-10 | LS-10 | `...::test_hv_net_without_class_is_sc10` | check run | SC-10 finding, not PASS |

## Probes
P1, P3 (topology change → realisation stale), P6, P8 (assignment ⇄ symbol, topology net ⇄ sch net).

## Done when
1. T-SCH-05…T-SCH-11 pass through the API (T-SCH-01…04, 12 in S6-KICAD / S6-INTEG).
2. Seven shared tests pass; planted defects KILLED.
3. DR-021, DR-022 rows from the owner answer; OI-150 closed with tests.

## Owner decisions (answered before the build)
| Card | Answer | Record |
|---|---|---|
| C-1 | A-72: DR-021, DR-022, DR-024, DR-025 APPROVED as written | `DECISIONS.md` |
| G-4 | A-69: 2-level three-phase inverter on FIXTURE data; stage closes CONDITIONAL until real data | `DECISIONS.md` |
| C-2 | A-75: PEEP reads KiCad text files itself; KiCad ERC JSON made on the owner's PC with `kicad-cli sch erc` and uploaded; no KiCad in CI | `DECISIONS.md` |
