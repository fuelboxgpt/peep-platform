# Part I — Schematic and electrical design

Schematic engineering is a mandatory first-class capability (ACCEPTED, v2.3 §15.1). PEEP owns the **canonical electrical design model**, meaning the engineering intent and its relationships. The native EDA project owns the editing semantics, graphics and placement (v2.3 §8.2, §15.8). Generating or exporting a schematic file is never evidence of electrical correctness (C-11; v2.3 §15.6).

## I.1 MOD-09 Electrical Design & Schematic — module specification

| Field | Specification |
|---|---|
| Purpose | Canonical, revisioned electrical design linked to topology nets, component assignments, BOM lines, MCU pin allocations, firmware interfaces, PCB constraints and tests |
| Responsibilities | Electrical design revisions; hierarchical sheets and blocks; symbol libraries (knowledge) and instances; pins with electrical types; nets, labels and net classes; power domains and isolation boundaries; connectors; refdes allocation; design rules; ERC (native results ingested, plus PEEP semantic checks); cross-probing; EDA mapping and synchronisation; lossy-mapping detection; scaffold generation |
| Internal components | MM-09.01 Electrical design repository · MM-09.02 Symbol/library service · MM-09.03 Refdes allocator · MM-09.04 Connectivity engine (netlist from model) · MM-09.05 Semantic ERC (PEEP rules) · MM-09.06 ERC ingestion · MM-09.07 EDA mapper and 3-way synchroniser · MM-09.08 Scaffold generator · MM-09.09 Cross-probe index |
| Inputs | Topology nets and objects (MOD-05), component revisions with symbol/footprint/pin maps (MOD-07), BOM (MOD-08), MCU allocation (MOD-10), native EDA artefacts (MOD-16) |
| Outputs | Electrical design revision; netlist; ERC report; sync and conflict reports; scaffold project; cross-probe links |
| Data owned | `sch.*` tables (I.3) and the symbol library package content (knowledge, MOD-04 type SYMBOL_LIBRARY) |
| Dependencies | MOD-05, MOD-07, MOD-08, MOD-16, MOD-14 |
| Interfaces | I-15 (new) (I.9) |
| Error handling | `LOSSY_MAPPING`, `SYNC_CONFLICT`, `PIN_MAP_MISMATCH`, `ERC_VIOLATION`, `NET_REALISATION_MISMATCH`, `ISOLATION_BOUNDARY_VIOLATION` |
| Lifecycle | Electrical design revision is CONTENT of a design revision; native EDA revisions are mapped by hash |
| Performance | 20,000-pin design imported and diffed in < 60 s |
| Security | Native EDA files are untrusted input, parsed in sandboxed workers |
| Verification | T-SCH-01…12 (I.12) |

## I.2 Canonical electrical design model — concepts

| Concept | Definition |
|---|---|
| ElectricalDesign | The electrical design of one assembly (typically a PCBA or a wiring harness) within a design revision |
| Sheet | A schematic page; belongs to one hierarchical block |
| HierBlock | A reusable or instantiated hierarchical block. Its *sheet ports* are its interface. Instances of the same block definition share structure (multi-channel designs such as 3 phases or 6 gate drivers) |
| SymbolDefinition | Library symbol (knowledge) with pins, each pin having a number, name, electrical type and optional functional role (e.g. `CTRL`, `CTRL_REF`, `HV`) |
| SymbolInstance | A placed symbol: refdes, symbol definition, component revision (or unassigned), unit (for multi-unit parts), DNP flag |
| PinInstance | A pin of a symbol instance; carries its electrical type |
| SchNet | A connected set of pins after resolving labels, hierarchy and power symbols; has a name, net class and power domain |
| NetLabel / PowerSymbol | Naming constructs resolved by the connectivity engine |
| PowerDomain | A named supply domain (HV_DC, 15V_GD_HI_A, 3V3_MCU, …), with nominal voltage, reference net and isolation group |
| IsolationBoundary | Declared boundary between isolation groups. Crossings are allowed only through objects flagged as barrier components (isolators, transformers, gate drivers with isolation rating) |
| Connector | A symbol with connector role, pin-to-signal map and mate reference (cable/harness) |
| NetClass | A rule group (current, voltage class, impedance, creepage/clearance inputs, routing intent) assigned to nets |
| DesignRule | Electrical rules (pin-type compatibility matrix, required pull-ups, unused-pin policy) from a rule package |

**Pin electrical types (normative set).** INPUT, OUTPUT, BIDIRECTIONAL, TRISTATE, PASSIVE, POWER_IN, POWER_OUT, OPEN_COLLECTOR, OPEN_EMITTER, NO_CONNECT, ANALOG_IN, ANALOG_OUT, UNSPECIFIED. The mapping to KiCad and Altium types is declared in the adapter manifest. Lossy cases are flagged, for example ANALOG_IN maps to PASSIVE in some tools.

## I.3 Data model (logical schema)

| Table | Key columns | Integrity rules |
|---|---|---|
| `sch.electrical_design` | id (registry kind ELECTRICAL_DESIGN), design_revision_id, assembly_item_id (BOM), name, native_project_artifact_id, sync_snapshot_id | One per assembly per revision |
| `sch.hier_block_def` | id, electrical_design_id, name, sheet_port set | Unique name per design |
| `sch.hier_block_inst` | id, block_def_id, parent_block_inst_id, instance_path (`/GD[A]/HI`) | Path unique; parent same design |
| `sch.sheet` | id, block_def_id, page_no, title | — |
| `sch.symbol_instance` | id (kind SYMBOL_INSTANCE), electrical_design_id, block_inst_id, refdes, symbol_def_ref (package@ver), component_revision_id NULL, unit, dnp, design_object_id NULL (link to topology position) | Refdes unique per electrical design (excluding units of the same part); component revision must provide a pin map matching the symbol (FK to `comp.pin_map` for (component_revision, symbol_def)) |
| `sch.pin_instance` | symbol_instance_id, pin_number, pin_name, electrical_type, functional_role | PK (symbol_instance_id, pin_number) |
| `sch.net` | id (kind SCH_NET), electrical_design_id, name, net_class_id, power_domain_id, topology_net_id NULL | Unique name per design after hierarchy resolution |
| `sch.net_member` | net_id, symbol_instance_id, pin_number | PK (symbol_instance_id, pin_number): a pin is on at most one net (mirror of T-1) |
| `sch.power_domain` | id, name, v_nom, reference_net_id, isolation_group | — |
| `sch.isolation_boundary` | id, group_a, group_b, barrier_symbol_instance_ids, required_insulation (input to Part K) | — |
| `sch.net_class` | id, name, rules (current, voltage class, impedance target, creepage inputs ref) | — |
| `sch.no_connect` | symbol_instance_id, pin_number, reason, actor | Pin must not be in `net_member` |
| `sch.erc_result` | id (RECORD), electrical_design_id, tool, tool_version, ruleset_version, artifact_id, summary | RECORD kind |
| `sch.erc_finding` | erc_result_id, code, severity, location (refdes/pin/net), waived_by NULL | — |
| `sch.eda_mapping` | electrical_design_id, peep_entity_id, eda_object_uuid, eda_kind, eda_name | Unique per (design, eda_object_uuid) |
| `sch.sync_snapshot` | id, electrical_design_id, native_hash, canonical_hash, created_at | Base for 3-way merge |

The ER view of these tables in relation to the BOM, MCU allocation and topology is Figure D07b.

![D07b — Product-development domains ER view: requirements, constraints, components, BOM, schematic, MCU allocation, firmware, tests and evidence.](../img/D07b_er_domains.png){width=17.0cm}

## I.4 Hierarchy, sheets and blocks

Hierarchy is mandatory for repeated channels: three gate-drive channel pairs, three current-sense channels. A block definition is instantiated N times, and instance paths parallel topology paths where a block realises a topology object. For example, block instance `/GD[A]/HI` realises `sys/inverter[1]/leg[A]/S_hi` (gate drive). This makes cross-probing deterministic.

## I.5 Relationship to topology nets, components and BOM

**Net realisation.** A topology power net, for example `sys/inverter[1]#MID[A]`, is realised by one or more SchNets in the electrical designs of the assemblies that carry it: the power-module busbar, the gate-drive PCBA's MID sense connection. `sch.net.topology_net_id` records the realisation. Semantic check SC-04 verifies that every topology net with schematic-relevant members has a realisation, and that two SchNets realising distinct topology nets are not shorted.

**Component and BOM.** A symbol instance with a component revision must:

* have a pin map compatible with its symbol (`PIN_MAP_MISMATCH` otherwise);
* appear as exactly one BOM line refdes (Part H validation).

A symbol instance realising a topology position (`design_object_id`) must use the component revision assigned to that position (`ASSIGNMENT_MISMATCH`).

**MCU pins.** MCU symbol pins are linked to `fw.pin_allocation` rows (Part J). Net names on allocated pins must match the allocation's signal name (`PIN_ALLOCATION_MISMATCH`).

## I.6 Power domains, isolation boundaries and connectors

Each net belongs to exactly one power domain and isolation group. Crossing an isolation boundary requires a barrier component whose isolation rating is a spec fact. The required insulation (basic, supplementary, reinforced) and working voltage are inputs from the safety analysis and the applicable standard (OI-013). They are never invented (C-10). Connectors carry a pin-to-signal map, and mating connectors form a harness or interconnect object so that cross-assembly nets are traceable.

## I.7 Electrical rule check (ERC)

ERC has two layers.

1. **Native ERC** is run by the EDA tool (`kicad-cli sch erc` with a JSON report, or an Altium export package). PEEP ingests it as an `erc_result` with tool version and rule set.
2. **PEEP semantic checks** use knowledge that native tools do not have:

| Code | Rule |
|---|---|
| SC-01 | Pin-type compatibility per the rule package matrix (e.g. two OUTPUT pins on one net is an error unless declared open-drain) |
| SC-02 | Every POWER_IN pin has a driven supply in its declared domain |
| SC-03 | Net crosses isolation groups only through declared barrier components |
| SC-04 | Topology-net realisation consistency (I.5) |
| SC-05 | Symbol ↔ component pin-map consistency |
| SC-06 | Gate-drive reference: each gate net's reference (Kelvin emitter or source) belongs to the same isolation group as the driver output (mirrors CV-10) |
| SC-07 | MCU pin allocation consistency (Part J) |
| SC-08 | Unused-pin policy (e.g. unused MCU inputs tied or configured per rule) |
| SC-09 | No-connect pins are not connected |
| SC-10 | Net class assigned to every HV net; creepage inputs present for every isolation boundary |

**Status semantics.** ERC PASS means only that no rule fired. It is evidence of rule compliance at fidelity L0, not electrical correctness. The critical review items of v2.3 §8.4 (gate-drive loops, current-sense placement intent, isolation boundary, precharge and discharge paths, interlocks, safe-state behaviour) remain human review items with records.

## I.8 EDA adapters, import/export, synchronisation and lossy mapping

![D15 — Schematic data model and EDA integration. PEEP owns intent and relationships; the native project owns editing and graphics.](../img/D15_schematic_eda.png){width=17.0cm}

**Ownership split (DR-022, APPROVED by the owner 2026-12-18, answer A-72).**

| Field class | Owner | Sync direction |
|---|---|---|
| Component identity (component revision, MPN), net class, power domain, isolation group, topology realisation, refdes reservations for topology positions | PEEP | PEEP → EDA |
| Placement, graphics, wire geometry, sheet layout, cosmetic properties | EDA | not synced (hash only) |
| Connectivity (which pins on which net), symbol presence, refdes values, DNP | Shared | 3-way merge |

**Synchronisation algorithm (3-way, never silent).**

```text
function sync_import(ED, native_project):
    theirs = parse_native(native_project)            # sandboxed; via adapter
    base   = ED.sync_snapshot.canonical               # last agreed state
    ours   = current_canonical(ED)
    changes = diff3(base, ours, theirs)
    for c in changes:
        if c.field_class == EDA_OWNED: ignore (hash updated)
        elif c.changed_only_in(theirs): accept_candidate(c)
        elif c.changed_only_in(ours): keep (export pending)
        elif equal(ours, theirs): keep
        else: conflict(c)                             # reported, never auto-resolved
    lossy = adapter.capability.lossy_fields ∩ fields_present(ours)
    report = SyncReport(changes, conflicts, lossy)    # LOSSY_MAPPING warnings listed per field
    if conflicts: return report (no change)
    on engineer acceptance: apply in DRAFT; new sync_snapshot; ingest ERC; outbox event
```

![D15b — EDA synchronisation sequence with three-way diff and conflict reporting.](../img/D15b_eda_sync.png){width=17.0cm}

**Adapter capability manifest (example, KiCad 9).**

```yaml
adapter: kicad
versions: ">=9.0,<11.0"
operations:
  export_netlist: {cli: "kicad-cli sch export netlist --format kicadxml"}
  export_bom:     {cli: "kicad-cli sch export bom"}
  run_erc:        {cli: "kicad-cli sch erc --format json"}
  run_drc:        {cli: "kicad-cli pcb drc --format json"}
  export_fab:     {cli: "kicad-cli pcb export gerbers|drill|ipc2581"}
  write_schematic: {method: s-expression file generation, scope: SCAFFOLD_ONLY}
supported_fields: [refdes, value, footprint, mpn(field), netname, netclass, pin_type, dnp]
lossy_fields:
  - {field: pin_type.ANALOG_IN, maps_to: passive, severity: WARNING}
  - {field: isolation_group, maps_to: custom field text, severity: INFO}
  - {field: topology_realisation, maps_to: custom field text, severity: INFO}
limits: [IPC API requires running GUI in KiCad 9/10; not used headless]
```

The KiCad automation surface is taken from REV §9.1. Altium is a governed manual path: PEEP provides an export script and checklist, the engineer runs it inside Altium, and PEEP validates the uploaded package by hashes, expected files and parsed schema before accepting it with status IMPORTED_MANUAL (REV §9.3).

## I.9 Interface definitions (I-15)

| Operation | Input | Output | Errors |
|---|---|---|---|
| `create_electrical_design(rev, assembly_item, template?)` | design revision (DRAFT), BOM item | ED id | `REVISION_FROZEN` |
| `import_native(ed, artifact, adapter, options)` | native project artefact | job id → SyncReport | `ADAPTER_CAPABILITY_MISSING`, `SYNC_CONFLICT` |
| `accept_sync(ed, report_id, expected_revision)` | report | new ED state | `REVISION_CONFLICT` |
| `export_native(ed, adapter, scope)` | ED | job id → artefact + lossy report | `LOSSY_MAPPING` (warning) |
| `generate_scaffold(ed, from_topology_paths, block_templates)` | topology paths | scaffold artefact (status GENERATED) | — |
| `run_semantic_checks(ed)` | — | findings SC-01…10 | — |
| `ingest_erc(ed, artifact)` | ERC JSON | erc_result | `ARTIFACT_HASH_MISMATCH` |
| `cross_probe(entity_ref)` | any of refdes, net, topology path, BOM line, MCU pin, firmware signal | linked entities across domains | `NOT_FOUND` |

## I.10 Schematic generation boundaries (resolution of CONFLICT CF-I1)

**The conflict.** REV §13.4 lists "automatic schematic or PCB generation for power stages" as a feature to avoid, and §16.3 excludes schematic generation from the first release. v2.3 §15.7 permits scaffolding generation where justified, and WP15 makes schematic capability mandatory.

**Resolution (DR-021, APPROVED by the owner 2026-12-18, answer A-72).** PEEP generates **scaffolds only**. Scaffolds include hierarchical block structure from topology objects, symbol placeholders bound to assigned components, net names from topology nets, net classes, power domains and refdes reservations. A scaffold has artefact maturity GENERATED and status "not electrically reviewed". It cannot be cited as evidence until an electrical engineer completes and reviews it in the EDA tool and PEEP has re-imported and checked it. Neither power-stage layout nor complete auxiliary circuitry (gate-drive supplies, sensing conditioning, protection) is generated. These are designed by engineers, possibly from reviewed reference blocks stored as knowledge. The capability stays first-class: the model, synchronisation, checks and traceability are mandatory. Only automatic *design* is excluded.

## I.11 Revision and approval

* An electrical design revision is CONTENT of its design revision and is frozen with it.
* The native project artefact hash at each sync is recorded.
* Schematic review is a review item on the electrical design revision, with findings, dispositions and a reviewer other than the author.
* Release gates follow v2.3 §8.7: schematic review, ERC independent of the author, and safety/isolation review.

## I.12 Schematic acceptance tests

| ID | Test | Expected |
|---|---|---|
| T-SCH-01 | Import KiCad gate-drive design (FIXTURE) | Symbols, pins, nets, refdes parsed; ERC ingested with tool version |
| T-SCH-02 | Re-import after a net rename in KiCad | 1 change (theirs-only), accepted |
| T-SCH-03 | Change net class in PEEP and in KiCad differently | SYNC_CONFLICT, no auto-resolution |
| T-SCH-04 | Export with ANALOG_IN pins to KiCad | LOSSY_MAPPING warning listed |
| T-SCH-05 | Symbol bound to component with incompatible pin map | PIN_MAP_MISMATCH |
| T-SCH-06 | Gate net whose reference is in another isolation group | SC-06 finding |
| T-SCH-07 | Topology net MID[A] realised by two SchNets that are shorted to P | SC-04 / NET_REALISATION_MISMATCH |
| T-SCH-08 | Symbol realising `leg[A]/S_hi` uses a different component than assigned | ASSIGNMENT_MISMATCH |
| T-SCH-09 | Cross-probe from refdes U3 | Returns topology path, BOM line, MCU pin and firmware signal (where linked) |
| T-SCH-10 | Generate scaffold for 2L stage gate drive | Artefact GENERATED; cannot be cited as evidence (EVIDENCE_NOT_REVIEWED) |
| T-SCH-11 | Edit electrical design of a FROZEN revision | REVISION_FROZEN |
| T-SCH-12 | Altium manual package missing ERC report | Import rejected (expected file absent) |
