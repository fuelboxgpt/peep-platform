# Appendix C — Glossary

| Term | Meaning in this document |
|---|---|
| Bindable | A design element that parameter values can bind to: a design object, port instance or net instance (not a terminal) |
| CONTENT / RECORD | Mutability classes: CONTENT is immutable once its revision leaves DRAFT; RECORD is append-only |
| Context | The operating condition a value or result belongs to (DESIGN_WIDE, OPERATING_POINT, STUDY, …) |
| Design revision | A snapshot of a variant's engineering state (DRAFT → IN_REVIEW → FROZEN) |
| EDM | Engineering Design Model: product-specific instances |
| EKB (EKG) | Engineering Knowledge Base: versioned reusable knowledge packages (EKG is the legacy name) |
| Evidence | An immutable record binding an artefact hash to what it supports |
| FIXTURE | Illustrative data used in tests and worked examples; never manufacturer data |
| Fidelity | Model level L0 (rule of thumb) … L6 (measured) |
| Freeze | The transition of a design revision to FROZEN, under a freeze policy |
| K3 | Kleene three-valued logic (TRUE, FALSE, UNKNOWN) with a separate ERROR channel |
| Lockfile | Per-revision pins of packages, topologies, method resolutions, components and runtime (sections A–E) |
| Method/Model Package | The knowledge unit for computation: manifest, kernel, validity, applicability, tests |
| MUS | Minimal unsatisfiable set (MCU allocation diagnostics) |
| Outbox / inbox | Transactional event publication and consumer de-duplication |
| Scaffold | A generated starting point (schematic/PCB) that needs human completion and review |
| Solver group (SG) | A strongly connected set of methods solved together by fixed-point iteration |
| Stale | A derived record whose input fingerprint no longer matches the current state |
| Variant | A distinct product configuration within a product |

# Appendix D — Source index

| Citation form | Document | Revision / date | Treatment in this master |
|---|---|---|---|
| v2.3 § | PEEP Complete Architecture and Implementation Design Master | v2.3 | Baseline; reconciled item by item (Appendix A) |
| REV § | PEEP Independent Architecture & Design Review | 29-Nov-2026 | Findings accepted, refined or rejected with reasons |
| WP4A § | WP4A Topology meta-model specification | — | Retained in full with recorded corrections (Part F) |
| AIB § | Architecture Integration Baseline | Rev 1.1 | Integration authority for ownership and interfaces |
| CP § | Architecture Decision Closure Pack (OD-01, OD-03, OD-05, OD-14) | 29-Nov-2026 | PROPOSED closures carried, not approved |
| S1 § | S1 Implementation Readiness and Execution Specification | Rev 0.2 | S1 execution specification; D-1/D-2 carried |

External standards are referred to by name and series only (for example IEC 62040, IEC 62477-1). No clause values are reproduced, and none were checked in this revision: the applicable editions are an open issue (OI-013).

# Appendix E — Diagram index

The sources are in `diagrams/`: Mermaid `.mmd`, Graphviz `.dot`, and matplotlib `plots.py`. The rendered images are in `img/`.

| ID | Subject | Part | Source file |
|---|---|---|---|
| D01 | PEEP end-to-end product lifecycle | A | `D01_lifecycle.mmd` |
| D02 | Platform context | C | `D02_context.mmd` |
| D03 | Logical architecture by layer | C | `D03_logical.mmd` |
| D04 | Physical deployment | C | `D04_physical.mmd` |
| D05 | Engineering Knowledge Base concept model | B | `D05_ekb.mmd` |
| D06 | Engineering Design Model concept model | B | `D06_edm.mmd` |
| D07a | Canonical core entity-relationship model: revision scoping, the entity registry (OD-14) and lockfile sections | B | `D07a_er_core.mmd` |
| D07b | Product-development domains ER view: requirements, constraints, components, BOM, schematic, MCU allocation, firmware, tests and evidence | I | `D07b_er_domains.mmd` |
| D08 | Method/Model Package execution architecture | D | `D08_method_exec.mmd` |
| D09 | Propagation: a parameter change marks computational dependants stale; structural and trace joins extend the impact set into BOM, schematic, firmware, PCB, simulation and verification | P | `D09_propagation.mmd` |
| D10 | Topology meta-model (knowledge side) | F | `D10_topology_meta.mmd` |
| D11 | Instantiated 2L VSI stage: flattened power nets with member counts | F | `D11_2l_vsi.dot` |
| D12 | Instantiated 3L NPC leg[p] | F | `D12_npc.dot` |
| D13 | Engineering calculation execution flowchart with explicit failure exits | D | `D13_calc_flow.mmd` |
| D14 | Component selection and BOM workflow | H | `D14_component_bom.mmd` |
| D15 | Schematic data model and EDA integration | I | `D15_schematic_eda.mmd` |
| D15b | EDA synchronisation sequence with three-way diff and conflict reporting | I | `D15b_eda_sync.mmd` |
| D16 | MCU/DSP resource allocation: demands and capabilities feed a constraint solver whose outputs are pin and peripheral allocations or a minimal conflict set | J | `D16_mcu_alloc.mmd` |
| D17 | Firmware layered architecture | J | `D17_fw_layers.mmd` |
| D18 | Firmware task/ISR timing over one outer-loop period (illustrative budgets) | J | `D18_fw_timing.py (plots.py)` |
| D19 | ADC/PWM synchronisation timing: sampling at the carrier peak, computing in the EOC ISR, and writing the shadow register before the next update event (values illustrative) | J | `D19_adc_pwm_timing.py (plots.py)` |
| D20 | Simulation execution sequence | L | `D20_sim_seq.mmd` |
| D21 | Change-impact sequence: preview, CCB triage, child revision, re-execution and gate re-evaluation | P | `D21_change_impact.mmd` |
| D22 | Design-revision and release state machine (AIB §9.2 / CP §3, PROPOSED) | O | `D22_revision_sm.mmd` |
| D23 | API and event interaction: command transaction with audit and outbox, then asynchronous at-least-once delivery with inbox deduplication | N | `D23_api_event.mmd` |
| D24 | Database architecture and persistence: one role per module, registry and audit in `platform`, artefacts in the object store with hashes | M | `D24_db_arch.mmd` |
| D25 | Verification and evidence lifecycle | L | `D25_evidence_lc.mmd` |
| D26 | CI/CD pipeline: static checks, contract tests, migrations, golden vectors, package publication gates and deployment | R | `D26_cicd.mmd` |
| D27 | Module dependency graph | C | `D27_modules.dot` |
| D28 | Switching-cycle-averaged device currents of the upper position (worked example of `wave.2l_carrier_based`) | G | `D28_device_currents.py (plots.py)` |
| D29 | Convergence trace of SG-ET (FIXTURE data) | D | `D29_electrothermal.py (plots.py)` |
| D30 | Reuse evaluation flow: prefilter, C1–C9 in K3, recommendation rules | U | `D30_reuse_flow.mmd` |
| D31 | Block maturity state machine (PROPOSED) | U | `D31_maturity.mmd` |
| D32 | Tenancy hierarchy and Windows-local-to-cloud deployment path | V | `D32_tenancy_deploy.mmd` |
