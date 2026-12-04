# Task packet — CL-01 and CL-02 (consolidated)

| Field | Value |
|---|---|
| Task IDs | CL-01 Intelligent engineering reuse library; CL-02 Tenancy model and Windows-local-first deployment path |
| Packet revision | 0.1 |
| Packet status | **PROPOSED** (awaiting reviewer packet review, then owner approval) |
| Author | Claude |
| Reviewer | ChatGPT / Codex |
| Owner | Parvez |
| Branch | `task/CL-01-02` in `fuelboxgpt/peep-platform` |
| Result location | `tasks/CL-01-02/RESULT_r<n>.md` (template `tasks/templates/RESULT_TEMPLATE.md`) |
| Review location | `tasks/CL-01-02/REVIEW_codex_r<n>.md` (template `tasks/templates/REVIEW_TEMPLATE.md`) |
| Target architecture revision | Rev 3.1 (delta on Rev 3.0; Rev 3.0 text is not silently rewritten) |

## 1. Why these two tasks together

Library scopes (personal, organisation, public) in CL-01 depend on the tenancy and identity model in CL-02, and both touch the same keys, row-level security, package scope and lockfile. Delivering them in one branch with one review round avoids designing the library twice.

## 2. Objectives

**CL-01.** Architect the intelligent, evidence-aware engineering reuse library required by the owner (PEEP-REQ-OWNER-001 §5) as a first-class part of PEEP. It must build on Rev 3.0's knowledge packages, applicability evaluation, lockfile and evidence model, not create a parallel registry. It closes disagreement-register item D-22 and lineage gap G-C1.

**CL-02.** Define the tenancy model and the deployment path from a single-user Windows PC to a cloud-hosted multi-user service (PEEP-REQ-OWNER-001 §2.1–2.2). It closes lineage gaps G-C2 (tenancy) and G-M3 (Windows-local-first).

## 3. Inputs (read in full)

| Ref | Source | Path | Commit |
|---|---|---|---|
| IN-01 | Owner requirements | `engineering-workflow-orchestrator/projects/PEEP/requirements/PEEP_Product_Vision_and_Owner_Requirements.md` (§2, §4, §5, §6, §8) | `32895a0` |
| IN-02 | Lineage comparison | `engineering-workflow-orchestrator/audit/consolidated/PEEP_Historical_Lineage_Comparison_Rev0.1.md` (§9 G-C1, G-C2, G-M3; §10 OD-A, OD-B, OD-C, OD-E; V-01, V-04, V-08) | `32895a0` |
| IN-03 | Consolidated assessment | `engineering-workflow-orchestrator/audit/consolidated/PEEP_Consolidated_Architecture_Assessment.md` (§6) | `32895a0` |
| IN-04 | Disagreement register | `engineering-workflow-orchestrator/audit/consolidated/PEEP_Technical_Disagreement_Register.md` (D-12, D-21, D-22) | `32895a0` |
| IN-05 | Rev 3.0 master source | `peep-platform/docs/architecture/src/` (Parts B, C, D.9, E, H, M, N, Q, R, T) | `edb905e` |
| IN-06 | Rev 3.0 registers | `peep-platform/docs/architecture/registers/register_data.py` | `edb905e` |
| IN-07 | v2.3 tenancy material (cited in IN-02 V-04: OD-003, OD13-02, `tenant_id`) | `engineering-workflow-orchestrator/projects/PEEP/source/historical/v2x/…v2.3.pdf` §12.3, §12.22, §13.3, §13.14 | `32895a0` |

## 4. Scope

**Allowed to create or change (branch `task/CL-01-02` only):**
- `docs/architecture/src/U_reuse_library.md` (new Part U)
- `docs/architecture/src/V_tenancy_deployment.md` (new Part V)
- `docs/architecture/src/00_front.md` (revision history entry only)
- `docs/architecture/registers/register_data.py` (append ADRs, open decisions, risks, reconciliation rows; existing rows unchanged except status corrections the packet names)
- `docs/adr/DR-034.md` … (one file per new decision)
- `contracts/schemas/domain/block_manifest.schema.json`, `contracts/schemas/domain/applicability_result.schema.json`, `contracts/schemas/domain/reuse_recommendation.schema.json` (drafts)
- `worksheets/reuse_applicability.py` and `tests/golden/test_reuse_applicability.py` (executable example)
- `docs/architecture/diagrams/`, `docs/architecture/img/` (new diagrams D30+)
- `tasks/CL-01-02/` (reports)

**Out of scope:** any change to Rev 3.0 Parts A–T text other than cross-references to the new Parts; application code under `src/peep/`; database migrations; the EWO repository; closing any other disagreement item; approving anything.

## 5. Deliverables and acceptance criteria

### CL-01 Reuse library (Part U)

| AC | Criterion |
|---|---|
| U-AC-01 | **Block definition.** An engineering block is defined as a composition of existing Rev 3.0 knowledge packages (topology, method, parameter, component, simulation template, firmware/HAL, test) plus a block manifest. The mapping to each existing package type is explicit; nothing duplicates the package registry. |
| U-AC-02 | **Block manifest.** Every field required by IN-01 §5.1 is covered (identity and SemVer, category and function, interfaces/terminals/units, operating limits and exclusions, dependencies and compatibility, content, V&V plan and evidence, standards, provenance/IP/licence/permissions, maturity, history, known issues, import/export format). A draft JSON Schema exists and validates the two worked examples. It is marked DRAFT, per IN-01 §5.1 "do not freeze prematurely". |
| U-AC-03 | **Applicability evaluation.** A defined algorithm that evaluates a candidate block against a target context per criterion: function, interface/terminal compatibility, ratings, operating-envelope coverage per operating point, dependencies, method validity ranges, standards, evidence maturity, licence/permissions. Each criterion returns TRUE / FALSE / UNKNOWN (K3, Rev 3.0 D.6) with a reason. It uses the single evaluator (no second evaluator). A language model never certifies compatibility. |
| U-AC-04 | **Recommendation.** Rules mapping the criterion results to REUSE / ADAPT / COMPOSE / CREATE, and a recommendation record: outcome, passed / failed / unknown checks, mismatches, assumptions, alternatives considered, required re-verification, human override with reason. |
| U-AC-05 | **Maturity ladder.** The IN-01 §5.2 labels as a PROPOSED state machine: states, promotion and demotion transitions, required evidence and authorised approver per transition, rule that AI output never self-promotes, rule that status is never inferred from popularity or AI confidence. |
| U-AC-06 | **Scopes and governance.** Personal / organisation / public scopes mapped to the CL-02 tenancy model; access control; ownership; versioning and dependency pinning via the lockfile; change impact when a block is revised; licence/IP checks; secure import/export (signature, hash, sandboxed validation, threat model for third-party packages); audit. Public scope designed, not built (IN-02 OD-C). |
| U-AC-07 | **Architecture integration.** Module placement (new module or extension of MOD-04 with ownership stated), data model additions (logical model and DDL sketch), interfaces (new I-23 …), events, workflows (publish, discover, evaluate, adopt, adapt, compose, promote, deprecate), and the impact on Part P staleness. |
| U-AC-08 | **Worked examples, executable.** At least two examples using Rev 3.0 FIXTURE data: (a) a 2L inverter leg block evaluated against the 100 kW reference context and a stretched context, giving REUSE in one and ADAPT or CREATE in the other with stated reasons; (b) a COMPOSE case. `worksheets/reuse_applicability.py` reproduces both; `pytest -q` passes. |
| U-AC-09 | **Traceability.** Every clause of IN-01 §4.2, §4.3, §5, §5.1–5.3 and §6 is traced to a Part U section, or marked deferred with a reason. |

### CL-02 Tenancy and deployment (Part V)

| AC | Criterion |
|---|---|
| V-AC-01 | **Tenancy options.** At least the three options of IN-02 OD-B, with isolation strength, cost, migration effort and effect on library scopes. Recommendation given; marked PROPOSED. |
| V-AC-02 | **Data model.** Tenant / organisation / user / workspace / project hierarchy; which tables carry the tenant key; unique keys; row-level security policies; how this joins the Rev 3.0 entity registry (triple FK) without breaking it. |
| V-AC-03 | **Identity.** Single-user local mode behind the same authorisation interface as multi-user OIDC; how a local user becomes a cloud identity. |
| V-AC-04 | **Windows-local-first deployment.** The IN-02 OD-E options (container runtime, native install, cloud-only) compared on the owner's Windows PC criteria: install effort, reliability, backup, resource use, licence, parity with cloud. Recommendation given. Nothing claims feasibility on the owner's PC unless a test was run; a prototype test plan is provided. |
| V-AC-05 | **Storage and adapters.** Object-store adapter (local filesystem vs S3-compatible), database (PostgreSQL in both modes), job worker and secret handling in local vs cloud mode. |
| V-AC-06 | **Local-to-cloud migration.** Export/import of projects, revisions, packages and evidence with hashes preserved; identity remapping; what cannot migrate. |
| V-AC-07 | **Data residency** is raised as an explicit owner decision (IN-02 OD-B note). |
| V-AC-08 | **Traceability** to IN-01 §2.1–2.3 and to the historical v2.3 tenancy items (OD-003, OD13-02, `tenant_id`), each with a disposition. |

### Common

| AC | Criterion |
|---|---|
| C-AC-01 | All new decisions are recorded as ADRs with status PROPOSED, options, recommendation, owner and closure gate, in `register_data.py` and `docs/adr/`. Registers and xlsx regenerate without error. |
| C-AC-02 | Reconciliation rows are added for D-22, G-C1, G-C2, G-M3 and the v2.3 tenancy items. |
| C-AC-03 | No manufacturer data or standard clause values are invented. Examples use FIXTURE data, labelled. |
| C-AC-04 | CI green on the branch head. The Word/PDF master builds with Parts U and V included; page count and diagrams checked. |
| C-AC-05 | The result report lists every human decision with options and a recommendation. |

## 6. Owner decisions requested before authoring starts

These come from IN-02 §10. The author proceeds on the recommendation if the owner confirms; otherwise the packet is revised.

| ID | Decision | Recommendation (IN-02) |
|---|---|---|
| OD-A | Architect the reuse library now? | Yes: block contract in S0, prototype in S2–S3 |
| OD-B | Tenancy model | Single tenant now, with tenant-ready keys and RLS |
| OD-C | Library scopes | Personal and organisation now; public designed, not built |
| OD-E | Windows-local deployment | Containerised stack on a Windows container runtime, prototyped in S0 |

## 7. Constraints

- Follow `CLAUDE.md` in this repository.
- Do not resolve any other open item (D-01…D-21, OD-01 engine choice) inside this task; reference it as open.
- Everything produced is PROPOSED. Nothing is APPROVED until the owner records it.

## 8. Estimated effort

Authoring: 2 sessions. Review: 1–2 rounds.

## Revision history

| Rev | Date | Change |
|---|---|---|
| 0.1 | 2026-12-04 | Initial packet by Claude |
