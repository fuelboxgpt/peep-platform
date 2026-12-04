# Result report — CL-01/CL-02 — round 1

| Field | Value |
|---|---|
| Task ID | CL-01 Intelligent engineering reuse library; CL-02 Tenancy and Windows-local-first deployment |
| Round | 1 |
| Branch / head commit | `task/CL-01-02`; this report is in the commit that follows `54751f1` (see `git log`) |
| status | **COMPLETED** (all acceptance criteria claimed met; claims below, evidence referenced) |
| CI result | GitHub Actions `ci`: success on every push of the branch (latest before this report: run 47415466548 on `54751f1`) |

## summary

**Rev 3.1 delta Parts.**
- **Part U** architects the reuse library: blocks as compositions of existing knowledge packages plus a manifest, new module MOD-19, criteria C1–C9 in three-valued logic, recommendation rules 1–7, maturity ladder, scopes and governance, data model, interfaces I-23…I-25, workflows WF-16…WF-23, staleness rules ST-9…ST-12, security and traceability.
- **Part V** defines the tenancy model (option 3, ACCEPTED), the data model with `tenant_id` and row-level security, two identity modes with a self-approval rule, storage adapters, the Windows-local deployment with a prototype test plan, the local-to-cloud migration archive, data residency (option 1, ACCEPTED) and traceability.

**Supporting deliverables.**
- Three DRAFT JSON Schemas.
- An executable reference evaluator with FIXTURE blocks and contexts, and tests that assert every cell of the packet §5.1 matrix (39 tests pass).
- Diagrams D30–D32.
- ADRs DR-034…DR-044, registers regenerated.
- The Word/PDF master rebuilt: 223 pages.

## files_changed_claimed

| Path | Change |
|---|---|
| `docs/architecture/src/U_reuse_library.md` | New (Part U) |
| `docs/architecture/src/V_tenancy_deployment.md` | New (Part V) |
| `docs/architecture/src/00_front.md` | Revision-history row 3.1-delta; reading guide sentence |
| `docs/architecture/src/Z_appendices.md` | Diagram index rows D30–D32 |
| `docs/architecture/src/T_governance.md`, `Y_appendix_A.md` | Regenerated (not hand-edited) |
| `docs/architecture/registers/register_data.py` | Appended RC-048…055, DR-034…044, OD-LIB-1…4, OD-TEN-1…4, AS-13/14, RK-13…17, I-23…25, MOD-19, 2 RTM rows; no existing row changed |
| `docs/architecture/registers/csv/*.csv`, `docs/architecture/PEEP_Registers.xlsx` | Regenerated |
| `docs/architecture/build/build.sh` | Source glob `[A-T]` → `[A-V]` so Parts U and V are built |
| `docs/adr/DR-034.md` … `DR-044.md` | New |
| `docs/architecture/diagrams/D30_reuse_flow.mmd`, `D31_maturity.mmd`, `D32_tenancy_deploy.mmd` and `img/` renders | New |
| `contracts/schemas/domain/block_manifest.schema.json`, `applicability_result.schema.json`, `reuse_recommendation.schema.json` | New (DRAFT 0.1.0) |
| `worksheets/reuse_applicability.py`, `worksheets/fixtures/reuse_blocks.json` | New |
| `tests/golden/test_reuse_applicability.py` | New |
| `pyproject.toml` | `jsonschema>=4.20` added to dev dependencies (**outside packet §4 scope**, see CL-CL0102-003) |
| `tasks/CL-01-02/` | DECISIONS.md, TASK_PACKET.md status rows, RESPONSE_PACKET_r1/r2, evidence/BUILD_EVIDENCE.md, this report |

## acceptance_criteria

| AC | Met? | Evidence |
|---|---|---|
| U-AC-01 | Yes | Part U §U.1 principle; U.2 mapping table (10 member kinds → existing packages) |
| U-AC-02 | Yes | U.3 table (every OWN §5.1 element → field); `block_manifest.schema.json`; tests `test_fixture_blocks_validate_against_schema`, `test_invalid_manifest_rule_1` |
| U-AC-03 | Yes | U.5 criteria table, missing-data rule, derived quantities via MOD-06, envelope aggregation, single evaluator; tests `test_every_criterion_cell` (8 cases × 9 criteria, value and reason), `test_k3_values_all_occur` |
| U-AC-04 | Yes | U.6 rules 1–7 and record; `reuse_recommendation.schema.json`; tests `test_recommendation` (schema-validated), `test_adapt_lists_mismatches_and_reverification`, `test_unresolved_lists_unknowns_and_defaults_nothing` |
| U-AC-05 | Yes | U.7 state machine (D31), transition table with evidence and approver, invariants; DR-037 |
| U-AC-06 | Yes | U.8 scopes table and governance; U.13 security; DR-038 |
| U-AC-07 | Yes | U.4 MOD-19 spec; U.9 DDL; U.10 interfaces and events; U.11 workflows; U.12 staleness; each traced to the Rev 3.0 section it extends |
| U-AC-08 | Yes | `worksheets/reuse_applicability.py`; `tests/golden/test_reuse_applicability.py` asserts every matrix cell, numbers to ±0.01, outcome/status/rule, rules 1–7 (`test_all_rules_exercised`, rule 1 and rule 7 tests), boundary 800.0/800.1 V; CI green |
| U-AC-09 | Yes | U.15 traceability table (OWN §4.2, §4.3, §5, §5.1–5.3, §6) |
| V-AC-01 | Yes | V.2 options table; DR-039 |
| V-AC-02 | Yes | V.3 hierarchy, keys, DDL, RLS, TR-6, entity-registry join |
| V-AC-03 | Yes | V.4 identity modes, SELF_APPROVED rule, identity remapping; DR-041 |
| V-AC-04 | Yes | V.6 options table, decision marked unverified, PT-01…09 with pass criteria; DR-040 |
| V-AC-05 | Yes | V.5 table with status and source per concern; DR-042 |
| V-AC-06 | Yes | V.8 archive, procedure, preserved and non-migrated items; DR-043 |
| V-AC-07 | Yes | V.9 per OD-RES-1 option 1; DR-044 |
| V-AC-08 | Yes | V.11 traceability table |
| C-AC-01 | Yes | `register_data.py`; `docs/adr/DR-034…044.md`; `build_registers.py` run (evidence) |
| C-AC-02 | Yes | RC-048…RC-054 (D-22, G-C1, AG-05, F-01, F-02, G-C2, V-04, G-M3, V-08, X-02, OD-003, OD13-02, `tenant_id`) |
| C-AC-03 | Yes | Fixture notice in `reuse_blocks.json`; all example values labelled FIXTURE; no standard clause values used |
| C-AC-04 | Yes, with one recorded defect | `evidence/BUILD_EVIDENCE.md`: 223 pages, 34/34 diagrams, p. 187 low-text page is not a diagram page (CL-CL0102-006) |
| C-AC-05 | Yes | Section `human_decisions_required` below lists only decisions created by this task |

## finding_responses (author self-findings)

| Finding ID | Response | Justification | Action / commit |
|---|---|---|---|
| CL-CL0102-001 | ACCEPTED | Packet §5.1 gives CTX-1 the function `INVERTER_3PH_2L`, but a single leg block cannot provide a whole three-phase stage, and CTX-6 composes three legs. The implementation targets the leg position (`PHASE_LEG_2L`) in CTX-1…5 and `INVERTER_STAGE_3PH_2L` in CTX-6. Every expected outcome and cell in the matrix is unchanged | Fixture `reuse_blocks.json`; the approved packet text is not edited; noted here for the reviewer |
| CL-CL0102-002 | ACCEPTED | The packet says CTX-4 declares only function, ports and scope, yet expects C5 = TRUE, which needs a lockfile. The fixture gives CTX-4 the same lockfile as the other contexts | Fixture; matrix unchanged |
| CL-CL0102-003 | ACCEPTED | `pyproject.toml` is outside the packet §4 allowed paths. Adding `jsonschema` to dev dependencies is needed for schema validation in tests and CI | Changed; flagged for the owner and reviewer |
| CL-CL0102-004 | ACCEPTED | `build.sh` built only Parts A–T | Glob widened to A–V (allowed by §4; reported) |
| CL-CL0102-005 | ACCEPTED | `build_registers.py` writes the xlsx but not the CSVs | CSVs regenerated by a one-off export; command recorded in evidence. A permanent CSV writer can be added in CL-09 |
| CL-CL0102-006 | DEFERRED (owner: author, CL-04) | PDF p. 187 holds only the last row of the generated T.12 table | Layout only; fix when T.12 gains rows in the consolidation task |
| CL-CL0102-007 | DEFERRED (CL-04) | Rev 3.0 cites D.6 for three-valued logic in Q.7 and S.4; correct is D.5 | Logged as RC-055 |
| CL-CL0102-008 | ACCEPTED | Generated T.12 revision history has no 3.1 row (template in `build_registers.py`, outside scope) | Revision recorded in `00_front.md` |

## verification_performed

| Kind | What | Evidence reference |
|---|---|---|
| UNIT_TEST_RUN | `pytest -q`: 39 passed, locally and in GitHub Actions | `evidence/BUILD_EVIDENCE.md`; CI runs on branch |
| CALCULATION | Reference evaluator over all packet cases; G-01, G-03, G-07/G-08 values reproduced (146.44 A, 219.66 A, 118.28/182.15/123.41/123.42 °C, 82.75 A, 2.857 mF) | `worksheets/reuse_applicability.py` output; tests |
| STATIC_REVIEW | Schemas checked with Draft 2020-12 meta-schema; ruff | evidence |
| BUILD | Register generation; DOCX/PDF build; page, diagram and low-text checks; first/last and selected pages inspected | evidence |

Not performed: model validation, simulation, physical validation, or any test on the owner's PC.

## assumptions

- AS-13: block examples use FIXTURE envelope limits from the packet.
- AS-14: the owner's PC supports WSL2 and virtualisation (to be checked by PT-01).
- The Rev 3.0 Parts A–T changes listed in V.12 and U (MOD-19 in C, `tenant_id` in M/N, identity in Q) are applied in a later consolidation task, not here.

## open_questions

- Should the Rev 3.0 Parts be consolidated into a single Rev 3.1 document after review, applying V.12 and the U cross-references (proposed as part of CL-04)?

## human_decisions_required

| ID | Decision (created by this task) | Options | Recommendation | Blocking for |
|---|---|---|---|---|
| OD-LIB-1 | Function and port-type vocabulary | Controlled vocabulary package; free text | Controlled package | S2 prototype |
| OD-LIB-2 | Minimum block maturity per freeze class | Enforced thresholds; advisory | Enforced (DESIGN ≥ PROJECT_VERIFIED, PROTOTYPE ≥ INDEPENDENTLY_REVIEWED, PRODUCTION ≥ ORGANISATION_APPROVED) | S5 |
| OD-LIB-3 | Library roles (owner, independent reviewer, organisation approver) | Map to A.3; new roles | Map to A.3; name a library owner | S5 |
| OD-LIB-4 | Public library operation | Curator service; federated archives; none | Defer | S9 |
| OD-TEN-1 | Container runtime on the owner's PC | Docker Desktop; Podman Desktop; Rancher Desktop | Decide after PT-01…09 | S0 |
| OD-TEN-2 | Local UI authentication | Windows binding; + passkey; + password | Windows binding + optional passkey | S1 |
| OD-TEN-3 | Export archive format | `peep-export/0.1`; DB dump | `peep-export/0.1` | First cloud step |
| OD-TEN-4 | Self-approval in single-user mode | V.4 rule; none | V.4 rule | S1 |
| — | Accept or rework the scope deviation CL-CL0102-003 (`pyproject.toml`) | Accept; revert | Accept | Merge |

Upstream blockers (by reference only, not resolved here): OD-01 engine choice (D-12), OD13-03 identity provider, OD-R-1 hosting, OI-001…015 product requirements.
