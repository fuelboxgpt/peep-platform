# Part O — End-to-end workflows

## O.1 Conventions

Each workflow is specified with the same fields:

* actors;
* preconditions;
* steps (each tagged with the owning module);
* state transitions;
* events;
* data updates;
* failure paths;
* rollback or compensation;
* approval gates.

Common rules:

* **One transaction per command.** A step that changes state is one command. It writes its domain rows, the audit row and the outbox rows in one transaction (M.9). A workflow is therefore a sequence of committed steps, never a distributed transaction.
* **Compensation, not rollback.** A committed step is never rolled back in place. Recovery is a new compensating command, such as returning a revision, superseding a run or withdrawing a proposal. Every step is recorded.
* **Draft-only edits.** All design edits happen in DRAFT revisions. IN_REVIEW, FROZEN and RELEASED content is never edited (CONTENT class, M.6).
* **Approval gates.** Gates are MOD-15 approval records against a domain object. Approver ≠ author (separation of duties). The role is defined per gate in the gate table O.17.

![D22 — Design-revision and release state machine (AIB §9.2 / CP §3, PROPOSED). Freeze is the transition to FROZEN. Release status is a separate record scoped to a frozen revision.](../img/D22_revision_sm.png){width=12.6cm}

## O.2 WF-01 New product and variant

| Field | Specification |
|---|---|
| Actors | Product owner (PO), system architect (SA), PEEP admin |
| Preconditions | Project exists; the actor holds the role `product:create` in the project |
| Steps | 1. PO creates the Product (MOD-02) with family, identity (OI-001) and target markets. 2. PO creates the ProductVariant with the configuration-option selections (output frequency, wiring, chemistry): the variant identity is owned by MOD-02 and the configuration by MOD-05 PC. 3. MOD-14 creates the first DesignRevision in DRAFT with an empty lockfile skeleton. 4. SA selects knowledge packages (topology templates, parameter packages, method packages): MOD-14 writes lockfile sections A–C. 5. MOD-03 imports or creates the initial requirements (WF-02). |
| Transitions | Product ACTIVE; Variant ACTIVE; DesignRevision ∅ → DRAFT |
| Events | ProductCreated, VariantCreated, DesignRevisionCreated, LockfileUpdated |
| Data | `ws.product`, `ws.product_variant`, `platform.entity` rows, `wp2.design_revision`, `wp2.lockfile_*_pin` |
| Failures | Duplicate product code → 409; package not PUBLISHED → 409 `PACKAGE_NOT_PUBLISHED`; configuration option outside the variant schema → 422 |
| Compensation | Archive the variant (ARCHIVED; never deleted once a revision exists) |
| Gates | None (no engineering content yet) |

## O.3 WF-02 Requirement import

| Field | Specification |
|---|---|
| Actors | Requirements engineer (RE), PO as approver |
| Preconditions | DRAFT revision; an import file in a supported format (ReqIF 1.2, CSV template, XLSX template) or manual entry |
| Steps | 1. RE uploads the file. MOD-16 stores it as an artefact and scans it (Q.5). 2. MOD-03 parses it into a staging set, never directly into the revision. 3. Validation: IDs unique, mandatory attributes present, units parse (OD-02), verification method present, source traceable. 4. Diff against existing requirements: new, changed or removed. 5. RE resolves the findings: map attribute columns, split compound requirements, mark missing data UNKNOWN with a reason. 6. RE commits the staging set. MOD-03 writes requirement rows (CONTENT) and source-trace links. 7. RE allocates requirements to constraint definitions and scopes (I-11). Each allocation compiles to a constraint instance. 8. MOD-06 marks dependent assessments stale. |
| Transitions | Staging: UPLOADED → PARSED → VALIDATED → COMMITTED / DISCARDED; requirement: DRAFT |
| Events | RequirementsImported, RequirementAllocated, ImpactComputed |
| Data | `req.requirement`, `req.requirement_allocation`, `wp2.trace_link` (REQUIREMENT → SOURCE_DOCUMENT) |
| Failures | Parse error → staging PARSE_FAILED with line numbers; a unit not in the library → finding, never coerced; conflicting values from two sources → `REQUIREMENT_CONFLICT` (E.12), escalated to the PO |
| Compensation | Discard the staging set; a committed import is superseded by a later import (removed requirements are marked WITHDRAWN, not deleted) |
| Gates | G-REQ: PO approval of the requirement baseline, required before the first freeze of class ARCHITECTURE |

## O.4 WF-03 Architecture definition

| Field | Specification |
|---|---|
| Actors | SA, power electronics lead (PEL) |
| Preconditions | Requirement baseline at least in DRAFT, with the key product-identity OIs resolved or explicitly assumed |
| Steps | 1. SA defines the stage chain (rectifier/AFE → DC link → inverter → filter, plus battery interface and charger) as top-level design objects (MOD-05 DS). 2. SA defines the inter-stage port bindings (DC_IN ↔ DC_OUT). These create inter-stage nets per DR-019. 3. SA defines the operating envelope ENV-INV-001 (OP-001…010) and its generators (MOD-05 PC). 4. MOD-06 runs a fidelity-L0 feasibility analysis: G-01, G-02, G-04, G-05 on all contexts, plus TC-05 voltage headroom. 5. SA records the architecture decisions as decision records with evidence links. |
| Events | StructureChanged, EnvelopeGenerated, AnalysisCompleted |
| Data | `wp4a.design_object`, `wp4a.port_binding`, `wp3.operating_context`, `wp5.calculation_run` |
| Failures | Headroom TC-05 FALSE (for example the −10 % input case: 504 V against 587 V) → architecture finding that forces a decision (AFE, boost stage or input tolerance); missing envelope data → per-context UNKNOWN, never dropped |
| Compensation | Remove or replace stages in DRAFT; earlier runs remain as superseded records |
| Gates | G-ARCH: SA plus PEL approval of the architecture decision records, followed by a freeze of class ARCHITECTURE (WF-14) |

## O.5 WF-04 Topology selection and instantiation

| Field | Specification |
|---|---|
| Actors | PEL |
| Preconditions | Architecture stage objects exist; the topology template revision is PUBLISHED; evaluator v0 is available (DR-018) |
| Steps | 1. PEL lists candidate templates for the stage role (MOD-04). MOD-06 runs applicability against the stage parameters, giving K3 per template. 2. Optional comparison study: run the G-07/G-08 loss estimate per candidate (2L versus NPC) under a STUDY context. 3. PEL selects the template. MOD-05 DS instantiates it: objects, terminals, ports, nets and memberships, validated against CV-01…12 (F.10). 4. The structure hash is computed (DR-020), and MOD-14 pins lockfile section B. 5. Ports are bound to neighbouring stages. 6. MOD-05 creates bindable registrations (I-2), and parameter definitions become available on the new objects. |
| Events | TopologyInstantiated, BindablesCreated, StructureChanged |
| Data | `wp4a.*` instance tables, `platform.entity`, `wp2.lockfile_*_pin` (section B) |
| Failures | Applicability FALSE → candidate rejected with the reason; UNKNOWN → allowed only with an explicit engineer override recorded as a decision; a CV failure → instantiation aborted (single transaction) |
| Compensation | Remove the instance (DRAFT only); the bindings are removed with it, and dependent runs and parameters go stale |
| Gates | None at instantiation; the topology choice is part of G-ARCH or G-DES |

## O.6 WF-05 Method execution (analysis)

| Field | Specification |
|---|---|
| Actors | PEL, design engineer (DE) |
| Preconditions | DRAFT revision; method packages pinned in lockfile C; the required inputs exist (UNKNOWN is allowed and propagates) |
| Steps | 1. DE requests outputs (`POST /analyses`). 2. MOD-06 resolves method bindings per object; ambiguous resolution → METHOD_BINDING_UNRESOLVED. 3. The planner builds the DAG, finds SCCs and solver groups, and computes the plan hash (D.7). 4. MOD-05 PC produces the parameter snapshot (I-3, immutable, hashed). 5. Execution: per context, per node, with fixed-point solving for the SGs (D.8). The per-context status is recorded. 6. Derived values are written through I-4 with the run ID. 7. Constraint evaluation runs: K3 plus margin. 8. The assessment is summarised. |
| Transitions | Run: QUEUED → RUNNING → COMPLETED / FAILED / CANCELLED; per-context: OK, MODEL_NOT_APPLICABLE, OUT_OF_MODEL_RANGE, SOLVER_NOT_CONVERGED, INPUT_UNKNOWN |
| Events | AnalysisCompleted / AnalysisFailed, ConstraintResultsRecorded |
| Data | `wp5.calculation_run`, `wp5.run_output`, `wp5.constraint_result` (RECORD), derived `wp3.parameter_instance` |
| Failures | A per-context failure does not fail the run. The run is FAILED only on infrastructure failure or plan error. Non-convergence is reported with the iteration history and is never silently relaxed. |
| Compensation | Re-run after input changes; the old run becomes SUPERSEDED for staleness purposes but stays readable |
| Gates | None; results become evidence only when referenced by a gate (G-DES) |

## O.7 WF-06 Component selection

| Field | Specification |
|---|---|
| Actors | DE, component engineer (CE) |
| Preconditions | Required ratings derived (WF-05): V class, current, losses, Tj |
| Steps | 1. DE requests a selection for a design object (IGBT position, DC-link capacitor, inductor core). 2. MOD-07 screens candidates by hard filters (H.4): rating, package, lifecycle status, approval for design. 3. For each survivor, MOD-06 evaluates the losses and Tj with that candidate's curves (G-07/G-08) in a STUDY context. 4. Ranking uses margins and cost, with weights declared in the request. 5. DE assigns the component: MOD-05 DS writes the component assignment, and MOD-14 pins the component revision in lockfile D. 6. If the CE has not approved the component for design, the assignment is flagged as NOT_RELEASABLE. |
| Events | ComponentAssignmentChanged, ImpactComputed |
| Data | `comp.selection_report` (RECORD), `wp4a.component_assignment`, `wp2.lockfile_*_pin` (section D) |
| Failures | No candidate satisfies the hard filters → empty set with the binding constraints listed; curve out of range → OUT_OF_MODEL_RANGE per candidate |
| Compensation | Re-assign; the old assignment is kept in revision history |
| Gates | G-CMP: CE approval of the component revision to APPROVED_FOR_DESIGN (knowledge-side gate, H.3) |

## O.8 WF-07 BOM generation

| Field | Specification |
|---|---|
| Actors | DE, CE, manufacturing engineer (ME) |
| Preconditions | Component assignments exist; an electrical design with refdes exists for PER_REFDES lines (otherwise an engineering BOM from assignments) |
| Steps | 1. MOD-08 generates the ENGINEERING BOM from assignments, symbol instances and quantity rules (H.6). 2. Validation T-BOM rules: every refdes has a line, no orphan lines, the footprint matches the symbol, lifecycle status, approved alternates only. 3. Diff against the previous BOM. 4. ME adds manufacturing-only items as FIXED lines with an origin. 5. Submit for review. |
| Transitions | BOM: DRAFT → IN_REVIEW → APPROVED (bound to the frozen revision) → SUPERSEDED |
| Events | BomRevised, BomApproved |
| Data | `bom.bom`, `bom.bom_line`, `bom.bom_line_refdes`, `bom.alternate` |
| Failures | Refdes mismatch with the schematic → BOM_SCHEMATIC_MISMATCH (blocking); an obsolete part → warning or block per policy |
| Compensation | A new BOM revision; an approved BOM is never edited |
| Gates | G-BOM: CE + ME approval; required for freeze class PROTOTYPE and above |

## O.9 WF-08 Schematic (electrical design) creation and sync

| Field | Specification |
|---|---|
| Actors | Hardware engineer (HE), DE |
| Preconditions | Topology instantiated; component assignments for the power stage (preferred); EDA adapter available, or the manual package path |
| Steps | 1. MOD-09 generates a scaffold (DR-021): hierarchical sheets per topology object, symbol placeholders, nets named from topology nets, net classes, refdes reservations. 2. Export to EDA (KiCad first, I.9) through MOD-16. 3. HE completes the design in the EDA tool: gate drive, sensing, auxiliary supplies, protection. 4. Import: a 3-way merge of base (last sync), PEEP and EDA (I.8). Conflicts are listed field by field, lossy fields are declared, and the engineer accepts per change. 5. Semantic checks SC-01…SC-10 run, including SC-01 that each topology net is realised by a schematic net and SC-05 pin-function consistency with the MCU allocation. 6. Cross-probe links are written to the trace graph. |
| Transitions | Electrical design: DRAFT; sync session OPEN → MERGED / ABANDONED |
| Events | ElectricalDesignSynchronised |
| Data | `sch.*`, `wp2.trace_link` (SCH_NET realises TOPO_NET) |
| Failures | EDA file schema version unsupported → ADAPTER_CAPABILITY_MISSING; conflicts unresolved → the session stays open, with no partial commit; SC failures → blocking or warning findings per rule |
| Compensation | Abandon the sync session; re-export the base |
| Gates | G-SCH: HE peer review plus PEL review of power-stage sheets; required before freeze class PROTOTYPE |

## O.10 WF-09 MCU selection and resource allocation

| Field | Specification |
|---|---|
| Actors | Firmware lead (FWL), HE |
| Preconditions | Control requirements (MOD-03), PWM channel count from the topology (6 for 2L, 12 for NPC), sensing list, comms list |
| Steps | 1. FWL derives the resource demand (J.3): PWM pairs with complementary outputs and dead time, break inputs, synchronised ADC triggers, ADC channels and sample time, comms, timers, memory and CPU budget from TB-01…10. 2. MOD-10 screens the MCU catalogue (by silicon revision, with errata). 3. CSP allocation per candidate (DR-026). An unsatisfiable candidate reports a minimal unsatisfiable set. 4. FWL selects the MCU. The allocation is written, and candidate pin changes are pushed to MOD-09 (WF-08 sync). 5. Timing budget check: the ISR WCET estimate against the PWM period (J.6). |
| Events | McuAllocationChanged, ComponentAssignmentChanged |
| Data | `fw.peripheral_allocation`, `fw.pin_allocation`, `fw.timing_budget` |
| Failures | No feasible MCU → MUS report; timing budget exceeded → finding against TB-xx |
| Compensation | Re-allocate; the pin diff propagates as a new candidate change |
| Gates | G-FWA: FWL + HE approval of the allocation (pin freeze); required before PCB layout release |

## O.11 WF-10 Firmware build

| Field | Specification |
|---|---|
| Actors | Firmware engineer (FWE), CI system |
| Preconditions | Firmware repository registered; allocation approved or in DRAFT; toolchain pinned in lockfile E |
| Steps | 1. MOD-10 generates the BSP configuration (pin mux, PWM/ADC configuration headers) from the allocation as a versioned artefact. 2. FWE commits to Git. A CI webhook sends a BuildRequested event to MOD-16. 3. The CI build runs with the pinned toolchain in a container. Static analysis (MISRA subset per policy) and unit tests run. 4. Artefacts: ELF, HEX/BIN, map file and SBOM, hashed. 5. Reproducibility check: a second build gives the same hash, when policy requires it. 6. MOD-10 registers the build run linked to the commit, revision and allocation hash. |
| Transitions | Build: QUEUED → RUNNING → COMPLETED / FAILED |
| Events | FirmwareBuildCompleted |
| Data | `fw.build_run` (RECORD), `wp2.artifact` |
| Failures | Toolchain not available → BLOCKED_TOOL_UNAVAILABLE; generated BSP hash ≠ the hash committed in the repository → BSP_DRIFT finding |
| Compensation | New build; failed builds are kept as records |
| Gates | G-FWR: firmware release approval at WF-15 (signing outside PEEP, J.9) |

## O.12 WF-11 Simulation

| Field | Specification |
|---|---|
| Actors | DE, simulation engineer (SE) |
| Preconditions | Simulation template PUBLISHED and pinned; tool agent online or the manual path |
| Steps | 1. SE creates a scenario: template, contexts, solver settings, probe map (L.3). 2. MOD-12 resolves the parameters (snapshot) and builds the job. 3. MOD-16 dispatches a signed job to an agent with the capability. 4. The agent prepares, executes, collects and normalises the results. 5. MOD-12 validates the results (L.5: convergence, steady-state detection, energy balance) and writes result quantities. 6. Correlation with analytical results (for example simulated Tj against the G-08 result), with tolerances from the model validation matrix. |
| Events | SimulationCompleted, ModelCorrelationRecorded |
| Data | `sim.run`, `sim.result_quantity`, `sim.correlation`, evidence |
| Failures | Steady state not reached → SIM_NOT_STEADY; licence unavailable → BLOCKED_TOOL_UNAVAILABLE; correlation outside tolerance → finding against the model validation matrix |
| Compensation | Re-run with changed settings; manual import (N.10) |
| Gates | None directly; simulation evidence feeds G-DES and G-VER |

## O.13 WF-12 Verification (test execution)

| Field | Specification |
|---|---|
| Actors | Test engineer (TE), test manager (TM), safety officer (SO) for hazardous tests |
| Preconditions | Test plan and cases linked to requirements; DUT build identity (hardware revision, firmware build, BOM revision) recorded |
| Steps | 1. TE requests readiness (I-19). Checks: equipment calibration valid, DUT configuration recorded, hazard assessment approved, firmware build is registered, procedure revision is approved. 2. TM approves execution. For HV/high-energy tests the SO also approves. 3. Execution: measurements are captured by an automated adapter or a manual import with attestation. 4. Results: pass/fail against criteria; deviations are recorded. 5. Coverage update in the RTM. |
| Transitions | Execution: PLANNED → READY → IN_PROGRESS → COMPLETED / ABORTED; result: PASS / FAIL / INCONCLUSIVE |
| Events | TestResultRecorded |
| Data | `vv.test_execution`, `vv.measurement`, `vv.result`, evidence |
| Failures | Readiness blocked → TEST_READINESS_BLOCKED; DUT identity mismatch → result INVALID |
| Compensation | Re-test; results are never edited, a retest creates a new execution |
| Gates | G-RDY (readiness), G-VER (verification acceptance by TM) |

## O.14 WF-13 Engineering change

| Field | Specification |
|---|---|
| Actors | Change requester, change owner, change control board (CCB) |
| Preconditions | Base revision FROZEN or RELEASED |
| Steps | 1. Change request (CR) with motivation and scope. 2. Impact preview (read-only, `GET /impact-preview`) on the proposed changes (P.4). 3. CCB triage: accept or reject, and assign a change class (P.5). 4. MOD-14 creates a DRAFT child revision from the base (copy-on-write). 5. Edits are made. Affected domains re-run their workflows as indicated by the impact report. 6. Change verification: affected evidence is re-established or justified. 7. Freeze (WF-14). |
| Transitions | CR: SUBMITTED → TRIAGED → ACCEPTED / REJECTED → IMPLEMENTED → CLOSED |
| Events | ChangeRequestAccepted, ImpactComputed, RevisionFrozen |
| Data | `chg.change_request`, `chg.impact_report` (RECORD), child revision |
| Failures | Impact report incomplete (an unresolved dependency) → the CR cannot pass to IMPLEMENTED |
| Compensation | Reject the child revision (REJECTED) |
| Gates | G-CCB (acceptance), G-CHG-VER (change verification closure) |

## O.15 WF-14 Revision freeze

| Field | Specification |
|---|---|
| Actors | Revision owner, approvers per freeze class |
| Preconditions | DRAFT → IN_REVIEW done by submit |
| Steps | 1. Submit: MOD-14 validates that the lockfile is complete for the required sections and that the revision content hash is computable. 2. The freeze policy for the class (ARCHITECTURE, DESIGN, PROTOTYPE, PRODUCTION) is evaluated: required gates approved, no blocking findings, no stale evidence among required evidence, required runs current (plan hash equals the current plan). 3. Approvals are collected (MOD-15). 4. Freeze: the revision becomes FROZEN, and the content hash and lockfile hash are recorded and signed (Q.6). 5. EV-RevisionFrozen is published. |
| Transitions | IN_REVIEW → FROZEN, or IN_REVIEW → DRAFT (returned) / REJECTED |
| Events | RevisionSubmitted, RevisionReturned, RevisionFrozen |
| Failures | FREEZE_POLICY_UNMET with the list of failed conditions; a concurrent edit is impossible (IN_REVIEW is not editable) |
| Compensation | Return to DRAFT |
| Gates | Per freeze class (O.17) |

## O.16 WF-15 Product release

| Field | Specification |
|---|---|
| Actors | Release manager (RM), quality, compliance authority, FWL |
| Preconditions | Revision FROZEN class PRODUCTION; verification complete for the release scope |
| Steps | 1. The RM creates a release record (scope: hardware, firmware, documentation; effectivity). 2. Release checklist: G-VER complete for the scope, released BOM approved, manufacturing package (I-17) built, firmware binary hash equals the verified build hash, compliance evidence attached (by reference: PEEP does not certify, A.6). 3. The firmware signing request goes to the external signing service (keys outside PEEP), and the signed binary hash is recorded. 4. Approvals: RM + quality + compliance. 5. Release status RELEASED. BOM kind RELEASED. Effectivity starts. |
| Transitions | Release record: DRAFT → PENDING_APPROVAL → RELEASED → (later) SUPERSEDED / WITHDRAWN |
| Events | ReleaseRecorded |
| Failures | Binary hash mismatch → block plus security alert; missing evidence → checklist failure |
| Compensation | Withdraw (WITHDRAWN) with a reason; never delete |
| Gates | G-REL |

## O.17 Gate table

| Gate | Object | Approver roles (≠ author) | Required by |
|---|---|---|---|
| G-REQ | Requirement baseline | PO | Freeze ARCHITECTURE |
| G-ARCH | Architecture decisions | SA + PEL | Freeze ARCHITECTURE |
| G-DES | Design analysis assessment | PEL + independent reviewer | Freeze DESIGN |
| G-CMP | Component revision | CE | Release use of the component |
| G-BOM | BOM | CE + ME | Freeze PROTOTYPE |
| G-SCH | Electrical design | HE peer + PEL | Freeze PROTOTYPE |
| G-FWA | MCU allocation | FWL + HE | PCB release |
| G-PCB | PCB constraint compliance | HE + safety/compliance reviewer | Freeze PROTOTYPE |
| G-RDY | Test readiness | TM (+ SO for hazardous tests) | Test execution |
| G-VER | Verification acceptance | TM | Freeze PRODUCTION / release |
| G-CCB | Change acceptance | CCB | Change implementation |
| G-REL | Release | RM + quality + compliance | Release |

The gate roles above are PROPOSED. Organisational role mapping is OI-041 (owner: product owner).
