# Task packet — CL-01 and CL-02 (consolidated)

| Field | Value |
|---|---|
| Task IDs | CL-01 Intelligent engineering reuse library; CL-02 Tenancy model and Windows-local-first deployment path |
| Packet revision | 0.2 |
| Packet status | **PROPOSED** (rev 0.2 answers review `REVIEW_PACKET_codex_r1.md`; awaiting owner approval) |
| Author | Claude |
| Reviewer | ChatGPT / Codex |
| Owner | Parvez |
| Branch | `task/CL-01-02` in `fuelboxgpt/peep-platform` |
| Trial basis | Owner decision PROC-1 / OD-EWO-LITE-01 (`DECISIONS.md`), bounded to this task |
| Target architecture revision | Rev 3.1 (delta on Rev 3.0; Rev 3.0 text is not silently rewritten) |

## 0. Review contract for this task (resolves CX-CL0102-P-001)

| Item | Rule |
|---|---|
| Review outcome vocabulary | EWO design §8.3 / `CODEX_INSTRUCTIONS.md`: ACCEPT, ACCEPT_WITH_OBSERVATIONS, REWORK_REQUIRED, HUMAN_DECISION_REQUIRED, INCONCLUSIVE. ACCEPT or ACCEPT_WITH_OBSERVATIONS with an open CRITICAL or MAJOR finding counts as REWORK_REQUIRED. |
| Severity | CRITICAL, MAJOR, MINOR, OBSERVATION |
| Coverage status per acceptance criterion | MET, PARTIAL, NOT_MET, NOT_VERIFIABLE |
| Finding IDs | Packet review: `CX-CL0102-P-nnn`. Deliverable review: `CX-CL0102-D-nnn`. Author self-findings: `CL-CL0102-nnn`. A re-raised finding keeps its ID with closure NEW, STILL_OPEN or VERIFIED_CLOSED. |
| Files | Packet review `tasks/CL-01-02/REVIEW_PACKET_codex_r<n>.md`; author response to it `RESPONSE_PACKET_r<n>.md`; result report `RESULT_r<n>.md`; deliverable review `REVIEW_codex_r<n>.md`; author response `RESPONSE_r<n>.md`; owner decisions `DECISIONS.md` |
| Templates | `tasks/templates/RESULT_TEMPLATE.md`, `tasks/templates/REVIEW_TEMPLATE.md` (both aligned with this table) |
| Who writes where | The reviewer writes only `REVIEW_*` files. The author never edits a `REVIEW_*` file. Only the owner edits decision and date columns in `DECISIONS.md` (the author may transcribe an owner decision given in chat, citing date and channel). |

## 1. Why these two tasks together

Library scopes (personal, organisation, public) in CL-01 depend on the tenancy and identity model in CL-02, and both touch the same keys, row-level security, package scope and lockfile. One branch and one review round avoids designing the library twice.

## 2. Objectives

**CL-01.** Architect the intelligent, evidence-aware engineering reuse library required by PEEP-REQ-OWNER-001 §5 as a first-class part of PEEP, built on Rev 3.0's knowledge packages, applicability evaluation, lockfile and evidence model, not as a parallel registry. Closes or dispositions: disagreement item D-22; lineage gap G-C1; lineage agreed finding AG-05; Codex lineage finding F-01 (CRITICAL).

**CL-02.** Define the tenancy model and the deployment path from a single-user Windows PC to a cloud-hosted multi-user service (PEEP-REQ-OWNER-001 §2.1–2.3). Closes or dispositions: lineage gaps G-C2 and G-M3; lineage verifications V-04 and V-08; v2.3 items OD-003, OD13-02 and `tenant_id`.

## 3. Inputs (resolves CX-CL0102-P-002, P-003)

All `peep-platform` inputs at commit `edb905e` (`main`). All EWO inputs in `fuelboxgpt/engineering-workflow-orchestrator` at commit `32895a0`.

| Ref | Source | Exact path and sections |
|---|---|---|
| IN-01 | Owner requirements PEEP-REQ-OWNER-001 Rev 0.1 | EWO `projects/PEEP/requirements/PEEP_Product_Vision_and_Owner_Requirements.md` §2.1–2.3, §4.1–4.3, §5, §5.1–5.3, §6, §8 |
| IN-02 | Lineage comparison Rev 0.1 | EWO `audit/consolidated/PEEP_Historical_Lineage_Comparison_Rev0.1.md` §1.4, §2 AG-05/AG-06, §3 C-04/C-06/C-09, X-02, §6 V-01/V-04/V-08, §9 G-C1/G-C2/G-M3, §10 OD-A/OD-B/OD-C/OD-E |
| IN-03 | Codex lineage review | EWO `audit/reports/PEEP_Historical_Lineage_Codex_Review.md` F-01 (and F-02 library scopes/trust) |
| IN-04 | Consolidated assessment Rev 0.1 | EWO `audit/consolidated/PEEP_Consolidated_Architecture_Assessment.md` §6 |
| IN-05 | Disagreement register Rev 0.1 | EWO `audit/consolidated/PEEP_Technical_Disagreement_Register.md` D-12, D-21, D-22 |
| IN-06 | Rev 3.0 master source | `docs/architecture/src/`: B_concepts.md (B.2–B.4 EKB/EDM), C_architecture.md (C.5–C.7 module and ownership registers), D_methods_framework.md (**D.3** package manifest, **D.5** applicability, validity and three-valued logic, **D.7** constraint evaluation, D.9 versioning and reuse, D.11 resolution), E_parameters.md (contexts, envelopes), H_components_bom.md (H.3–H.5 component lifecycle and selection), M_data.md (M.4 schemas, M.5 registry DDL, M.6 mutability), N_contracts.md (N.4 interfaces, N.5 events), Q_security_ai.md (Q.5, Q.8), R_deployment.md (R.1–R.2, R.6), T_governance.md |
| IN-07 | Rev 3.0 registers | `docs/architecture/registers/register_data.py` |
| IN-08 | FIXTURE data for examples | `worksheets/run_worksheets.py` lines 110–135 (G-07 IGBT and diode `SwitchModel`, G-08 `ThermalPath`), `worksheets/change_impact.py` lines 9–19 (IGBT-A, IGBT-B, diode, thermal path, CORE-A/B/C, `TJ_DESIGN_LIMIT` 150 °C), `worksheets/peep_methods.py` (G-01…G-15 functions). Reference results: Rev 3.0 Appendix B and Part P.6. |
| IN-09 | Existing machine contracts | `contracts/` at `edb905e` contains **no contract files** (placeholders only). Rev 3.0 N.1 names `contracts/` as implementation authority; producing S0/S1 contracts is task CL-07. This task adds only the three draft domain schemas listed in §4. |
| IN-10 | v2.3 tenancy material | EWO `projects/PEEP/source/historical/v2x/PEEP_Complete_Architecture_and_Implementation_Design_Master_v2.3.pdf` §12.3 (contract envelope `tenant_id`), §12.22 (OD-003), §13.3 (`project.tenant_id`), §13.14 (OD13-02), §13.16 (tenant scope) |

**Known erratum found while preparing rev 0.2 (not fixed here; logged for CL-04):** Rev 3.0 Q.7 ES-1 and S.4 MM-06.05 cite "D.6" for three-valued logic; the correct section is D.5 (and D.7 for constraint evaluation). This packet cites D.5.

## 4. Scope (resolves CX-CL0102-P-005)

**Allowed to create or change (branch `task/CL-01-02` only):**

| Path | Purpose |
|---|---|
| `docs/architecture/src/U_reuse_library.md` | New Part U |
| `docs/architecture/src/V_tenancy_deployment.md` | New Part V |
| `docs/architecture/src/00_front.md` | Revision history entry and reading guide only |
| `docs/architecture/src/T_governance.md`, `Y_appendix_A.md` | **Generated** by `build_registers.py`; never hand-edited |
| `docs/architecture/src/Z_appendices.md` | Diagram-index rows for new diagrams only |
| `docs/architecture/registers/register_data.py` | Append ADRs, open decisions, risks, reconciliation rows; existing rows unchanged |
| `docs/architecture/registers/csv/*.csv`, `docs/architecture/PEEP_Registers.xlsx` | **Generated** register outputs |
| `docs/architecture/build/*.sh`, `*.py` | Only if the build needs a path fix for this repository layout; any change is listed in the result report |
| `docs/adr/DR-034.md` … | One file per new decision |
| `contracts/schemas/domain/block_manifest.schema.json`, `applicability_result.schema.json`, `reuse_recommendation.schema.json` | DRAFT schemas |
| `worksheets/reuse_applicability.py`, `worksheets/fixtures/reuse_blocks.json` | Executable example and its FIXTURE block/context data |
| `tests/golden/test_reuse_applicability.py` | Tests for U-AC-08 |
| `docs/architecture/diagrams/D30*…`, `docs/architecture/img/D30*…` | New diagram sources and renders |
| `tasks/CL-01-02/` (including `evidence/`) | Reports and verification evidence |

Build outputs (`docs/architecture/build/*.docx`, `*.pdf`, thumbnails) are **not committed** (they are git-ignored, about 10 MB per build). The owner receives the PDF and DOCX as chat attachments; `tasks/CL-01-02/evidence/BUILD_EVIDENCE.md` records the evidence.

**Out of scope:** Rev 3.0 Parts A–T text other than cross-references to Parts U/V; application code under `src/peep/`; database migrations; the EWO repository; closing any other disagreement item or open decision; approving anything.

## 5. Deliverables and acceptance criteria

### 5.1 FIXTURE cases for the executable example (resolves CX-CL0102-P-004)

All values below are FIXTURE (illustrative, not manufacturer data). Block envelope limits are new FIXTURE values defined here; device and thermal data reuse IN-08.

**Blocks** (to be written to `worksheets/fixtures/reuse_blocks.json`):

| ID | Block | Content (packages) | Declared envelope (inclusive limits) | Adaptation points declared | Maturity |
|---|---|---|---|---|---|
| FX-B1 | 2L VSI phase-leg power stage | topology `inv.vsi2l` leg; methods G-07, G-08; component FIXTURE IGBT-A + diode (IN-08); thermal path IN-08 | V_dc ≤ 800 V; I_rms ≤ 160 A per phase; f_sw 8–20 kHz; T_amb ≤ 40 °C; Tj ≤ 150 °C (FIXTURE limit) | device substitution (same package); parallel device count; heatsink R_ha | PROJECT_VERIFIED (code-verified only; no physical validation) |
| FX-B2 | DC-link capacitor bank | topology `dcl.2w`; methods G-03; component FIXTURE film bank | V_dc ≤ 900 V; I_cap,rms ≤ 90 A; C = 3.0 mF; T_amb ≤ 40 °C | parallel count | EXPERIMENTAL |
| FX-B3 | Isolated DC-DC stage (placeholder) | function `DCDC_ISOLATED` | — | — | EXPERIMENTAL |

**Target contexts:**

| ID | Context | Key values |
|---|---|---|
| CTX-1 | Reference, OP-005 | 100 kW, 415 V L-L, PF 0.95, V_dc 750 V, f_sw 16 kHz, T_amb 40 °C, function `INVERTER_3PH_2L` |
| CTX-2 | Stretched power | as CTX-1 but 150 kW |
| CTX-3 | Ambient unknown | as CTX-1 but T_amb UNKNOWN (missing, with reason) |
| CTX-4 | Function mismatch | function `DCDC_ISOLATED_BIDIR`, galvanic isolation required |
| CTX-5a / 5b | Envelope boundary | as CTX-1 with V_dc = 800.0 V (5a) and 800.1 V (5b) |
| CTX-6 | Composition target | full 3-phase 2L inverter stage at CTX-1 values (3 legs + DC link) |
| CTX-7 | Invalid input | a block manifest with a required field missing |

**Expected results (the tests assert these):**

| Case | Expected per-criterion result | Expected recommendation |
|---|---|---|
| FX-B1 × CTX-1 | function TRUE; interfaces TRUE; ratings TRUE (146.44 A ≤ 160 A); envelope TRUE; method validity TRUE; Tj TRUE (118.28 °C ≤ 150 °C, from G-08); evidence maturity sufficient for a design proposal TRUE; licence TRUE | **REUSE** |
| FX-B1 × CTX-2 | ratings FALSE (219.66 A > 160 A); all failures at declared adaptation points | **ADAPT**, with required re-verification G-07, G-08 and the changed items listed |
| FX-B1 × CTX-3 | envelope (T_amb) UNKNOWN; Tj UNKNOWN; other criteria TRUE | **REUSE**, recommendation status UNRESOLVED (not acceptable until the unknowns are resolved); unknowns listed; nothing defaulted |
| FX-B1 / FX-B3 × CTX-4 | function FALSE for FX-B1; FX-B3 function FALSE (unidirectional placeholder) | **CREATE**, with reasons |
| FX-B1 × CTX-5a | envelope TRUE (inclusive limit) | **REUSE** |
| FX-B1 × CTX-5b | envelope FALSE (V_dc above limit; not an adaptation point) | **CREATE** (or ADAPT only if a declared adaptation covers V_dc, which FX-B1 does not) |
| {3 × FX-B1, FX-B2} × CTX-6 | each leg as CTX-1; FX-B2: I_cap,rms 82.75 A ≤ 90 A TRUE, C 3.0 mF ≥ 2.857 mF TRUE (G-03 hold-up result); interface DC_OUT ↔ DC_IN compatible TRUE | **COMPOSE** |
| CTX-7 | schema validation fails before evaluation | **error** `MANIFEST_INVALID`, not UNKNOWN |

Recommendation rules to be specified in Part U and implemented in the example: any function or interface FALSE → CREATE; failures only at declared adaptation points → ADAPT; target satisfied only by several compatible blocks → COMPOSE; all TRUE → REUSE; any UNKNOWN → recommendation status UNRESOLVED (outcome kept, never auto-accepted).

### 5.2 CL-01 Reuse library (Part U)

| AC | Criterion |
|---|---|
| U-AC-01 | **Block definition.** A block is a composition of existing Rev 3.0 knowledge packages (D.3 and the package types in B/C) plus a block manifest. The mapping to each package type is a table; nothing duplicates the package registry. |
| U-AC-02 | **Block manifest.** Every field required by IN-01 §5.1 is covered, including declared adaptation points. The DRAFT JSON Schema `block_manifest.schema.json` validates FX-B1, FX-B2 and FX-B3 and rejects CTX-7. Marked DRAFT (IN-01 §5.1). |
| U-AC-03 | **Applicability evaluation.** An algorithm evaluating a candidate block against a target context per criterion: function, interfaces/terminals, ratings, operating-envelope coverage per operating point, dependencies, method validity ranges, standards, evidence maturity, licence/permissions. Each criterion returns TRUE, FALSE or UNKNOWN (Rev 3.0 D.5) with a reason and evidence reference; ERROR is separate (D.7). Uses the single evaluator; a language model never certifies compatibility. Missing data gives UNKNOWN, never a default; invalid manifests give an error. Boundary rule: declared limits are inclusive unless the manifest says otherwise. |
| U-AC-04 | **Recommendation.** The rules of §5.1 and a recommendation record (schema `reuse_recommendation.schema.json`): outcome, recommendation status (RESOLVED / UNRESOLVED), passed / failed / unknown checks, mismatches, assumptions, alternatives considered, required re-verification, human override with reason. |
| U-AC-05 | **Maturity ladder.** The IN-01 §5.2 labels as a PROPOSED state machine with states, transitions, required evidence and authorised approver per transition; AI output never self-promotes; status never inferred from popularity or AI confidence. |
| U-AC-06 | **Scopes and governance.** Personal / organisation / public scopes mapped to the Part V tenancy model; access control; ownership; versioning and pinning via the lockfile; change impact when a block is revised; licence/IP; secure import/export (signature, hash, sandboxed validation, threat model for third-party packages); audit. Public scope designed, not built (OD-C). All PROPOSED. |
| U-AC-07 | **Architecture integration.** Module placement and ownership; logical data model and DDL sketch; interfaces (I-23 …) and events; workflows (publish, discover, evaluate, adopt, adapt, compose, promote, deprecate); effect on Part P staleness. Each item traced to the Rev 3.0 section it extends. |
| U-AC-08 | **Executable example.** `worksheets/reuse_applicability.py` evaluates every case in §5.1. `tests/golden/test_reuse_applicability.py` asserts every expected per-criterion result and recommendation, plus: TRUE, FALSE and UNKNOWN each occur; the inclusive boundary (CTX-5a/5b); the invalid manifest (CTX-7). `pytest -q` passes in CI. |
| U-AC-09 | **Traceability.** Every clause of IN-01 §4.2, §4.3, §5, §5.1–5.3 and §6 is traced to a Part U section or marked deferred with a reason. |

### 5.3 CL-02 Tenancy and deployment (Part V)

| AC | Criterion |
|---|---|
| V-AC-01 | **Tenancy options.** At least the three options of IN-02 OD-B, compared on isolation strength, cost, migration effort and effect on library scopes; recommendation PROPOSED. |
| V-AC-02 | **Data model.** Tenant / organisation / user / workspace / project hierarchy; which tables carry the tenant key; unique keys; row-level security policies; how this joins the Rev 3.0 entity registry (M.5, triple FK) without breaking it. PROPOSED. |
| V-AC-03 | **Identity.** Single-user local mode behind the same authorisation interface as multi-user OIDC; local-to-cloud identity remapping. |
| V-AC-04 | **Windows-local-first deployment.** IN-02 OD-E options compared on install effort, reliability, backup, resource use, licence and cloud parity. Recommendation PROPOSED and marked unverified; a prototype test plan with pass criteria is provided. No feasibility claim without a test. |
| V-AC-05 | **Storage and adapters.** Object-store adapter (local filesystem vs S3-compatible), database (PostgreSQL in both modes), job worker and secret handling, local vs cloud; each choice carries a status (PROPOSED / carried from Rev 3.0 DR-030/DR-031, also PROPOSED) and a trace to its source. |
| V-AC-06 | **Local-to-cloud migration.** Export/import of projects, revisions, packages and evidence with hashes preserved; identity remapping; non-migratable items. |
| V-AC-07 | **Data residency.** Handled per decision OD-RES-1 (§6). If it is still open, the architecture keeps data location a per-deployment and per-tenant configuration and assumes no residency policy. |
| V-AC-08 | **Traceability** to IN-01 §2.1–2.3 and to the v2.3 items of IN-10, each with a disposition. |

### 5.4 Common

| AC | Criterion |
|---|---|
| C-AC-01 | New decisions recorded as ADRs (PROPOSED, options, recommendation, owner, closure gate) in `register_data.py` and `docs/adr/`. `python3 docs/architecture/registers/build_registers.py` runs without error and regenerates T, Appendix A, CSV and XLSX. |
| C-AC-02 | Reconciliation rows for D-22, G-C1, AG-05, Codex F-01, G-C2, G-M3, V-04, V-08 and the v2.3 items OD-003, OD13-02, `tenant_id`. |
| C-AC-03 | No manufacturer data or standard clause values invented; all example data labelled FIXTURE. |
| C-AC-04 | CI green on the branch head. `bash docs/architecture/build/build.sh` produces DOCX and PDF including Parts U and V. Recorded in `evidence/BUILD_EVIDENCE.md`: PDF page count (`pdfinfo`); the list of every diagram referenced in the source with confirmation that each appears in the DOCX (inline image count equals reference count); the page numbers of every page with fewer than 25 words and confirmation that each is a diagram page; the first and last page rendered and inspected; the build commit hash. |
| C-AC-05 | The result report lists every human decision **created or directly required by CL-01/CL-02**, with options and a recommendation. Upstream blockers are listed by reference only, not resolved. |

## 6. Owner decisions

| ID | Decision | Recommendation | State |
|---|---|---|---|
| OD-A | Architect the reuse library now? | Yes: block contract in S0, prototype in S2–S3 | Owner accepted recommendation, 2026-12-05 (chat) |
| OD-B | Tenancy model | Single tenant now, tenant-ready keys and RLS | Owner accepted recommendation, 2026-12-05 (chat) |
| OD-C | Library scopes | Personal and organisation now; public designed, not built | Owner accepted recommendation, 2026-12-05 (chat) |
| OD-E | Windows-local deployment | Containerised stack on a Windows container runtime, prototyped before commitment; feasibility unverified | Owner accepted recommendation, 2026-12-05 (chat) |
| PROC-1 / OD-EWO-LITE-01 | Bounded GitHub handoff trial for CL-01/CL-02 only (wording proposed by Codex, `DECISIONS.md`) | Yes | Owner accepted recommendation, 2026-12-05 (chat) |
| OD-RES-1 | Data residency (new, from CX-CL0102-P-006) | Option 1 (see `DECISIONS.md`) | **Open: owner to decide** |
| PKT-1 | Approve packet rev 0.2 | Approve | **Open: owner to decide** |

## 7. Constraints

- Follow `CLAUDE.md` in this repository.
- Do not resolve any other open item (D-01…D-21, OD-01 engine choice); reference it as open.
- Everything produced is PROPOSED. Nothing is APPROVED until the owner records it.

## 8. Estimated effort

Authoring: 2 sessions. Review: 1–2 rounds.

## Revision history

| Rev | Date | Change |
|---|---|---|
| 0.1 | 2026-12-04 | Initial packet by Claude |
| 0.2 | 2026-12-05 | Answers Codex packet review r1 (P-001…P-007): review contract aligned with EWO §8.3; exact inputs including D.5, fixtures, contracts status, full v2.3 path, Codex F-01; FIXTURE cases with expected results; scope extended to generated outputs and evidence with build commands and check definitions; data-residency decision OD-RES-1; C-AC-05 bounded; owner decisions of 2026-12-05 recorded |
