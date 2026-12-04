# Part C — Complete system architecture

## C.1 Architectural views

| View | Question answered | Section | Diagram |
|---|---|---|---|
| Context | Who and what does PEEP interact with? | C.2 | D02 |
| Logical | Which modules exist, and what may depend on what? | C.3 | D03, D27 |
| Physical / deployment | Where does it run? | C.4 | D04, D26 |
| Application | How is a request processed inside the monolith? | C.5 | D23 |
| Domain | Which bounded contexts own which concepts? | C.6 | D05–D07 |
| Data | How is data stored, versioned and protected? | C.7, Part M | D24 |
| Integration | How are tools and external systems connected? | C.8, Part N | D20 |
| Security | Trust boundaries and controls | C.9, Part Q | D04 |
| Execution | Jobs, workers, agents, solver runtime | C.10 | D08, D13 |
| AI-assisted engineering | Where AI helps and what it may not do | C.11, Q.8 | — |

## C.2 Platform context

![D02 — Platform context. PEEP is the system of record. Specialist tools stay authoritative for their own execution and are reached only through agents.](../img/D02_context.png){width=17.0cm}

## C.3 Logical architecture

**Decision DR-002 (PROPOSED).** v2.3 §12.4 defines 48 micro-modules; the Review recommends about eight modules (REV §13.5, §14). Revision 3.0 defines **18 modules**. The eight Review modules are retained as the engineering core. Six product-development modules make schematic, BOM, firmware, PCB, simulation and verification first-class, as WP15 requires, and four support modules complete the set. Every v2.3 micro-module maps to exactly one Revision 3.0 module (C.13), so traceability is preserved. Modules are packages in one deployable, not services (C-1).

![D03 — Logical architecture by layer. Arrows point to the layer a module depends on. AI writes only through the same command API as the UI, under a restricted identity.](../img/D03_logical.png){width=17.0cm}

**Layer rule (retained from v2.3 §12.5, sharpened).** A module may depend only on modules in the same or a lower layer, through published interfaces (ports). Domain modules never import the web framework, ORM, UI or vendor SDKs (v2.3 §14.5). Cross-module orchestration lives in application use cases, never in database triggers. The only triggers are integrity triggers (Part M). The rule is enforced in CI with an import-contract linter.

![D27 — Module dependency graph. Edges point from the dependent module to the module it uses. The graph is acyclic.](../img/D27_modules.png){width=17.0cm}

## C.4 Physical and deployment architecture

![D04 — Physical deployment. All agent connections are outbound mTLS. The lab network is isolated, and the lab agent can sequence and read but is never part of a safety function.](../img/D04_physical.png){width=17.0cm}

| Node | Runs | Scaling | State |
|---|---|---|---|
| `peep-app` | REST API + all domain modules (FastAPI, PROPOSED DR-030) | 1–N replicas behind proxy; stateless | none (DB/object store) |
| `peep-worker-calc` | Method execution sandbox (NumPy/SciPy), solver groups | N workers; lease-based | none |
| `peep-worker-ingest` | Datasheet/EDA/firmware artefact parsing (sandboxed, size-limited) | N workers | none |
| `outbox-relay` | Event publication from the outbox table | 1 active (advisory lock), standby | DB |
| `agent-gateway` | Signed job dispatch to local/remote/lab agents | 1–2 | DB |
| PostgreSQL ≥ 15 | All relational data | Primary + streaming replica; PITR | durable |
| Object store | Artefacts (versioned, retention lock) | — | durable |
| Local agent | Licensed desktop tools, MCU programming | per workstation | local cache only |
| Remote agent | Containerised builds, simulations, static analysis | ephemeral | none |
| Lab agent | Instrument read-out, non-hazardous sequencing | per lab | none |
| Signing service + HSM | Firmware image signing for approved releases only | isolated | keys in HSM |

## C.5 Application architecture (request path)

Each command follows the same path. Validation, authorisation, the domain change, the audit record and the outbox event commit in one transaction (v2.3 §13.3.2):

1. The transport layer (REST) validates the schema, authenticates (OIDC) and resolves the project scope.
2. The application use case authorises the action against role and object.
3. The domain module enforces invariants in pure functions, with no I/O.
4. The repository writes the change, the `audit_event` and the `outbox_event` in one transaction, using an optimistic concurrency token.
5. The response returns the new revision token and any job reference.

The sequence appears in Figure D23 (Part N).

## C.6 Domain architecture — bounded contexts and ownership

The ownership model of AIB §4 is retained. Each shared entity has exactly one owning module (WP code in brackets). Other modules read it through interfaces and write only through the owner's commands.

| Bounded context | Owner | Owns (authoritative) | Does not own |
|---|---|---|---|
| Platform & revisions | MOD-14 (WP2) | Design revision lifecycle, entity registry, lockfile, freeze evaluation, release record, artefacts, evidence, audit | Engineering values |
| Knowledge packages | MOD-04 (WP2 registry; content owners per type) | Package versions and their content: object types and topologies (WP4A), parameter definitions (WP3), methods and constraint definitions (WP5), rules, simulation templates (MOD-12), component revisions (MOD-07) | Design instances |
| Design structure (DS) | MOD-05 / WP4A | Design objects, ports, port bindings, nets, memberships, NC declarations | Values |
| Parameters & contexts (PC) | MOD-05 / WP3 | Parameter instances, contexts, envelopes, configuration, proposals | Structure |
| Requirements | MOD-03 | Requirements, source spans, allocations (allocation evaluation is WP5) | Constraint results |
| Calculation | MOD-06 (WP5) | Method resolutions, constraint instances and results, calculation runs, solver results, assessment computation, instance graph | Parameter storage (writes via I-4) |
| Components | MOD-07 | Components, revisions, spec facts, curves, lifecycle events, sourcing snapshots | Assignments (MOD-05 DS) |
| BOM | MOD-08 | BOM, BOM revisions, lines, refdes groups, alternates, effectivity | Component facts |
| Electrical design | MOD-09 | Electrical design revisions, sheets, symbol instances, pins, schematic nets, net classes, power domains, isolation boundaries, ERC results, EDA mappings | BOM lines, MCU allocation |
| Firmware | MOD-10 | MCU/DSP capability models (knowledge), allocations, firmware requirements, components, tasks, timing/memory budgets, build configs, build runs, artefacts | Schematic pins |
| PCB | MOD-11 | PCB constraint sets, stack-ups, footprint maps, DRC/DFM results, manufacturing packages | Schematic connectivity |
| Simulation | MOD-12 | Scenarios, simulation runs, normalised results (templates are knowledge in MOD-04) | Solver numerics |
| Verification | MOD-13 | Verification plans, cases, procedures, benches, equipment, executions, measurements, results, defects | Release decisions |
| Workflow & jobs | MOD-15 | Job lifecycle, reviews, approvals (decision records are owned by the domain), notifications | Domain logic |
| Integration | MOD-16 | Tool registry, adapters, capability manifests, agents, tool executions | Results interpretation |
| AI | MOD-17 | AI proposal records, prompt templates, evaluation harness | Any approved state |
| Identity & audit | MOD-01 | Users, roles, grants, audit event store | — |
| Workspace | MOD-02 | Projects, products, variants (identity) | Variant configuration content (PC) |

### C.6.1 Ownership register by concern

Assignment §2.2 requires single ownership of lifecycle, revision, validation, evidence and execution. The table assigns each concern.

| Concern | Single owner | Rule |
|---|---|---|
| Design revision lifecycle and freeze | MOD-14 (WP2) | Only MOD-14 changes `design_revision.state` (TR-4) |
| Knowledge package lifecycle (DRAFT→PUBLISHED→DEPRECATED→RETIRED) | MOD-04 | Content owners validate; MOD-04 publishes |
| Revision of component data | MOD-07 | New datasheet revision = new component revision |
| BOM revision lifecycle | MOD-08, bound to a design revision | BOM revision frozen with its design revision |
| Electrical design revision | MOD-09, bound to a design revision | EDA native revisions are mapped, not owned |
| Firmware release baseline | MOD-10 + MOD-14 | A firmware release is evidence cited by a release record |
| Structural validation (CV-01…CV-12) | MOD-05 DS (WP4A) | Graph checks in WP4A code; expressions through I-6 |
| Parameter validation (units, ranges, attribute matrix) | MOD-05 PC (WP3) | |
| Constraint evaluation and assessment | MOD-06 (WP5) | Single evaluator library (C-5) |
| ERC result interpretation | MOD-09 | Native ERC is run by the tool; PEEP ingests |
| Evidence record lifecycle | MOD-14 | Domains register evidence; MOD-14 owns state and hashes |
| Execution of methods | MOD-06 | Workers run methods; MOD-06 owns semantics |
| Execution of external tools | MOD-16 | Domain modules request jobs; MOD-16 executes |
| Approval records | MOD-15 workflow, stored against the domain object | Separation of duties enforced by MOD-15 |

## C.7 Data architecture (summary)

Four data layers are kept separate (ACCEPTED, v2.3 §11.4):

* knowledge, versioned and immutable once published;
* design, snapshot per revision;
* execution records, append-only;
* artefacts, in the object store with hash and URI.

Part M gives the full conceptual, logical and physical model.

## C.8 Integration architecture (summary)

Tools are reached through adapters with declared capability manifests, in tiers (REV §9.1):

* full automation: PLECS Standalone (JSON/XML-RPC), PSIM (Python API), KiCad (`kicad-cli`), GCC/CMake, Cppcheck/clang-tidy;
* batch file exchange: LTspice;
* licence-constrained local use: MATLAB/Simulink, Coverity, VectorCAST;
* governed manual import: Altium, instruments without APIs, external labs.

Tool independence means PEEP's data does not depend on any one tool. It does not mean models are portable between tools (REV §9.2). Part N specifies the contracts.

## C.9 Security architecture (summary)

There are five trust boundaries:

1. browser ↔ API;
2. API ↔ agents;
3. agents ↔ licensed tools on engineer machines;
4. lab network;
5. signing zone.

Uploaded artefacts are untrusted input, parsed in sandboxes. Part Q specifies the controls.

## C.10 Execution architecture

There are three execution classes.

* **In-transaction domain logic.** Validation, the structural part of instantiation and impact preview run synchronously, bounded by the latency budget NFR-004.
* **Calculation jobs.** Run on `peep-worker-calc` with leases, heartbeats, per-job resource limits (CPU-time, memory) and cancellation checkpoints. The method runtime is a restricted Python process with no network and a read-only package directory. The input is an immutable, hashed snapshot.
* **External-tool jobs.** Dispatched by MOD-16 to agents as signed, scoped, expiring job envelopes. The outcomes are COMPLETED, FAILED, CANCELLED and BLOCKED_TOOL_UNAVAILABLE (v2.3 §7.4).

## C.11 AI-assisted engineering architecture (summary)

AI is a bounded assistant behind the same command API as the UI. It runs under the identity `peep_ai`, whose database grants allow inserts into proposal tables only (REV §10.2). It retrieves only project-authorised, status-filtered knowledge. Every engineering claim cites a stable ID. Numbers displayed in the UI always come from runs, never from model text. Part Q.8 specifies the governance, the evaluation harness and the permitted uses.

## C.12 Module register and specifications

Every module below follows the standard specification of assignment Part C.

### MOD-01 Identity, Access & Audit

| Field | Specification |
|---|---|
| Purpose | Authenticate actors and authorise every action; keep the append-only audit store |
| Responsibilities | OIDC token validation; role and project grants; policy evaluation (RBAC + attribute rules such as separation of duties); service identities; audit append and query |
| Internal components | MM-01.01 Token verifier · MM-01.02 Grant store · MM-01.03 Policy engine · MM-01.04 Audit writer · MM-01.05 Audit query |
| Inputs / outputs | Token + (action, resource) → allow/deny + reason; audit events → queryable trail |
| Data owned | `platform.user`, `role_grant`, `service_identity`, `audit_event` |
| Dependencies | IdP (external) |
| Interfaces | `authorize(actor, action, resource)`; `append_audit(event)` (in-transaction) |
| Error handling | Deny by default; an audit write failure aborts the mutation (AT-AUD-001) |
| Lifecycle | Grants have expiry; service identities rotate credentials |
| Performance | Policy decision < 2 ms p95 (cached grants, invalidated on change) |
| Security | MFA for privileged roles; audit table is INSERT/SELECT only for the application roles |
| Verification | Policy unit tables; cross-project access tests (AT-SEC-001); audit atomicity under DB crash |

### MOD-02 Workspace, Product & Variant

| Field | Specification |
|---|---|
| Purpose | Projects, products, variants (identity) and team membership |
| Responsibilities | Create/archive project; product and variant identity; variant configuration hash; membership |
| Internal components | MM-02.01 Project registry · MM-02.02 Product/variant registry |
| Inputs / outputs | Commands → IDs and revision metadata |
| Data owned | `project`, `product`, `product_variant` |
| Dependencies | MOD-01 |
| Interfaces | `create_project`, `create_product`, `create_variant(product, configuration_ref)` |
| Error handling | Duplicate code → `CONFLICT_DUPLICATE_CODE`; stale token → `REVISION_CONFLICT` |
| Lifecycle | ACTIVE, ARCHIVED (no hard delete if referenced by a frozen revision) |
| Performance | Trivial |
| Security | Project isolation root |
| Verification | CRUD, isolation, archive rules |

### MOD-03 Requirements & Allocation

| Field | Specification |
|---|---|
| Purpose | Requirements as engineering objects, with source spans and allocation to constraints |
| Responsibilities | Import (with AI-assisted extraction as proposals); atomic requirement records; trace links; allocation to constraint instances (DIRECT, DERIVED, VERIFICATION); baseline views; external-ALM ID mapping |
| Internal components | MM-03.01 Ingestion · MM-03.02 Repository · MM-03.03 Allocation · MM-03.04 Coverage view |
| Inputs / outputs | Artefacts and statements → requirement records; allocations → constraint instances (created through MOD-06) |
| Data owned | `requirement`, `requirement_source_span`, `requirement_allocation` (allocation evaluation by MOD-06) |
| Dependencies | MOD-02, MOD-05, MOD-14, MOD-06 (through the I-6 typecheck) |
| Interfaces | I-11 (new): `create_requirement`, `allocate(requirement, constraint_definition, scope, kind)` |
| Error handling | Missing source → `REQ_SOURCE_REQUIRED`; ambiguous unit → `UNIT_AMBIGUOUS` |
| Lifecycle | Content is part of the design revision (snapshot model A, REV §8.2) |
| Performance | Import is asynchronous |
| Security | Customer RFQs never leave project scope; knowledge promotion strips project data (REV §8.4) |
| Verification | Allocation compile tests; orphan/coverage reports |

### MOD-04 Knowledge Base

| Field | Specification |
|---|---|
| Purpose | Versioned, immutable engineering knowledge packages |
| Responsibilities | Package registry; publication pipeline (schema validation, owner validation, change-class verification, hash); dependency resolution; deprecation and retirement; legacy key register (OD-05) |
| Internal components | MM-04.01 Package registry · MM-04.02 Publication pipeline · MM-04.03 Quantity/unit catalogue · MM-04.04 Object-type & topology store (content owner WP4A) · MM-04.05 Parameter-definition store (WP3) · MM-04.06 Method & constraint-definition store (WP5) · MM-04.07 Rule store · MM-04.08 Simulation template store · MM-04.09 MCU/DSP capability catalogue (content owner MOD-10) |
| Inputs / outputs | Package manifest + content → PUBLISHED version with content hash |
| Data owned | `package_version`, its content tables (owned per type) |
| Dependencies | MOD-14 (artefacts), MOD-01 |
| Interfaces | I-1 `publish_package`, `resolve_package`; I-7; I-8 publication part |
| Error handling | `PACKAGE_IMMUTABLE`, `PACKAGE_SCHEMA_INVALID`, `CHANGE_CLASS_UNDERDECLARED` |
| Lifecycle | DRAFT → PUBLISHED → DEPRECATED → RETIRED; published content never edited; retirement blocks new use only |
| Performance | Package resolution cached by (id, version) |
| Security | Signed package manifests; no executable code stored in the database |
| Verification | Publication pipeline tests; change-class diff tests (T1-36) |

### MOD-05 Design Model

| Field | Specification |
|---|---|
| Purpose | Product-specific engineering structure and values within a design revision |
| Responsibilities | **DS (WP4A):** instantiation, port binding, nets, structural validation, NC declarations, component assignments. **PC (WP3):** parameter instances and their attribute rules, contexts, envelopes, configuration, proposals and adoption |
| Internal components | MM-05.01 Instantiator · MM-05.02 Port binder (union-find) · MM-05.03 Structural validator (CV-01…CV-12) · MM-05.04 Path resolver · MM-05.05 Parameter service · MM-05.06 Context & envelope service · MM-05.07 Configuration service · MM-05.08 Proposal service · MM-05.09 Assignment service |
| Inputs / outputs | Commands → design rows; queries → bindables, electrical locations, snapshots |
| Data owned | `wp4a.design_object`, `port_instance`, `port_binding`, `net_instance`, `net_membership`, `terminal_nc_declaration`, `component_assignment`; `wp3.parameter_instance`, `operating_context`, `envelope`, `configuration`, `parameter_proposal` |
| Dependencies | MOD-04, MOD-02, MOD-14 |
| Interfaces | I-2, I-3, I-4, I-5, I-8 instantiate part |
| Error handling | `STRUCTURE_UNDETERMINED`, `PORT_TYPE_INCOMPATIBLE`, `UNIT_DIMENSION_MISMATCH`, `DUPLICATE_QUANTITY_BINDING`, `CONFIGURABILITY_VIOLATION`, `LOCK_STAGE_PASSED`, `REVISION_FROZEN` |
| Lifecycle | All content follows its revision's lifecycle (mutability matrix, Part M) |
| Performance | Instantiation of a 2L stage < 200 ms; 10⁴-object designs bulk-loaded with COPY |
| Security | RLS restricts each module role to its own kinds in the registry |
| Verification | S1 tests T1-01…T1-41 |

### MOD-06 Calculation Engine

| Field | Specification |
|---|---|
| Purpose | Plan, execute and evaluate engineering methods and constraints over operating contexts |
| Responsibilities | Method resolution (FIXED_BY_TOPOLOGY, AUTO_SINGLE_CANDIDATE, ENGINEER_SELECTED); instance-graph derivation; SCC detection and solver groups; vectorised execution; constraint instantiation and evaluation; assessment; impact computation; replay |
| Internal components | MM-06.01 Method resolver · MM-06.02 Planner · MM-06.03 Executor · MM-06.04 Solver-group runner · MM-06.05 Evaluator library (OD-01; the only expression evaluator) · MM-06.06 Constraint service · MM-06.07 Assessment · MM-06.08 Impact engine · MM-06.09 Replay/verification |
| Inputs / outputs | Analysis request + immutable snapshot → run record, derived values, constraint results, assessment |
| Data owned | `wp5.method_resolution`, `constraint_instance`, `constraint_result`, `calculation_run`, `solver_group_result`, `assessment_record`, `dependency_edge` (DERIVED_CACHE) |
| Dependencies | MOD-05, MOD-04, MOD-14 |
| Interfaces | I-6, I-9; I-12 (new) `request_analysis`, `preview_impact` |
| Error handling | `METHOD_BINDING_UNRESOLVED`, `MODEL_NOT_APPLICABLE`, `SOLVER_NOT_CONVERGED`, `OUT_OF_MODEL_RANGE`, `DEPENDENCY_CYCLE`, `EXPR_*` |
| Lifecycle | Runs immutable; results RECORD kind |
| Performance | Vectorised over contexts (NumPy); 200 contexts × 25 methods per stage in < 30 s on 4 cores (PROPOSED target, to be measured) |
| Security | Sandboxed runtime, resource limits, signed method packages |
| Verification | Golden vectors, independent oracles, cross-tool validation cases (Part D.10) |

### MOD-07 Component Intelligence

| Field | Specification |
|---|---|
| Purpose | Trustworthy component facts and role-based selection |
| Responsibilities | Component and revision registry; datasheet ingestion (assisted extraction plus mandatory review, dual extraction for critical fields); normalisation; curves; lifecycle and sourcing snapshots; screening and ranking |
| Internal components | MM-07.01 Registry · MM-07.02 Datasheet ingestion · MM-07.03 Normaliser · MM-07.04 Curve store · MM-07.05 Lifecycle/sourcing · MM-07.06 Selection service |
| Data owned | `comp.manufacturer`, `component`, `component_revision`, `spec_fact`, `curve_artifact`, `datasheet`, `lifecycle_event`, `sourcing_snapshot` |
| Dependencies | MOD-04, MOD-14, MOD-06 (for evaluation of candidates) |
| Interfaces | I-10, I-13 (new) `screen(role_requirement)`, `evaluate_candidates` |
| Error handling | `MISSING_COMPONENT_DATA`, `OUT_OF_MODEL_RANGE` (curve extrapolation forbidden unless declared) |
| Lifecycle | Spec fact: EXTRACTED → REVIEW_REQUIRED → VERIFIED_FROM_DATASHEET → APPROVED_FOR_DESIGN (v2.3 §6.3) |
| Security | Distributor data licensing respected (REV §8.4); datasheets not redistributed beyond licence |
| Verification | Extraction harness precision/recall; unit normalisation; selection tests |

### MOD-08 BOM Engineering · MOD-09 Electrical Design & Schematic · MOD-10 MCU/DSP & Firmware · MOD-11 PCB & Manufacturing · MOD-12 Simulation · MOD-13 Verification & Test

These six modules are specified in full in their own parts: H, I, J, K and L. Each part uses the same twelve-field specification and adds data models, workflows and interface contracts.

### MOD-14 Evidence, Revision & Release

| Field | Specification |
|---|---|
| Purpose | Revision lifecycle, entity registry, lockfile, freeze, release records, artefacts and evidence |
| Responsibilities | `create_draft` (copy algorithm), `submit`, `return`, `reject`, `request_freeze`, lockfile generation and verification, release records, artefact store, evidence registry |
| Internal components | MM-14.01 Revision manager · MM-14.02 Entity registry · MM-14.03 Lockfile service · MM-14.04 Freeze evaluator · MM-14.05 Release service · MM-14.06 Artefact store · MM-14.07 Evidence registry |
| Data owned | `platform.entity`, `entity_kind`; `wp2.design_revision`, `lockfile_*`, `freeze_evaluation`, `release_record`, `artifact`, `evidence` |
| Interfaces | I-1, I-9 evidence part |
| Error handling | `ILLEGAL_TRANSITION`, `FREEZE_POLICY_UNMET`, `LOCKFILE_INTEGRITY_FAILURE`, `STRUCTURE_HASH_MISMATCH`, `ARTIFACT_HASH_MISMATCH` |
| Verification | S1 §8 T1-29…T1-39; replay tests |

### MOD-15 Workflow, Jobs & Notifications

| Field | Specification |
|---|---|
| Purpose | Durable jobs, review and approval workflows, notifications. It never holds engineering logic (v2.3 §11.6) |
| Responsibilities | Job lifecycle with leases; outbox relay; consumer inbox deduplication; review assignments; approvals with separation of duties; waivers; notifications |
| Internal components | MM-15.01 Job manager · MM-15.02 Outbox relay · MM-15.03 Inbox · MM-15.04 Review/approval · MM-15.05 Notifications |
| Data owned | `wp2.job`, `platform.outbox_event`, `platform.inbox`, `approval_record`, `review_item`, `notification` |
| Error handling | Retry only transient errors; poison jobs go to a dead-letter state |
| Verification | Duplicate delivery, lease expiry, crash recovery tests |

### MOD-16 Integration Gateway, Agents & Adapters

| Field | Specification |
|---|---|
| Purpose | Execute authorised external-tool operations reproducibly and safely |
| Responsibilities | Tool registry; capability manifests with version ranges; agent registration, revocation and heartbeat; signed job envelopes; artefact upload and hash verification; governed manual-import packages |
| Internal components | MM-16.01 Tool registry · MM-16.02 Capability matcher · MM-16.03 Agent gateway · MM-16.04 Job signer · MM-16.05 Manual-import validator · MM-16.06 Adapter SDK |
| Data owned | `tool`, `adapter_version`, `capability`, `agent`, `tool_execution` |
| Error handling | `BLOCKED_TOOL_UNAVAILABLE`, `ADAPTER_CAPABILITY_MISSING`, `ARTIFACT_HASH_MISMATCH` |
| Security | mTLS; least-privilege capability grants; job expiry; agents erase short-lived credentials on revocation |
| Verification | Adapter contract tests with fakes; labelled real-tool integration suites |

### MOD-17 AI Assistance

| Field | Specification |
|---|---|
| Purpose | Proposals that save engineering time without ever deciding (Q.8) |
| Responsibilities | Requirement extraction proposals; datasheet extraction proposals; retrieval-grounded explanations; draft reports and test cases; evaluation harness |
| Data owned | `ai.proposal`, `ai.prompt_template_version`, `ai.eval_run` |
| Security | Restricted DB identity; data boundary per OD-008 |
| Verification | Golden corpus precision/recall; regression gating on model upgrade |

### MOD-18 Web UI / BFF

| Field | Specification |
|---|---|
| Purpose | Engineer-facing UI: workspaces, envelope grids, margin heat-maps, candidate comparison, impact views, "what does this rest on" panels |
| Responsibilities | Rendering, export (CSV/Excel/PDF), deep links |
| Data owned | none (read models only) |
| Security | Authorisation is never UI-only (v2.3 §12.19) |
| Verification | Component tests; E2E vertical-slice tests |

## C.13 Mapping of v2.3 micro-modules to Revision 3.0 modules

| v2.3 micro-modules | Revision 3.0 module |
|---|---|
| M-001 Identity & Access, M-046 Audit & Observability (audit part) | MOD-01 |
| M-002 Project Registry, M-003 Product/Variant Registry | MOD-02 |
| M-004…M-007 Requirement ingestion, parser, repository, traceability | MOD-03 (traceability edges stored under MOD-14 registry) |
| M-009 Ontology, M-010 Formula registry, M-011 Rule registry, M-012 Model registry, M-013 Parameter definitions, M-018 Topology catalogue | MOD-04 (formula registry generalised to method packages, DR-007) |
| M-014 Parameter instances, M-015 Unit service (boundary part), M-016 Operating points, M-017 EDM manager | MOD-05 |
| M-019 Port compatibility, M-020 Topology evaluator, M-026 Dependency graph, M-027 Planner, M-028 Formula executor, M-029 Solver adapter, M-030 Constraint validation, M-031 Optimisation | MOD-06 |
| M-021…M-024 Component registry, extraction, normaliser, matcher | MOD-07 |
| M-025 BOM & lifecycle | MOD-08 (BOM) + MOD-07 (lifecycle) |
| M-037 CAD/PCB integration | MOD-09 (schematic) + MOD-11 (PCB) |
| M-038 Firmware integration | MOD-10 |
| M-033 Scenario manager, M-034 Simulation orchestrator | MOD-12 |
| M-039…M-043 Test plan, readiness, execution, acceptance, defect & change impact | MOD-13 (change-impact computation in MOD-06) |
| M-008 Baseline manager, M-032 Result & evidence, M-045 Artefact store | MOD-14 |
| M-044 Workflow & approval, M-047 Notification | MOD-15 |
| M-035 Tool & adapter registry, M-036 Local/remote agent | MOD-16 |
| (AI assistants, v2.3 §11.9) | MOD-17 |
| M-048 Reporting & review UI | MOD-18 |
