# Part T — Governance registers

All registers in this part are generated from one data file (`registers/register_data.py`), which also generates `PEEP_Registers.xlsx`. The two cannot drift. Nothing in them is APPROVED: approval is a decision of the named owner at the named gate (DR-001).

## T.1 Architecture decision register (ADR)

| ID | Title | Decision | Alternatives | Status | Owner | Source | Closure gate |
|---|---|---|---|---|---|---|---|
| DR-001 | Status vocabulary and source hierarchy | This master approves nothing; statuses APPROVED/PROPOSED/ACCEPTED/REJECTED/SUPERSEDED/TBD/CONFLICT; conflicts recorded, not silently resolved | — | PROPOSED | Architecture owner | Assignment | GA |
| DR-002 | 18-module decomposition | MOD-01…MOD-18 in layers L0–L5; micro-modules inside modules | 8 modules (REV); 48 deployable modules (v2.3) | APPROVED (owner, 2026-12-05, DCP-001) | Architecture owner | REV §13.5; v2.3 §12.4 | GA |
| DR-003 | Object-bound parameters | Key (revision, bindable, definition@version, context) | Global keys (v2.3) | PROPOSED | WP3 owner | AIB §8; REV §6 | GB |
| DR-004 | Operating contexts as key component | Per-context values and results; envelopes with generators | Scalar design point | PROPOSED | WP3 owner | AIB §9 | GB |
| DR-005 | EKB / EDM separation | Knowledge packages vs design instances | Single mixed model | PROPOSED | Architecture owner | v2.3 §5; AIB §4 | GA |
| DR-006 | Relational EKB | EKG realised in PostgreSQL tables; no graph DB | Neo4j | PROPOSED | Platform architect | REV §8 | GA |
| DR-007 | Method/Model Package | Knowledge unit = method package with manifest, kernel, validity, tests | Scalar formula registry | PROPOSED | WP5 owner | REV §7 | GA |
| DR-008 | Revision models A and B | Snapshot design revisions; versioned knowledge packages | Event sourcing; per-row versioning | PROPOSED | WP2 owner | AIB §7 | GA |
| DR-009 | Lockfile sections A–E | Packages, topologies, method resolutions, components, runtime | Implicit latest | PROPOSED | WP2 owner | AIB §7; OD-06 | GA (A–D), S2-REL (E, DR-062) |
| DR-010 | Entity registry with triple FK | (id, kind, design_revision_id) FK on all typed references | (id, kind) only; polymorphic refs | APPROVED (owner, 2026-12-05, DCP-001) | WP2 owner | CP §5; S1 §6 | GA |
| DR-011 | Mutability classes | CONTENT immutable after DRAFT; RECORD append-only | Soft-lock flags | APPROVED (owner, 2026-12-05, DCP-001) | WP2 owner | S1 §6.3 | GA |
| DR-012 | Variant defaults by base-revision copy | Variant defaults realised by copying the base revision | Inheritance chain at read time | PROPOSED | WP3 owner | E.11 | GB |
| DR-013 | K3 + error logic | TRUE/FALSE/UNKNOWN plus ERROR channel | Boolean with defaults | PROPOSED | WP5 owner | AIB §12 | GC |
| DR-014 | Solver groups | Tarjan SCC; fixed point with relaxation, Broyden fallback; per-context status | Global Newton; manual iteration | PROPOSED — built in S3-THERM to the recommended option of S3-Q4 (DR-069); pending owner answer | WP5 owner | Part D | S3 entry |
| DR-015 | Fidelity levels L0–L6 | Every method and result carries fidelity | None | APPROVED (owner, 2026-12-08, tasks/S2-METH/DECISIONS.md Q-1); earlier DEFERRED to the first method package task S2-METH (owner, 2026-12-06, tasks/S2-entry/DECISIONS.md) | WP5 owner | Part D | S2-METH start (owner deferral 2026-12-06; Rev 3.0 planned S2 entry) |
| DR-016 | Neutral JSON AST as interchange form (engine open; see DR-046, RC-056) | One evaluator (OD-01) | Python expressions; SQL; WP4A syntax | APPROVED (owner, 2026-12-05, DCP-001) | WP5 owner | CP §2.6 | GA |
| DR-017 | Lifecycle mapping | DRAFT/IN_REVIEW/FROZEN/REJECTED + release records (OD-03) | Single combined state | APPROVED (owner, 2026-12-05, DCP-001) | WP2 owner | CP §3 | GA |
| DR-018 | Evaluator v0 in S1 | WP5 delivers applicability subset in S1 (D-1 option A) | Second evaluator; move instantiation to S2 | APPROVED (owner, 2026-12-05, DCP-001) | Architecture owner | S1 §9.2 | GA |
| DR-019 | Net identity after binding | Inter-stage net at lowest common ancestor; aliases for pre-binding paths | Keep stage-local names | APPROVED (owner, 2026-12-05, DCP-001) | WP4A owner | AIB §8.5/§17.2; S1 Q-06 | GC (DCP-001 GC-03; Rev 3.0 planned GB) |
| DR-020 | Hash scopes | Structure, content, lockfile, plan hashes with defined scopes | Single revision hash | PROPOSED | WP2 owner | S1 §4.6 | GB |
| DR-021 | Schematic/PCB scaffolds only | Generated artefacts are scaffolds until reviewed | Full generation | PROPOSED | Architecture owner | REV §13.4; v2.3 §15.6 | S6 entry |
| DR-022 | Schematic field ownership split | PEEP owns identity/net semantics; EDA owns geometry | EDA master; PEEP master | PROPOSED | MOD-09 owner | Part I | S6 entry |
| DR-023 | BOM kinds and effectivity | ENGINEERING/PROTOTYPE/RELEASED/AS_BUILT with effectivity and alternates | Single BOM | PROPOSED | MOD-08 owner | Part H | S6 entry |
| DR-024 | 3-way EDA sync with declared lossy fields | Base/PEEP/EDA merge; lossy fields reported | Overwrite import | PROPOSED | MOD-09 owner | Part I | S6 entry |
| DR-025 | KiCad as first EDA target | KiCad 8+ adapter first | Altium first | PROPOSED | MOD-09 owner | R.2 | S6 entry |
| DR-026 | MCU allocation as CSP | Backtracking + forward checking + MUS | Manual pin table; ILP | PROPOSED | MOD-10 owner | Part J | S7 entry |
| DR-027 | Firmware signing outside PEEP | Signing request to organisational HSM | Keys in PEEP | PROPOSED | Security owner | Q.6 | S7 entry |
| DR-028 | Creepage/clearance as inputs | Computed per standard edition from declared inputs | Fixed tables | PROPOSED | MOD-11 owner | Part K | S8 entry |
| DR-029 | Outbox/inbox at-least-once | Transactional outbox; idempotent consumers | Broker-first; 2PC | PROPOSED | Platform architect | N.5 | GA |
| DR-030 | Python/FastAPI modular monolith | One app process + separate workers | Microservices; JVM; .NET | APPROVED (owner, 2026-12-05, DCP-001) | Platform architect | R.1–R.2 | GA |
| DR-031 | PostgreSQL single relational store | PostgreSQL ≥ 15 + S3 object store | SQL Server; multi-store | APPROVED (owner, 2026-12-05, DCP-001) | Platform architect | v2.3 ADR-002 | GA |
| DR-032 | AI proposal-only | Restricted identity creates proposals only | AI with write access | PROPOSED | Architecture owner | REV §11 | S9 entry |
| DR-033 | Staleness by input fingerprints | Fingerprint comparison, not timestamps or flags | Mutable stale flags | PROPOSED | WP5 owner | P.2 | S3 entry |
| DR-034 | Engineering reuse library architecture | Block = composition of existing knowledge packages + manifest; block versions are MOD-04 packages of kind BLOCK; new module MOD-19 owns evaluation, recommendation, maturity, scopes, discovery; manifest schema DRAFT | Parallel block registry; defer library | PROPOSED (direction ACCEPTED, OD-A, 2026-12-05) | Architecture owner | OWN §5; Part U | S0 contract; S2–S3 prototype |
| DR-035 | Applicability criteria C1–C9 in K3 | Nine criteria evaluated for every candidate and context; no defaults; NO_REQUIREMENT / TARGET_UNSPECIFIED / BLOCK_UNSPECIFIED; derived quantities from MOD-06 methods; single evaluator | Similarity search; LLM judgement; boolean checks | PROPOSED; DEFERRED to reuse library work (owner, 2026-12-06, tasks/S2-entry/DECISIONS.md) | WP5 owner + library owner | Part U.5 | S5 entry (owner deferral 2026-12-06; Rev 3.1 planned S2 entry) |
| DR-036 | Reuse recommendation rules 1–7 | REUSE / ADAPT / COMPOSE / CREATE with RESOLVED/UNRESOLVED status; adaptation points; ranking never by popularity or AI confidence | Score-based ranking only | PROPOSED; DEFERRED to reuse library work (owner, 2026-12-06, tasks/S2-entry/DECISIONS.md) | Library owner | Part U.6 | S5 entry (owner deferral 2026-12-06; Rev 3.1 planned S2 entry) |
| DR-037 | Block maturity ladder | EXPERIMENTAL → PROJECT_VERIFIED → INDEPENDENTLY_REVIEWED → ORGANISATION_APPROVED → PUBLISHED, plus DEPRECATED/REVOKED; evidence and human approver ≠ author per transition; AI never promotes | Free-form labels; popularity-based trust | PROPOSED | Library owner | OWN §5.2; Part U.7 | S5 entry |
| DR-038 | Library scopes | PERSONAL and ORGANISATION built now; PUBLIC designed, not built | Public from start; personal only | ACCEPTED (OD-C, 2026-12-05); details PROPOSED | Owner | Part U.8 | — |
| DR-039 | Tenancy model | Single tenant now with tenant_id on every table, tenant-led unique keys, RLS, TR-6; SYSTEM-scope packages | One organisation per deployment; multi-tenant from day one | ACCEPTED (OD-B option 3, 2026-12-05); DDL PROPOSED | Owner / platform architect | Part V.2–V.3 | S1 schema |
| DR-040 | Windows-local-first deployment | Containerised stack on a Windows container runtime (WSL2), identical images and schema to cloud; fallback native install | Native Windows install; cloud-only | ACCEPTED as direction (OD-E, 2026-12-05); unverified until PT-01…09 | Owner / platform architect | Part V.6 | S0 prototype |
| DR-041 | Local single-user identity mode | LOCAL_SINGLE_USER and OIDC adapters behind one authorisation engine; SELF_APPROVED records never satisfy independent-review gates | Separate local authorisation; no local auth | PROPOSED | Security owner | Part V.4 | S1 |
| DR-042 | Storage and secret adapters | ObjectStore port: filesystem adapter locally, S3-compatible in cloud, shared contract tests; secrets via DPAPI/Docker secrets locally, secret manager in cloud | MinIO locally; one adapter | PROPOSED | Platform architect | Part V.5 | S1 |
| DR-043 | Local-to-cloud migration archive | peep-export/0.1 with hashes, preserved IDs and freeze signatures, identity map, sealed audit segment | Database-native dump only | PROPOSED | Platform architect | Part V.8 | Before first cloud step |
| DR-044 | Data residency | No residency requirement now; data location is per-deployment and per-tenant configuration (platform.tenant.data_location) | India-only; per-tenant region from start | ACCEPTED (OD-RES-1 option 1, 2026-12-05) | Owner | Part V.9 | Revisit at first cloud deployment or first external customer |
| DR-045 | Document precedence | Layered: owner-approved decisions > Rev 3.x incl. delta Parts > S1 Rev 0.2 (S1/S2 execution detail) > CP > AIB Rev 1.1 > WP4A > Independent Review > v2.3 (historical); conflicts recorded, never silently resolved | Rev 3.x supersedes all; AIB governs | APPROVED (owner, 2026-12-05, DCP-001) | Owner | DCP-001 §2 | GA |
| DR-046 | OD-01 split: interchange form vs runtime engine | OD-01a neutral JSON AST as stored form (approve now); OD-01b engine (custom vs CEL) decided after OD-01c comparison; evaluator v0 behind I-6 meanwhile | Single combined decision (Rev 3.0 framing) | APPROVED (owner, 2026-12-05, DCP-001) | Architecture owner (WP5 delivers) | DCP-001 §6 | GA (OD-01a); GD (OD-01b, OD-01c) |
| DR-047 | S1 implementation decisions N-30…N-89 | Choices the sources leave open, made while building S1 (CL-11b…CL-11e) and approved item by item by the owner; recorded per task in tasks/CL-11b…CL-11e/DECISIONS.md with the text in each RESULT file (e.g. N-44/N-88 unified net naming, N-62 OPERATING_ENVELOPE kind, N-66 statuses deferred to S2, N-75 lockfile header at submit, N-89 GC-06 for submit) | Leave each choice in the task record only | APPROVED (owner, 2026-12-05, per task DECISIONS.md) | Owner | tasks/CL-11b…CL-11e/DECISIONS.md | GC |
| DR-048 | S1 rework decisions (S1-R) | Absorbed nets kept as merged markers (proposals stay valid); instance configurability equals the definition's and P4 reads the definition; ports required unless marked optional (GC-08, PORT_UNBOUND); WP2 reaches WP3/WP4A data only through their ports, grants narrowed; stage configuration is a WP3 record (GB-04); tenant_id in every FK between tenant-owned tables (V.3 rule 4); detail items N-90…N-95 | Refuse bindings over proposals; record a module-rule exception; defer GC-08 and GB-04; record FK equivalence | APPROVED (owner, 2026-12-06, tasks/S1/DECISIONS.md; N-90…N-95 in round 2) | Owner | tasks/S1/DECISIONS.md; tasks/S1/PREREVIEW_claude_r1.md | GC |
| DR-049 | S1 round 2 decisions | WP3 and WP4A reach other modules' instance data only through their ports (element_port, state_port; grants removed in 0007); position-level GATE ports reached by the stage's GATE ports are not required; E.8 refined: an instance always has its definition's configurability; N-96 port-coverage rule (covering port must be required); faulty designs hash the same in any binding order; WP5 grant on design_revision removed (0008) | Record a module-rule exception until S2; keep position GATE ports required; follow E.8 literally | APPROVED (owner, 2026-12-06, rounds 2 and 3, tasks/S1/DECISIONS.md) | Owner | tasks/S1/DECISIONS.md; tasks/S1/REVIEW_claude_r2.md | GC |
| DR-050 | OD-01b engine selection | Option A: PEEP's own evaluator over the neutral AST; the S2 full evaluator starts from spikes/gd01/engine_a (owner answer Q7) | Option B: CEL (common-expression-language) with PEEP extensions, AST compiled to it | APPROVED (owner, 2026-12-07, tasks/GD-01/DECISIONS.md) | Architecture owner (WP5 delivers) | tasks/GD-01/RESULTS.md; DCP-001 §6 OD-01b/OD-01c | GD |
| DR-051 | S2 first-build choices | Web UI in TypeScript + React (R.2); REST routes exactly as N.2 incl. colon action routes; optional passkey built in UI-01, off by default; local credential: install key saved in the Windows profile (encrypted to the user) and a launcher that opens the browser with a one-time link setting a session | Server-rendered UI; adjusted routes; passkey later; local-only without key; passkey always | APPROVED (owner, 2026-12-06, tasks/S2-entry/DECISIONS.md) | Owner | tasks/S2-entry/DECISIONS.md; S2_PLAN_AND_PACKET.md | S2 entry |
| DR-052 | Passkey deferred (amends DR-051 item 3) | The optional passkey is not built in UI-01; it is built with the step that gives PEEP a named address (HTTPS / multi-user). Reason found while building UI-01b: browsers refuse WebAuthn on an IP-address origin such as http://127.0.0.1:8080, and moving PEEP to localhost changes the launcher, cookie and Host checks and can fail where localhost resolves to IPv6 first. The local lock stays the Windows user + install key + one-time link (DR-051 item 4) | Build it now on http://localhost:8080 | APPROVED (owner, 2026-12-08, tasks/UI-01/DECISIONS.md) | Owner | tasks/UI-01/DECISIONS.md; tasks/UI-01/TASK_PACKET.md | UI-01b |
| DR-053 | S2-EVAL evaluator conventions, error code, governing context, margins | GD01-N-01…N-14 are the evaluator contract; new EXPR_ARITHMETIC_ERROR (division by zero, count over undefined role, inconsistent barrier path); EXPR_UNKNOWN_FUNCTION kept (RC-070 text difference recorded); I-6 result gains governing_context (RC-072); margins: ≥ left−right, ≤ right−left, relative margin when right side ≠ 0, none for set rules; TC-03/TC-04 in WP4A form (GD01-N-14) | Explain first; keep EXPR_TYPE_ERROR; trace-only governing point; absolute margin only | APPROVED (owner, 2026-12-08, tasks/S2-EVAL/DECISIONS.md) | Owner | tasks/S2-EVAL/DECISIONS.md; tasks/S2-EVAL/TASK_PACKET.md | S2-EVAL |
| DR-054 | S2-EVAL items found while building and in review (S2E-N-01…11) | WP4A form: k_v = 0 gives FAIL, margins in device volts; governing context = first envelope aggregation outside every lambda (branch tracking later); EVALUATOR_VERSION now, lockfile section E with OD-06; S2E-N-02, -03, -05…-10 as proposed | Force ERROR for k_v = 0; branch tracking now; section E now | APPROVED (owner, 2026-12-08, tasks/S2-EVAL/DECISIONS.md) | Owner | tasks/S2-EVAL/RESULT_r1…r3.md | S2-EVAL |
| DR-055 | S2-METH choices: fidelity levels, knowledge additions, analysis plan, API only | DR-015 approved; ship methods.modulation@1.0.0 (dc.min_voltage_2l DRAFT), topo.inverters@2.4.0 (DC_LINK_MIN_VOLTAGE, TC-05), params.core@1.1.0, FIXTURE-flagged; analysis plan = engineer's explicit list, lockfile C = its resolutions; API only, screens in UI-02 | No fidelity labels; method only; all required bindings automatically; screens now | APPROVED (owner, 2026-12-08, tasks/S2-METH/DECISIONS.md) | Owner | tasks/S2-METH/TASK_PACKET.md | S2-METH |
| DR-056 | S2-METH items found while building and in review (S2M-N-01…19) | Frozen stdlib-only kernel file per method version, SHA-256 checked at load, freeze and run; one package per method version; differing TENANT/SYSTEM copies withheld; publishing = new package version after owner decision; section C: three D.11.1 modes, stage::analysis, method@version, manifest hash; highest version in range; DRAFT for WORKING, PUBLISHED for RELEASE; P1 checks plan and C; AI may not change the plan; TC-05 without applicability; codes UNKNOWN_INPUT, INVALID_INPUT; four API routes; plan in content hash only when not empty | Explain each item first | APPROVED (owner, 2026-12-08, tasks/S2-METH/DECISIONS.md) | Owner | tasks/S2-METH/RESULT_r1…r3.md | S2-METH |
| DR-057 | S2-RUN plan choices | Two PRs (a requirements + allocations; b run, results, assessment, evidence); DIRECT = requirement value used as-is by a rule, DERIVED = method turns it into a requirement on another quantity which is then checked (to be checked against AIB §11, OI-067); run results stay in the run record (no write-back in S2, S1 Q-18 open); evidence artefacts in the database, content-addressed | One PR; wait for AIB §11; write back now; Docker volume files | APPROVED (owner, 2026-12-08, tasks/S2-RUN/DECISIONS.md) | Owner | tasks/S2-RUN/TASK_PACKET.md | S2-RUN |
| DR-058 | Checkpoint GE: S1 Q-12, Q-13, Q-17 and OD-06 timing | Q-12: v_dc_lo entered per operating point in S2, v_dc method in S3; Q-13 closed (DR-055/056); Q-17: content DRAFT-only, runs/results/assessments/evidence in DRAFT and IN_REVIEW, none on FROZEN except replay; OD-06 decided at S2-REL start | DC-source method now; keep Q-13 open; runs in DRAFT only; decide OD-06 now | APPROVED (owner, 2026-12-08, tasks/S2-RUN/DECISIONS.md) | Owner | S1 Rev 0.2 §9.1; tasks/S2-RUN/DECISIONS.md | GE |
| DR-059 | S2-RUN-a: requirements, allocations, constraint instances | Requirements WP2, allocations and instances WP5 (S1 §6.2; MOD-03 discrepancy recorded); FR-REQ-002 subset with UNKNOWN reason; DIRECT to STAGE rules, DERIVED compiles req.<req>.<analysis> checked GE\|LE method output; one value, one requirement per input, one instance per rule and stage, pinned definitions first; sources referenced not copied; hash only when present; stale blocks P1, UNKNOWN is a note; 8 routes; 4 codes | New MOD-03 role; allocate ranges; copy values into instances | APPROVED (owner, 2026-12-08, tasks/S2-RUN/DECISIONS.md) | Owner | tasks/S2-RUN/RESULT_a_r2.md | S2-RUN |
| DR-060 | S2-RUN-b: calculation run, results, assessment, evidence, freeze link | Runs, outputs, rule results WP5; artefacts, evidence, assessments WP2 (M_data; S1 and packet discrepancies recorded); synchronous idempotent runs in DRAFT/IN_REVIEW; requirement replaces entered value; methods per operating point with kernel re-check; INFEASIBLE > INCOMPLETE > FEASIBLE; content-addressed evidence, fidelity = lowest method level; freeze stores latest run and currency; gaps accepted (text context keys, float margins, OUT_OF_MODEL_RANGE kept, no quarantine yet) | Runs under WP2; asynchronous queue now; close gaps now | APPROVED (owner, 2026-12-08, tasks/S2-RUN/DECISIONS.md) | Owner | tasks/S2-RUN/RESULT_b_r2.md | S2-RUN |
| DR-061 | Stage reviews by an independent Claude agent (Codex dropped) | From S2 on, each whole-stage review is done by a separate independent Claude agent (review only); same loop (fix branch, self-check, owner merge, re-check, max 3 rounds, then owner); findings PR-S2ST-nnn; S1 Codex review stands as history | Keep Codex for stage reviews | APPROVED (owner, 2026-12-09, chat instruction) | Owner | Owner instruction 9 Dec 2026 | S2 exit |
| DR-062 | OD-06 runtime pins (lockfile section E) and the S2-REL plan | Section E built now (S2-REL): evaluator, unit library, instantiation engine, planner, Python and numeric package versions, in the lockfile hash, written at submit, required for a RELEASE freeze; container digest informational; revisions frozen earlier stay valid without E; replay on a different runtime runs, lists every difference and passes only on matching output hashes or declared tolerance; S2-REL as one PR | B defer E to S5; C container digest only; refuse replay on a different runtime; two PRs | APPROVED (owner, 2026-12-09, tasks/S2-REL/DECISIONS.md) | Owner | AIB Rev 1.1 §7.1, §7.2, §19; S1 Rev 0.2 §5, §9.1; DR-058 item 4 | S2 exit |
| DR-063 | S2-REL result: proposals, DIRECT allocations, replay record, source differences | S2REL-N-01…15 approved; DIRECT values stay bound in the run until the write-back decision (S1 Q-18), OI-067 closed; replay stores one report, no replay runs; RC-084…086 accepted | Change proposals; write DIRECT into WP3 now; replay runs with replay_of | APPROVED (owner, 2026-12-09, tasks/S2-REL/DECISIONS.md) | Owner | tasks/S2-REL/RESULT_r1.md, RESULT_r2.md; RC-082…086 | S2 exit |
| DR-064 | S2 stage review round 1: fixes built to the reviewer's recommended options | Owner answers 2026-12-09 (tasks/S2/DECISIONS.md): every item approved as built, D-6 b; S2ST-N-12 b and Q-C b (runs stop recording packages in lockfile section A) approved for the S2 follow-up task; Q-B b (item text corrected, OI-074). Built on task/S2-ST to the recommended option of each: D-1 b (N-14, N-12 a and P-24 built; N-15, N-12 b, P-16, N-09 Tj half and P-21 deferred to S3 as OI-068…072); D-2 a for unresolved analyses and CV-02 / STRUCTURE_UNDETERMINED, b for unallocated topology rules (RC-087); D-3 a (stored results and evidence verified on every replay); D-4 c (validity ranges at entry and ERROR in the rule; OI-065 built; OI-064 and OI-066 to S3); D-5 a (RC-088); D-6 b (UI-02 first after the S2 exit); D-7 (process files follow DR-061). Round 2 (tasks/S2/REVIEW_claude_S2ST_r2.md, PR-S2ST-013…018), also PROPOSED: a DRAFT adopts the newest validity range of every parameter definition its rules read and pins that package in lockfile section A, an IN_REVIEW revision reads the range and cannot be frozen until it has been back in draft, a method output with PARAM_RANGE_VIOLATION makes the assessment INCOMPLETE (S2ST-N-11); a recorded milestone also locks the requirement and allocation that stand in for a locked entered value and refuses a new value of it in another context (S2ST-N-10); a run stored as FAILED that holds records, or a freeze that no longer agrees with its run, is an integrity failure on replay. Applied, not proposed: DR-062 item 2 for runs stored by planner 1.0.0 (they are re-run on replay) | Any other option of D-1…D-7 | APPROVED (owner, 2026-12-09, question card) | Owner | tasks/S2/REVIEW_claude_S2ST_r1.md, _r2.md; tasks/S2/RESULT_r1.md, RESULT_r2.md; tasks/S2/DECISIONS.md | S2 exit |
| DR-065 | S3-PLAN and S3-METH-A: run planner, plan document version 2, status propagation, deciding branch, scalar method packages | PROPOSED, not decided (tasks/S3-PLAN/DECISIONS.md N-01…N-12). (1) A run executes every resolved analysis in dependency order: an input whose binding is an output of another resolved method is an edge; Tarjan SCC and topological sort, ties by binding key (peep.analysis.planner); an undeclared cycle refuses the run with DEPENDENCY_CYCLE before anything is written and is a P1 freeze finding; solver groups come with S3-THERM. (2) The plan document is versioned: version 2 holds the methods in execution order with their dependencies; a run names its plan version in its runtime manifest and is replayed in the format it was stored in, so revisions frozen under planner 1.1.0 still reproduce their hashes; planner 2.0.0. (3) Status per D.11.3: UNKNOWN_INPUT; an upstream error code is passed on; OUT_OF_MODEL_RANGE keeps the value, is passed on and reaches rules as a warning (OI-066). (4) Evaluator 1.1.0: the governing context is that of the deciding logic branch, which is recorded (OI-064). (5) Eleven scalar methods of G-01, G-02, G-03, G-04 (mod.index) and G-12 as DRAFT FIXTURE-labelled packages (methods.ac, methods.modindex, methods.dclink, methods.rectifier, methods.efficiency 1.0.0) with params.core 1.3.0, topo.inverters 2.5.0 and topo.dclinks 1.1.0; rec.six_pulse_with_overlap gives port.dc_bus.v_dc (DR-058 item 1). (6) A non-finite number is refused at parameter entry and in context variables (PR-S3PLAN-002); (7) a method that declares applicability fails the run and is a P1 freeze finding until applicability is evaluated (PR-S3PLAN-004); the replay reads the plan format from the hashed plan document (PR-S3PLAN-001) | Walk back from requested outputs and refuse a DERIVED input without producer (D.11.2 literally); one plan format only (frozen S2 revisions would no longer replay); OUT_OF_MODEL_RANGE makes the assessment INCOMPLETE; rectifier and DC-link methods on their own stages with value transfer along port bindings | PROPOSED (S3-PLAN, 2026-12-09; built to the recommended options, pending owner answers) | Owner | tasks/S3-entry/S3_PLAN_AND_PACKET.md §5; tasks/S3-PLAN/TASK_PACKET.md; tasks/S3-PLAN/RESULT_r1.md; tasks/S3-PLAN/DECISIONS.md | S3 exit |
| DR-066 | S3-COMP: component library, manual reviewed entry, curves, assignments with multiplicity, lockfile section D, read-through, OBJECT-scoped topology rule instances | PROPOSED, not decided (tasks/S3-COMP/DECISIONS.md C-01…C-14). (1) Module MOD-07 in src/peep/components owns schema comp (role peep_wp6; migration 0016): manufacturer, component (manufacturer + normalised MPN), ordering codes, datasheet record (sha256, retrieval date, source URL; no PDF), component revision (OPEN → LOCKED with content hash; APPROVED_FOR_DESIGN), spec facts, curves, insert-only review records; forced RLS; locked content immutable by triggers. (2) Manual entry through the API only (S3-Q5 a); every fact is converted to the canonical unit of a spec-fact vocabulary key (0.1.0) with typed test conditions and a datasheet page. (3) Vocabulary of fact keys, typed condition names and curve quantities NEW. (4) H.3 lifecycle as RC-095 (the human check is in the service; the database refuses non-USER VERIFIED records, approval with unverified entries and approval of FIXTURE data). (5) Curves as RC-094; extrapolation FORBIDDEN by default, an out-of-range point is OUT_OF_MODEL_RANGE without a value. (6) MM-05.09 assignment (wp4a.component_assignment): a LOCKED revision on a leaf position whose slot role accepts the component type, multiplicity 1…1000, equal sharing (OD-08 a, S3-Q3 a); DRAFT edits with If-Match. (7) Lockfile section D (RC-093) pinned by the assignment, checked at freeze P1 (pins = assignments, content hashes recomputed), RELEASE needs APPROVED_FOR_DESIGN, WORKING flags unapproved parts; verify/replay recompute the content hashes and quarantine with a security event on a mismatch or when a pinned revision no longer exists; an assignment also pins the PARAMETER packages of its read-through definitions in section A, and they stay after unassign. (8) Read-through: a PARAMETER definition may declare read_through (spec fact, designator, conditions, parallel PER_DEVICE/SUM/DIVIDE, or the multiplicity); a run binds it at the assigned position with provenance DATASHEET and the component revision and content hash in its source; exactly one fact must match the declared designator and conditions, never a choice by order: none or several → MISSING_COMPONENT_DATA with a finding listing the candidates; no assignment → UNKNOWN; methods read it with the bind child:<slot> (D.3.2); D reaches runs through the input snapshot, the plan stays version 2. (9) OBJECT-scoped topology rules (TC-03 in topo.inverters 2.6.0) are instantiated once per selected object without an allocation (P-16, OI-070). (10) FIXTURE devices only (S3-Q2 a), from the worksheet FIXTURE models; FIXTURE data is never APPROVED_FOR_DESIGN | AI extraction now (S3-Q5 b); explicit per-device objects (OD-08 b); plan document version 3 carrying section D; curves as Parquet artefacts; TC-03 as one STAGE rule with a quantifier | PROPOSED (S3-COMP, 2026-12-09; built to the recommended options, pending owner answers) | Owner | tasks/S3-entry/S3_PLAN_AND_PACKET.md row 3, S3-Q2, S3-Q3, S3-Q5; tasks/S3-COMP/TASK_PACKET.md; tasks/S3-COMP/RESULT_r1.md; tasks/S3-COMP/DECISIONS.md | S3 exit |
| DR-067 | S3-IMP: impact engine v1 — per-result staleness by input fingerprints, impact report, preview and save summary | PROPOSED, not decided (tasks/S3-IMP/DECISIONS.md I-01…I-06), built to DR-033's recommended option (S3-Q4 unanswered). (1) A completed run stores wp5.run_input (RECORD): per method output (analysis, context) and rule result (instance, context or envelope) one fingerprint per entered or requirement value read per context (VALUE), per value produced by another method with its producer (PRODUCED) and for its plan entry (PLAN: method and kernel; rule definition hash, inputs, unit signature, validity ranges, operating points of an envelope rule). (2) A result is CALC_STALE when a stored fingerprint differs from, or is missing in, the fingerprints the revision supplies now, or a result it read from is stale in that context (P.2 ST-2, ST-7); frozen and released revisions are never staled (ST-8); computed, never a flag on a record (ST-1). (3) Run-level staleness of S2 (snapshot and plan hash; freeze, stale_list) is unchanged; a run with a stale result is never current, a run can be non-current without a stale result. (4) wp5.stale_index caches the computed staleness keyed by the state fingerprint, rebuilt on a parameter save, not read by the API (RC-097). (5) HTTP: impact summary in the PUT /parameters body (RC-088 option c), GET /revisions/{id}/impact (RC-096), GET /revisions/{id}/impact-preview (N.2, read-only), calc_stale and stale_reasons on run results, staleness on GET /runs/{id}. (2a) A rule over the envelope fingerprints its reads at DESIGN_WIDE and every point; a per-context rule with an envelope aggregation every point (PR-S3IMP-001). The freeze deletes the cache rows (PR-S3IMP-002); the preview validates each change (PR-S3IMP-003). (6) Runs stored before have no fingerprints: they take the run-level answer and the report is INCOMPLETE (P.4). Migration 0020 | Mutable stale flags; timestamps; staleness per run only; a PostgreSQL materialised view; stored chg.impact_report now | PROPOSED (S3-IMP, 2026-12-09; built to the recommended options, pending owner answers) | Owner | tasks/S3-entry/S3_PLAN_AND_PACKET.md §3 row 8; tasks/S3-IMP/TASK_PACKET.md, RESULT_r1.md, DECISIONS.md; P.1, P.2, P.4; N.2 | S3 exit |
| DR-068 | S3-LOSS: G-07 loss methods, kernel-level component-curve inputs, curve record in plan and evidence, T_j as an input | PROPOSED, not decided (tasks/S3-LOSS/DECISIONS.md L-01…L-12). (1) Package methods.losses 1.0.0 with wave.2l_carrier_based, loss.conduction_generic, loss.switching_generic (G-07) and loss.position_total, each with a D.3 manifest, a frozen standard-library kernel and SRC (TV-G07-001…004, G-07 example table) plus DERIVED vectors; status DRAFT (DR-055 item 2); params.core 1.5.0 adds definitions only; topo.inverters 2.7.0 (inv.vsi2l/3w 1.6.0) binds DEVICE_CURRENT_WAVEFORMS, CONDUCTION_LOSS (was a capability), SWITCHING_LOSS, DEVICE_LOSS_TOTALS. (2) Methods are applied at the inverter stage and bind each of the six switch positions by child:leg[X]/S_y; outputs per position; N = 720 samples (G-07 item 8); balanced three-phase legs shifted by 2π/3; co-packed diode curves read from the switch position's component. (3) Waveform statistics as outputs, sampled waveforms not stored (RC-098). (4) Kernel-level component-curve input (D.3.1 source: component_curve; form CURVE; curve key, typed axes and value in canonical units, conditions read, designator): the run binds exactly one curve of the component revision assigned at the bound position (none, several, other axes or a missing condition → MISSING_COMPONENT_DATA with a finding; no assignment → UNKNOWN); the kernel receives a CurveInput evaluated by the platform's D.8 interpolator (FORBIDDEN extrapolation gives no value; a declared CLAMP/LINEAR value is kept and flagged); the interpolator version is recorded in the runtime manifest; the curve document (no row ids), its digest, the component revision and the section D content hash enter the input snapshot, the evidence and an optional plan-document key component_curves (plan format stays 2; runs without curve inputs hash exactly as before); replay re-checks section D (tamper → INTEGRITY_FAILURE, quarantine) and replays an older run from the curves in its evidence. (5) Conduction from V_CE(I_C, T_j), V_F(I_F, T_j) over the waveform; switching from E_sw(I_C, T_j), E_rr(I_F, T_j) at the curve's recorded V_CE / V_R scaled by (V_dc/V_ref)^k_v with k_v read through from the facts k_v_esw, k_v_err; validity per G-07 item 9 (RC-099). (6) loss.position_total (RC-100). (7) Parallel devices (OD-08 a): each of n devices carries i/n; loss outputs per device, position totals n × device. (8) T_j is an input per device (pos.switch.t_j, new pos.switch.t_j_diode; DERIVED, entered as ASSUMED per operating point); G-07 prescribes no default temperature; S3-THERM produces them from SG-ET. (9) One status per context for all outputs of a method (D.4; OI-087). (10) eff.stage is not wired to device losses (G-12 gives no form; OI-085). (11) Review round 1 (PROPOSED): the modulation is a required ENUM input of wave.2l_carrier_based, loss.conduction_generic, loss.switching_generic and ripple.dc_current_2l — SPWM computed, SPWM_3H/SVPWM/DPWM60 MODEL_NOT_APPLICABLE with a finding, unentered UNKNOWN_INPUT (RC-102, OI-090); methods.losses 1.0.0 and methods.dclink 1.0.0 were changed in place before the first owner publication (DR-065 precedent; lead instruction of 2026-12-09); any later change is a new version. A device that carries no current still has its T_j checked against the curve temperatures (PR-S3LOSS-006). Component-curve inputs are fingerprinted by the impact engine through their source (curve digest, component revision; PR-S3IMP-010). Departures registered: RC-103 (placement), RC-104 (curve selection and use), RC-105 (bindings against the contract example) | SERIES values between methods (a waveform artefact); scalar-only switching formula from e_sw_ref facts; per-position analyses (one method application per position); a plan format 3; T_j defaulted to the curve's reference temperature | PROPOSED (S3-LOSS, 2026-12-09; built to the recommended options, pending owner answers) | Owner | tasks/S3-entry/S3_PLAN_AND_PACKET.md row 4, Q7; tasks/S3-LOSS/TASK_PACKET.md; tasks/S3-LOSS/RESULT_r1.md; tasks/S3-LOSS/DECISIONS.md | S3 exit |
| DR-069 | S3-THERM: solver groups, G-08 thermal.foster_network, SG-ET, junction-temperature limit | PROPOSED, not decided (tasks/S3-THERM/DECISIONS.md T-01…T-10). (1) A cycle is a solver group when every member declares the same coupling (D.3.1 'coupling: SG-ET' on an input or output) and exactly one member defines the group's solver policy (D.3.2 solver requirements: unknowns, initial guess, tolerance, budget, relaxation, fallback); any other cycle stays DEPENDENCY_CYCLE (D.11.2). (2) Runner (MM-06.04, peep.analysis.solver_groups): per context, fixed point with relaxation on the owner's declared unknowns, convergence ‖Φ(x) − x‖∞ ≤ τ_abs + τ_rel‖x‖∞, residual history; the non-owner members run in dependency order with x bound, the owner last. (3) Broyden fallback and divergence thresholds as RC-101; SOLVER_NOT_CONVERGED at the budget; SOLVER_DIVERGED (NEW catalogue code, RESULT_STATUS) on divergence; a member result without a value ends the context with that status. (4) In a converged context the outputs are those at the solution x; in any other context every group output is withheld with the context status; such a run is never FEASIBLE (assessment INCOMPLETE with a reason), and rules reading the outputs are ERROR. (5) The convergence record (group, owner, members, unknowns, policy, runner version, per context status / iterations / method / switch / residual history) is part of the hashed output document and the evidence (key solver_groups only when a group ran); the integrity check rebuilds it from the verified evidence; replay recomputes it. No migration; plan format stays 2 (group rows carry step_kind / group_id). (6) G-08 thermal.foster_network 1.0.0 (methods.thermal 1.0.0): steady-state network of the six positions on one heatsink, owner of SG-ET with the G-08 item 8 policy (ω 0.7, 0.01 K, 100 iterations, Broyden) and the initial guess T_amb + 40 K of the worksheet; coupled loss methods 1.1.0 (methods.losses 1.1.0, same kernels); params.core 1.6.0; topo.inverters 2.11.0 binds JUNCTION_TEMPERATURE and the T_j-limit rules (RC-120). (7) T_j is DERIVED by the group when the thermal analysis is resolved (the group's output replaces an entered value, with a finding); an entered ASSUMED T_j drives the loss methods otherwise | Global Newton over the whole plan; per-context Python loops in kernels; a solver-group table (migration); T_j limit as TC-13 | PROPOSED (S3-THERM, 2026-12-09; built to the recommended options, pending owner answers) | Owner | tasks/S3-entry/S3_PLAN_AND_PACKET.md row 5, S3-Q4; tasks/S3-THERM/TASK_PACKET.md; tasks/S3-THERM/RESULT_r1.md; tasks/S3-THERM/DECISIONS.md | S3 exit |

Every ADR has a full record in the repository (`docs/adr/DR-nnn.md`) with context, decision, consequences and the evidence behind it. This table is the index. ADR numbers not listed above are not allocated.

## T.2 Open decision register

Each unresolved decision is listed with its options, trade-offs, recommendation, owner, evidence needed and closure gate.

| ID | Subject | Options | Trade-offs | Recommendation | Owner | Evidence needed | Closure gate | Status |
|---|---|---|---|---|---|---|---|---|
| OD-01 | Constraint expression language | (a) neutral JSON AST; (b) Python subset; (c) SQL | (a) safe, portable, more tooling; (b) expressive, unsafe | (a), CP §2.6 | Architecture owner (WP5 delivers; DCP-001 §6) | Spike corpus TC-01…12 | GA (OD-01a); GD (OD-01b, OD-01c) (DCP-001 §6; Rev 3.0 planned GA) | SPLIT: OD-01a and OD-01c APPROVED (owner, 2026-12-05, DCP-001 §6); OD-01b APPROVED (owner, 2026-12-07, tasks/GD-01/DECISIONS.md): PEEP's own evaluator over the neutral AST (DR-050); OD-01 fully decided |
| OD-02 | Unit and quantity library | (a) Pint at boundary; (b) own library; (c) unyt | (a) mature, slower; (b) control, effort | (a) with SI floats in kernels | WP3 owner | Spike: performance + dimension coverage | GB | APPROVED (owner, 2026-12-05, DCP-001) |
| OD-03 | Lifecycle enum confirmation | CP §3 mapping | — | Adopt CP mapping | WP2 owner | Review | GA | APPROVED (owner, 2026-12-05, DCP-001) |
| OD-04 | Value-level revision_state | (a) none (revision-level only); (b) per-value states | (b) duplicates revision lifecycle | (a) | WP3 owner | S1 tests | GB | APPROVED (owner, 2026-12-05, DCP-001) |
| OD-05 | Legacy WP3 key mapping | CP §4 register | — | Adopt CP register | WP3 owner | Migration test | S5 entry (owner deferral 2026-12-06; Rev 3.0 planned GB) | PROPOSED; DEFERRED to S5 (owner, 2026-12-06, tasks/S1-CX/DECISIONS.md): S1–S4 import no v2.3 data |
| OD-06 | Runtime pins (lockfile E) | (a) container digest; (b) package list | (a) exact; (b) readable | (a) + package list | WP2 owner | Replay test across upgrade | S2-REL (moved from S5 by DR-062) | APPROVED (owner, 2026-12-09, tasks/S2-REL/DECISIONS.md): option A — package/version list pinned (evaluator, unit library, instantiation engine, planner, Python, numeric packages); container digest recorded as information only; DR-062 |
| OD-07 | Project-local topology variants | (a) forbid; (b) allow as project-scoped packages | (b) flexibility vs governance | (b) with publication pipeline | WP4A owner | Use cases | S4 | TBD |
| OD-08 | Parallel devices | (a) multiplicity on assignment; (b) explicit objects | (a) compact; (b) per-device asymmetry | (a) with optional expansion | WP4A owner | Current-sharing method need | S3 | TBD — built to (a) in S3-COMP as PROPOSED (DR-066 item 6: multiplicity on the assignment, equal sharing); used by the S3-LOSS methods (DR-068 item 7: each of n devices carries 1/n of the current, losses per device, position totals n × device); pending owner answer S3-Q3 |
| OD-09 | Multi-winding magnetics | (a) winding sub-objects; (b) port groups | — | (a) | WP4A owner | Transformer use case | S4 | TBD |
| OD-10 | Commutation loops | (a) derived from cells; (b) declared | — | (b) declared in template | WP4A owner | Layout constraint use | S8 | TBD |
| OD-11 | Reference product identity | UPS vs inverter-charger | Standards and topology | Decide with OI-001 | Product owner | Product requirements | G-REQ | TBD |
| OD-12 | First user and workflow | PE designer vs system architect | — | PE designer, WF-05/06 | Product owner | User interviews | S2 entry | APPROVED (owner, 2026-12-06, tasks/S2-entry/DECISIONS.md): PE designer, WF-05/06 |
| OD-13 | Calibration product | A product with measured losses/Tj | Data access | Identify one | Product owner | Measured data set | S3 entry | TBD |
| OD-14 | Entity registry | CP §5 + triple FK | — | Adopt DR-010 | WP2 owner | S1 tests | GA | APPROVED (owner, 2026-12-05, DCP-001) |
| D-1 | Evaluator availability in S1 (S1 Rev 0.2 §9.2) | (A) evaluator v0 in S1; (B) move instantiation; (C) second evaluator | (C) violates AP-08 | (A) = DR-018 | Architecture owner | Evaluator v0 scope | GA | APPROVED (owner, 2026-12-05, DCP-001 GA-06): option (A) = DR-018 |
| D-2 | Lockfile section C in S1 (S1 Rev 0.2 §9.3) | (a) empty section satisfies the policy; (b) defer section C | — | (a), as in S1 Rev 0.2 | WP2 + WP5 owners | S1 freeze test | GC (DCP-001 GC-01; Rev 3.0 planned GA) | APPROVED (owner, 2026-12-05, DCP-001 GC-01): option (a), an empty section C is valid when the analysis plan is empty; RELEASE still needs a complete plan |
| OD-001 | REV: reference product requirements (with OD-002) | Requirements workshop | — | Close through OI-001…OI-015 | Product owner | Signed requirement baseline | G-REQ | OPEN (REV) |
| OD-002 | REV: reference product requirements (with OD-001) | Requirements workshop | — | Close through OI-001…OI-015 | Product owner | Signed requirement baseline | G-REQ | OPEN (REV) |
| OD-006 | REV: licence verification per tool | Per-tool licence audit | — | Runtime outcome (NFR-011) plus audit | MOD-16 owner | Licence inventory | S6 entry | OPEN (REV) |
| OD-008 | REV: AI data boundary for customer RFQs and designs | Self-hosted model vs contracted provider | Capability vs confidentiality | No customer data to external providers without retention/training terms (AI-7) | Architecture owner + legal | Contract terms | Before any AI use (S9) | OPEN (REV) |
| OD-009 | REV: MCU/DSP family selection | Per S7 allocation study | — | Decide from CSP results on ≥ 2 families | Firmware lead | Allocation + timing budget results | S7 | OPEN (REV) |
| OD-LIB-1 | Function and port-type vocabulary governance | (a) controlled vocabulary package in MOD-04; (b) free text with synonyms | C1/C2 need exact keys vs flexibility | (a) | Library owner | Vocabulary draft from Parts F and U | S5 entry (owner deferral 2026-12-06; Rev 3.1 planned S2 entry) | OPEN; DEFERRED to reuse library work (owner, 2026-12-06, tasks/S2-entry/DECISIONS.md): nothing in the S2 API or first UI uses library vocabulary |
| OD-LIB-2 | Minimum block maturity per freeze class | (a) DESIGN ≥ PROJECT_VERIFIED, PROTOTYPE ≥ INDEPENDENTLY_REVIEWED, PRODUCTION ≥ ORGANISATION_APPROVED; (b) advisory only | Safety vs speed | (a), enforced by freeze policy | Owner | — | S5 entry | OPEN |
| OD-LIB-3 | Roles for block owner, independent reviewer, organisation approver | Map to A.3 roles; new roles | — | Map to A.3; name a library owner | Owner | Role list | S5 entry | OPEN |
| OD-LIB-4 | Public library operation | Hosted curator; federated signed-archive exchange; none | Reach vs governance cost | Defer until after first organisation use | Owner | Usage evidence | S9 | OPEN |
| OD-TEN-1 | Container runtime on the owner's PC | Docker Desktop (licence check); Podman Desktop; Rancher Desktop | Licence terms vs familiarity | Decide after PT-01…09; prefer Podman Desktop if Docker Desktop terms do not fit | Owner | PT-01…09 results; licence terms | S0 | APPROVED (owner, 2026-12-06, tasks/S2-entry/DECISIONS.md): Docker Desktop, used free under Docker Personal (company under 250 staff and under US$10M revenue); PT-01…09 still to run on the owner's PC |
| OD-TEN-2 | Local UI authentication | Windows user binding only; plus passkey; plus password | Convenience vs protection | Windows binding + optional passkey | Security owner | — | S1 | APPROVED (owner, 2026-12-06, tasks/S2-entry/DECISIONS.md): Windows user binding plus optional passkey; credential: install key in the Windows profile plus launcher one-time link (DR-051). Passkey deferred to the named-address step (DR-052, owner 2026-12-08; tracked as OI-062) |
| OD-TEN-3 | Export archive format | peep-export/0.1; database-native dump | Portability and verification vs effort | peep-export/0.1 | Platform architect | Round-trip test T-TEN-05 | Before first cloud step | OPEN |
| OD-TEN-4 | Self-approval in single-user mode | SELF_APPROVED rule (V.4); no self-approval | Usability alone vs gate integrity | V.4 rule | Owner | — | S1 | APPROVED (owner, 2026-12-05: V.4 rule) |
| OD13-03 | Identity provider | Organisation IdP vs Keycloak | — | Organisation IdP | Security owner | IT policy | S1 | TBD |
| OD-R-1 | Hosting | On-prem K8s / cloud K8s / VM compose | Ops cost vs control | VM compose for MVP | Platform architect | IT constraints | S5 | TBD |
| OD-SIM-1 | First automated simulation adapter | PLECS / LTspice / manual only | Licence availability | Decide by licence audit | MOD-12 owner | Licence inventory | S8 entry | TBD |
| OD-AI-1 | AI evaluation thresholds | Per use case | — | Set before enablement | MOD-17 owner | Labelled sets | S9 | TBD |

## T.3 Open issues

| ID | Subject | Owner | Closure gate | Status |
|---|---|---|---|---|
| OI-061 | REV decision items OD-003, OD-004, OD-005, OD-007, OD-010 not individually re-verified against the Review text in this revision | Architecture owner | GA | OPEN |
| OI-001 | Product identity (UPS vs inverter-charger) | Product owner | G-REQ | OPEN |
| OI-002 | Output kVA and PF envelope | Product owner | G-REQ | OPEN |
| OI-003 | Neutral / four-wire output | Product owner | G-ARCH | OPEN |
| OI-004 | Unbalanced and non-linear load capability | Product owner | G-ARCH | OPEN |
| OI-005 | Short-circuit current and duration | Product owner | G-DES | OPEN |
| OI-006 | Overload profile | Product owner | G-DES | OPEN |
| OI-007 | Input tolerance, PF/THD, charger power | Product owner | G-ARCH | OPEN |
| OI-008 | Battery chemistry and voltage window | Battery/system authority | G-ARCH | OPEN |
| OI-009 | Backup-time definition | Product owner | G-REQ | OPEN |
| OI-010 | Earthing and isolation | Product owner | G-ARCH | OPEN |
| OI-011 | Ambient, altitude, cooling, IP | Product owner | G-DES | OPEN |
| OI-012 | Design life and retention period | Product owner / quality | G-REQ | OPEN |
| OI-013 | Target markets and standards | Compliance authority | G-REQ | OPEN |
| OI-014 | Parallel operation / redundancy | Product owner | G-ARCH | OPEN |
| OI-015 | Communications and HMI, EPO | Product owner | G-ARCH | OPEN |
| OI-031 | Root ports on `sys` (S1 Q-05) | WP4A owner | GC | CLOSED by GC-02 (owner, 2026-12-05, DCP-001) |
| OI-032 | Owning object of GATE ports (S1 Q-07) | WP4A owner | GC | CLOSED by GC-04 (owner, 2026-12-05, DCP-001) |
| OI-033 | Net identity after binding (DR-019) | WP4A owner | GC | CLOSED by GC-03 (owner, 2026-12-05, DCP-001) |
| OI-034 | Thermal terminals on clamp/switch (S1 Q-08) | WP4A owner | GC | CLOSED by GC-05 (owner, 2026-12-05, DCP-001) |
| OI-041 | Organisational role mapping for gates | Product owner | Multi-user mode (owner deferral 2026-12-06; Rev 3.0 planned S2 entry) | OPEN; DEFERRED to multi-user mode (owner, 2026-12-06, tasks/S2-entry/DECISIONS.md): single-user mode has one user in all roles (V.4) |
| OI-050 | MinIO AGPL licence review | Legal | S5 | OPEN |
| OI-060 | 20-field specs for non-critical micro-modules | Module owners | Each phase entry (EC-1) | OPEN |
| OI-062 | Optional passkey of OD-TEN-2 at the named-address step | Security owner | Named-address step (HTTPS / multi-user) | OPEN; DEFERRED by DR-052 (owner, 2026-12-08, tasks/UI-01/DECISIONS.md): browsers refuse WebAuthn on 127.0.0.1 |
| OI-063 | Range check for the derating factor k_v (0 < k_v ≤ 1) before rules run | WP3 owner | S3 (PROPOSED re-gate; was S2-METH) | OPEN — mechanism BUILT in S2-ST (PROPOSED, D-4): a parameter definition may declare a validity range; entry outside it is PARAM_RANGE_VIOLATION and a rule reading such a value is ERROR (params.core 1.2.0: required voltage > 0, headroom ≥ 0). S3-COMP (PROPOSED, DECISIONS C-12, DR-066): the TC-03 derating factor is the entered definition inv.vsi2l.stage.k_v_block in params.core 1.4.0 with validity 0 < k_v ≤ 1 (no default; tested through TC-03 on six switches). Remaining: a published rules.derating package (H.6) as the source of k_v, and TC-04 (NPC, S4) |
| OI-064 | Deciding-branch tracking for the governing context | WP5 owner | S3 (PROPOSED re-gate; was S2-RUN) | CLOSED — PROPOSED (S3-PLAN, DR-065; pending owner answer): evaluator 1.1.0 keeps, of the envelope aggregations of and / or / implies, only those of the arguments that decided the result; the governing context is the first of them and the deciding arguments are recorded on the result (explanation.deciding_branches). Evaluator 1.0.0 behaviour is kept for the replay of runs it stored (tests/analysis/evaluator/test_deciding_branch.py; tests/db/test_s3plan_api.py::test_the_governing_context_is_the_one_of_the_branch_that_decided) |
| OI-065 | Port names in method input binds checked against the stage | WP5 owner | S2-RUN | CLOSED — PROPOSED (S2-ST, PR-S2ST-006; pending owner answer D-4): the run checks every port:NAME bind of a method's inputs and outputs against the ports of the stage object; a wrong name fails the run with PATH_NOT_FOUND (tests/db/test_s2st_api.py::test_a_method_bind_to_a_port_the_stage_does_not_have_fails_the_run) |
| OI-066 | OUT_OF_MODEL_RANGE inputs keep their value | WP5 owner | S3 (PROPOSED re-gate; was S2-RUN) | CLOSED — PROPOSED (S3-PLAN, DR-065; pending owner answer): a value computed outside the method's validity domain, or from a flagged input, is OUT_OF_MODEL_RANGE with its value kept; it is bound with the flag, dependent methods compute with it and are flagged too, and a rule that reads it is evaluated on the value and carries the warning; the assessment states the warning and keeps the verdict (RC-091, OI-081) (tests/db/test_s3plan_api.py::test_an_out_of_model_range_value_is_kept_passed_on_and_the_rule_carries_the_warning) |
| OI-067 | Check the DIRECT/DERIVED allocation meanings of DR-057 against AIB §11 | Architecture owner | S2 stage review | CLOSED (owner, 2026-12-09, DR-063): DERIVED matches AIB §11.2; DIRECT differs in mechanism (RC-082), kept until the write-back decision (S1 Q-18) |
| OI-068 | S1 T2-20 / N-15: authoring a VALUE_DEPENDENCY edge with origin AUTHORED is refused (EDGE_TYPE_NOT_AUTHORABLE) | WP5 owner | S3 | OPEN — deferral to S3 APPROVED (owner, 2026-12-09, D-1 option b). Stage review PR-S2ST-001 (b) |
| OI-069 | S1 T2-18 (b) / N-12 (b): changing a PRODUCT_CONFIGURATION-locked option needs a change request and creates a new variant | WP3 owner + WP2 owner | S3 | OPEN — deferral to S3 APPROVED (owner, 2026-12-09, D-1 option b). Stage review PR-S2ST-001 (c) |
| OI-070 | S1 T2-06 / P-16: TC-03 instantiated on the six switch positions | WP5 owner | S3 | BUILT in S3-COMP as PROPOSED (DR-066 item 9): TC-03 in topo.inverters 2.6.0, instantiated per CONTROLLED_SWITCH position, evaluated on all six switches with FIXTURE devices (tests/db/test_s3comp_api.py); pending owner answer. Stage review PR-S2ST-001 (d) |
| OI-071 | S1 T2-08 / N-09: the junction-temperature limit is UNKNOWN wherever it depends on PF or Tj | WP5 owner | S3 | BUILT in S3-THERM as PROPOSED (DR-069 items 6 and 8, RC-120): thermal.tj_limit_t / _d per switch position and operating point; UNKNOWN when PF is unknown (test_unknown_power_factor_leaves_t_j_and_its_limit_unknown_never_pass_or_fail) and UNKNOWN when T_j is an entered value rather than computed by the solver group (derived_inputs; test_with_no_thermal_analysis_the_t_j_limit_on_an_entered_t_j_is_unknown; review PR-S3THERM-006); pending owner answer. Stage review PR-S2ST-001 (e) |
| OI-072 | S1 T2-09 / P-21: a changed input marks only the dependent results CALC_STALE | WP5 owner | S3 | CLOSED — PROPOSED (S3-IMP, DR-067; pending owner answer): per-result CALC_STALE by input fingerprints (wp5.run_input), transitively along the method chain and per operating context; the N.2 impact summary is in the parameter-save body (RC-088). Earlier: OPEN — PROPOSED deferral to S3 (S2-ST, D-1 option b), stage review PR-S2ST-001 (f) |
| OI-073 | methods.modulation 1.0.0 still requires params.core 1.1.0 | WP5 owner | S3 | OPEN — option (a) APPROVED (owner, 2026-12-09, S2ST-N-05) |
| OI-074 | What a replay does not verify: evidence fidelity and review status, run findings, runtime manifest, freeze check rows, earlier replay reports | WP2 owner + WP5 owner | Security stage (or S3) | OPEN — option (b) APPROVED (owner, 2026-12-09, D-3 and Q-B): with the security stage |
| OI-075 | A method result that is not OK and that no rule reads does not change the assessment | WP5 owner | S2 follow-up task | OPEN — option (b) APPROVED (owner, 2026-12-09, S2ST-N-12): build in the S2 follow-up task after PR #35 |
| OI-076 | A method bind child:<slot> to an object that does not exist is not refused | WP5 owner | S3 exit | OPEN — PROPOSED (S3-COMP, pending owner answer) |
| OI-077 | Dual extraction of critical spec facts (H.3 REV §10.3) is not built | Owner | S9 | OPEN — PROPOSED deferral (S3-COMP, pending owner answer S3-Q5) |
| OI-078 | Which component types a component role accepts is a code table | WP4A owner | S3 exit | OPEN — PROPOSED (S3-COMP, pending owner answer) |
| OI-079 | Migration 0016 follows 0014 directly | Author at merge | S3-COMP merge | CLOSED — no 0015 is created (lead instruction to the S3-PLAN author, 2026-12-09); 0016 keeps down_revision 0014 |
| OI-080 | A value produced at one stage is not seen at the connected port of another stage | WP5 owner + WP4A owner | S3 | OPEN — PROPOSED (S3-PLAN, pending owner answer) |
| OI-081 | Does a result that rests on an OUT_OF_MODEL_RANGE value allow FEASIBLE? | Owner | S3 exit | OPEN — PROPOSED (S3-PLAN): built to (a), pending owner answer |
| OI-082 | Staleness that the impact engine v1 does not compute per result | WP5 owner | S4 or later | OPEN — PROPOSED (S3-IMP, pending owner answer) |
| OI-083 | wp5.run_input rows are not verified on replay | WP5 owner | Security stage (or S3 review) | OPEN — PROPOSED (S3-IMP, pending owner answer) |
| OI-084 | Validity range of the switching-energy voltage law | WP5 owner | S3 exit | OPEN — S3-LOSS (PROPOSED) checks current and T_j only (G-07 item 9) |
| OI-085 | eff.stage from device losses | WP5 owner | S3 exit | OPEN — S3-LOSS gives inv.vsi2l.stage.p_semis and does not wire eff.stage (G-12 gives no method form) |
| OI-086 | Discrete diode positions are not read by the G-07 loss methods | WP5 owner | S4 | OPEN |
| OI-087 | One status per context for all outputs of a method | WP5 owner | S3-THERM | OPEN |
| OI-090 | Loss and ripple methods for SPWM_3H, SVPWM and DPWM60 | WP5 owner | S3 exit | OPEN — S3-LOSS refuses them (PROPOSED) |
| OI-088 | Ambient temperature is a stage parameter, not an operating-context variable | WP5 owner | S3-ENV | OPEN |
| OI-089 | Heatsink limit T_h ≤ heatsink limit (G-08 item 9) is not built | WP5 owner | S3-SEL | OPEN |
| OI-110 | Margin of the derating rule is entered, not from rules.derating | WP3 owner | S3 exit | OPEN |
| OI-111 | Topology lineage and loss-method resolution after S3-THERM | Integration author | S3 integration | OPEN |
| OI-095 | WP5 reads WP4A topology constraints directly | WP4A owner | S3 | OPEN — DEFERRED (S3-COMP review rounds 1–2) |
| OI-096 | A draft run reads the live component-library rows, not the section D content hash | WP5 owner | S3-IMP | OPEN — DEFERRED (S3-COMP review rounds 1–2) |

## T.4 Assumptions

| ID | Assumption | Used in | Owner | Retired by |
|---|---|---|---|---|
| AS-01 | Reference product: 100 kW, 415 V L-L, 50 Hz, 3-phase output, PF 0.95 at OP-005 | Worked examples | Product owner | OI-001/002 |
| AS-02 | DC link 750 V nominal for worked examples | G-03…G-08 | PEL | OI-007/008 |
| AS-03 | f_sw = 16 kHz baseline | G-07…G-14 | PEL | Design study |
| AS-04 | Filter L_f = 300 µH, C_f = 50 µF (illustrative) | G-09…G-11 | PEL | Filter design |
| AS-05 | All device, core and battery data in worksheets are FIXTURES | Parts G, P | Author | Calibration data (OD-13) |
| AS-06 | FIXTURE design limit Tj ≤ 150 °C | P.6 | PEL | Device datasheet + derating policy |
| AS-07 | Team of 4–6 with a coding PE engineer | Part S | Programme manager | Staffing |
| AS-08 | Engineering users in tens to hundreds | R.1 | Product owner | Adoption plan |
| AS-09 | KiCad available to the pilot team | S6 | HW lead | Tool audit |
| AS-10 | Organisation provides OIDC IdP and HSM signing service | Q | IT/security | OD13-03 |
| AS-11 | Averaged loss model valid for steady-state sizing; dynamic thermal ripple needs Foster model | G-07/08 | WP5 owner | Model validation matrix |
| AS-12 | G-04 Vdc_min excludes filter drop; TC-05 needs explicit headroom | G-04, TC-05 | WP5 owner | P.6.6 |
| AS-13 | Block examples (FX-B1…B3, CTX-1…7) use FIXTURE envelope limits defined in task packet CL-01-02 | Part U.14; tests | Author | Real block data |
| AS-14 | Owner's PC supports WSL2/virtualisation and has resources for the compose stack | Part V.6 | Owner | PT-01…09 |

## T.5 Risk register

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| RK-01 | Effort exceeds plan (REV: 15–20 person-years) | High | High | Vertical slices; exit gates; scope cuts at S5 | Programme manager |
| RK-02 | Over-generalised meta-model slows delivery | Medium | High | 2L walking skeleton first; NPC only in S4 | Architecture owner |
| RK-03 | Decision owners unavailable; OD/D items slip | High | High | GA gate with dated owners; default recommendations recorded | Architecture owner |
| RK-04 | No calibration data → models unvalidated | Medium | High | OD-13 early; label fidelity; restrict claims | Product owner |
| RK-05 | Registry triggers cost write performance | Medium | Medium | Benchmark B-01 in S1; bulk paths | Platform architect |
| RK-06 | Engineers bypass PEEP (spreadsheets) | High | High | CSV/Excel round-trip; fast impact preview; usable UI | Product owner |
| RK-07 | Manufacturer data licensing restricts curve storage | Medium | Medium | Store references + engineer-digitised curves with provenance | Component engineering |
| RK-08 | EDA format changes break adapters | Medium | Medium | Adapter version ranges; contract tests on sample projects | MOD-09 owner |
| RK-09 | MCU catalogue effort and errata modelling | Medium | Medium | Two families first; errata as constraints | Firmware lead |
| RK-10 | AI proposals trusted without review | Medium | High | Proposal-only identity; UNGROUNDED flags; evaluation gates | Architecture owner |
| RK-11 | Tool licences unavailable for automation | High | Medium | Manual import path first-class | MOD-12 owner |
| RK-12 | Silent model misuse outside validity | Medium | High | Validity ranges; OUT_OF_MODEL_RANGE; fidelity shown | WP5 owner |
| RK-13 | Applicability results trusted beyond their evidence (false confidence in REUSE) | Medium | High | K3 with UNRESOLVED status; maturity per transition; evidence links; no LLM certification | Library owner |
| RK-14 | Function / port vocabulary drift breaks C1/C2 matching | Medium | Medium | Controlled vocabulary package (OD-LIB-1) | Library owner |
| RK-15 | Container runtime on Windows unreliable (WSL2 resources, sleep, file performance) | Medium | Medium | Prototype PT-01…09; native-install fallback with same code | Platform architect |
| RK-16 | Malicious or tampered imported block (method code) | Low | High | Signed archives; sandbox; human code review before imported method code runs; imports start EXPERIMENTAL | Security owner |
| RK-17 | Single user cannot satisfy separation of duties; gates silently weakened | High | Medium | SELF_APPROVED never satisfies independent-review gates; waiting state visible (OD-TEN-4) | Owner |

## T.6 Requirement traceability (architecture level)

The product RTM is a runtime view (P.7). The matrix below traces this document's own requirements to their design and verification.

| Architecture requirement | Subject | Parts | Modules | Interfaces | Tests | Gate |
|---|---|---|---|---|---|---|
| FR-REQ-001..003 | Requirement ingestion, maintenance, allocation | A.4, O.3 | MOD-03 | I-11 | T-REQ (S2 P-16…P-19) | G-REQ |
| PR-03 / FR design model | Object-bound parameters and contexts | E | MOD-05 PC | I-3, I-4 | S1 P-06…P-12 | GB |
| Topology modelling | Meta-model, 2L, NPC | F | MOD-05 DS, MOD-04 | I-2, I-5, I-8 | S1 P-13…P-15; F.11/F.12 counts | GB/S4 |
| Method execution | Method packages, planning, solver groups | D, G | MOD-06, MOD-04 | I-6, I-9, I-12 | Worksheets 36/36; TV-G* | S2/S3 |
| Component intelligence | Selection, curves, pin maps | H | MOD-07 | I-10, I-13 | T-CMP | S3 |
| BOM first-class | Kinds, effectivity, alternates, diff | H | MOD-08 | I-14 | T-BOM-01…10 | G-BOM |
| Schematic first-class | Canonical model, 3-way sync, checks | I | MOD-09 | I-15, I-20 | T-SCH-01…12 | G-SCH |
| Firmware first-class | MCU allocation, HAL, timing, builds | J | MOD-10 | I-16 | T-FW-01…14 | G-FWA/G-FWR |
| PCB constraints | Inputs not values; mfg package | K | MOD-11 | I-17 | T-PCB-01…08 | G-PCB |
| Simulation & V&V | Templates, correlation, readiness, evidence | L | MOD-12, MOD-13 | I-18, I-19 | T-SIM, T-VV | G-VER |
| Traceability & impact | Staleness, impact report, XG gates | P | MOD-06, MOD-14 | I-12 | P.6 worksheets; XG-1…6 | G-CCB |
| NFR-001 Reproducibility | Replay identical hashes | D, M, R | MOD-06, MOD-14 | I-9, I-12 | Replay tests (S2) | XS2 |
| NFR-002 Integrity | Triple FK | M | MOD-14 | — | S1 N-13, N-16 | GB |
| NFR-003 Auditability | Audit + outbox in one transaction | M, N | MOD-01, MOD-15 | I-21 | Transaction tests | GB |
| NFR-004/005 Performance | p95, impact preview | R.5 | all | — | B-01…B-05 | S5 |
| NFR-006/007 Availability, recovery | SLA, RPO/RTO | R.6 | platform | — | Restore drill | S5 |
| NFR-008 Security | OIDC, RBAC, signed jobs | Q | MOD-01, MOD-16 | I-20 | Security tests | S5 |
| NFR-010 Extensibility | Knowledge-only extension | D, F | MOD-04 | I-1 | S4 exit demo | S4 |
| NFR-011 Licence compliance | No circumvention | N.9, R.2 | MOD-16 | I-20 | Adapter tests | S6 |
| AI governance | Proposal-only | Q.8 | MOD-17 | I-22 | AI evaluation harness | S9 |
| OWN §5 reuse library | Applicability, recommendation, maturity, scopes | U | MOD-19, MOD-04, MOD-06 | I-23, I-24, I-25 | tests/golden/test_reuse_applicability.py (every matrix cell) | G-LIB |
| OWN §2.1–2.3 deployment and tenancy | Tenant keys, RLS, local identity, Windows-local deployment, migration | V | MOD-01, MOD-14, all modules | N.5/N.9 envelopes | T-TEN-01…10, T-ADP-01, PT-01…09 | S0/S1 |

## T.7 Verification matrix

| Level | What | Tooling | Applies to | When |
|---|---|---|---|---|
| Unit | Pure domain functions, kernels | pytest + hypothesis | Every MM | CI stage 2 |
| Golden vector | Method outputs vs independent oracle | worksheets / package test suites | MOD-06 packages | CI stage 5; package publication |
| Property | Invariance (units, ordering, permutation), monotonicity | hypothesis | Evaluator, planner, G-01 | CI stage 6 |
| Negative | Error codes for invalid input | pytest | All commands | CI stage 2 |
| Contract | OpenAPI, event schema compatibility | schemathesis / schema diff | REST, events | CI stage 3 |
| Migration | Forward-only, expand–contract, triggers | Alembic + pytest | DB | CI stage 4 |
| Integration | Module-to-module through ports | pytest + PostgreSQL container | I-1…I-22 | CI |
| Adapter | Round-trip with real tool versions | agent test rigs | MOD-16 adapters | test environment |
| End-to-end | Workflows WF-01…15 | Playwright + API scripts | UI, APIs | staging |
| Performance | B-01…B-05 | k6 / custom | NFR-004/005 | S5 |
| Security | AuthZ matrix, upload fuzzing, dependency scan | custom + scanners | Q | CI stage 7, periodic |
| Model validation | Correlation with measurement/simulation | MOD-12/13 | Model validation matrix | S3, S8 |

## T.8 Model validation matrix

"VERIFIED (code)" means the implementation agrees with its mathematical definition and an independent oracle. It does **not** mean the model is validated against hardware. No method is VALIDATED against measurement in this revision.

| Method | Subject | Model form | Key assumptions | Current validation evidence | Status | Next validation |
|---|---|---|---|---|---|---|
| G-01 | Three-phase current | Closed form | Exact algebra | Analytical identity | VERIFIED (code) | — |
| G-02 | Six-pulse rectifier average/overlap | Closed form | Ideal diodes, constant Id | Literature formula; simulation planned | VERIFIED (code) | Simulation correlation S8 |
| G-03 | DC-link capacitor RMS (Kolar) | Closed form + numeric oracle | SPWM, balanced, ripple-free DC | Numeric oracle agreement < 1 % | VERIFIED (code) | Measurement S8 |
| G-04 | DC-link minimum | Closed form | Linear modulation; excludes filter drop (AS-12) | Analytical | VERIFIED (code) | — |
| G-05 | Battery energy and CP discharge | ECM | FIXTURE OCV curve | Code tests only | VERIFIED (code) | Chemistry data OI-008 |
| G-06 | Boost CCM | Closed form | Ideal CCM | Analytical | VERIFIED (code) | Simulation S8 |
| G-07 | Semiconductor losses | Waveform + closed form | Linear Esw scaling; Vce0+rI | Waveform vs closed form < 0.5 % | VERIFIED (code) | Calibration data OD-13 |
| G-08 | Electrothermal SG | Fixed point | Steady-state average; symmetric legs | Convergence and negative tests | VERIFIED (code) | Thermal measurement S8 |
| G-09/G-10 | Inductor and core loss | Area product + iGSE | FIXTURE cores; triangular ripple | iGSE = Steinmetz for sine < 1 % | VERIFIED (code) | Core data + measurement |
| G-11 | LC filter | Closed form | Lossless LC | Analytical | VERIFIED (code) | Simulation S8 |
| G-12 | Chain efficiency | Product | Independent stages | Analytical | VERIFIED (code) | Measurement |
| G-14 | Control delay | 1.5 Ts | Single-update sampling | Analytical | VERIFIED (code) | HIL S7 |
| G-15 | i²t coordination | Ratio check | Adiabatic | Analytical | VERIFIED (code) | Fuse data |

## T.9 Interface register

| ID | Provider | Consumer | Scope | Specified in | First phase |
|---|---|---|---|---|---|
| I-1 | WP2 (MOD-14/04) | all | Lifecycle, lockfile, packages | AIB §16 | S1 |
| I-2 | WP4A (MOD-05 DS) | WP3 (MOD-05 PC) | Bindables, paths | AIB §16 | S1 |
| I-3 | WP3 | WP5 | Parameter snapshot, contexts | AIB §16 | S1 |
| I-4 | WP5 | WP3 | Derived values, proposals | AIB §16 | S2 |
| I-5 | WP4A | WP5 | Structure queries, constraint definitions | AIB §16 | S2 |
| I-6 | WP5 (MM-06.05) | all | typecheck/evaluate | AIB §16 | S1 (v0)/S2 |
| I-7 | WP3 ↔ WP2 | — | Parameter package publication, lockfile A | AIB §16 | S1 |
| I-8 | WP4A ↔ WP2 | — | Topology publication, instantiate, bind, lockfile B | AIB §16 | S1 |
| I-9 | WP5 ↔ WP2 | — | Runs, lockfile C, evidence | AIB §16 | S2 |
| I-10 | MOD-07 | WP2, WP5 | Component pins, curves | AIB §16 | S3 |
| I-11 | MOD-03 | MOD-06 | Requirements, allocations | N.4 | S2 |
| I-12 | MOD-06 | all | Analysis, impact, replay | N.4 | S2/S3 |
| I-13 | MOD-07 | MOD-08/09/10/06 | Selection, pin maps, footprints | N.4 | S3 |
| I-14 | MOD-08 | MOD-09/11/14 | BOM generate/validate/diff | H, N.4 | S6 |
| I-15 | MOD-09 | MOD-08/10/11 | Schematic sync, checks, cross-probe | I, N.4 | S6 |
| I-16 | MOD-10 | MOD-09/13 | Allocation, BSP, builds, release | J, N.4 | S7 |
| I-17 | MOD-11 | MOD-14 | PCB constraints, reports, mfg package | K, N.4 | S8 |
| I-18 | MOD-12 | MOD-06/13 | Simulation, manual import, correlation | L, N.4 | S8 |
| I-19 | MOD-13 | MOD-14 | Readiness, execution, evidence | L, N.4 | S8 |
| I-20 | MOD-16 | MOD-09…13 | Adapters, jobs, manual packages | N.9 | S6 |
| I-21 | MOD-15 | all | Jobs, approvals, notifications | N.4 | S1 |
| I-22 | MOD-17 | MOD-03/05/07 | Proposals only | Q.8 | S9 |
| I-23 | MOD-19 | MOD-05/06/18, MOD-17 (read) | Discover, evaluate, recommend, override | Part U.10 | S2 |
| I-24 | MOD-19 ↔ MOD-04/14/15 | — | Publish block, promote, deprecate, revoke, adopt, derive | Part U.10 | S2 |
| I-25 | MOD-19 | MOD-16 | Block import validation and export | Part U.10, U.13 | S5 |

## T.10 Module ownership register

Each entity, lifecycle, revision, evidence record, execution and contract has exactly one owner:

* entities and data: the module that owns the table (below);
* lifecycle and revisions: MOD-14;
* evidence: MOD-14 (MM-14.07);
* execution: MOD-06 for methods, MOD-16 for external tools, MOD-15 for jobs;
* contracts: the providing module of each interface (T.9).

| Module | Name | Layer | Owner | Data owned (schemas/tables) |
|---|---|---|---|---|
| MOD-01 | Identity, Access & Audit | L0 | Platform architect | platform (user, grants, audit_event) |
| MOD-02 | Workspace, Product & Variant | L1 | WP2 | ws |
| MOD-03 | Requirements & Allocation | L2 | Requirements lead | req |
| MOD-04 | Knowledge Base | L1 | WP2 (registry) + content owners | wp2.package_*, content tables per type |
| MOD-05 | Design Model (DS = WP4A, PC = WP3) | L2 | WP4A / WP3 | wp4a instance tables, wp3 |
| MOD-06 | Analysis & Constraints | L3 | WP5 | wp5 |
| MOD-07 | Component Intelligence | L2 | Component engineering | comp |
| MOD-08 | BOM Engineering | L3 | Component/manufacturing engineering | bom |
| MOD-09 | Electrical Design (Schematic) | L3 | Hardware engineering tools | sch |
| MOD-10 | MCU/DSP & Firmware | L3 | Firmware lead | fw |
| MOD-11 | PCB Constraints & Manufacturing | L3 | Hardware engineering tools | pcb |
| MOD-12 | Simulation Integration | L3 | Simulation lead | sim |
| MOD-13 | Verification & Test | L4 | Test manager | vv |
| MOD-14 | Revision, Evidence & Release | L1 | WP2 | wp2 (revision, lockfile, artifact, evidence, release, trace_link), chg |
| MOD-15 | Workflow, Jobs & Notifications | L0 | Platform architect | wp2.job, wp2.approval_record, platform.outbox_event/inbox |
| MOD-16 | Integration Gateway, Agents & Adapters | L4 | Platform architect | integ |
| MOD-17 | AI Assistance | L5 | Architecture owner | ai |
| MOD-18 | Web UI / BFF | L5 | Frontend lead | none (reads via APIs) |
| MOD-19 | Engineering Reuse Library | L3 | Library owner (OD-LIB-3) | lib (block, block_version, block_maturity, maturity_transition, applicability_result, reuse_recommendation, adoption) |

## T.11 Quality-gate self-review

Reviews 1–7 were run on this revision. The results are recorded as found, including conditional outcomes.

| Review | Criterion | Scope examined | Result | Finding |
|---|---|---|---|---|
| Review 1 | Product completeness | Parts A, O; OI-001…015 | PASS WITH OPEN ISSUES | Product requirements are open (OI-001…015); recorded, owners named, gates assigned. No requirement invented. |
| Review 2 | Engineering correctness | Parts F, G, P; worksheets | PASS | 36/36 worksheet checks pass; 4 source numeric errors corrected (RC-015, RC-016, RC-017, RC-031); FIXTURE data labelled; P.6 numbers generated by change_impact.py. |
| Review 3 | Software architecture | Parts C, M, N, R | PASS WITH OPEN ISSUES | Single ownership per entity, lifecycle, revision, evidence, execution and contract (C.6, T.10). Schema naming aligned across Parts M–S during review. OD-02, OD-06 and OD-R-1 remain open. |
| Review 4 | Schematic, BOM and firmware first-class | Parts H, I, J, S6, S7 | PASS | Each has a module spec, data model, interfaces, tests, workflows (WF-07…10), gates and roadmap phases. |
| Review 5 | Cross-domain consistency | Part P, XG-1…6 | PASS | Six worked change examples propagate across computation, BOM, schematic, firmware, PCB and verification with change classes. |
| Review 6 | Testability | Parts S, T.6; test IDs | PASS WITH OPEN ISSUES | Test IDs per domain; acceptance per phase. Non-critical micro-modules lack 20-field specs (OI-060). |
| Review 7 | Independent implementation readiness | Whole document | CONDITIONAL | An independent team can start S0/S1 from this document and S1 Rev 0.2. Completion of S1 depends on D-1/D-2 and the GA decisions. Later phases need their phase-entry specs (EC-1). |

## T.12 Revision history

| Revision | Date | Author | Change |
|---|---|---|---|
| v2.3 | — | PEEP team | Master design (source) |
| AIB 1.1 | 29-Nov-2026 | Architecture | Integration baseline (source) |
| CP | 29-Nov-2026 | Architecture | Closure pack OD-01/03/05/14 (source) |
| S1 0.2 | 29-Nov-2026 | Architecture | S1 readiness specification (source) |
| 3.0 | 29-Nov-2026 | Chief Architect (draft) | Complete reconstruction; this document |
| 3.1-delta (draft) | 05-Dec-2026 | Claude (task CL-01-02) | Part U (reuse library) and Part V (tenancy, identity, Windows-local-to-cloud deployment) |
| Register corrections (draft) | 06-Dec-2026 | Claude (task CL-04b) | Appendix A rows RC-003, 006, 028, 029, 030, 031, 033, 035, 040, 046 corrected in place; errata RC-063…RC-069 and the DR-002 correction note; WP4A change sheet CS-001 |
