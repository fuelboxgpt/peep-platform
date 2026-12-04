# Part A — Product and platform definition

## A.1 Vision, objectives and scope

**Vision (ACCEPTED, v2.3 §1.1, §11.1, §15.1).** PEEP is a reusable engineering and product-development platform for power-electronics products. It carries a product from customer PRD/RFQ to released product and field change. It holds the engineering intent, the reusable engineering knowledge, the design decisions, the revisions and the evidence. Specialist tools remain authoritative for their own execution: simulators for solving, EDA tools for native editing, compilers for building, instruments for measuring. PEEP is the system of record that connects them.

**What PEEP is not (ACCEPTED, v2.3 §12.2, REV §13.4).** PEEP is not a requirements tracker, a calculation spreadsheet, a PLM system, a document repository or a chatbot. It is never in the real-time control or protection path of a converter. It is not a safety controller for laboratory equipment, and it does not self-certify compliance.

**Objectives.**

| ID | Objective | Measure of success |
|---|---|---|
| PR-01 | Represent reusable engineering knowledge (object types, topologies, methods, rules, component models) separately from design instances | A second product family is modelled by adding knowledge packages, without code changes (AT-PR-01) |
| PR-02 | Execute engineering methods deterministically over operating envelopes, including iterative and coupled models | Golden vectors reproduce within declared tolerance; solver groups report per-context convergence (Part D) |
| PR-03 | Make schematic, structured BOM, MCU/DSP allocation and firmware first-class connected models | Cross-domain gates XG-1…XG-6 pass (Part P) |
| PR-04 | Propagate change with minimal, complete invalidation and explainable impact | Change scenarios P.6.1–P.6.6 produce the expected affected sets |
| PR-05 | Reproduce any frozen design revision and its results | Replay of a frozen revision after knowledge upgrades gives identical output hashes or stays within declared tolerance |
| PR-06 | Keep humans accountable for safety-critical decisions and release | No AI or automated identity can set an approval, a SPECIFIED value or a released state (database-enforced) |
| PR-07 | Stay tool-independent and useful without any one commercial tool | Every adapter-backed workflow has a governed manual-import path |

**Scope.** The platform scope covers all sixteen lifecycle activities in Figure D01. Delivery is phased (Part S). A narrow first increment is a delivery sequence, not a reduction of platform scope (v2.3 §14.1 as corrected by §15.1).

![D01 — PEEP end-to-end product lifecycle. Solid arrows: nominal flow. Dotted arrows: change and iteration loops, each passing through impact analysis (Part P).](../img/D01_lifecycle.png){width=17.0cm}

## A.2 Product families and variants

PEEP must support several product families through knowledge packages, never through family-specific code (ACCEPTED, v2.3 §1.1, §11.1). The table lists the families named in the assignment and the platform features each one exercises. It shows why the core model must be generic.

| Family | Typical power chain | Model features exercised | Knowledge packages needed (examples) |
|---|---|---|---|
| Industrial UPS / inverter (online, double conversion) | AC–DC rectifier/AFE → DC link ← battery interface → DC–AC inverter → LC filter; static bypass | Multiple stages, independent power-flow directions, shared DC link, energy store, operating modes, transfer | `rec.*`, `dcl.*`, `bat.*`, `inv.*`, `flt.*`, `byp.*` |
| Modular UPS | N parallel power modules sharing input, output and battery buses | Repeated stages (`sys/module[1..N]`), redundancy (N+1), current sharing, hot-swap states | as above + `sys.parallel` rules |
| Solar inverter (string / central) | PV → MPPT DC–DC → DC link → grid-tied inverter → LCL | Irradiance/temperature envelopes, grid codes, anti-islanding, LCL resonance damping | `pv.*`, `inv.*`, `flt.lcl`, grid-code rule packages |
| Motor drive | AC–DC → DC link (braking chopper) → inverter → motor | Variable output frequency (an **operating variable** here, not configuration: AIB §9.1), regeneration, motor models, encoder interfaces | `inv.*`, `mot.*`, `brk.*` |
| DC–DC and battery converters | Buck/boost, interleaved, DAB, LLC | Isolation, interleaving multiplicity, soft-switching validity domains | `dcdc.*`, `bat.dab`, `mag.transformer` |

**Variants (PROPOSED, AIB §9.1, AIB-D11).** Configuration choices fixed for a delivered unit create a ProductVariant: output frequency 50 or 60 Hz, three- or four-wire output, battery chemistry, topology selection per stage. Conditions that vary in operation are operating variables of an OperatingContext: load, PF, input voltage, ambient, battery SOC, mode. Switching frequency is always a design variable. This rule decides whether a change creates a new variant (and its own design revisions) or only a new evaluation context.

## A.3 Users and engineering roles

| Role | Primary activities in PEEP | Key permissions (Part Q) | Cannot |
|---|---|---|---|
| Product owner | Requirement baselines, variant definitions, product-level decisions | Approve requirement baselines; create variants | Approve engineering calculations or releases alone |
| Power-electronics engineer | Topology, methods, component selection, decisions | Edit DRAFT design revisions; run analyses; propose decisions | Approve own safety-critical decision (separation of duties) |
| Knowledge engineer / method author | Author and validate knowledge packages | Publish DRAFT packages; submit for review | Publish a package as PUBLISHED without review |
| Electrical design engineer | Schematic, net classes, EDA synchronisation | Edit electrical design model; run ERC import | Release a schematic without review |
| Firmware engineer | MCU allocation, firmware architecture, builds, tests | Edit firmware model; trigger builds | Access signing keys; approve own release |
| Layout / manufacturing engineer | PCB constraints, DRC/DFM, manufacturing packages | Edit PCB constraint sets; import EDA reports | Override creepage inputs without approval |
| Test and lab engineer | Verification plans, executions, evidence | Execute approved procedures; ingest results | Bypass the readiness gate |
| Reviewer | Technical review of designated objects | Approve/reject review items in their domain | Review own work |
| Quality / release authority | Freeze policy, release records, waivers | Approve RELEASE freeze, release, withdrawal | Edit design content |
| Platform administrator | Users, roles, agents, tool registry | Manage identities and agents | Change engineering content or approvals |
| AI assistant (service identity) | Proposals only | Insert into proposal tables | Write any approved, SPECIFIED, CALCULATED, SIMULATED, MEASURED or VERIFIED record (DB-enforced, REV §10.2) |

## A.4 Product development lifecycle and its states

The lifecycle in Figure D01 is not a waterfall. Topology, methods, components, schematic and firmware iterate through controlled change cycles (v2.3 §11.5). PEEP represents progress with explicit state machines, not with a single "project phase" field:

* the **design revision lifecycle** (DRAFT, IN_REVIEW, FROZEN, SUPERSEDED, REJECTED; Part O and Figure D22);
* per-domain **artefact maturity** (PLANNED, GENERATED, IMPORTED, REVIEWED, APPROVED, VERIFIED, RELEASED; v2.3 §15.10);
* **assessment** (UNKNOWN, INCOMPLETE, FEASIBLE, INFEASIBLE; AIB §6.2);
* **evidence state** (Figure D25).

## A.5 Functional requirements

Functional requirements are stated at platform level. Each one traces to the sources and to the parts of this document that design it. The full requirement traceability matrix is a companion deliverable.

| ID | Requirement (platform MUST) | Source | Designed in |
|---|---|---|---|
| FR-REQ-001 | Ingest PRD/RFQ artefacts, retain the source file and link each candidate requirement to a source span | v2.3 §11.5, REV §10.1 | O.2 |
| FR-REQ-002 | Maintain requirements with ID, statement, rationale, priority, verification method, acceptance criterion, status and revision | v2.3 §1.6 | M, O |
| FR-REQ-003 | Allocate quantitative requirements to constraint instances as DIRECT, DERIVED or VERIFICATION allocations | AIB §11, REV R-14 | E.9, P |
| FR-KB-001 | Version knowledge packages (object types, parameter definitions, methods, topologies, rules, simulation templates) with SemVer and a content hash; published versions are immutable | AIB §5.2, WP4A §15 | B.3, D, F |
| FR-KB-002 | Classify knowledge changes as PATCH/MINOR/MAJOR and verify the declared class by structural or behavioural diff | WP4A §15.2, REV §7.3 | D.9, F.9 |
| FR-DM-001 | Represent each design as a tree of design objects instantiated from topology packages, with ports, virtual terminals and flattened nets | WP4A §6–§8, AIB §10 | F |
| FR-DM-002 | Bind parameter instances to (design revision, bindable element, definition version, operating context) | AIB §5.1 ID-5 | E |
| FR-DM-003 | Represent operating envelopes and generate operating contexts (named points, corners, sweeps) | AIB §9, REV R-4 | E.6 |
| FR-CALC-001 | Plan, execute and record method packages over operating contexts, including solver groups for coupled models | REV §7.2, v2.3 §5.10 | D |
| FR-CALC-002 | Evaluate constraints with results PASS, FAIL, UNKNOWN, ERROR, NOT_APPLICABLE and margins per context | AIB §12.3 | D.7 |
| FR-CALC-003 | Never convert missing data to a default, and never report a non-converged result as valid | v2.3 §2.5, §12.6 | D, E |
| FR-CMP-001 | Maintain component revisions with manufacturer, MPN, datasheet revision, spec facts with test conditions, and curves as artefacts | v2.3 §6.2–6.3, REV §8.1 | H |
| FR-CMP-002 | Screen and rank components against role stress envelopes with hard constraints before ranking | v2.3 §6.4 | H.4 |
| FR-BOM-001 | Maintain structured, revisioned BOMs (engineering, prototype, released, as-built) with lines, refdes, quantities, alternates, effectivity and sourcing snapshots | v2.3 §15.5 | H.7–H.10 |
| FR-SCH-001 | Maintain a canonical hierarchical electrical design model (sheets, symbols, pins, nets, power domains, isolation boundaries, net classes) linked to component revisions and BOM lines | v2.3 §15.6 | I |
| FR-SCH-002 | Synchronise with native EDA projects through adapters that declare supported and lossy fields | v2.3 §8.2, §15.6 | I.8 |
| FR-FW-001 | Maintain MCU/DSP capability models, resource allocations, firmware requirements, architecture, tasks/ISRs, timing and memory budgets | v2.3 §9, §15.7 | J |
| FR-FW-002 | Record firmware builds with source revision, toolchain, configuration, dependency lock, binary hash, analysis and tests | v2.3 §9.10, §15.10 | J.9 |
| FR-PCB-001 | Maintain PCB constraint sets, stack-up, footprint mappings and manufacturing packages; derive creepage/clearance from declared standard inputs, never a universal value | v2.3 §8.5 | K |
| FR-SIM-001 | Register simulation templates as versioned knowledge with probe maps, and execute scenarios through adapters or governed manual import | REV §9.2–9.3, v2.3 §7 | L |
| FR-VV-001 | Manage verification plans, cases, procedures, executions, measurements, results, defects and evidence with readiness gates | v2.3 §10 | L.8–L.10 |
| FR-REV-001 | Snapshot design revisions; freeze with a knowledge lockfile; release through append-only release records | AIB §6–§7, CP §3 | B.10, O.15 |
| FR-CHG-001 | Compute and report change impact across all domains with cause paths and required actions | v2.3 §12.8, §15.10 | P |
| FR-AI-001 | Offer AI proposals that are cited, labelled and unable to write approved or measured states | v2.3 §11.9, REV §10.2 | Q.8 |

## A.6 Non-functional requirements

| ID | Requirement | Target / rule | Source |
|---|---|---|---|
| NFR-001 | Reproducibility | Same inputs, lockfile and runtime pins give identical canonical output hashes, or results within the method's declared reproducibility tolerance | AIB §7.2, REV §7.3 |
| NFR-002 | Integrity | Every reference is checked by FK for existence, kind and revision scope (OD-14 as amended by S1 §6) | CP §5, S1 §6 |
| NFR-003 | Auditability | No acknowledged mutation without a committed audit and outbox record | v2.3 §13.10 |
| NFR-004 | Interactive latency | p95 ≤ 500 ms for CRUD/reads at declared concurrency (PROPOSED, re-baseline after S1 benchmark) | v2.3 §13.10 |
| NFR-005 | Impact preview | ≤ 3 s at 10,000 instance nodes / 50,000 edges (PROPOSED). Instance graphs are derived per method-binding, not per (method, context), to keep them small (REV §7.1) | v2.3 §13.10 |
| NFR-006 | Availability | 99.5 % monthly for the MVP; production SLA TBD | v2.3 §13.10 |
| NFR-007 | Recovery | RPO ≤ 24 h and RTO ≤ 8 h for the MVP, proven by restore drill | v2.3 §13.10 |
| NFR-008 | Security | OIDC authentication, project-scoped authorisation on every object, signed agent jobs, no secrets in artefacts | v2.3 §11.11, §13.12 |
| NFR-009 | Retention | Engineering records for the product life plus the liability period (OI-012); open formats (Parquet, HDF5, PDF/A, CSV) kept beside native files | REV §8.4 |
| NFR-010 | Extensibility | New topology, method, component class, adapter or rule added as a package or plugin without core change | v2.3 §12.18 |
| NFR-011 | Licence compliance | No circumvention of vendor licensing. A licence check is best-effort, and unavailability is a runtime job outcome | v2.3 §2.7, REV §9.2 |
| NFR-012 | Usability | Envelope grids, margin heat-maps, candidate comparison, "what does this rest on" panels, CSV/Excel round-trip | REV R-12 |

## A.7 Platform versus reference-product boundary

| Item | Platform capability (specified now, delivered by phase) | Reference-product artefact (deferred until product requirements are closed) |
|---|---|---|
| Requirements | Ingestion, allocation, baselines | PEEP-INV-001 requirement baseline (many TBD, A.9) |
| Topology | Generic metadata-driven instantiation; 2L VSI and 3L NPC packages | Final topology per stage for PEEP-INV-001 |
| Methods | Method SDK, planner, executor, solver groups, method library | Released ratings for PEEP-INV-001 |
| Components/BOM | Component intelligence, BOM model and workflow | Released BOM for PEEP-INV-001 |
| Schematic | Electrical design model, EDA adapters, ERC ingestion | Final schematics |
| MCU/firmware | Capability model, allocation solver, firmware model, build/test evidence | Selected MCU/DSP, production firmware |
| PCB | Constraint model, adapters, manufacturing package | Layout and manufacturing release |
| Verification | Test management and evidence | Product qualification evidence |

A deferred artefact never permits a deferred platform capability, lifecycle, interface or acceptance definition (v2.3 §15.2).

## A.8 Design principles and architectural constraints

Principles P-1…P-12 come from the assignment and agree with all six sources (ACCEPTED). Constraints C-1…C-14 bound every design choice in this document.

| ID | Constraint | Source / status |
|---|---|---|
| C-1 | Modular monolith with in-process typed interfaces. No microservices, message broker, graph database or Kubernetes before a measured need | v2.3 §13.1, REV §13.4; ACCEPTED |
| C-2 | PostgreSQL (≥ 15) as the single relational store; S3-compatible object store for artefacts | v2.3 ADR-002/006; ACCEPTED direction, PROPOSED ADR |
| C-3 | Snapshot (copy-on-write) design revisions; independently versioned knowledge packages pinned by a lockfile | AIB §7, REV §8.2; PROPOSED |
| C-4 | Parameters bound to design elements, never identified by global product-family keys | AIB §8, REV R-1; PROPOSED |
| C-5 | One expression evaluator library, owned by WP5, used by all modules (AP-08) | AIB §10.4; SOURCE-DERIVED |
| C-6 | No executable code stored in the database. Method implementations are signed, versioned packages | v2.3 §5.12, WP4A §16.6; ACCEPTED |
| C-7 | No AI or automated identity can create approved, SPECIFIED, CALCULATED, SIMULATED, MEASURED or VERIFIED records | v2.3 §11.9, REV §10.2; ACCEPTED |
| C-8 | Human approval for safety-critical decisions, waivers, freeze class RELEASE and release | v2.3 §11.17 (labelled "frozen direction"); ACCEPTED |
| C-9 | PEEP is never in a converter's real-time control or protection path, nor the sole safety system in a lab | v2.3 §12.2, §10.11; ACCEPTED |
| C-10 | No universal creepage/clearance, standard clause or component rating is invented; inputs are declared and sourced | v2.3 §8.5, §6.3; ACCEPTED |
| C-11 | No automatic power-stage schematic or PCB generation is claimed correct; generated artefacts are scaffolds until reviewed | v2.3 §15.6, REV §13.4; CONFLICT resolved in DR-021 |
| C-12 | At-least-once delivery with idempotent consumers; exactly-once is never claimed | v2.3 §14.8; ACCEPTED |
| C-13 | Product-specific values are data | v2.3 §1.1; ACCEPTED |
| C-14 | Unknown values stay UNKNOWN with a reason; a dependent evaluation is UNKNOWN unless the rule declares a conservative branch | v2.3 §12.6, §13.7, AIB AP-12; ACCEPTED |

## A.9 Assumptions and open product requirements (PEEP-INV-001)

The reference product is under-specified in ways that hide its hardest engineering problems (REV §11.3). These items stay TBD in the design model as UNKNOWN parameters with owners. They are listed here so that evaluations which depend on them correctly return INCOMPLETE.

| ID | Open requirement | Why it matters | Owner |
|---|---|---|---|
| OI-001 | Product identity: online double-conversion UPS (IEC 62040 series applies) or standalone inverter with charger (IEC 62477-1 and application standards) | Sets bypass, transfer, reference non-linear load and efficiency requirements (REV §11.1; contradiction C-5 between v2.3 WP1 and WP14 wording) | Product owner |
| OI-002 | Output kVA and PF envelope (the review cites PF to 0.8 and 125 kVA → 173.9 A, which sizes the output, not 139 A) | Device, filter and protection sizing | Product owner |
| OI-003 | Neutral / four-wire output | Topology (4w variant, split link or transformer) | Product owner |
| OI-004 | Unbalanced and non-linear load capability, crest factor | DC-link 2f ripple, current headroom, THD control | Product owner |
| OI-005 | Short-circuit / fault-clearing current and duration | Often sizes semiconductors more than rated load does | Product owner |
| OI-006 | Overload profile | Thermal and device sizing | Product owner |
| OI-007 | Input voltage/frequency tolerance, input PF and THD, charger power and recharge time | Rectifier choice (−10 % input gives 504 V six-pulse average against 587 V ideal SVPWM minimum: a hard-constraint failure for a passive front end) | Product owner |
| OI-008 | Battery chemistry, voltage window, string count, BMS protocol, DC protection | Device voltage class, interface topology | Battery/system authority |
| OI-009 | Backup definition: "one hour at rated load": basis (kW or kVA), BOL/EOL, temperature, initial SOC, end-of-discharge, auxiliary loads | Battery sizing (CP §4.5, S1 Q-14…Q-16) | Product owner |
| OI-010 | Earthing system and galvanic isolation | Topology and protection | Product owner |
| OI-011 | Ambient, altitude, cooling, IP rating, acoustic noise | Thermal design and derating | Product owner |
| OI-012 | Design life, MTBF target, retention/liability period | Capacitor/fan life models; record retention | Product owner / quality |
| OI-013 | Target markets and standards set (e.g. BIS, CE, UL) | Everything compliance-related | Compliance authority |
| OI-014 | Parallel operation / redundancy | Control architecture, communications | Product owner |
| OI-015 | Communications and HMI (Modbus, SNMP, dry contacts, EPO) | Firmware and certification scope | Product owner |

**Calibration product (PROPOSED, REV R-8, AIB OD-13).** A 10–25 kW three-phase inverter with published or measured data validates the native models years before 100 kW hardware exists. PEEP-INV-001 remains the data-model and change-propagation stress test.

## A.10 Success criteria and platform maturity levels

| Level | Name | Demonstrated capability | Exit evidence |
|---|---|---|---|
| PML-0 | Kernel | Revisions, registry, parameters, one method, audit, lockfile | S1 exit tests (S1 §8.1) |
| PML-1 | Engineering core | Method SDK, planner, solver groups, envelopes, constraints, 2L VSI loss/thermal slice | Native losses and T_j agree with an independent tool within a tolerance agreed before testing (REV §15 Gate 2) |
| PML-2 | Component and BOM | Component library with curves, screening/ranking, structured BOM with effectivity and change impact | XG-1 passes |
| PML-3 | Electrical and firmware | Schematic model and EDA adapter (KiCad), MCU allocation, firmware build/test evidence | XG-2, XG-3, XG-4 pass |
| PML-4 | Verification and simulation closure | Simulation adapters, test management, cross-domain traceability | XG-5 passes; traceability report complete |
| PML-5 | Product release | PCB/manufacturing integration and a controlled product release | XG-6 passes for a bounded reference design |

A product-development MVP is not declared after PML-0 (v2.3 §15.11). It requires PML-1 to PML-3 on a bounded subsystem.
