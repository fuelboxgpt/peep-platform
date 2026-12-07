# CL-04b pre-review, round 1 (Claude, step 6a)

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (step 6a, `tasks/README.md`). This reviewer did not write the work |
| Date | 2026-12-06 |
| Branch / commit | `task/CL-04b` at `ef5ccbf` (`ef5ccbfd1ac93dfb702b1aa1a733b15f4643a3fe`). Diff base: `main` at `0fb19d2` |
| Inputs read | `tasks/CL-04b/TASK_PACKET.md` (rev 0.2), `DECISIONS.md`, `RESULT_r1.md`, `evidence/BUILD_EVIDENCE.md`; `docs/decisions/CS-001_WP4A_Change_Sheet.md`; the three new test files; the diffs of `register_data.py` and `build_registers.py`; the regenerated `Y_appendix_A.md`, `T_governance.md` and CSV; DCP-001 §7, §8, §10; `CL-11b`/`CL-11c`/`CL-11e`/`CL-07`/`S1` `DECISIONS.md`; `S_roadmap.md` S.1; `F_topology.md` F.3 and F.8; `M_data.md` M.4; `00_front.md`. From the EWO repo (read-only): `pdftotext` of the WP4A PDF (90 pp), AIB Rev 1.1, S1 Rev 0.2 and Master v2.3 (`source/historical/v2x/`); `PEEP_Historical_Lineage_Comparison_Rev0.1.md`; `PEEP_Technical_Disagreement_Register.md`; `PEEP_Consolidated_Architecture_Assessment.md` (D-07); `audit/reports/PEEP_Rev3.0_Claude_Independent_Review.md` (the F-07 to F-09 table) |
| Verdict | **REWORK_REQUIRED**: one MAJOR finding, and the fix is small (relabel one row and adjust the RESULT wording). Everything else is ACCEPT_WITH_OBSERVATIONS quality |

## Validation run

| Check | Result |
|---|---|
| `PEEP_REQUIRE_DB=1 pytest -q`, own PostgreSQL 16 on port 5550 | **824 passed** (77 s) |
| `ruff check src tests migrations` | All checks passed |
| CI, REST `actions/runs` | 47653965985 on `ef5ccbf`: success. 47653604428 on `f266e5a`: success. 47653140138 on `8c68d37`: success. These match the runs RESULT names |
| `git diff --stat 0fb19d2 ef5ccbf -- src migrations docs/architecture/src` | Only `T_governance.md` and `Y_appendix_A.md` changed. Both are generated (written by `build_registers.py`). No production code or migration changed |
| `python3 registers/build_registers.py` | Only `PEEP_Registers.xlsx` changes, which is expected. `test_registers_in_sync.py` is green |
| New tests collected | 75. Matches RESULT |
| Every node ID cited in CS-001 (64) | All exist in the pytest collection, including the parametrised IDs. All pass |
| WP4A quotes | **All 19 W rows and all 8 C rows** checked against the PDF text at the cited page and section. All match. The only page slip is C-07 (PR-CL04B-006) |
| AIB §A.5 A-43…A-52 (pp72–73) and F-07 table | The coverage table matches them |
| v2.3 quotes in the D-16 rows | All match: §12.4 p58, §2.4 p8, §11.15 p53, §15.6 p109, §15.12 p111, §8.5 p22, §11.9 p50, §14.4 p101, §15.5 p109, §15.9 p110. RC-064: v2.3 p2 prints `PEEP-ARCH-SPEC-WP01-WP08`, and Rev 3.0 `00_front.md` line 15 has `…WP01-WP15` |
| OQ-1 reproduced | Throwaway test (deleted afterwards): `instantiate` with `PHASE=["U","V","W"]` gives INSTANTIATED, and `resolve_path("sys/inverter[1]/leg[U]")` returns DESIGN_OBJECT. The WP4A fixture itself binds PHASE to `config.phase_labels` (WP4A p68), so OQ-1 is fairly stated |

## Findings

| ID | Severity | Location | Finding | Evidence | Correction |
|---|---|---|---|---|---|
| PR-CL04B-001 | MAJOR | CS-001 W-16; `RESULT_r1.md` AC-03 and R-02 | W-16 is marked `Enforced: code`, but the rule is not enforced in code. The rule is D-09 (APPROVED): display aliases never appear in paths. Both W-16 tests only show that the fixture's default {A,B,C} gives canonical paths. `test_w16_a_display_alias_is_not_a_path` passes only because the design was built with A,B,C. With an alias configuration, `leg[U]` is a real path. The meta-test therefore counts W-16 as guarded, and RESULT says "positive and negative tests per row" for every row enforced in code. Closing D-07 on this basis would rest on a test that does not guard the rule. The author does state the gap (OQ-1, CL-04b-001); only the classification is wrong | Reproduction above. CS-001 defines `code` as "the rule is enforced in code" | Re-mark W-16, for example `not enforced: OQ-1` with the tests listed as "fixture default only", or add a status that the meta-test accepts. State in RESULT AC-03 and R-02 that W-16 is not guarded until OQ-1 is decided. Make the proposed "D-07 Closed" depend on OQ-1 |
| PR-CL04B-002 | MINOR | CS-001 coverage table; RESULT self-check 5(c) | One approved interim departure from WP4A is missing: N-37 (CL-11b, APPROVED). WP4A §16.1 p60 lists `constraint_def`, `method_binding`, `operating_mode_def` and `cell_interlock` as relational tables. PEEP stores these as JSON on `topology_revision` until S2. The sweep compared only the §16.3 sample DDL, and its grep needed the word "WP4A", which N-37's text does not contain | `tasks/CL-11b/RESULT_r1.md` line 36; WP4A p60 table groups; migrations 0002/0003 table list | Add a row (`not in S1`, interim until WP5 projects them in S2), or add a stated exclusion to the coverage table. Widen the sweep to §16.1 |
| PR-CL04B-003 | MINOR | `tests/contracts/test_wp4a_change_sheet_index.py` | The meta-test checks the function name only, not the parametrised ID. I changed `[direct P to N transition (D-08)]` to `[direct P to Q transition]` in CS-001 and all 41 index tests still passed. Six rows cite parametrised IDs (W-06, W-08, C-05, C-07) | Revert check R-10 below | Check bracketed IDs against `pytest --collect-only` output, or against the `ids`/params of the parametrize decorator |
| PR-CL04B-004 | MINOR | `RESULT_r1.md` OQ-2 and OQ-4 | OQ-4 proposes "D-16 Closed" on merge. Lineage OD-F, however, says D-16 closes only once the S.1/RC corrections are made **and** "a disposition for every WEAKENED or OMITTED row in §7" is recorded. RESULT recommends a follow-up task for that second part (OQ-2 b). The two proposals do not fit together | Lineage Rev 0.1 lines 392–399 | Propose D-16 "Closed" only if the owner picks OQ-2 (a). Otherwise propose "Partly closed (RC/S.1 done; §7 dispositions in follow-up)" |
| PR-CL04B-005 | OBSERVATION | `tests/db/test_wp4a_change_sheet.py::test_w13_wp3_owns_the_rows` | The test builds an `owners` dictionary but never checks the owner values. It only checks that the two tables are in schema `wp3` and that 11 contexts exist. The negative side, the WP4A grant refusal, is sound | Code read | Assert the owning role, or that `peep_wp3` holds the write grant |
| PR-CL04B-006 | OBSERVATION | CS-001 C-07 | The row says "the §17.2 excerpt (p70) writes indexed names inside the name". §17.2 starts at the foot of p70, but `AC[p]`, `AC[A]` and so on appear on p71 | WP4A pp70–71 | Change to p70–71 |
| PR-CL04B-007 | OBSERVATION | RC-063…RC-068 status; Appendix A legend | The corrected D-16 rows apply the legend strictly ("status of the source statement at intake"): they move to PROPOSED, or TBD for RC-029. The new errata use REJECTED/SUPERSEDED as verdicts, which follows the RC-055…061 precedent. RC-068 is SUPERSEDED, yet it covers C rows (refinements) and rows whose replacements are PROPOSED in their source (W-10, W-12, W-17, W-18). No APPROVED is claimed, so CLAUDE.md is not breached. RC-068's section list also leaves out §7.3, §7.5, §8.4, §13.4 and §16.6, which rows cite | `register_data.py` RC-055…068; `Y_appendix_A.md` legend | Ask the owner to clarify the legend for erratum rows. Complete the RC-068 section list |
| PR-CL04B-008 | OBSERVATION | CS-001 Decision column (W-11, W-12, W-14, W-15) | The sheet header says the Decision column "gives each decision's status as recorded", but these cells give no status word. W-12, for example, rests on RC-023/A-46 (PROPOSED in source), and on N-11 (APPROVED), which is cited only in C-01 | CS-001 | Add the status words, for example "N-11 APPROVED; RC-023 PROPOSED" |
| PR-CL04B-009 | OBSERVATION | W-05, W-07, C-03 tests | These are schema or static checks, not loader/service calls. The W-05 constraint side uses `Draft202012Validator` on the contract schema. C-03 greps the source text. W-07's "code" is the golden worksheet, because TC-05 is in no package yet. This is acceptable in S1: constraint definitions are not loaded, and AP-08 is a structural rule. The W-07 regex would also flag a legitimate `0.707` (for example a 1/√2 RMS factor), and it misses other roundings such as `0.6124` | Code read; revert checks R-04 and R-05 | Say in the sheet that these rows are checked statically until S2 |
| PR-CL04B-010 | OBSERVATION | `BUILD_EVIDENCE.md` | The build is from `8c68d37`. Head differs in one generated row (RC-068 "W-18" changed to "W-19"), which is too small to move pages. The p. 187 fix is incidental and fragile, which the author already states | `git diff 8c68d37 f266e5a` | None needed. Rebuild at the final head before merge if any register row changes |

## Revert checks (done by this reviewer; each restored with `git checkout -- .`, tree clean after each)

| # | Rule reverted | Change made | Expected failing test(s) | Result |
|---|---|---|---|---|
| R-01 | W-01 DDL | `DEFAULT 'PASSIVE'` added to `terminal_def.direction` in 0002 (fresh DB) | `test_w01_direction_and_domain_kind_have_no_default_and_no_not_null` | FAILED as expected. The positive test still passes, because the loader inserts an explicit NULL |
| R-02 | W-01 loader | `x.get("direction", "PASSIVE")` in `loader.py:640` | `test_w01_unstated_…_stored_as_null`, `test_pr008_…` | Both FAILED |
| R-03 | W-04 | `wp3.parameter_instance.context_id` made nullable in 0004 | `test_w04_a_value_without_a_context_row_is_refused` | FAILED. It fails through the catalog assertion; the service also refuses with CONTEXT_UNDEFINED |
| R-04 | W-07 method | `vdc_min_2l` returns `v/0.612` and `v/0.707` | `test_w07_the_reference_method…`, `test_w07_no_package…`, `test_reference_worksheets_pass` | All 3 FAILED (worksheets 34/36) |
| R-05 | W-07 data | A `0.707` literal added to a package fixture JSON | `test_w07_no_package_or_contract_file…` | FAILED |
| R-06 | W-08 (D-08) | Loader gate-change check disabled (`> 99`, `loader.py:274`) | `test_r07_…[direct P to N transition (D-08)]` | FAILED |
| R-07 | W-02 (N-31) | CHECK `class = 'PROHIBITED' OR output_connection IS NOT NULL` replaced by `CHECK (true)` | `test_w02_output_stays_mandatory_outside_prohibited_states` | FAILED |
| R-08 | W-15 (A-45) | `'DESIGN'`, `'MODE'` added to the `context_type` CHECK in 0004 | `test_w15_wp4a_context_kind_names_are_refused[DESIGN/MODE]` | Both FAILED. The DB CHECK alone enforces this rule; the service does not |
| R-09 | Meta-test | W-12 negative test name removed; W-09 positive name misspelt | Index test | 3 FAILED (W-09, W-12, and the "named by its row" test) |
| R-10 | Meta-test | Parametrised ID misspelt (`[direct P to Q transition]`) | Index test | **Not detected**: 41 passed (PR-CL04B-003) |
| R-11 | W-16 | None needed: aliases are already accepted (OQ-1 reproduction) | W-16 tests | Both pass with aliases allowed (PR-CL04B-001) |

## Check 1–7 summary

1. **Change-sheet rows.** All W and C quotes match the WP4A PDF at the cited page and section; the only slip is C-07's page (006). Replacements match the cited records. The status words copied from CL-11b, CL-11c, CL-11e, CL-07, S1 and DCP-001 §10 are correct: GB-03, GC-03/04/05, GA-01 and GA-06 are approved in the §10 record. Nothing is shown APPROVED without an owner record. The k_mod approval in W-07, RC-028, RC-031 and RC-067 matches DECISIONS Q-6 ("Approve exact values").
2. **D-07 coverage.** The coverage table covers the register, assessment, F-07 and A-43…A-52 items honestly, plus D-08 and D-09. It misses N-37 (002). W-16's enforcement is overstated (001).
3. **D-16 corrections.** All seven rows match lineage C-01/V-03 and the v2.3 text. RC-029 was re-read in v2.3, as the lineage asked, and is correctly TBD. RC-040, RC-028 and RC-031 are fixed within the same defect class. RC-063 quotes S.1 rows 9–18 correctly; its new mapping is marked PROPOSED and raised as OQ-4. RC-064 and RC-065 are verified: 15 `CREATE TABLE` in M.4, 0 `tenant_id`; FORCE RLS present in the migrations. RC-066 is verified: the 0003 PK includes `terminal_index`. The legend rule is respected in the corrected rows; see 007 for the errata.
4. **Tests.** Positive and negative sides go through the real path (loader, services, catalog), apart from 009. The reverts behave as claimed, except R-10 and W-16.
5. **Generated files** are in sync.
6. **No production code, migration or hand-written Rev 3.0 text changed.**
7. **RESULT claims are true** except AC-03's coverage of W-16 (001). The test counts, CI runs and four author reverts are consistent with mine. CL-04b-002 (586.899 V shown truncated as 586.89) is correct. OQ-1…OQ-4 are fairly stated. Two notes: OQ-1 option (b) would reverse D-09, which is APPROVED and Closed in DCP-001 §7, and the question could say so; and OQ-4's D-16 closure depends on OQ-2 (004).

## Status check

- **APPROVED is used only with an owner record:** N-31/32/33/34/40/43 (CL-11b), N-44/46/47/49/53 (CL-11c), N-88 (CL-11e), N-96 (S1), N-02/06/08/11 (CL-07), GA-01, GA-06, GB-03, GC-01/03/04/05, D-08, D-09 (DCP-001 §10), DR-010/016/018/019/046/047/048/049, and k_mod (CL-04b Q-6). All verified.
- **PROPOSED items are labelled as such:** DR-009, DR-021, DR-028, the RC-063 mapping, the AIB-D14 change, and the T.12 rows (marked "draft").
- **Appendix A status words** are all from the legend set (PROPOSED, ACCEPTED, REJECTED, SUPERSEDED, CONFLICT, TBD).
- **DCP-001 §7** is not edited. D-07 and D-16 states are left to the owner, as the packet requires.
