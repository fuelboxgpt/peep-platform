# DCP-001 — Decision Closure Pack for S0/S1 (gates GA, GB, GC; GD plan)

| Field | Value |
|---|---|
| Document ID | PEEP-DCP-001 |
| Revision | 0.2 (answers Codex review r1: CX-CL-03-06-D-001, D-002) |
| Status | **OWNER DECIDED 2026-12-05:** all recommendations approved; GC-07 approved later the same day (§10, before 23:52 IST). The record is `tasks/CL-03-06/DECISIONS.md`; §10 summarises it. The recommendation texts below are kept as they were put to the owner |
| Task | CL-03 (OD-01 reframing), CL-04 part 1 (disagreement-register dispositions and errata), CL-05 (document precedence), CL-06 (gate decision pack) |
| Branch | `task/CL-03-06` |
| Date | 2026-12-05 |
| Sources | S1 Rev 0.2 §5, §6, §9 (gates GA–GF, decisions D-1/D-2), §10 (Q-01…Q-21); AIB Rev 1.1; CP; Rev 3.0 Parts C, D, E, F, M, T and Rev 3.1 delta Parts U/V; EWO `audit/consolidated/PEEP_Technical_Disagreement_Register.md` (D-01…D-22), consolidated assessment, lineage comparison Rev 0.1 |

## 1. Why this pack exists

Every review so far says the same thing (consolidated assessment F-01, F-03):
- PEEP's architecture is coherent, but **no architectural decision has been approved**.
- The first implementation slice (S1) **cannot be completed** until gates GA, GB and GC close.

This pack puts every decision those gates need on one page, each with options, a recommendation and its consequence. The owner can approve the recommendations in one step, change individual items, or defer them.

**Effect of approval:**
- each approved item becomes APPROVED in the registers and ADR files, with date and channel;
- S1 implementation can start against an approved baseline;
- the disagreement items it settles are closed.

**What this pack does not do:**
- It does not decide the product requirements (OI-001…015, register D-18).
- It does not pick the constraint-evaluator engine. That needs the comparison spike in §6.
- It does not claim any EWO gate.

## 2. Document precedence (CL-05; register D-02 context, F-02 of the consolidated assessment)

**Problem.** The sources disagree on which document wins:
- S1 Rev 0.2 states the hierarchy AIB > CP > WP4A > Review.
- Rev 3.0 says it supersedes v2.3, but is silent on the AIB.

Where AIB Rev 1.1 and Rev 3.x differ, no rule says which one governs.

| Option | Rule | Consequence |
|---|---|---|
| A | Rev 3.x supersedes all earlier sources | Simple, but loses the S1-level detail that only S1/AIB/CP contain (DDL, triggers, test oracles) |
| B | AIB governs; Rev 3.x is informative | Discards the Rev 3.x decisions the owner has already accepted (OD-A…OD-E) and the review corrections |
| **C (recommended)** | **Layered precedence:** (1) owner-approved decision records; (2) Rev 3.x master including its delta Parts; (3) S1 Rev 0.2, for S1/S2 execution detail not contradicted by (1) or (2); (4) CP; (5) AIB Rev 1.1; (6) WP4A; (7) Independent Review; (8) v2.3 and earlier, as historical evidence only | A conflict between levels is a recorded discrepancy, never resolved silently. Within S1 scope, S1 Rev 0.2 detail applies unless a higher level says otherwise. Machine contracts in `contracts/` become level (2) once approved, as Rev 3.0 N.1 intends |

**Recommendation: C** (new DR-045).

## 3. Gate GA — needed before the S1 schema and instantiation build

| ID | Decision | Options | Recommendation | Basis | Closes |
|---|---|---|---|---|---|
| GA-01 | Entity registry (OD-14) | (a) `(id, kind)` FK; (b) triple FK `(id, kind, design_revision_id)`; (c) polymorphic references | **(b), with `tenant_id`** on `platform.entity` (Part V.3 rule 5) | CP §5; S1 §6.2; DR-010, DR-039 | OD-14 |
| GA-02 | Mutability classes and triggers | (a) CONTENT/RECORD with TR-1…TR-5; (b) soft-lock flags | **(a), plus TR-6** (tenant consistency, Part V.3) | S1 §6.3; DR-011 | S1 C-04/C-05 |
| GA-03 | Row-level security | (a) per-module roles plus tenant policy; (b) application checks only | **(a)**: `ENABLE` and `FORCE ROW LEVEL SECURITY` on `platform.entity` and on every tenant-owned table, with the tenant policy `tenant_id = NULLIF(current_setting('peep.tenant_id', true), '')::uuid`. **Evidence:** `tasks/CL-03-06/evidence/entity_rls_check.sql` executes this policy, TR-6 and the triple FK on a representative subset (11 tests passed, PostgreSQL 16.15). The earlier CL-01-02 check covered ENABLE-only RLS on `ws.project` and `kb.package_version`; it did not test FORCE or `platform.entity` | S1 §6.3; Part V.3 | — |
| GA-04 | Revision copy algorithm | (a) S1 §6.3 five-step copy; (b) copy-on-read | **(a)** | S1 §6.3 | — |
| GA-05 | Lifecycle (OD-03) | (a) DRAFT → IN_REVIEW → FROZEN, plus REJECTED, freeze classes WORKING/RELEASE, release records separate; (b) one combined state | **(a)** | CP §3; S1 §4.9; DR-017 | OD-03 |
| GA-06 | D-1: evaluator availability in S1 (S1 Q-01) | (A) evaluator v0 (applicability subset) in S1; (B) move instantiation to S2; (C) a second, temporary evaluator | **(A)**. v0 sits behind interface I-6, so the engine chosen later (§6) replaces its internals without changing callers. (C) violates the single-evaluator rule | S1 §9.2; DR-018 | D-02 |
| GA-07 | Document precedence | §2 options A/B/C | **C** | §2 | F-02 |
| GA-08 | Technology baseline for S0/S1 | (a) Python 3.12, FastAPI, Pydantic v2, PostgreSQL ≥ 15 (16 used in tests), Alembic forward-only migrations, pytest; (b) JVM; (c) .NET | **(a)** | DR-030, DR-031; R.2 | — |
| GA-09 | Module decomposition (register D-13) | (a) Rev 3.x 18 modules + MOD-19, with S1's eight *logical* modules mapped onto them (table below); (b) eight modules only | **(a)**. The eight are a view of the S1 subset, not a competing decomposition | DR-002; S1 §4.10 | D-13 |

**S1 logical modules → Rev 3.x modules (GA-09).**

| S1 logical module (S1 §4.10) | Owner | Rev 3.x module / micro-module |
|---|---|---|
| Revision and lockfile | WP2 | MOD-14 (MM-14.01, MM-14.03) |
| Package registry | WP2 | MOD-04 (MM-04.01, MM-04.02) |
| Entity registry | WP2 | MOD-14 (MM-14.02) |
| Topology | WP4A | MOD-05 DS (MM-05.01, MM-05.02, MM-05.04) and MOD-04 (MM-04.04) |
| Parameters and contexts | WP3 | MOD-05 PC (MM-05.05, MM-05.06) and MOD-04 (MM-04.05) |
| Evaluator and constraints | WP5 | MOD-06 (MM-06.05, MM-06.06) |
| Methods and execution | WP5 | MOD-06 (MM-06.01–06.04) |
| Evidence and artefacts | WP2 | MOD-14 (MM-14.07) |

## 4. Gate GB — needed before S1 parameter work

| ID | Decision | Options | Recommendation | Reasoning | Closes |
|---|---|---|---|---|---|
| GB-01 | OD-02 unit and quantity library | (a) Pint at the boundaries, SI floats inside kernels; (b) own library; (c) unyt | **(a)**, confirmed by a one-day performance check in S1 week 1 (batch of 1,000 values ≤ 500 ms, MM-05.05 target) | Mature and dimension-checked; kernels stay NumPy-fast | OD-02 |
| GB-02 | OD-04 value-level `revision_state` | (a) none: state lives only on the design revision; (b) per-value states | **(a)** | Per-value states duplicate the revision lifecycle and create contradictions | OD-04 |
| GB-03 | S1 Q-03 DESIGN_WIDE representation | (a) `context_id IS NULL` (WP4A §16.3); (b) an explicit context row of kind DESIGN_WIDE (AIB §9.2) | **(b)** | Uniqueness on (revision, bindable, definition, context) works without NULL special cases; every value references a typed context; queries are uniform | Q-03 |
| GB-04 | S1 Q-04 `reverse_path_impl` | (a) WP3 configuration option; (b) WP4A position property; (c) set by component assignment | **(a)**: a configuration option (`config.reverse_path_impl`), owned by WP3 and read by WP4A applicability at instantiation. A later component assignment must agree, checked by a constraint (CO_PACKED_DIODE requires a part with an integrated diode) | Applicability is needed before components are chosen; making it a component property would create a cycle | Q-04 |

## 5. Gate GC — needed before S1 exit

| ID | Decision | Options | Recommendation | Reasoning | Closes |
|---|---|---|---|---|---|
| GC-01 | D-2: lockfile section C in S1 (Q-02) | (a) section C contains exactly the method bindings that the analysis plan requires; an empty section is valid when the plan is empty; (b) defer section C | **(a)**, as recommended by S1 Rev 0.2 | WORKING freeze in S1 works; RELEASE freezes later still require a complete plan | D-03 (register) |
| GC-02 | Q-05: root `sys` object type and its ports | (a) a SYSTEM-scope package `sys.product_root` owned by WP4A, with ports declared per product-family template (AC_IN, AC_OUT, optional DC_BAT); (b) every product defines its own root | **(a)** | One root type for all products; the rated product power binds to `sys:AC_OUT` as S1 §4.5 expects | Q-05, OI-031 |
| GC-03 | Q-06: net identity after binding (register D-01) | (a) inter-stage net at the lowest common ancestor (`sys#…`), stage-level net paths kept as aliases, net-bound parameters moved to the unified net in the same transaction (rejected with DUPLICATE_QUANTITY_BINDING if two values collide); (b) keep stage-local names | **(a)** = DR-019 | One canonical identity for hashing and copying; old paths still resolve | Q-06, OI-033, D-01 |
| GC-04 | Q-07: owner of GATE_HI[p]/GATE_LO[p] ports | (a) the stage, with member terminals on descendant leg objects via `member_slot_path`; (b) each leg | **(a)**, as in the Rev 3.0 F.11 tree | Matches the 2L counts (8 ports on the stage) | Q-07, OI-032 |
| GC-05 | Q-08: TH_CASE terminals | (a) required terminal, declared NOT_CONNECTED in S1; thermal ports and nets arrive with the thermal network in S3; (b) thermal nets in S1 | **(a)** | Keeps the F.11 counts (6 unconnected = TH_CASE) and avoids modelling thermal networks before G-08 exists | Q-08, OI-034 |
| GC-06 | Q-09: who may submit and freeze a WORKING revision | (a) the author alone (recorded); (b) a second person | **(a) for WORKING; RELEASE always needs an approver who is not the author.** In single-user mode, RELEASE uses the SELF_APPROVED rule of Part V.4 and never satisfies independent-review gates | WORKING freezes are citable snapshots, not approvals | Q-09 |
| GC-07 | Q-10: structure oracle of `dcl.2w` | (a) the oracle below; (b) another structure supplied by WP4A | **(a)** (PROPOSED fixture, WP4A owner to confirm) | No source defines `dcl.2w` (S1 F-S1-D note) | Q-10 |
| GC-08 | Q-11: unbound required port | (a) a freeze finding: reported for WORKING, blocking for RELEASE; (b) always blocking; (c) never a finding | **(a)** | The same pattern as CV-02 for unconnected terminals | Q-11 |
| GC-09 | Q-21: definition of the analysis plan | (a) the set of outputs required by the constraint instances allocated in the revision (requirement allocations → constraint instances → required outputs), planned by MM-06.02 with a plan hash (D.7, D.11); (b) all methods applicable to the structure | **(a)** | Keeps lockfile C minimal and reproducible | Q-21 |

**Proposed `dcl.2w` structure oracle (GC-07).**

| Item | Count | Content |
|---|---|---|
| Objects | 2 | `dcl.2w.stage` (composite root); `pos.cap_bank` (one capacitor-bank element; parallel count is a parameter, not separate objects, consistent with OD-08) |
| Terminals | 4 | `pos.cap_bank`: A, K; stage boundary: P, N |
| Nets | 2 | `#P` = {stage.P, cap_bank.A}; `#N` = {stage.N, cap_bank.K} |
| Memberships | 4 | — |
| Ports | 1 | `DC_OUT` (DC_BUS_2W), members P, N |

## 6. Gate GD — OD-01 reframed (CL-03; register D-12, D-10)

**Correction.** Rev 3.0 framed OD-01 as "neutral JSON AST vs Python subset vs SQL", and titled DR-016 "Neutral JSON AST constraint language". The Closure Pack framed it differently: a custom PEEP DSL (option A) against a constrained existing engine such as CEL (option B), with the neutral JSON AST as the authoring form in either case. Both reviewers found that Rev 3.0 conflated authoring form with engine. **This pack proposes** splitting OD-01 into three decisions (the owner approved OD-01a and OD-01c on 2026-12-05; OD-01b stays open until gate GD):

| ID | Decision | Options | Recommendation | Gate |
|---|---|---|---|---|
| OD-01a | Interchange (stored) form of constraints, applicability and derivations | Neutral JSON AST; engine-native text | **Neutral JSON AST, approve now.** Both CP options use it, so it does not pre-empt the engine choice | GA |
| OD-01b | Runtime evaluation engine | (A) custom PEEP evaluator over the AST; (B) constrained existing engine (CEL) with PEEP extensions, AST compiled to it | **Decide after the comparison in OD-01c.** Until then evaluator v0 (GA-06) implements the AST directly behind I-6 | GD |
| OD-01c | Comparison test plan | The S1 §4.8 semantics (K3 truth tables, quantifiers, result mapping, vector amendments) as the test corpus, run against both engine candidates; criteria: K3 conformance, unit and dimension handling, error channel, determinism, performance, sandboxing, maintenance | **Approve the plan now**; the result goes to an ADR selecting the engine | GD |

**Accountability (register D-10).** The architecture owner is accountable for OD-01, WP5 delivers, and the gate is GD. This replaces the conflicting owner and gate statements in CP §2.9/§7, AIB §19 and Rev 3.0 T.2.

DR-016 is retitled "Neutral JSON AST as interchange form (engine open)" (reconciliation row RC-056).

## 7. Disagreement register D-01…D-22: proposed dispositions (CL-04 part 1)

| ID | Topic | Proposed disposition | Closed by | State after approval |
|---|---|---|---|---|
| D-01 | Net identity after binding | Option (a), DR-019 | GC-03 | Closed |
| D-02 | WORKING freeze vs evaluator timing | Evaluator v0 in S1 | GA-06 | Closed |
| D-03 | Lockfile completeness in S1 | D-2 option (a) | GC-01 | Closed |
| D-04 | OP-008 "full load" vs "rated load" | Product-owner question S1 Q-14; gate GF (battery increment) | — | Deferred to GF (owner: product owner) |
| D-05 | Legacy key register (text selectors vs registry IDs) | Registry IDs canonical; text selectors only as legacy aliases (CP §6) | Approve with GF | Deferred to GF (register schema only, S5) |
| D-06 | Backup time vs battery autonomy | Keep two quantities (`system.backup_duration`, `battery.autonomy`), as CP §4.5 states; AIB row A-18 superseded | Approve now | Closed (the AIB text erratum is recorded, not edited) |
| D-07 | Stale WP4A rules vs AIB | WP4A change sheet listing each superseded rule, with a regression test per rule | Task CL-04b | Closed except W-16 (display names in paths; closes with the fixed-values task) and proposals P-01/P-02 (owner, 2026-12-07, `tasks/CL-04b/DECISIONS.md`; merged PR #20) |
| D-08 | Switching-transition sample (P→N) vs rule | Express the sample as P → Z → N, with the dead-time step mapped to state Z; add a package-validation regression test in S1 | Approve now; test in S1 | Closed when the S1 test exists |
| D-09 | Display alias in a path (`leg[U]`) | Paths use canonical indices only; display labels are a separate attribute and never appear in paths (AIB-D04) | Approve now | Closed |
| D-10 | OD-01 owner and gate | Architecture owner accountable, WP5 delivers, gate GD | §6 | Closed |
| D-11 | "Existing approved" labels in AIB | Reclassified as CONSENSUS (unsigned) until signed. Items the owner approves in this pack become APPROVED with date | Approve now | Closed |
| D-12 | Constraint-language framing | OD-01a/b/c split | §6 | Closed (engine choice open at GD) |
| D-13 | 8 vs 18 modules | Mapping table, GA-09 | GA-09 | Closed |
| D-14 | First-release scope | First release = S1–S5 plus the reuse-library prototype (OD-A); S6–S9 domains stay roadmap placeholders with entry gates | Approve now | Closed |
| D-15 | Effort-estimate attribution | The lineage audit located the 15–20 person-year figure in REV p. 47 (agreed finding AG-08); the citation stands | Lineage comparison Rev 0.1 | Closed |
| D-16 | v2.3 → Rev 3.0 lineage | Lineage comparison Rev 0.1 done; the Appendix A corrections (RC-003, 006, 029, 030, 033, 035, 046) and the S.1 mapping corrections remain | Task CL-04b | Partly closed: corrections and S.1 mapping done in CL-04b (PR #20); closes when the lost-capabilities follow-up is decided (owner, 2026-12-07, `tasks/CL-04b/DECISIONS.md`) |
| D-17 | Machine-readable contracts absent | Three draft domain schemas exist (CL-01); S0/S1 contracts in task CL-07 | CL-07 | Open (scheduled) |
| D-18 | Reference-product requirements | Owner to supply or defer with impact | — | Open (owner) |
| D-19 | Model calibration data | Owner to identify a product with measured data (OD-13) | — | Open (owner) |
| D-20 | Requirement-level traceability | Task CL-09 | CL-09 | Open (scheduled) |
| D-21 | External dependencies and resources | Dependency register in CL-09 | CL-09 | Open (scheduled) |
| D-22 | Reuse library | Rev 3.1 Part U | CL-01 (merged) | Closed |

## 8. Errata recorded (not edited in Rev 3.0 text)

| ID | Location | Erratum | Correction |
|---|---|---|---|
| RC-055 | Rev 3.0 Q.7 ES-1; S.4 MM-06.05 | Three-valued logic cited as D.6 | D.5 (D.7 for constraint evaluation) |
| RC-056 | Rev 3.0 T.1 DR-016; T.2 OD-01 | OD-01 framed as AST vs Python vs SQL | OD-01a/b/c (§6) |
| RC-057 | Rev 3.0 T.3 OI-031…OI-034 | Gate stated as GB | S1 Rev 0.2 assigns Q-05…Q-08 to **GC** |

## 9. How to decide

Any of these replies works:
- "Approve all recommendations in DCP-001".
- "Approve all except GB-03 and GC-07" (those items stay open).
- Item-by-item changes ("GA-08: use .NET instead").

The author transcribes the reply into `tasks/CL-03-06/DECISIONS.md`. Approved items become **APPROVED** in `register_data.py` and in the ADR files, with date and channel. S1 implementation (task CL-11) starts after GA and GB are approved; GC must close before S1 can exit.

## 10. Owner decision record (2026-12-05)

| Item | Decision | Status now |
|---|---|---|
| §2 / GA-07 precedence | Approved (option C) | DR-045 APPROVED |
| GA-01 … GA-06, GA-08, GA-09 | Approved as recommended | DR-010, DR-011, DR-017, DR-018, DR-030, DR-031, DR-002 APPROVED; OD-14, OD-03 APPROVED |
| GB-01 … GB-04 | Approved as recommended | OD-02, OD-04 APPROVED; GB-01 performance check still to run in S1 week 1 |
| GC-01 … GC-06, GC-08, GC-09 | Approved as recommended | DR-019 APPROVED; OI-031…OI-034 CLOSED |
| **GC-07** `dcl.2w` oracle | Not approved at 02:51; **approved before 23:52 IST** (option a), with the port named DC_2W as in S1 §4.1 (owner decision N-56) | APPROVED. S1 Q-10 closed; gate GC complete. The structure stays labelled FIXTURE in tests until the WP4A owner supplies a sourced one |
| OD-01a, OD-01c | Approved | DR-046 APPROVED; DR-016 APPROVED (interchange form only) |
| OD-01b engine | Not decided by design | Open, gate GD |
| §7 dispositions | Approved as proposed | Items marked "Closed" in §7 are closed; the others keep the state shown |

Channel: owner message in the Claude session, 2026-12-05 02:51 IST, "approve all except GC-07". GC-07: owner question card in the Claude session, 2026-12-05, answered before 23:52 IST (git time of commit `fede301`, which records it; wording confirmed by the owner on 2026-12-06), "Approve the proposal".
