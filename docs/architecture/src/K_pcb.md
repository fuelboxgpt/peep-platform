# Part K — PCB and manufacturing integration

PCB layout and manufacturing release are phased (Phase F, Part S). Their data model and interfaces are defined now so that schematic, BOM and firmware integrate with them from the start (v2.3 §15.1). PEEP does not claim automatic production-PCB generation (v2.3 §8.1, REV §13.4).

## K.1 MOD-11 PCB & Manufacturing — module specification

| Field | Specification |
|---|---|
| Purpose | Carry engineering constraints to the board design, ingest DRC/DFM/DFT results and manufacturing outputs, and manage manufacturing release packages |
| Responsibilities | PCB design records linked to electrical designs; stack-up; footprint and pad mapping; constraint sets (electrical, creepage/clearance inputs, thermal, EMC, mechanical, manufacturing, assembly, test); DRC/DFM/DFT result ingestion; manufacturing package assembly and verification; PCB revision mapping |
| Internal components | MM-11.01 PCB design repository · MM-11.02 Stack-up service · MM-11.03 Constraint-set compiler · MM-11.04 Creepage/clearance input resolver · MM-11.05 Report ingestion (DRC/DFM/DFT) · MM-11.06 Manufacturing package builder and verifier |
| Inputs | Electrical design (nets, net classes, isolation boundaries), component footprints (MOD-07), BOM (MOD-08), method outputs (currents, voltages, losses), standards inputs |
| Outputs | Constraint export (EDA rules), check reports, manufacturing release packages with manifests |
| Data owned | `pcb.*` (K.2) |
| Dependencies | MOD-09, MOD-07, MOD-08, MOD-16, MOD-14 |
| Interfaces | I-17 (new): `compile_constraints(ed_rev)`, `export_constraints(adapter)`, `ingest_report(kind, artifact)`, `build_manufacturing_package(pcb_rev)` |
| Error handling | `CREEPAGE_INPUT_MISSING`, `FOOTPRINT_PAD_MISMATCH`, `DRC_VIOLATION`, `PACKAGE_INCONSISTENT` |
| Lifecycle | PCB revision is CONTENT of the design revision; reports are RECORD kind; manufacturing package released only with a release record |
| Verification | T-PCB-01…08 |

## K.2 PCB data model

| Entity | Key attributes | Rules |
|---|---|---|
| `pcb.pcb_design` | id, electrical_design_id, native_project_artifact_id, board_outline_ref | One per PCBA electrical design |
| `pcb.stackup` | layers (order, type, copper weight [µm or oz with conversion], dielectric material and thickness, εr, Tg), finish, total thickness | Material properties are spec facts with source |
| `pcb.footprint_map` | component_revision_id, footprint ref (library@ver), pad ↔ symbol-pin map | Every symbol pin maps to ≥ 1 pad; pad count consistent (`FOOTPRINT_PAD_MISMATCH`) |
| `pcb.constraint_set` | id, pcb_design_id, version, rules (per net class), source refs | Compiled from net classes and method results |
| `pcb.placement_intent` | groups (power loop, gate driver near module, sensor near shunt), keep-outs, orientation hints | Advisory unless marked HARD |
| `pcb.report` (RECORD) | kind (DRC, DFM, DFT, IMPEDANCE), tool, version, rule set, artefact, summary, findings | — |
| `pcb.mfg_package` | Gerber/ODB++/IPC-2581, drill, BOM, pick-and-place, assembly drawings, stack-up, fabrication notes, test instructions, manifest with hashes | Consistency verified (K.6) |

## K.3 Electrical, power and gate-drive layout constraints

Constraints are compiled from model data, not typed by hand.

| Constraint | Derived from | Example rule |
|---|---|---|
| Conductor current capacity | Net RMS current from methods (G-01, G-07) per context, ambient | Minimum copper cross-section per net class; the formula and standard come from the rule package with edition (e.g. an IPC current-capacity chart), not invented |
| Commutation loop inductance target | Switching speed (di/dt from device data), allowed overshoot ΔV = L_loop·di/dt within TC-03 V_overshoot | L_loop ≤ V_overshoot,allowed / (di/dt)_max: a target handed to layout and verified by extraction or measurement |
| Gate-drive loop | Gate-driver placement, Kelvin connections (CTRL_REF tie, WP4A §8.2) | Gate and return routed as a pair; Kelvin source used |
| Current-sense routing | Shunt or sensor positions | Differential pair, no switching-node crossing |
| Analogue/digital separation | Power domains | Domain zoning, reference plane rules |

## K.4 Isolation, creepage and clearance — inputs, not universal values

PEEP never applies a universal creepage or clearance distance (C-10; v2.3 §8.5). For each isolation boundary the constraint resolver needs these **inputs**:

| Input | Source |
|---|---|
| Applicable standard and edition | Compliance authority (OI-013), e.g. product-safety standard for the product class |
| Working voltage (RMS and peak) across the boundary | Methods (envelope max), including transients |
| Transient / impulse withstand category (overvoltage category) | Installation and standard |
| Pollution degree | Product environment (OI-011) |
| Material group (CTI) of the PCB material | Stack-up material spec fact |
| Altitude | OI-011 (altitude correction factor from the standard) |
| Insulation type: functional, basic, supplementary, reinforced | Safety analysis |
| Coating or potting assumptions | Design decision |
| Frequency of the working voltage (high-frequency effects) | Methods |

The resolver looks up distances from a **rule package** that encodes the standard's tables, with the standard ID, edition and clause on every entry. The package must be authored and reviewed by the compliance authority. If any input is UNKNOWN the boundary's constraint is UNKNOWN and the finding is `CREEPAGE_INPUT_MISSING`. No guessed value is ever exported to the EDA tool.

## K.5 Thermal, EMC, DRC, DFM and DFT

* **Thermal.** Copper heat spreading, via arrays under hot components and keep-outs near capacitors are derived from losses (G-07, G-10) and component temperature limits. They are verified by thermal measurement or simulation (L-level evidence).
* **EMC.** Loop areas, return paths, filter placement and shielding intents are advisory constraints with reviewers. EMC compliance is verified only by testing (L8).
* **DRC.** Native DRC runs in the tool (`kicad-cli pcb drc --format json`). PEEP ingests the result and checks that the exported constraint set version equals the one compiled for this revision (stale constraints give a finding).
* **DFM and DFT.** These use manufacturer capability profiles (knowledge with source) and test-point coverage requirements from MOD-13 (production EOL coverage).

## K.6 Manufacturing data, revision and release

The manufacturing package verifier checks:

1. the BOM in the package equals the RELEASED BOM of the design revision (line by line);
2. pick-and-place refdes equals BOM refdes;
3. the Gerber/ODB++ revision equals the PCB revision hash recorded at the last sync;
4. the stack-up document equals `pcb.stackup`;
5. every file has a manifest hash;
6. DRC, DFM and DFT reports exist for the same native hash.

The package is immutable once a release record cites it (v2.3 §8.7).

## K.7 EDA integration

PCB integration uses the same adapter framework and three-way synchronisation as schematics (I.8). PEEP-owned fields are net classes, constraint values and footprint assignments. EDA-owned fields are placement and routing geometry. KiCad supports headless DRC and fabrication export; Altium uses governed manual export (REV §9.1).

## K.8 PCB acceptance tests

| ID | Test | Expected |
|---|---|---|
| T-PCB-01 | Compile constraints for an isolation boundary with UNKNOWN pollution degree | CREEPAGE_INPUT_MISSING; no value exported |
| T-PCB-02 | Footprint with 3 pads for 4-pin symbol | FOOTPRINT_PAD_MISMATCH |
| T-PCB-03 | Import DRC run against older constraint-set version | STALE_CONSTRAINTS finding |
| T-PCB-04 | Manufacturing package BOM ≠ RELEASED BOM | PACKAGE_INCONSISTENT |
| T-PCB-05 | Net RMS current increases after f_sw/component change | Copper-width constraint stale; impact report |
| T-PCB-06 | Commutation loop target computed from di/dt and V_os | Target value with sources |
| T-PCB-07 | Edit PCB record of FROZEN revision | REVISION_FROZEN |
| T-PCB-08 | Package file hash altered after release | ARTIFACT_HASH_MISMATCH; quarantine |
