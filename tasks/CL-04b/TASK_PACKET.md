# CL-04b — WP4A change sheet, Appendix A and S.1 corrections, carried-over residuals

| Field | Value |
|---|---|
| Task | CL-04b (CL-04 part 2: DCP-001 §7 D-07 and the rest of D-16, plus residuals deferred to CL-04b by earlier tasks) |
| Packet status | APPROVED (owner, 2026-12-06, question card, see DECISIONS.md) |
| Branch | `task/CL-04b` from `main` at `0fb19d2` (the PR #16 merge). Not stacked: S1 is merged and no task branch is open under review |
| Author / pre-reviewer / reviewer / approver | Claude / independent Claude agent (step 6a) / Codex once per stage (owner decision of 2026-12-05) / Owner |
| Sources | DCP-001 §7 D-07 and D-16, §8 (errata convention, RC-055…057); `tasks/CL-11b/DECISIONS.md` (N-40), `RESULT_r1.md` (N-30…N-38), `RESULT_r2.md` (N-40, N-43); `tasks/CL-11c/RESULT_r1.md` and `DECISIONS.md` (N-44…N-59, N-47); `tasks/CL-07/RESULT_r1.md` (N-06, CL-07-004); `tasks/CL-03-06/RESULT_r1.md` ("Appendix A corrections and the p.187 layout fix (CL-04b)"), `RESPONSE_r2.md` (M_data line 72 residual); `tasks/CL-01-02/RESULT_r1.md` (CL-CL0102-006, open question on Rev 3.1 consolidation); `docs/architecture/registers/register_data.py` (RECON); `docs/architecture/src/F_topology.md`, `M_data.md`, `S_roadmap.md` §S.1, `V_tenancy_deployment.md` §V.12; DR-016, DR-019, DR-046, DR-047 |

## 1. Purpose (plain English)

Several of PEEP's working rules differ from the WP4A topology work package. Each difference was decided and recorded at the time, but the records are spread over a dozen task files. This task collects them into one table, the WP4A change sheet. Each row says what WP4A said, what PEEP does instead, who decided it, and which test proves it. A later change cannot then bring the old WP4A rule back without a test failing (register D-07).

The task also finishes the record-keeping left over from S1:
- the Appendix A row corrections named in D-16;
- the corrections to the roadmap mapping table in §S.1;
- the out-of-date DDL sketch in Part M (the tables shown without tenant keys);
- one PDF layout defect (p. 187).

Rev 3.0 prose is not rewritten. It is corrected through register rows (errata), as DCP-001 §8 requires, unless the owner decides otherwise (Q-4).

## 2. Scope

| In | Out |
|---|---|
| WP4A change sheet: one row per WP4A rule that PEEP supersedes or changes, with source, replacement, decision, status as recorded, and test(s) | Any new design decision. A row whose replacement has no recorded decision is listed as PROPOSED or put to the owner (Q-6), never shown as decided |
| A regression test per change-sheet row that is enforced in code: one positive and one negative, through the real public path (loader, service, database). Existing tests may be cited where they already cover a side | Changes to production behaviour. Expected code change: none. If a regression test fails, the defect is reported to the owner before any fix |
| A meta-test that keeps the change sheet and the tests in step | The OD-01b engine comparison (gate GD), CL-09 traceability, S2 work |
| D-16: corrections to RC-003, 006, 029, 030, 033, 035, 046 in `register_data.py`, then regeneration (Appendix A, Part T, CSVs, xlsx) | Rewriting Rev 3.0 Parts A–T (only if the owner picks Q-4 option b) |
| D-16: §S.1 mapping corrections, recorded as erratum rows (S_roadmap.md is not generated) | Opening or closing D-07/D-16 in DCP-001 §7. The author proposes the new state; the owner records it |
| CL-07-004 / CL-03-06 residual: Part M DDL sketch without tenant keys, as erratum rows pointing to Part V.3/V.12 and migrations 0001/0006 (or per Q-4) | |
| CL-CL0102-006: p. 187 layout defect (T.12 table tail) | |
| Items found while drafting (§7), same defect class as D-16 | |

## 3. Inputs

| ID | Input | Location | In repo? |
|---|---|---|---|
| IN-01 | D-07, D-16 dispositions; errata convention | `docs/decisions/DCP-001_S1_Decision_Closure_Pack.md` §7 (lines 131, 140), §8 | Yes |
| IN-02 | N-40 deviation, APPROVED, "to be listed in the WP4A change sheet (CL-04b, register D-07)" | `tasks/CL-11b/DECISIONS.md` line 10; `RESULT_r2.md` N-40; `REVIEW_codex_r2.md` lines 46, 51 | Yes |
| IN-03 | N-31, N-32, N-33, N-34 (WP4A §16.3/§17 differences), APPROVED | `tasks/CL-11b/RESULT_r1.md` NEW items; `DECISIONS.md` ("N-30 … N-39 APPROVED") | Yes |
| IN-04 | N-43 (D-08 transition rules), APPROVED | `tasks/CL-11b/RESULT_r2.md`; `DECISIONS.md` | Yes |
| IN-05 | N-47 (index domain from configuration, else package default), N-53, N-44, APPROVED | `tasks/CL-11c/RESULT_r1.md` lines 58–67; `DECISIONS.md` lines 8–11 | Yes |
| IN-06 | N-06 (predicate form, WP4A §11.1), APPROVED | `tasks/CL-07/RESULT_r1.md`; `tasks/CL-07/DECISIONS.md` line 9 | Yes |
| IN-07 | GB-03 (DESIGN_WIDE as an explicit context row, against WP4A §16.3 `context_id IS NULL`), APPROVED | DCP-001 §4, §10 | Yes |
| IN-08 | D-08 (P → Z → N), APPROVED | DCP-001 §7; `F_topology.md` F.10 line 164, F.13 line 229 | Yes |
| IN-09 | RC-022 (WP4A D4A-10 own expression syntax → neutral AST), RC-028/RC-031 (TC-05 k_mod), RC-021, RC-044 | `register_data.py` RECON; `F_topology.md` line 133 | Yes |
| IN-10 | AIB refinements applied over WP4A in Part F (path sigils AIB §5.3, terminal rules T-1…T-4 AIB §10.3, evaluator ownership AP-08); net identity DR-019 | `F_topology.md` lines 3, 36–47, 73; RC-024, RC-061; DR-019 | Yes (Rev 3.0 wording only) |
| IN-11 | Fixture representation deviations (stage terminal nature POWER from §8.2; `AC[p]`, `MID[p]` written with an index) | `contracts/fixtures/examples/topology_package/valid/topo_inverters.json` label; `tasks/CL-11b/RESPONSE_prereview_r1.md` (PR-013) | Yes |
| IN-12 | Appendix A rows RC-003, 006, 029, 030, 033, 035, 046 (current text) | `register_data.py` lines 8–51 | Yes |
| IN-13 | **What** each D-16 correction and §S.1 mapping correction is | Lineage comparison Rev 0.1, EWO repo `audit/consolidated/PEEP_Historical_Lineage_Comparison_Rev0.1.md` (cited in `tasks/CL-01-02/TASK_PACKET.md` IN-02) | **No** (EWO repo is private; the clone failed without credentials) — Q-1 |
| IN-14 | WP4A source text (§11.1, §11.4, §12.2, §16.3, §16.5, §17, D4A-10, TC-05) | Not in the repo. Earlier reviews cite it by section; one cites lines (`tasks/CL-11b/PREREVIEW_claude_r1.md`: "§12.2 (line ~2406–2443)"). Two Codex reviews say they could not inspect it (`tasks/CL-11c/REVIEW_codex_r1.md` line 44) | **No** — Q-2 |
| IN-15 | Original D-07 list of "stale WP4A rules vs AIB" | EWO `audit/consolidated/PEEP_Technical_Disagreement_Register.md` D-07 | **No** — Q-3 |
| IN-16 | Part M DDL residual; V.12 "Effects on Rev 3.0 Parts (to apply when Rev 3.1 is consolidated)" | `M_data.md` lines 64–72 (`platform.entity` without `tenant_id`); `V_tenancy_deployment.md` lines 301–312; `tasks/CL-07/RESULT_r1.md` CL-07-004 | Yes |
| IN-17 | p. 187 defect and the build procedure | `tasks/CL-01-02/evidence/BUILD_EVIDENCE.md` lines 30, 50; `docs/architecture/build/build.sh`; T.12 template in `registers/build_registers.py` lines 95–103; DOC-1 (PDFs not stored in Git) | Yes |
| IN-18 | Register sync tests | `tests/contracts/test_registers_in_sync.py` | Yes |

## 4. Change-sheet rows that can be stated from in-repo citations

WP4A wording below is taken only from the in-repo records cited. It has not been checked against the WP4A document (Q-2). "Status" is copied from the record; this packet approves nothing.

| Row | WP4A rule (as cited) | PEEP replacement | Decision / status as recorded | Enforced in code | Planned tests (existing → new) |
|---|---|---|---|---|---|
| W-01 | §16.3: `terminal_def.direction` and `domain_kind` NOT NULL | NULL when the package does not state them; never defaulted (the earlier loader/DDL default `PASSIVE` removed) | N-40, APPROVED (owner, 2026-12-05, `CL-11b/DECISIONS.md`); "recorded deviation" | `migrations/sql/0002_wp4a_knowledge.sql` lines 92–93; `src/peep/knowledge/loader.py` | `test_pr008_unstated_direction_is_stored_as_null` (direction only) → new: `domain_kind` NULL when unstated; catalog check that neither column has a DEFAULT; stated value stored unchanged |
| W-02 | §16.3: `switching_state_def.output_connection` NOT NULL | NULL allowed only for PROHIBITED states (WP4A §17.1 SHOOT_THROUGH has no output) | N-31, APPROVED | 0002; loader | `test_cx_d002_state_without_output_is_refused_before_any_row` (negative) → new positive: PROHIBITED state without output publishes |
| W-03 | §16.3: instance key `(design_object, terminal_def)` | Terminal index is part of the instance keys (`AC[p]` = three terminals) | N-32, APPROVED | 0002, 0003 | `test_r01_one_net_per_terminal`, `test_r01_terminal_outside_the_objects_type_is_impossible` → new: three indexed AC terminals on one object coexist; a duplicate (object, terminal, index) is refused. Also erratum for Rev 3.0 F.3 T-1 (§7 F-2) |
| W-04 | §16.3: DESIGN_WIDE value as `context_id IS NULL` | Explicit context row of kind DESIGN_WIDE; `context_id` NOT NULL | GB-03, APPROVED (DCP-001 §10) | `0004…sql` lines 148, 184, 213 | `test_r02_env_inv_001_and_design_wide` → new negative: a parameter value with NULL `context_id` is refused through the parameter service |
| W-05 | D4A-10: constraints in WP4A's own expression syntax | Neutral JSON AST, one evaluator | RC-022; OD-01a / DR-046, DR-016 APPROVED | `contracts/schemas/domain/constraint_definition.schema.json`, `expression_ast.schema.json`; loader | new: a constraint or applicability given as a WP4A-style text expression fails schema validation (PACKAGE_SCHEMA_INVALID); an AST node passes |
| W-06 | §11.1: constraint = lhs / comparator / rhs | Adds a `predicate` form for boolean-only constraints (interlocks) | N-06, APPROVED (`CL-07/DECISIONS.md`) | constraint schema | contract examples `interlock_predicate.json` (valid), `both_forms.json` (invalid). Extension, not supersession; inclusion depends on Q-3 |
| W-07 | TC-05: k_mod = 0.612 (SPWM), 0.707 (SVPWM) | Exact √3/(2√2), 1/√2 | RC-028 (source REJECTED), RC-031; Part F F.8 line 133 labels the correction **PROPOSED**; no owner approval found → Q-6 | `worksheets/peep_methods.py` (golden TV-G04-001 = 677.69 V); TC-05 is not yet in any package (omitted until WP5, `CL-11b/RESULT_r1.md`) | golden worksheet vector (existing) → new: sweep test that no package or constraint file uses the rounded literals for k_mod |
| W-08 | §12.2 sample with a direct P → N transition (in conflict with its own rule) | P → Z → N; at most one gate change per transition; nothing into or out of PROHIBITED | D-08, N-43, APPROVED | loader semantic validation | `test_pr007_fixture_transitions_follow_d08`; R-07 mutation "direct P to N transition (D-08)" (`test_knowledge.py` line 308). Both sides exist |
| W-09 | §16.5: index-domain values "resolve from configuration" | Configuration, else the package's declared default, else IDX_UNRESOLVED | N-47, APPROVED ("Use package default") | `src/peep/design_model/structure.py` | `test_r05_missing_index_domain_value_is_idx_unresolved` (negative) → new positive: no configuration value, package default {A,B,C} used, and recorded in the stage root (N-51) |

**Candidate rows: classification needed (Q-3).** These are recorded refinements or AIB-over-WP4A changes. The WP4A wording they replace is not in the repo:
- C-01: path sigils (AIB §5.3, A-46) over WP4A path notation.
- C-02: terminal rules T-1…T-4 (AIB §10.3).
- C-03: evaluator ownership AP-08 (graph checks in WP4A code, expressions only through I-6).
- C-04: net identity after binding (DR-019 / GC-03, N-44/N-88); F.5 had "WP4A owner to decide".
- C-05: N-33 file-format grammar (WP4A §17 "examples without a grammar").
- C-06: N-34 structure-hash closure rule (WP4A §17 "structure, states, constraints, bindings").
- C-07: fixture representation (stage nature POWER, `AC[p]`, `MID[p]`, PR-013).
- C-08: GC-04 / GC-05 (GATE ports on the stage; TH_CASE NOT_CONNECTED, no thermal ports in S1).
- C-09: N-53 (bind, then check). This is consistent with WP4A §16.5, so probably not a row.

## 5. Deliverables

1. `docs/decisions/CS-001_WP4A_Change_Sheet.md`. The name and folder are proposed, mirroring DCP-001. Contents: rows W-xx (and C-xx per Q-3), columns as in §4 plus "Test IDs", and a status legend saying the sheet records decisions and approves none.
2. `tests/db/test_wp4a_change_sheet.py`: the new regression tests in §4. Each docstring starts with its row ID.
3. `tests/contracts/test_wp4a_change_sheet_index.py`: a meta-test that parses CS-001. It checks that every row marked "enforced in code" names at least one positive and one negative test that exists, and that every test named cites its row. It also checks that rows marked prose-only name a register row ID that exists in `register_data.RECON`.
4. `docs/architecture/registers/register_data.py`:
   - D-16 corrections to RC-003, 006, 029, 030, 033, 035, 046, in the form chosen in Q-5;
   - new erratum rows RC-062… for the §S.1 mapping corrections, the Part M DDL residual (per Q-4), Rev 3.0 F.3 T-1 / F.3 terminal identity (W-03), and the RC-028/RC-031 section citation (§7 F-1);
   - the regenerated `T_governance.md`, `Y_appendix_A.md`, CSVs and xlsx.
5. T.12 revision-history rows in `build_registers.py`: the missing 3.1-delta row (§7 F-3) and a CL-04b errata row, both PROPOSED. Plus the layout fix for p. 187 (in `build/post.py` or the table source; how is decided during the work).
6. `tasks/CL-04b/evidence/BUILD_EVIDENCE.md`: master build page count, low-text page list, diagram count, same method as CL-01-02. PDFs are not committed (DOC-1).
7. `tasks/CL-04b/RESULT_r1.md` with the requirement checklist and the 5-point self-check; later `DECISIONS.md`.

## 6. Acceptance criteria

1. AC-01: CS-001 has one row for every item in §4 W-01…W-09 and, per Q-3, the C-xx rows or a stated exclusion for each. N-40 is present with the owner's words ("Recorded deviation from WP4A §16.3 (NOT NULL)"), word for word.
2. AC-02: every row quotes its WP4A rule only from a cited location (the WP4A section via a named repo record, or the WP4A text if Q-2 supplies it). Rows whose WP4A wording is not verified say so.
3. AC-03: every row enforced in code has at least one positive and one negative test. The tests go through the loader, service or database, not hand-called helpers. Each new negative test is shown to fail when the rule is reverted (for example, temporarily restoring `DEFAULT 'PASSIVE'`), and the RESULT reports this.
4. AC-04: the meta-test (deliverable 3) passes, and fails when a row's test name is removed or misspelt (shown in RESULT).
5. AC-05: no row shows a replacement as APPROVED unless an owner record is cited. W-07 shows the status Q-6 gives it.
6. AC-06: each D-16 row correction cites the lineage-comparison item that requires it (IN-13). No correction is made without one. Prose-only checks: the reviewer compares each corrected row against the cited lineage item.
7. AC-07: each §S.1 mapping correction is an erratum row with location, the old statement, the correction and the lineage citation. `S_roadmap.md` is unchanged unless Q-4 says otherwise.
8. AC-08: the Part M residual is closed as Q-4 decides. For errata only: an RC row names `M_data.md` M.3/M.4 `platform.entity` and every other pre-tenancy table sketch found by a sweep, and points to V.3 rule 4, V.12, and migrations 0001/0006.
9. AC-09: generated files match `register_data.py` (`tests/contracts/test_registers_in_sync.py` green). No status word other than those in the Appendix A legend.
10. AC-10: master build (`docs/architecture/build/build.sh`): no page under 25 words except diagram pages; 0 unresolved references; diagram count unchanged (34). Evidence in deliverable 6.
11. AC-11: `PEEP_REQUIRE_DB=1 pytest -q` and `ruff check src tests migrations` pass locally and in CI. No production-code change, or any change is listed and justified.
12. AC-12: RESULT_r1 has the requirement checklist (§8 below, filled in) and the 5-point self-check, including a sweep for other unlisted WP4A deviations (grep "WP4A" with "deviation|discrepancy|NOT NULL|superseded" across `tasks/`, `migrations/`, `contracts/`, `src/`).

## 7. Found while drafting (proposed for this task; the reviewer may contest)

| ID | Finding | Proposed treatment |
|---|---|---|
| F-1 | RC-028 and RC-031 say the k_mod correction is "applied in F.10" / "F.10 table". The text is in **F.8** (`F_topology.md` line 133, under "## F.8 Constraints shipped with topologies"); F.10 is topology validation | Correct the RECON section reference (generated Appendix A) |
| F-2 | Rev 3.0 F.3 T-1 states PK `(design_object_id, terminal_def_id)` on `net_membership`, and line 36 says a terminal is identified by (design object, terminal definition). N-32 (APPROVED) adds the terminal index | Erratum row (Part F is not generated) |
| F-3 | T.12 (generated by `build_registers.py`) ends at 3.0. The front-matter history (`00_front.md`) has a 3.1-delta row | Add the row to the T.12 template; check the effect on p. 187 |
| F-4 | RC-055 consequence says "Erratum logged for task CL-04". CL-04 was split into part 1 (CL-03-06) and part 2 (this task) | Check only; change the text if Q-5 allows in-place edits |

## 8. Requirement checklist (skeleton, filled in at RESULT)

| Req | Rule | Source | Planned file | Planned test / check |
|---|---|---|---|---|
| R-01 | WP4A change sheet listing each superseded rule | DCP-001 §7 D-07 | CS-001 | AC-01, meta-test |
| R-02 | Regression test per superseded rule | DCP-001 §7 D-07 | `tests/db/test_wp4a_change_sheet.py` | W-01…W-09 tests; AC-03 |
| R-03 | N-40 listed as a recorded deviation from WP4A §16.3 | `CL-11b/DECISIONS.md` line 10 | CS-001 W-01 | W-01 tests; word-for-word check |
| R-04 | Appendix A corrections RC-003, 006, 029, 030, 033, 035, 046 | DCP-001 §7 D-16 | `register_data.py` | AC-06. **Owner question Q-1** (content unknown) |
| R-05 | S.1 mapping corrections | DCP-001 §7 D-16 | `register_data.py` (errata) | AC-07. **Owner question Q-1** |
| R-06 | M_data.md pre-tenancy keys | CL-07-004; `CL-03-06/RESPONSE_r2.md` | `register_data.py` or `M_data.md` | AC-08. **Owner question Q-4** |
| R-07 | p. 187 layout fix | CL-CL0102-006; `CL-03-06/RESULT_r1.md` | build / T.12 | AC-10 |
| R-08 | Rev 3.0 text corrected by errata, not edited | DCP-001 §8 | `register_data.py` | AC-07/08; diff shows no Rev 3.0 Part edits except generated files |
| R-09 | Nothing APPROVED without the owner; UNKNOWN never defaulted | CLAUDE.md | all | AC-05; W-01 |
| R-10 | Generated registers in sync | `test_registers_in_sync.py` | regenerated files | AC-09 |
| R-11 | Original D-07 list fully covered | EWO disagreement register D-07 | CS-001 | **Owner question Q-3** (source not in repo) |

## 9. Owner questions (answer before work starts)

**Q-1. Where do the D-16 corrections come from?**
DCP-001 names the rows (RC-003, 006, 029, 030, 033, 035, 046) and "the S.1 mapping corrections", but not what is wrong with them. That is in the lineage comparison Rev 0.1, in the private EWO repository, which this session cannot read.
- (a) Give the task read access to the EWO repo, or copy the relevant lineage sections into `tasks/CL-04b/evidence/`.
- (b) State the corrections yourself.
- (c) Do the change sheet now (R-01…R-03, R-06…R-10) and move D-16 to a follow-up task when the source is available.

Impact: without (a) or (b), R-04 and R-05 cannot be done without guessing, which the rules forbid.

**Q-2. WP4A source text.**
The WP4A document is not in the repo. Every WP4A rule in the sheet would be quoted second-hand, from the task records that cite it.
- (a) Make WP4A available to the task (attach it; it does not have to be committed).
- (b) Accept second-hand citations, with each row marked "WP4A wording not verified".

Impact: under (b), neither the pre-reviewer nor Codex can check that a row states WP4A correctly.

**Q-3. What counts as a "superseded WP4A rule"?**
- (a) Only rules where a record says PEEP departs from WP4A text (W-01…W-09).
- (b) (a) plus the recorded refinements and gap-fills (C-01…C-09).
- (c) The full original D-07 list from the EWO disagreement register (needs access, as in Q-1a).

Impact: (a) is smallest and fully sourced. (b) adds roughly 6–9 rows, several of them prose-only. (c) is the only option that proves D-07 is complete.

**Q-4. Part M residual and Rev 3.1 consolidation.**
Part V.12 says its changes are "to apply when Rev 3.1 is consolidated". CL-01-02 asked whether to consolidate (`RESULT_r1.md` line 103), and no decision is recorded. DCP-001 §8 says Rev 3.0 text is not edited.
- (a) Errata rows only (consistent with §8; small).
- (b) Consolidate Rev 3.1 now: apply V.12 and the Part U cross-references to Parts C, M, N, Q, R and S. Large; probably its own task.
- (c) Edit only the M.3/M.4 DDL sketch.

**Q-5. How to correct an Appendix A row.**
Appendix A is generated from `register_data.py`.
- (a) Edit the row in place, with the reason noting "corrected in CL-04b, lineage <item>". Git keeps the old text.
- (b) Keep the row and add a superseding erratum row (RC-062…).

Impact: (a) keeps one row per subject, and the many references to these IDs stay valid. (b) keeps the original visible in the document but doubles rows.

**Q-6. Status of the k_mod correction (W-07).**
Part F labels it PROPOSED (RC-031), and I found no owner approval in any DECISIONS file.
- (a) Approve it now.
- (b) Keep it in the sheet as PROPOSED.

Impact: under (b), the W-07 regression test guards a proposal, not a decision.

After the work (not blocking): the owner records the new D-07 and D-16 states in DCP-001 §7. The proposal will be "D-07 Closed" and "D-16 Closed" when the sheet, tests and corrections are merged.

## 10. Risks

- Sources missing (IN-13, IN-14, IN-15). Without them the task runs partly on second-hand citations, or only partly, depending on Q-1 to Q-3.
- Scope creep into a full Rev 3.1 consolidation (Q-4 b).
- Regression tests that duplicate existing tests. Mitigation: cite existing tests and add only the missing side; the meta-test enforces the mapping.
- A regression test may reveal that a recorded rule is not actually enforced. Mitigation: report it to the owner before fixing; no silent behaviour change.
- The p. 187 fix is fragile. Any register or T.12 change moves page breaks, so it is checked only on the final build.
- Status words: corrected rows must keep the Appendix A legend (the S1-CX finding PR-S1CX-103 class).

## 11. Estimated effort

- With Q-1 a or b, Q-2 b, Q-3 a or b, Q-4 a, Q-5 a: about 1–1.5 author days, then step 6a review rounds.
  - Change sheet and 9–15 tests: about 0.5 day.
  - Register corrections and errata: about 0.3 day.
  - Build fix and evidence: about 0.2 day.
  - RESULT and self-check: about 0.2 day.
- Q-4 b would add several days and should be a separate task.
- Q-1 c removes about 0.3 day here and creates a follow-up task.

## Revision 0.2 (2026-12-06, after the owner's answers)

The packet text above is otherwise unchanged from the approved draft (`c796de1`). The owner's answers (`DECISIONS.md`) change it as follows:

- **Q-1/Q-2 (EWO access).** IN-13, IN-14 and IN-15 are now available, read-only, at `/home/claude/engineering-workflow-orchestrator`. WP4A is quoted from the PDF with page and section; no PDF is committed. Rows are no longer marked "WP4A wording not verified" (AC-02).
- **Q-3 (departures + refinements).** Scope is W-01…W-09 and C-01…C-09; C-09 is excluded with a reason. Checking the full D-07 list (disagreement register, consolidated assessment, Claude review F-07, AIB Appendix A §A.5) added rows W-10…W-18. A sweep of the WP4A §16.3 DDL against the migrations added W-19 (bindable supertable → entity registry). The sheet has a D-07 coverage table. C-01 and C-02 are partly absorbed by W-12 and W-10 but are kept as rows.
- **Q-4 (correction rows only).** R-06 is done by erratum RC-065; `M_data.md` is untouched.
- **Q-5 (in place).** R-04 rows are corrected in place, the reason noting "corrected in CL-04b, lineage C-01/V-03". The same defect class was swept: RC-040 (cites the non-existent v2.3 §16), RC-028 and RC-031 (cite F.10 instead of F.8).
- **Q-6 (approve exact values).** W-07 is recorded as APPROVED in RC-028, RC-031 and erratum RC-067. The approval is pinned by a test of the Consequence column, because the RECON Status column is the source statement's status, not the owner's.
- **Numbering.** New register rows start at RC-063 (RC-062 is taken on `task/S2-entry`), so the numbers may need renumbering at merge.
- **Deliverables 1–4.** Delivered as `docs/decisions/CS-001_WP4A_Change_Sheet.md`, `tests/db/test_wp4a_change_sheet.py`, `tests/contracts/test_wp4a_change_sheet_rules.py` (rules that need no database) and `tests/contracts/test_wp4a_change_sheet_index.py`.
