# Appendix A — Source reconciliation register

Every material statement taken from, changed in, or rejected from the six sources is listed here. A PROPOSED item is not approved. A CONFLICT item is still open: it is resolved only by the owner named in T.2.

| ID | Source / revision | Section | Subject | Existing statement | Status | Treatment | Reason | Consequence |
|---|---|---|---|---|---|---|---|---|
| RC-001 | v2.3 | §4, §12.4 | Unit of engineering knowledge | Scalar formula registry (M-010) as the knowledge unit | SUPERSEDED | replaced | REV §7: real methods are vectorised, waveform-based and coupled; scalar formulas cannot express loss↔Tj iteration | Method/Model Package (Part D, DR-007); scalar formulas survive as the simplest method form |
| RC-002 | v2.3 | §13.4.2 | Parameter identity | Global keys PE.INV.V_LL_RMS / PARDEF:{domain}:{name} | SUPERSEDED | replaced | Breaks with two inverters, NPC stages or parallel modules (REV §6) | Object-bound key (revision, bindable, definition@ver, context) (Part E, AIB §8); legacy keys kept as import aliases (OD-05) |
| RC-003 | v2.3 | §12.4 | Module decomposition | 48 micro-modules M-001…M-048 as deployable units | SUPERSEDED | refined | Too fine for team size; REV §13.5 recommends ~8 modules | 18 modules MOD-01…18 with micro-modules inside (DR-002); M-xxx mapped in C.13 |
| RC-004 | REV | §13.5, §14 | Module count | About eight modules | PROPOSED | refined | Eight engineering-core modules lack product-development domains (schematic, BOM, firmware, PCB, V&V) the assignment makes first-class | Eight retained as core; six product-development and four platform modules added (DR-002) |
| RC-005 | v2.3 | ADR-002, ADR-006 | Database technology | PostgreSQL + object store; graph DB considered | PROPOSED | retained | REV §8: no measured need for a graph store | PostgreSQL ≥ 15 single store (DR-031); EKG becomes the relational EKB (DR-006) |
| RC-006 | v2.3 | §5 | Engineering Knowledge Graph | Graph-native EKG | SUPERSEDED | replaced | Graph DB adds operational cost without a proven query need | Name EKG kept as alias of the relational EKB (B.2) |
| RC-007 | AIB Rev 1.1 | §7 | Revision model | Snapshot design revisions (A), versioned packages (B), lockfile | PROPOSED | retained | Consistent with REV §8.2 | DR-008; lockfile sections A–E (DR-009) |
| RC-008 | AIB Rev 1.1 | §19 OD-06 | Lockfile section E (runtime) | Open | TBD | deferred | Not needed until replay across runtime upgrades | Planned in S5; reproducibility claims before S5 limited to same runtime |
| RC-009 | CP | §5 | Entity registry (OD-14) | Registry with (id, kind) FK | PROPOSED | refined | S1 §6 adds design_revision_id to prevent cross-revision references | Triple FK (DR-010) |
| RC-010 | S1 Rev 0.2 | §6.3 | Mutability classes | CONTENT vs RECORD | PROPOSED | retained | Distinguishes frozen content from append-only records | DR-011; mutability matrix M.6 |
| RC-011 | CP | §2.6 | Constraint language (OD-01) | Neutral JSON AST, one evaluator | PROPOSED | retained | Prevents a second evaluator (AP-08) | DR-016; MM-06.05 |
| RC-012 | CP | §3 | Lifecycle mapping (OD-03) | DRAFT/IN_REVIEW/FROZEN + release records | PROPOSED | retained | Separates engineering freeze from release | DR-017; D22 |
| RC-013 | CP | §4 | Legacy WP3 keys (OD-05) | Mapping register with grammar validation | PROPOSED | retained | Migration path for v2.3 data | Knowledge-level legacy_key_map (E.13) |
| RC-014 | AIB Rev 1.1 | §21 | Increment plan | S0–S5 | PROPOSED | refined | No schedule for schematic/BOM/firmware/PCB/V&V | S6–S9 added (Part S) |
| RC-015 | v2.3 | §1.4 | Output current at PF 0.85 | 163.0 A | REJECTED | replaced | Arithmetic error: 100 kW/(√3·415·0.85) = 163.67 A | Golden vector TV-G01 uses 163.67 A |
| RC-016 | v2.3 | TV-DC-002 | Six-pulse average DC | 1.35 × 415 = 560.25 V | REJECTED | replaced | Exact coefficient 3√2/π = 1.35047 → 560.45 V | Golden vector TV-G02-001 = 560.45 V |
| RC-017 | v2.3 | §1.4 | SPWM DC-link minimum | ≈ 679 V | REJECTED | refined | Exact 2√2·415/√3 = 677.69 V; and filter drop must be added (P.6.6) | TV-G04-001 = 677.69 V; TC-05 requires a headroom term (AS-12) |
| RC-018 | REV | §11.2 | Rectifier adequacy | Six-pulse diode bridge cannot supply SVPWM minimum at −10 % input | ACCEPTED | retained | Verified: 504.41 V < 586.89 V | Architecture finding in WF-03; drives OI-007 and AFE/boost decision |
| RC-019 | REV | §10.4 | Output sizing basis | 125 kVA → 173.9 A sizes the output, not 139 A | ACCEPTED | retained | Verified: 173.90 A | OI-002 kept open; device sizing uses envelope, not a single point |
| RC-020 | REV | §10 | Product identity | Functionally an online double-conversion UPS (IEC 62040-3 VFI) | CONFLICT | deferred | v2.3 describes an inverter-charger; standards set differs | OI-001 open; owner product owner; gate G-REQ |
| RC-021 | WP4A | §3–§16 | Topology meta-model | Object types, slots, terminals, ports, nets, switching states | PROPOSED | retained | Sound and S1-tested | Part F in full |
| RC-022 | WP4A | D4A-10 | Constraint expressions inside WP4A | Own expression syntax | SUPERSEDED | replaced | AIB reopened it as OD-01: one evaluator | WP4A constraints expressed in the neutral AST |
| RC-023 | AIB Rev 1.1 | §5.3 (A-46) | Path sigils | / for containment, : port, . terminal, # net | PROPOSED | retained | Unambiguous grammar | F.3; MM-05.04 |
| RC-024 | AIB Rev 1.1 vs §17.2 | §8.5, §17.2, N-05 | Net identity after binding | sys/dclink[1]#P vs sys#DC1_P | CONFLICT | refined | Two incompatible spellings in one baseline (S1 Q-06) | DR-019 PROPOSED: inter-stage net at lowest common ancestor + aliases; OI-033 open |
| RC-025 | S1 Rev 0.2 | §9.2 (D-1) | Applicability evaluation in S1 | Instantiation needs the evaluator, scheduled for S2 | CONFLICT | refined | Either a second evaluator or schedule change | DR-018 adopts option A (evaluator v0 in S1) as PROPOSED; open until D-1 approved |
| RC-026 | S1 Rev 0.2 | §9.3 (D-2) | Lockfile section C in S1 | What counts as a required binding | TBD | deferred | S1 has no method packages | D-2 open; this master recommends option (a) as in S1 Rev 0.2; gate GA |
| RC-027 | S1 Rev 0.2 | §4.6 | Hash scopes | Structure and content hashes | PROPOSED | retained | Needed for staleness and replay | DR-020; P.2 fingerprints |
| RC-028 | WP4A | AP (k_mod) | TC-05 modulation coefficients | 0.612 (SPWM), 0.707 (SVPWM) | REJECTED | replaced | Rounded constants hide error; exact √3/(2√2) and 1/√2 | RC-031 correction applied in F.10 |
| RC-029 | v2.3 | §15.6 | Automatic schematic generation | Generate power-stage schematics | CONFLICT | replaced | REV §13.4: generated designs cannot be claimed correct | Scaffolds only (DR-021) |
| RC-030 | v2.3 | §15 | PCB safety distances | Tabulated creepage/clearance values | REJECTED | replaced | Values depend on standard edition, voltage, pollution degree, material group, altitude, OVC | Inputs, not values (K.4, DR-028) |
| RC-031 | WP4A | TC-05 | k_mod exactness | see RC-028 | PROPOSED | replaced | Exact form | F.10 table |
| RC-032 | v2.3 | §9 | Firmware signing | Signing inside the platform | REJECTED | replaced | Keys must stay in the organisation's HSM | Signing outside PEEP (DR-027, Q.6) |
| RC-033 | v2.3 | §11 | AI role | AI-assisted design generation | SUPERSEDED | refined | REV §11: AI must not hold approval authority | Proposal-only identity (DR-032, Q.8) |
| RC-034 | v2.3 | §13.5 | Job lifecycle | QUEUED…COMPLETED with retries | PROPOSED | retained | Sound | N.6 with lease and retry policy |
| RC-035 | v2.3 | §13.4 | REST conventions | OpenAPI everywhere | PROPOSED | refined | Assignment: OpenAPI only at the external boundary | Internal ports are typed protocols (N.4) |
| RC-036 | v2.3 | §13.10 | NFR targets | p95 500 ms, 99.5 %, RPO/RTO | PROPOSED | retained | Reasonable for MVP; unmeasured | NFR-004…007; benchmarks B-01…05 in S5 |
| RC-037 | AIB Rev 1.1 | §9.4 (AIB-D13) | Operating points | WP3 OP-001…010 as global points | PROPOSED | refined | Points belong to an envelope | Named points of ENV-INV-001 (E.6) |
| RC-038 | REV | §9.2 | Licensing | Licence availability is a runtime outcome | ACCEPTED | retained | Cannot be predicted | BLOCKED_TOOL_UNAVAILABLE status (N.7) |
| RC-039 | REV | §9.3 | Manual tool results | Governed manual import | ACCEPTED | retained | Many licensed tools cannot be automated | N.10 package format |
| RC-040 | v2.3 | §16 | Phases A–F | Six phases | SUPERSEDED | refined | Mapped onto S0–S9 | S.1 mapping table |
| RC-041 | REV | §14 | Effort estimate | 15–20 person-years | ACCEPTED | retained | Planning realism | Risk RK-01 |
| RC-042 | AIB Rev 1.1 | §19 | Open decisions OD-01…OD-14 | Fourteen open | PROPOSED | refined | OD-01/03/05/14 proposed in CP; others still open | T.2 open decision register carries all 14 with status |
| RC-043 | v2.3 | §12.11 | Error codes | Per-module code lists | PROPOSED | refined | Duplicate and inconsistent codes across sections | Single catalogue N.7 |
| RC-044 | WP4A | OQ-02…05 | Magnetics, commutation loops, parallel devices, project-local variants | Open questions | TBD | deferred | Not needed for 2L/NPC walking skeleton | OD-07…OD-10 open |
| RC-045 | v2.3 | §9.14 | Evidence services | Evidence in WP5 and WP10/WP11 (REV: duplicate) | SUPERSEDED | replaced | One evidence registry | MM-14.07 single evidence registry |
| RC-046 | v2.3 | §10 | BOM | BOM as an export | SUPERSEDED | replaced | BOM must be first-class with kinds, effectivity, alternates | Part H BOM model |
| RC-047 | v2.3 | §9.6 | Firmware requirements | Firmware-specific attribute set | PROPOSED | retained | Sound | Requirement object + firmware extension (J.2) |
| RC-048 | Disagreement register Rev 0.1 | D-22 | Intelligent engineering reuse library | Owner requirement not reconciled with packages, topology knowledge, methods, evidence | ACCEPTED | refined | OWN §5 makes reuse a core differentiator; Rev 3.0 had substrate only | Rev 3.1 Part U, MOD-19, DR-034…DR-038 (direction ACCEPTED OD-A/OD-C; design PROPOSED) |
| RC-049 | Lineage comparison Rev 0.1 / Codex lineage review | G-C1, AG-05, F-01 (CRITICAL), F-02 | No architected block reuse capability; scopes and trust unspecified | Rev 3.0 packages, applicability and AI governance are a foundation, not the capability | ACCEPTED | refined | Confirmed by both reviewers | Part U U.2–U.8; block = package composition + manifest; maturity ladder; scopes |
| RC-050 | Lineage comparison Rev 0.1 | G-C2, V-04 | No tenancy model in Rev 3.0 | v2.3 OD-003, OD13-02 and tenant_id dropped | ACCEPTED | replaced | OWN §2.2 multi-user/multi-project is mandatory direction | Part V V.2–V.3; DR-039 (option 3 ACCEPTED, OD-B) |
| RC-051 | Lineage comparison Rev 0.1 | G-M3, V-08, X-02 | No Windows-local-first deployment path | Rev 3.0 R.1 offered on-prem K8s, cloud K8s or VM compose only | ACCEPTED | refined | OWN §2.1 local Windows PC first | Part V V.5–V.8; DR-040 (direction ACCEPTED OD-E, unverified until PT-01…09) |
| RC-052 | v2.3 | §12.22 OD-003 | Platform tenancy, deployment, data residency | Open decision in v2.3 | SUPERSEDED | refined | Split into three decisions | DR-039 tenancy, DR-040 deployment, DR-044 residency (option 1 ACCEPTED, OD-RES-1) |
| RC-053 | v2.3 | §13.14 OD13-02 | Tenant model | Single organisation vs multi-tenant SaaS (open) | SUPERSEDED | replaced | Decided by owner direction OD-B | DR-039 option 3 |
| RC-054 | v2.3 | §12.3, §13.3, §13.16 | tenant_id in contract envelope and project table; tenant scope proof | tenant_id on envelope and project | ACCEPTED | refined | Extended to every table with RLS | Part V V.3; N.5/N.9 envelopes gain tenant_id; tests T-TEN-01…10 |
| RC-055 | Rev 3.0 | Q.7 ES-1; S.4 MM-06.05 | Section citation for three-valued logic | Cites D.6 | REJECTED | deferred | D.6 is numerical solvers; K3 is D.5 (constraint evaluation D.7). Found while preparing packet CL-01-02 rev 0.2 | Erratum logged for task CL-04; not corrected in Rev 3.0 text by this task |
| RC-056 | Rev 3.0 | T.1 DR-016; T.2 OD-01 | OD-01 framing | AST vs Python subset vs SQL | REJECTED | refined | CP frames OD-01 as custom DSL vs constrained engine (CEL), JSON AST in both; Rev 3.0 conflated form and engine (register D-12) | Split into OD-01a/b/c (DCP-001 §6, DR-046 PROPOSED) |
| RC-057 | Rev 3.0 | T.3 OI-031…OI-034 | Gate of S1 Q-05…Q-08 | GB | REJECTED | refined | S1 Rev 0.2 §9.1 assigns Q-05…Q-08 to GC | Register corrected to GC (task CL-03-06) |
