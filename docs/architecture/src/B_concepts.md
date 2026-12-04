# Part B — Conceptual architecture and engineering theory

## B.1 The central separation: knowledge versus design instances

PEEP has two kinds of engineering data, with different lifecycles (ACCEPTED, v2.3 §2.1; AIB §5).

* **Engineering Knowledge Base (EKB).** Reusable, versioned definitions: object types, topology templates, parameter definitions, method packages, constraint definitions, rule packages, simulation templates, component revisions and standards references. Knowledge changes rarely, is reviewed and published, and is never edited after publication. v2.3 calls this the *Engineering Knowledge Graph (EKG)*. Revision 3.0 keeps EKG as an accepted alias but uses EKB as the primary term. The store is a versioned relational catalogue, not an RDF graph or a graph database (REV §7.5, DR-005). The useful graph is the derived instance graph, built in memory during planning (B.11).
* **Engineering Design Model (EDM).** Product-specific instances: requirements, design objects, ports, nets, parameter values, operating contexts, component assignments, decisions, constraint results, runs and evidence. Design data changes constantly in DRAFT and is snapshotted at freeze.

The bridge between the two is the **knowledge lockfile** of each design revision. It pins exactly which knowledge versions the design used (AIB §7). A design revision never "floats" on the latest knowledge.

![D05 — Engineering Knowledge Base concept model. Composition (filled diamond) means the element is versioned inside its package version.](../img/D05_ekb.png){width=17.0cm}

## B.2 Product and product-variant model

| Concept | Definition | Identity | Lifecycle owner |
|---|---|---|---|
| Project | Access and work container | `PRJ-{ULID}` | MOD-02 |
| Product | A product family member being developed (e.g. PEEP-INV-001) | `PROD-{ULID}` | MOD-02 |
| ProductVariant | One distinct configuration (identity owned by WP2, configuration content by WP3) | `VAR-{ULID}` + configuration hash | MOD-02 / MOD-05 |
| ProductConfiguration | The option selections that define the variant (output frequency, wiring, chemistry, topology per stage) | Part of the variant's design revisions | MOD-05 (PC) |
| DesignRevision | An immutable-once-frozen snapshot of a variant's engineering state | `DREV-{ULID}` + content hash | MOD-14 (WP2) |

**Rule (PROPOSED, AIB §9.1).** Changing a PRODUCT_CONFIGURATION-locked option creates a new variant, or a new configuration of the variant, through a change request. The 50 Hz and 60 Hz variants of PEEP-INV-001 are separate ProductVariants, each with its own design revisions and its own copy of envelope ENV-INV-001. Output frequency is therefore never a context variable for this product (N-12).

## B.3 Engineering methods and Method/Model Packages

The Independent Review's central criticism (REV §1, §7) is that a scalar formula is too small a unit of engineering knowledge. Real design is done with **design methods**: vectorised over operating points, waveform-based, iterative and coupled. Revision 3.0 adopts the Method/Model Package as the first-class unit of executable knowledge (PROPOSED, DR-007; REV R-2). A one-line formula is the degenerate case of a method. Part D specifies the framework in full.

A method package declares:

* typed inputs and outputs, bound by object type and parameter definition (never by global key);
* the context axis it vectorises over;
* an applicability predicate in the single evaluator language (OD-01);
* assumptions, validity domain and fidelity level;
* numerical policy (tolerances, solver, convergence);
* uncertainty treatment;
* an implementation reference (a signed package and hash);
* reference vectors and validation cases.

## B.4 Parameter definitions and parameter instances

A **ParameterDefinition** (knowledge, owner WP3) names a quantity scoped to a bindable type, for example `port.dc_bus.v_dc`, `pos.switch.t_j` or `inv.vsi2l.stage.f_sw`. It declares a quantity kind (SI dimension vector), a canonical unit, a value form, a `quantity_identity` for duplicate detection, and a default behaviour (AIB §5.2, §8.5).

A **ParameterInstance** (design, owner WP3) holds one value for exactly one key (AIB ID-5):

$$\text{key} = (\text{design\_revision},\ \text{bindable element},\ \text{definition@version},\ \text{operating context})$$

It also carries five independent attributes (AIB §8.2):

* **behaviour**: INPUT, DERIVED, DESIGN_VARIABLE, CONSTRAINT (a limit value) or MEASURED;
* **configurability**: FIXED, SELECTABLE, ENTERED or NOT_SETTABLE;
* **lock stage**;
* **epistemic status**: UNKNOWN, ASSUMED, SPECIFIED, CALCULATED, SIMULATED, MEASURED or VERIFIED;
* **provenance**.

This replaces the global-key model of v2.3 (`PE.INV.V_LL_RMS`, `PARDEF:{domain}:{name}`), which breaks for two inverters, three-level stages or parallel modules (REV §6). Legacy keys survive as import aliases through the OD-05 mapping register (CP §4).

## B.5 Operating contexts and operating-point vectors

An **OperatingEnvelope** is a domain of operating variables (ranges, generators and named points). An **OperatingContext** is one evaluation condition. Context kinds (AIB §9.2):

* **DESIGN_WIDE**: applies regardless of operating condition.
* **OPERATING_POINT**: one vector of variable values.
* **MODE_AGGREGATE**: aggregated over one mode.
* **ENVELOPE_AGGREGATE**: an aggregate such as max, min, abs-max or RMS over the envelope, with a pointer to the governing point.
* **TEST_CONDITION**: the conditions of a datasheet or test measurement.
* **SOLVER_RESULT**: the result of a solver group at a point, for example a converged T_j.

An operating point is a vector, for example

$$\mathbf{x} = (\text{load}_P,\ \text{load}_S,\ PF,\ V_{in},\ f_{in},\ V_{out},\ T_{amb},\ SOC,\ V_{bat},\ T_{bat},\ \text{mode},\ \text{altitude})$$

Each variable is itself a parameter definition with bindable type `context`. An UNKNOWN variable makes every dependent evaluation at that point UNKNOWN (AIB AP-12).

## B.6 Topology definitions and topology instances

A **topology revision** (knowledge, owner WP4A) is a hierarchical template:

* object types and slots with multiplicity and applicability;
* terminals and functional ports;
* net templates;
* switching states, transitions and interlocks;
* constraint definitions;
* method bindings.

**Instantiation** creates design objects, port instances, net instances and net memberships in a DRAFT revision. The result is identified by canonical paths such as `sys/inverter[1]/leg[A]/S_hi`, `sys/inverter[1]:DC_IN` and `sys/inverter[1]#MID[A]` (AIB §5.3). Terminals are virtual, identified by (design object, terminal definition), and never registered or parameter-bindable (WP4A D4A-05). Part F specifies the meta-model and the 2L VSI and 3L NPC worked models.

## B.7 Constraint definitions and constraint instances

A **ConstraintDefinition** (knowledge) is a typed expression over parameter definitions in the neutral JSON AST of OD-01 (CP §2.6). It has a severity (HARD, SOFT or PREFERENCE), an applicability predicate, a scope pattern and a source: topology, rule package, requirement or component compatibility.

A **ConstraintInstance** binds a definition to concrete design elements, for example TC-03 on each of the six switch positions.

A **ConstraintResult** records the evaluation per context:

* the result: PASS, FAIL, UNKNOWN, ERROR or NOT_APPLICABLE;
* the margin;
* the governing context;
* an explanation trace (AIB §12.3).

A waiver is a separate disposition, never a result state.

## B.8 Component models and design instances

A **ComponentRevision** is knowledge, owned by MOD-07, identified as `mfr:MPN#spec_revision`. It holds:

* normalised spec facts, each with its test conditions and min/typ/max;
* curves stored as artefacts with named axes;
* package and lifecycle data;
* provenance down to the datasheet page and region (v2.3 §6, REV §8.1).

A **ComponentAssignment** is design data. It assigns a component revision to a design object that has a component role, for example `pos.switch` with role CONTROLLED_SWITCH, through a pin map. Component data are read through, never copied into parameter instances (WP4A §10.5). A `pos.switch.v_block_rated` instance is a CONSTRAINT-behaviour, NOT_SETTABLE read-through value with provenance DATASHEET (AIB §17.3).

## B.9 Engineering decisions, evidence and provenance

A **DesignDecision** records the following, and is approved by an accountable engineer:

* the question;
* the candidates, at exact revisions;
* the criteria;
* the evidence (run IDs, constraint results, simulation evidence);
* the rejected candidates with reasons;
* the selected option and the rationale.

**Evidence** is an immutable record binding an artefact (SHA-256 identified) to:

* its producer (method run, tool execution, test execution or manual import);
* its fidelity level: L0 requirement check, L1 analytical, L2 averaged, L3 component-level, L4 dynamic, L5 switching simulation, L6 hardware (v2.3 §5.2);
* its status;
* the design elements and contexts it supports.

**Provenance** answers "where did this value come from". It is mandatory for every externally sourced fact (v2.3 §12.6).

## B.10 Revisions, freeze and release

The design revision lifecycle is the WP13 enumeration: DRAFT, IN_REVIEW, FROZEN, SUPERSEDED, REJECTED (AIB §6.1; CP §3). Three attributes are kept independent (AIB §6):

* **lifecycle**: can it still change?
* **assessment**: what do the current evaluations say?
* **freeze class**: WORKING or RELEASE, the policy that was checked at freeze.

Release is an append-only **release record** per scope (PILOT_BUILD, PRODUCTION, CUSTOMER_DELIVERY, QUALIFICATION) on a frozen revision. It has status RELEASED or WITHDRAWN (CP §3.5, PROPOSED). Supersession never withdraws a release, because units built from that revision exist.

## B.11 Dependency and impact propagation

Revision 3.0 distinguishes three dependency structures (PROPOSED; REV R-3; AIB §14):

1. **Knowledge graph of methods** (static). Each method's declared inputs and outputs form a bipartite graph between methods and parameter definitions.
2. **Instance graph** (derived). The planner binds methods to the design objects of a revision. The nodes are (method binding, design object) pairs and the parameter instances. Edges follow from bindings and applicability. The graph is computed and cached by hash, never hand-authored. Strongly connected components become solver groups.
3. **Trace graph** (stored). Authored relationships the planner cannot derive: requirement allocations, decisions resting on evidence, schematic net realising a topology net, firmware interface using an MCU pin, test verifying a requirement. These are typed rows with real foreign keys (OD-14; `dependency_edge` origin AUTHORED, AIB §14.3).

Impact analysis is the union of a re-derived instance graph diff and a closure over the trace graph (Part P).

## B.12 How the concepts interact — worked example

**Scenario.** An engineer evaluates whether PEEP-INV-001's inverter stage can use a 2L VSI fed from a 750 V DC link at 16 kHz.

1. **Variant and revision.** VAR "100 kW / 50 Hz" exists. The engineer creates DRAFT DREV-…07 from its last frozen revision (MOD-14 copy algorithm).
2. **Topology.** `sys/inverter[1]` is instantiated from `inv.vsi2l/3w@1.2.0` (lockfile B). This creates 1 stage, 3 legs, 6 switch positions, 5 power nets and 12 gate nets (Part F). `sys/dclink[1]` comes from `dcl.2w` and is bound `DC_2W ↔ DC_IN`.
3. **Parameters.** `port.ac_3ph.v_ll_rms` = 415 V on `sys/inverter[1]:AC_OUT` (INPUT, SPECIFIED; source WP3 §3.1). `port.ac_3ph.pf` = 0.95 at OP-005: in this example a FIXTURE value with status ASSUMED, because the real PF is TBD (OI-002). `port.dc_bus.v_dc` = 750 V (ASSUMED, design choice under study). `inv.vsi2l.stage.f_sw` = 16 kHz (DESIGN_VARIABLE, ASSUMED). `modulation` = SVPWM (SELECTABLE).
4. **Methods.** The planner resolves the binding DC_LINK_FEASIBILITY → `dc.min_voltage_2l`. It derives an ideal minimum V_dc of 586.9 V for SVPWM; 750 V gives modulation index m = 0.904 (computed in Appendix B). It resolves `wave.2l_carrier_based`, `loss.conduction_generic`, `loss.switching_generic` and `thermal.foster_network`, and forms solver group SG-ET per switch position. Lockfile C records all resolutions.
5. **Execution.** The executor computes device-current waveforms (Figure D28). It iterates SG-ET to convergence: 11 iterations, T_j(IGBT) = 118.3 °C with the FIXTURE device of Appendix B.
6. **Constraints.** TC-03 (blocking voltage) runs on all 6 positions. It returns UNKNOWN because no component is assigned yet, so no `v_block_rated` value exists. TC-05 (DC link sufficient for linear modulation) returns PASS with margin 750 − 586.9 = 163.1 V at OP-005. At OP-006 (minimum input) it is UNKNOWN, because V_in,min is TBD.
7. **Assessment.** INCOMPLETE, because UNKNOWN HARD results exist (AIB §6.2).
8. **Decision.** The engineer records "continue 2L VSI at 750 V pending battery window (OI-008)", citing the run IDs.
9. **Freeze.** WORKING freeze is allowed with assessment INCOMPLETE. The infeasibility and the gaps become an immutable, citable record (AIB §6.3).

![D06 — Engineering Design Model concept model. A design revision exclusively owns its design objects, nets and contexts. Parameter instances bind to exactly one of object, port or net.](../img/D06_edm.png){width=17.0cm}

![D07a — Canonical core entity-relationship model: revision scoping, the entity registry (OD-14) and lockfile sections.](../img/D07a_er_core.png){width=17.0cm}
