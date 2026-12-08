# Part S — Implementation roadmap

## S.1 Reconciling the three roadmaps

There are three roadmaps in the sources. Revision 3.0 keeps the AIB increment structure (S0–S5, AIB §21, as refined by S1 Rev 0.2). It extends that structure with S6–S9 for the product-development domains that the AIB did not schedule (schematic, BOM, firmware, PCB, simulation, verification, release). The table maps the other two roadmaps onto it.

| Revision 3.0 phase | AIB Rev 1.1 | Review (REV §14) | v2.3 (§16) | Status |
|---|---|---|---|---|
| S0 Contracts and spikes | S0 | P0 Decisions and spikes | Phase A (part) | PROPOSED |
| S1 Walking skeleton (2L, structure + parameters + lifecycle) | S1 | P1 Engineering core (part) | Phase A–B | PROPOSED; S1 Rev 0.2 is the execution spec |
| S2 First engineering flow (evaluator, one method, one constraint, evidence) | S2 | P1 (rest) | Phase B | PROPOSED |
| S3 Coupled engineering model (losses, thermal, components) | S3 | P2 Inverter loss/thermal slice | Phase C (part) | PROPOSED |
| S4 Generalisation (NPC, rectifier, split link) | S4 | P3 Full reference chain (part) | Phase C | PROPOSED |
| S5 Hardening and migration | S5 | P3 (part) | Phase F (part) | PROPOSED |
| S6 BOM and schematic | — (new) | P4 Tools and EDA | Phase D | PROPOSED (new) |
| S7 MCU, firmware and HW↔FW trace | — (new) | P5 Firmware and verification trace | Phase E | PROPOSED (new) |
| S8 Simulation, verification and PCB constraints | — (new) | P4/P5 | Phase D–E | PROPOSED (new) |
| S9 Release governance, AI and scale | — (new) | P6 Release governance and scale | Phase F | PROPOSED (new) |

The durations are judgement-based (AIB-D24). They assume a team of 4–6 with at least one power-electronics engineer who writes code. The Review's effort estimate (about 15–20 person-years to a credible single-family platform, REV §14) is retained as a planning risk (RK-01), not as a commitment.

## S.2 Micro-module specification template (20 fields)

Every micro-module (MM-xx.yy) is specified with these 20 fields before its phase starts. The phase entry criterion EC-1 is "20-field specs approved for all micro-modules of the phase". Section S.4 gives the full specifications for the micro-modules on the critical path of S1–S2 and the first product-development phases (S6, S7). The remaining micro-modules are listed per phase in S.3, and their 20-field specifications are phase-entry deliverables (OI-060).

| # | Field | Content |
|---|---|---|
| 1 | ID | MM-xx.yy |
| 2 | Name | — |
| 3 | Parent module | MOD-xx |
| 4 | Owner | Work-package owner (WP2/WP3/WP4A/WP5/…) |
| 5 | Purpose | One sentence |
| 6 | Responsibilities | What it does |
| 7 | Not responsible for | Explicit exclusions, to prevent overlap |
| 8 | Inputs | Commands, queries and events consumed |
| 9 | Outputs | Results, records and events produced |
| 10 | Data owned | Tables and columns written by this MM only |
| 11 | Interfaces provided | Port operations (I-xx) |
| 12 | Interfaces consumed | Port operations used |
| 13 | Events | Emitted / consumed |
| 14 | Invariants | Must always hold |
| 15 | Error codes | From the N.7 catalogue |
| 16 | Algorithm and complexity | Key algorithm and its O() |
| 17 | Performance target | Measurable |
| 18 | Security | Authorisation and data handling |
| 19 | Tests | Acceptance test IDs |
| 20 | Phase and exit criterion | When it is done |

## S.3 Phase specifications

### S0 Contracts and spikes (weeks 1–4, overlaps S1)

| Field | Specification |
|---|---|
| Scope | Close OD-03, OD-05, OD-14 (CP PROPOSED → APPROVED); OD-01 constraint-language spike with corpus; OD-02 unit-library spike; decide D-1 (DR-018) and D-2 (S1); path-grammar parser; schemas for the slice tables; ADR approvals DR-001…DR-031 as required by S1 |
| Micro-modules | MM-04.03 (spike), MM-06.05 (spike), MM-05.04 path parser |
| Inputs | CP, S1 Rev 0.2, this master |
| Outputs | Approved ADRs; spike reports; frozen S1 schema v0 |
| Dependencies | Decision owners available (RK-03) |
| DB changes | Schema v0 draft (not yet migrated to a shared environment) |
| Interfaces | I-1, I-2, I-3 signatures frozen at v0 |
| Tests | Path-grammar property tests; OD-01 corpus results (all TC-01…TC-12 expressible) |
| Acceptance | All S1-blocking decisions APPROVED or explicitly deferred with a mitigation |
| Risks | Decisions slip (RK-03); OD-01 spike finds the AST insufficient |
| Exit gate | GA (S1 Rev 0.2 gate A): decisions closed |

### S1 Walking skeleton (weeks 2–12)

| Field | Specification |
|---|---|
| Scope | WP2: DRAFT/IN_REVIEW/FROZEN, WORKING freeze, lockfile A and B, audit, entity registry. WP3: parameter definitions with bindable type and quantity identity, values with five attributes, DESIGN_WIDE and OPERATING_POINT contexts, ENV-INV-001 named points, proposals. WP4A: vocab, cells, `inv.vsi2l`, `dcl.2w`; instantiation; CV-01…CV-12; port binding; switching-state definitions loaded (evaluated in S2). Evaluator v0 for applicability (DR-018) |
| Micro-modules | MM-01.01–01.04, MM-02.01–02.02, MM-04.01–04.05, MM-05.01–05.07, MM-14.01–14.03, MM-14.06, MM-15.02–15.03, MM-06.05 (v0 subset) |
| Inputs | S0 outputs |
| Outputs | Running service: create a 2L design, bind it, enter parameters, freeze, replay the structure hash |
| Dependencies | S0 GA |
| DB changes | Migrations 0001–00xx: `platform.*`, `wp2.*`, `wp2.package_*`, `wp4a.*`, `wp3.*`, triggers TR-1…TR-5, RLS roles |
| Interfaces | I-1, I-2, I-3, I-7, I-8 (v1) |
| Tests | S1 P-01, P-02, P-06…P-15; N-01, N-05, N-06, N-07, N-13, N-16; 2L counts (10/56/5+12/50/8, F.11); triple-FK negative tests |
| Acceptance | All S1 tests pass in CI; the 2L worked model reproduces F.11 exactly |
| Risks | Registry trigger performance (RK-05); scope creep into methods |
| Exit gate | GB–GD (S1 Rev 0.2) |

### S2 First engineering flow (weeks 10–20)

| Field | Specification |
|---|---|
| Scope | Full evaluator (OD-01); method package `dc.min_voltage_2l` (G-04) with resolution and lockfile C; TC-05 with all five result states; DIRECT and DERIVED allocation; one CalculationRun; one evidence artefact; assessment; RELEASE freeze policy; replay with integrity verification; interlock and transition checks |
| Micro-modules | MM-03.02, MM-03.03, MM-04.06, MM-06.01–06.07, MM-06.09, MM-14.04, MM-14.07 |
| Outputs | First reproducible assessed run |
| Dependencies | S1 |
| DB changes | `req.*`, `wp5.*`, `wp5.method_*`, `wp5.constraint_definition_version`, `wp2.evidence`, `wp2.evidence_link` |
| Interfaces | I-4, I-5, I-6, I-9, I-11, I-12 (analysis only) |
| Tests | S1-spec P-03…P-05, P-16…P-19, P-21…P-25; N-02…N-04, N-09…N-12, N-14, N-15; golden vectors TV-G04 |
| Acceptance | Replay of a frozen revision gives identical output hashes |
| Exit gate | XS2: one end-to-end requirement → run → evidence → freeze chain |

### S3 Coupled engineering model (weeks 18–36)

| Field | Specification |
|---|---|
| Scope | G-01…G-03, G-07, G-08 (SG-ET), G-09/G-10, G-11, G-12 as method packages; component read-through and lockfile D (about 20 devices, OD-13 calibration product); generated envelope points; impact engine v1 (computational only) |
| Micro-modules | MM-06.04, MM-06.08, MM-07.01–07.04, MM-07.06, MM-05.09 |
| DB changes | `comp.*`, `wp5.run_input`, `wp5.stale_index` |
| Interfaces | I-10, I-12 (impact), I-13 |
| Tests | All worksheet golden vectors (36/36 at present, Appendix B); SG convergence negative tests; component selection tests; NFR-005 benchmark B-02 |
| Acceptance | Loss and Tj results within the model validation matrix tolerance against the calibration data (T.8) |
| Risks | Calibration data unavailable (OD-13, RK-04) |
| Exit gate | Review Gate 2 criteria (REV §14) |

### S4 Generalisation (after S3)

| Field | Specification |
|---|---|
| Scope | `dcl.split`, `inv.npc3l` (both variants), T-type, rectifier packages; DC_BUS_3W conformance; NP-balance method; G-02, G-05, G-06 complete |
| DB changes | None structural (packages only); a demonstration of the knowledge-only extension (NFR-010) |
| Tests | NPC counts (22/114/12+24/102/14, F.12); WP4A AT-02, AT-06, AT-17; NT-04, NT-05, NT-09…NT-11 |
| Exit gate | NFR-010 demonstrated: new topologies added without core code change |

### S5 Hardening and migration (parallel with S4)

| Field | Specification |
|---|---|
| Scope | Replay test across a runtime upgrade (lockfile E itself built in S2-REL, DR-062); migration of the legacy WP3 catalogue and WP13 enums (CP §4); performance benchmarks B-01…B-05; backup/restore drill; security hardening (Q.2–Q.5) |
| Tests | Migration tests from the WP13 starter schema; benchmark report; restore drill report |
| Exit gate | NFR-004…NFR-007 measured and met |

### S6 BOM and schematic (months ~9–15)

| Field | Specification |
|---|---|
| Scope | MOD-08 BOM (engineering/prototype kinds, effectivity, alternates, diff, export); MOD-09 electrical design repository, scaffold generator (DR-021), KiCad adapter with 3-way sync, semantic checks SC-01…SC-10, cross-probe; XG-1, XG-2 |
| Micro-modules | MM-08.01–08.07, MM-09.01–09.09, MM-16.01–16.06 (adapter SDK, KiCad adapter, manual import) |
| Inputs | Component assignments (S3), topology instances (S1/S4) |
| Outputs | Reference product power-stage schematic in sync with PEEP; ENGINEERING BOM consistent with it |
| DB changes | `bom.*`, `sch.*`, `integ.tool_*`, `integ.agent`, `integ.tool_execution` |
| Interfaces | I-14, I-15, I-20 |
| Tests | T-BOM-01…10, T-SCH-01…12; round-trip KiCad fidelity tests with the declared lossy-field list |
| Acceptance | A schematic edit in KiCad shows up as a reviewed change in PEEP, and the BOM diff is correct |
| Risks | EDA format churn (RK-08); scaffold over-expectation (DR-021 managed) |
| Exit gate | XG-1 and XG-2 pass on the reference product |

### S7 MCU, firmware and HW↔FW trace (months ~13–20)

| Field | Specification |
|---|---|
| Scope | MOD-10: MCU catalogue (≥ 2 families, by silicon revision), allocation CSP with MUS, BSP configuration generator, toolchain registry (lockfile E), CI build ingestion, timing budget service, firmware release manifest; XG-3, XG-4 |
| Micro-modules | MM-10.01–10.11, MM-04.09 |
| Inputs | Control requirements, pin nets from S6 |
| Outputs | Allocation for 2L (6 PWM) and NPC (12 PWM); generated `hal_*` configuration; registered reproducible build |
| DB changes | `fw.*` |
| Interfaces | I-16 |
| Tests | T-FW-01…14; MUS correctness test (known-infeasible case); BSP drift detection; reproducible-build check |
| Acceptance | A pin change in the allocation propagates to a schematic sync proposal and a BSP rebuild with full trace |
| Risks | MCU data effort (RK-09); errata modelling incomplete |
| Exit gate | XG-3 and XG-4 pass; HIL timing test on a reference board (if available) or documented deferral |

### S8 Simulation, verification and PCB constraints (months ~15–24)

| Field | Specification |
|---|---|
| Scope | MOD-12 template registry, scenarios, one automated adapter + manual import, normalisation, correlation; MOD-13 test plans, readiness gate, measurement ingestion, acceptance, coverage; MOD-11 constraint compiler (creepage inputs, net classes), report ingestion, manufacturing package; XG-5, XG-6 |
| DB changes | `sim.*`, `vv.*`, `pcb.*` |
| Interfaces | I-17, I-18, I-19 |
| Tests | T-SIM, T-VV, T-PCB-01…08 |
| Acceptance | Simulated Tj correlates with G-08 within the matrix tolerance; one test execution traced to requirements in the RTM |
| Exit gate | Model validation matrix rows for G-07/G-08 at status VALIDATED (L5) |

### S9 Release governance, AI and scale (months 24+)

| Field | Specification |
|---|---|
| Scope | MOD-14 release service, release BOM, effectivity, signing integration (external); MOD-17 AI use cases UC-AI-1…4 behind evaluation gates; change-control workflows (WF-13) complete; multi-product scale; message broker if triggered (R.2) |
| Tests | Release workflow E2E; AI evaluation harness thresholds; scale benchmarks |
| Exit gate | First product revision released through PEEP with complete evidence |

## S.4 Critical micro-module specifications (20-field)

### MM-14.02 Entity registry

| # | Field | Specification |
|---|---|---|
| 1 | ID | MM-14.02 |
| 2 | Name | Entity registry |
| 3 | Parent | MOD-14 |
| 4 | Owner | WP2 |
| 5 | Purpose | Give every typed engineering entity a registered identity (id, kind, design_revision_id), so that references are checked by foreign key |
| 6 | Responsibilities | Insert the registry row in the same transaction as the domain row (TR-1); reject kind changes; copy rows on revision copy; serve kind lookups |
| 7 | Not responsible for | Domain content; authorisation; the audit log (which keeps unvalidated polymorphic references by design) |
| 8 | Inputs | Domain inserts (trigger-driven) |
| 9 | Outputs | `platform.entity` rows |
| 10 | Data owned | `platform.entity` |
| 11 | Provided | `register` (internal), `kind_of(id)`, FK target for all typed references |
| 12 | Consumed | none |
| 13 | Events | none (domain events carry the entity) |
| 14 | Invariants | (id) unique; (id, kind, design_revision_id) unique; kind immutable; a revision-scoped entity's revision equals its owner's revision |
| 15 | Errors | ENTITY_KIND_MISMATCH, ENTITY_REVISION_SCOPE_VIOLATION |
| 16 | Algorithm | Trigger insert O(1); revision copy O(n) bulk `INSERT … SELECT` |
| 17 | Performance | Revision copy of 50k entities ≤ 5 s (B-01) |
| 18 | Security | Writable only by the owner role through triggers; RLS by project |
| 19 | Tests | S1 N-13, N-16; triple-FK negative tests; copy test |
| 20 | Phase / exit | S1; exit when all typed references in S1 tables use the triple FK |

### MM-14.03 Lockfile service

| # | Field | Specification |
|---|---|---|
| 1 | ID | MM-14.03 |
| 2 | Name | Lockfile service |
| 3 | Parent | MOD-14 |
| 4 | Owner | WP2 (sections populated by domain owners) |
| 5 | Purpose | Pin every knowledge and runtime dependency of a design revision |
| 6 | Responsibilities | Maintain sections A (packages), B (topologies), C (method resolutions), D (component revisions), E (runtime); compute the lockfile hash; verify on freeze and replay |
| 7 | Not responsible for | Resolution logic (MOD-06 for methods, MOD-05 for topologies) |
| 8 | Inputs | Pin requests from the domain modules |
| 9 | Outputs | `wp2.lockfile_*_pin`; lockfile hash |
| 10 | Data owned | `wp2.lockfile_*_pin` |
| 11 | Provided | I-1 `get_lockfile`, `verify_lockfile`; internal `pin(section, key, version, hash)` |
| 12 | Consumed | MOD-04 `resolve_package` |
| 13 | Events | LockfileUpdated |
| 14 | Invariants | One entry per (section, key) per revision; entries immutable after DRAFT; every pinned version PUBLISHED at the time of pinning |
| 15 | Errors | PACKAGE_NOT_PUBLISHED, LOCKFILE_INCOMPLETE, LOCKFILE_HASH_MISMATCH |
| 16 | Algorithm | Canonical JSON (sorted keys) → SHA-256 |
| 17 | Performance | Verify ≤ 1 s for 5k entries |
| 18 | Security | Hash included in the signed freeze record (Q.6) |
| 19 | Tests | Replay tests; tamper test |
| 20 | Phase / exit | S1 (A, B), S2 (C), S3 (D), S5 (E) |

### MM-05.01 Instantiator

| # | Field | Specification |
|---|---|---|
| 1 | ID | MM-05.01 |
| 2 | Name | Topology instantiator |
| 3 | Parent | MOD-05 DS |
| 4 | Owner | WP4A |
| 5 | Purpose | Expand a pinned topology template into design objects, terminals, ports, nets and memberships |
| 6 | Responsibilities | Evaluate applicability (via MM-06.05); expand repetitions (`leg[1..3]`); create canonical paths; register bindables; compute the structure hash; run CV-01…CV-12 |
| 7 | Not responsible for | Inter-stage binding (MM-05.02); parameter values |
| 8 | Inputs | `instantiate(revision, template@version, parent_path, options)` |
| 9 | Outputs | DS rows; BindablesCreated |
| 10 | Data owned | `wp4a.design_object`, `wp4a.port_instance_terminal`, `wp4a.port_instance`, `wp4a.net_instance`, `wp4a.net_membership` |
| 11 | Provided | I-8 `instantiate`; I-2 bindable registration |
| 12 | Consumed | MM-04.04 template read; MM-06.05 evaluate; MM-14.03 pin (B) |
| 13 | Events | TopologyInstantiated, BindablesCreated |
| 14 | Invariants | All-or-nothing in one transaction; path uniqueness; counts equal the template's declared expansion |
| 15 | Errors | APPLICABILITY_FALSE, APPLICABILITY_UNKNOWN (requires override), CV_FAILED (with the CV ID), REVISION_NOT_EDITABLE |
| 16 | Algorithm | Template DAG walk O(objects + terminals) |
| 17 | Performance | NPC (22 objects, 114 terminals) ≤ 300 ms |
| 18 | Security | `design:write` on the revision |
| 19 | Tests | F.11/F.12 count tests; CV negative tests; idempotent retry |
| 20 | Phase / exit | S1 (2L), S4 (NPC and others) |

### MM-05.02 Port binder

| # | Field | Specification |
|---|---|---|
| 1 | ID | MM-05.02 |
| 2 | Name | Port binder |
| 3 | Parent | MOD-05 DS |
| 4 | Owner | WP4A |
| 5 | Purpose | Connect ports of neighbouring stages and unify their nets |
| 6 | Responsibilities | Port-type compatibility (TC-xx port rules); union-find over nets; inter-stage net creation at the lowest common ancestor (DR-019); alias records for pre-binding net paths |
| 7 | Not responsible for | Electrical value checks (MOD-06) |
| 8 | Inputs | `bind_ports(revision, port_a, port_b)` |
| 9 | Outputs | `wp4a.port_binding`, unified nets, `wp4a.net_alias` |
| 10 | Data owned | `wp4a.port_binding`, `wp4a.net_alias` |
| 11 | Provided | I-8 `bind_ports`, `unbind_ports` |
| 12 | Consumed | MM-05.04 path resolver |
| 13 | Events | StructureChanged |
| 14 | Invariants | A port is bound at most once (unless the port type is multi-drop); net membership remains a partition of terminals |
| 15 | Errors | PORT_TYPE_INCOMPATIBLE, PORT_ALREADY_BOUND, DUPLICATE_QUANTITY_BINDING |
| 16 | Algorithm | Union-find with path compression, O(α(n)) per union |
| 17 | Performance | ≤ 50 ms per binding |
| 18 | Security | `design:write` |
| 19 | Tests | S1 N-05; alias resolution tests (OI-033) |
| 20 | Phase / exit | S1 |

### MM-05.05 Parameter service

| # | Field | Specification |
|---|---|---|
| 1 | ID | MM-05.05 |
| 2 | Name | Parameter service |
| 3 | Parent | MOD-05 PC |
| 4 | Owner | WP3 |
| 5 | Purpose | Store and serve object-bound parameter values with five attributes per context |
| 6 | Responsibilities | Batch upsert; attribute rules (E.5); unit and dimension checks; binding policy (E.8); snapshot (I-3); derived writes (I-4) with the run ID; proposals |
| 7 | Not responsible for | Computing values (MOD-06); context generation (MM-05.06) |
| 8 | Inputs | `PUT /parameters`; I-4 writes |
| 9 | Outputs | `wp3.parameter_instance`; ParameterValuesChanged |
| 10 | Data owned | `wp3.parameter_instance`, `wp3.parameter_proposal` |
| 11 | Provided | I-3 `resolve_parameter_snapshot`; I-4 `write_derived_values` |
| 12 | Consumed | MM-04.05 definitions; MM-04.03 units; MM-05.04 paths |
| 13 | Events | ParameterValuesChanged |
| 14 | Invariants | Unique (revision, bindable, definition@version, context); UNKNOWN never defaulted; DERIVED only with a run ID |
| 15 | Errors | UNIT_DIMENSION_MISMATCH, PARAM_RANGE_VIOLATION, DUPLICATE_QUANTITY_BINDING, REVISION_FROZEN |
| 16 | Algorithm | Batch upsert with `ON CONFLICT`; snapshot = sorted canonical rows → hash |
| 17 | Performance | 1k-value batch ≤ 500 ms; snapshot of 20k values ≤ 1 s |
| 18 | Security | `design:write`; proposals from the AI identity only via I-22 |
| 19 | Tests | S1 P-06…P-12; E.14 example |
| 20 | Phase / exit | S1 |

### MM-06.05 Evaluator library

| # | Field | Specification |
|---|---|---|
| 1 | ID | MM-06.05 |
| 2 | Name | Evaluator library |
| 3 | Parent | MOD-06 |
| 4 | Owner | WP5 |
| 5 | Purpose | The single evaluator for the neutral JSON AST (OD-01): applicability, constraints, interlocks |
| 6 | Responsibilities | Typecheck (dimensions, enums); evaluate in K3 with an error channel (D.6); margins |
| 7 | Not responsible for | Method kernels; storage |
| 8 | Inputs | AST + bindings + values |
| 9 | Outputs | K3 result, margin, diagnostics |
| 10 | Data owned | none (pure library; version pinned in lockfile E) |
| 11 | Provided | I-6 `typecheck`, `evaluate` |
| 12 | Consumed | MM-04.03 units |
| 13 | Events | none |
| 14 | Invariants | Deterministic; no I/O; total over all inputs (ERROR, never an exception escape) |
| 15 | Errors | EXPR_TYPE_ERROR, EXPR_UNKNOWN_OPERATOR |
| 16 | Algorithm | Recursive descent over the AST, O(nodes) |
| 17 | Performance | ≥ 100k evaluations/s for typical TC expressions |
| 18 | Security | No eval; depth and size limits |
| 19 | Tests | K3 truth-table tests; fuzzing; corpus of TC-01…TC-12 |
| 20 | Phase / exit | v0 S1 (applicability subset, DR-018); full S2 |

### MM-06.02 Planner

| # | Field | Specification |
|---|---|---|
| 1 | ID | MM-06.02 |
| 2 | Name | Execution planner |
| 3 | Parent | MOD-06 |
| 4 | Owner | WP5 |
| 5 | Purpose | Build a hashed execution plan from requested outputs |
| 6 | Responsibilities | Backward chaining over method bindings; DAG construction; Tarjan SCC → solver groups; declared-cycle check; plan hash (D.7) |
| 7 | Not responsible for | Execution; numerics |
| 8 | Inputs | Requested outputs, method resolutions, structure |
| 9 | Outputs | Plan (nodes, edges, SGs, hash) |
| 10 | Data owned | `wp5.plan` (RECORD) |
| 11 | Provided | Part of I-12 |
| 12 | Consumed | MM-06.01 resolver; I-5 |
| 13 | Events | none |
| 14 | Invariants | Every cycle is a declared SG, otherwise DEPENDENCY_CYCLE; the plan hash is independent of request ordering |
| 15 | Errors | DEPENDENCY_CYCLE, METHOD_BINDING_UNRESOLVED, OUTPUT_NOT_PRODUCIBLE |
| 16 | Algorithm | Tarjan O(V+E) |
| 17 | Performance | ≤ 2 s for the reference product (R.5) |
| 18 | Security | Read-only |
| 19 | Tests | Planner property tests (permutation invariance); SG detection tests |
| 20 | Phase / exit | S2 (acyclic), S3 (SGs) |

### MM-08.01 BOM generator

| # | Field | Specification |
|---|---|---|
| 1 | ID | MM-08.01 |
| 2 | Name | BOM generator |
| 3 | Parent | MOD-08 |
| 4 | Owner | MOD-08 owner (component engineering) |
| 5 | Purpose | Derive BOM lines from assignments, symbol instances and quantity rules |
| 6 | Responsibilities | Line grouping; quantity rules (PER_REFDES, PER_PARALLEL_COUNT, FIXED, FORMULA_REF); refdes linkage; effectivity stamp |
| 7 | Not responsible for | Sourcing prices; refdes allocation (MOD-09) |
| 8 | Inputs | `generate_bom(revision, kind, scope)` |
| 9 | Outputs | `bom.bom`, `bom.bom_line`, `bom.bom_line_refdes` |
| 10 | Data owned | Those tables |
| 11 | Provided | I-14 `generate_bom` |
| 12 | Consumed | I-13 component data; I-15 symbol instances |
| 13 | Events | BomRevised |
| 14 | Invariants | quantity = count(refdes) for PER_REFDES; every line references an approved component revision for kinds ≥ PROTOTYPE |
| 15 | Errors | BOM_SCHEMATIC_MISMATCH, COMPONENT_NOT_APPROVED |
| 16 | Algorithm | Group-by over (component revision, item path), O(n log n) |
| 17 | Performance | 2k-line BOM ≤ 2 s |
| 18 | Security | Export restrictions per classification |
| 19 | Tests | T-BOM-01…05 |
| 20 | Phase / exit | S6 |

### MM-09.07 EDA mapper and 3-way synchroniser

| # | Field | Specification |
|---|---|---|
| 1 | ID | MM-09.07 |
| 2 | Name | EDA mapper and 3-way synchroniser |
| 3 | Parent | MOD-09 |
| 4 | Owner | MOD-09 owner (hardware engineering tools) |
| 5 | Purpose | Merge EDA-side and PEEP-side changes against the last synchronised base |
| 6 | Responsibilities | Map the native model to the canonical model; diff base→PEEP and base→EDA; classify changes (non-conflicting, conflicting, lossy); session management; accept/reject per change |
| 7 | Not responsible for | Native file parsing (the adapter); semantic checks (MM-09.05) |
| 8 | Inputs | Normalised EDA model from the adapter; PEEP model; base snapshot |
| 9 | Outputs | Sync session with a change list; merged model on acceptance |
| 10 | Data owned | `sch.sync_snapshot`, `sch.sync_report`, `sch.sync_change` (I.3) |
| 11 | Provided | I-15 `import`, `export`, `accept_sync` |
| 12 | Consumed | I-20 adapter jobs |
| 13 | Events | ElectricalDesignSynchronised |
| 14 | Invariants | No partial commit; every lossy field declared in the adapter manifest is reported, never silently dropped |
| 15 | Errors | SYNC_CONFLICT_UNRESOLVED, ADAPTER_CAPABILITY_MISSING, SYNC_BASE_MISSING |
| 16 | Algorithm | Keyed diff by stable IDs (UUID in an EDA user field, fallback refdes + sheet path), O(n) |
| 17 | Performance | 5k-symbol design ≤ 30 s |
| 18 | Security | Files via the Q.5 pipeline |
| 19 | Tests | T-SCH-06…T-SCH-10; round-trip fidelity |
| 20 | Phase / exit | S6 |

### MM-10.03 Allocation solver

| # | Field | Specification |
|---|---|---|
| 1 | ID | MM-10.03 |
| 2 | Name | MCU resource allocation solver |
| 3 | Parent | MOD-10 |
| 4 | Owner | MOD-10 owner (firmware lead) |
| 5 | Purpose | Assign the demanded functions to MCU peripherals and pins under hardware constraints |
| 6 | Responsibilities | CSP formulation; backtracking with forward checking (DR-026); minimal unsatisfiable set extraction; pin-lock respect |
| 7 | Not responsible for | Device catalogue content (MM-10.01); schematic changes (MOD-09 via sync) |
| 8 | Inputs | Demand set, candidate device@silicon revision, locks |
| 9 | Outputs | Allocation or MUS |
| 10 | Data owned | `fw.peripheral_allocation`, `fw.pin_allocation` |
| 11 | Provided | I-16 `allocate_resources` |
| 12 | Consumed | MM-10.01 |
| 13 | Events | McuAllocationChanged |
| 14 | Invariants | Allocation satisfies every hard constraint; an MUS is minimal by deletion filtering |
| 15 | Errors | ALLOCATION_INFEASIBLE (with MUS), DEVICE_REVISION_UNKNOWN |
| 16 | Algorithm | Worst-case exponential; bounded by a timeout (default 10 s) → ALLOCATION_TIMEOUT |
| 17 | Performance | NPC demand on a 100-pin device ≤ 2 s |
| 18 | Security | `design:write` |
| 19 | Tests | T-FW-02…05 |
| 20 | Phase / exit | S7 |
