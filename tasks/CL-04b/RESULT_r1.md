# Result report — CL-04b — round 1

Fields follow the EWO author-report contract (EWO design §8.2). This report makes claims; it approves nothing.

| Field | Value |
|---|---|
| Task ID | CL-04b (WP4A change sheet D-07; Appendix A and S.1 corrections D-16; carried-over residuals) |
| Round | 1 |
| Branch / head commit | `task/CL-04b` at `f266e5a` (deliverables). This report is added in the next commit |
| status | COMPLETED, with four owner questions (none blocks the merge of what is built) |
| CI result on head commit | GitHub Actions `ci` run **47653604428** on `f266e5a`: success. Earlier deliverable commit `8c68d37`: run 47653140138, success |
| Tests (local, PostgreSQL 16, own cluster) | `PEEP_REQUIRE_DB=1 pytest -q`: **824 passed** (main had 749: +75). `ruff check src tests migrations`: clean |

## summary

- **WP4A change sheet.** `docs/decisions/CS-001_WP4A_Change_Sheet.md` has 27 rows:
  - W-01…W-19 are departures from WP4A text;
  - C-01…C-08 are refinements or gap-fills;
  - C-09 is excluded, with the reason stated.
- **Sources.** Every row quotes WP4A from the PDF with page and section, gives the deciding record and its status, and names its positive and negative tests.
- **D-07 coverage.** A coverage table maps every item of the original D-07 list to a row:
  - disagreement register;
  - consolidated assessment;
  - Claude Rev 3.0 review F-07;
  - AIB Appendix A §A.5, A-43…A-52.
- **Regression tests.** 75 new test cases across the three new files, parametrised cases counted separately: the regressions plus the sheet/test index. A meta-test keeps the sheet and the tests in step.
- **D-16.** RC-003, 006, 029, 030, 033, 035 and 046 are corrected in place from the lineage comparison (C-01/V-03) and the v2.3 PDF (owner Q-5). The same defect class was swept and corrected in RC-028, RC-031 and RC-040.
- **Errata.** RC-063 (S.1 mapping) and RC-064 (v2.3 document ID) record the S.1 and citation corrections. RC-065 covers the Part M residual (owner Q-4: correction rows only). RC-066 covers the Part F terminal-identity text (N-32). RC-067 records the Part F k_mod status (owner Q-6). RC-068 points from Appendix A to CS-001.
- **k_mod.** The exact coefficients are recorded as APPROVED (owner, 2026-12-06) in RC-028, RC-031 and RC-067, and pinned by a test.
- **p. 187.** The defect is gone in the current build (232 pages, no low-text page). The fix is incidental, not a layout change; see the evidence file.

## files_changed_claimed

| Path | Change |
|---|---|
| `docs/decisions/CS-001_WP4A_Change_Sheet.md` | New: change sheet, D-07 coverage table |
| `tests/db/test_wp4a_change_sheet.py` | New: database regressions (W-01…W-04, W-09, W-11…W-16, C-04) |
| `tests/contracts/test_wp4a_change_sheet_rules.py` | New: regressions without a database (W-05, W-07, C-03) |
| `tests/contracts/test_wp4a_change_sheet_index.py` | New: sheet/test index; D-16 in-place note (Q-5); k_mod approval pin (Q-6) |
| `docs/architecture/registers/register_data.py` | RC-003, 006, 028, 029, 030, 031, 033, 035, 040, 046 corrected in place; RC-063…RC-068 added |
| `docs/architecture/registers/build_registers.py` | T.12: rows "3.1-delta (draft)" and "Register corrections (draft)" |
| `docs/architecture/src/Y_appendix_A.md`, `T_governance.md`, `PEEP_Registers.xlsx`, `registers/csv/Reconciliation.csv` | Regenerated |
| `tasks/CL-04b/TASK_PACKET.md` | Status APPROVED (owner, 2026-12-06); Revision 0.2 note |
| `tasks/CL-04b/DECISIONS.md` | Owner answers Q-1…Q-6, word for word as relayed |
| `tasks/CL-04b/evidence/BUILD_EVIDENCE.md` | Master build checks (AC-10) |

No production code, migration or Rev 3.0 Part text (other than generated files) was changed.

## acceptance_criteria

| AC | Met? | Evidence |
|---|---|---|
| AC-01 | Yes | CS-001 has W-01…W-09 and C-01…C-08, and C-09 is excluded with a reason (Q-3). N-40 is quoted word for word in W-01 (`test_n40_is_listed_with_the_owners_words`) |
| AC-02 | Yes | Each row quotes the WP4A PDF with its page (checked by the index test: a quotation and a `pNN` page in every WP4A cell). With the PDF available (Q-2), no row is marked "not verified" |
| AC-03 | Yes, for every row enforced in code | Positive and negative tests per row (`test_rows_enforced_in_code_have_existing_positive_and_negative_tests`, 27 cases). Revert proofs run locally, each restored afterwards: (1) `DEFAULT 'PASSIVE'` restored in 0002 → `test_w01_direction_and_domain_kind_have_no_default_and_no_not_null` fails; (2) `context_id` made nullable in 0004 → `test_w04_…` fails; (3) P5 made blocking on STRUCTURE_UNDETERMINED → `test_w11_working_freeze_…` fails; (4) a rounded `0.612` put in a contract fixture → `test_w07_no_package_…` fails. Rows that cite only existing tests (W-06, W-08, W-10, W-17, W-19, C-01, C-02, C-05…C-08) were not revert-proved here; those tests were proved in their own tasks. W-18 is "not in S1": no test, stated in the row |
| AC-04 | Yes | The index test passes, and fails (2 failures) when a row's test is removed or a test name is misspelt; both shown locally, then restored |
| AC-05 | Yes | Each Decision cell cites its record and status. W-07 is APPROVED by Q-6. Items PROPOSED in their source say so (DR-009, DR-021, RC-063 mapping) |
| AC-06 | Yes | Each corrected RC row quotes v2.3 with section and page and notes "corrected in CL-04b, lineage C-01/V-03" (`test_d16_rows_are_corrected_in_place_with_the_lineage_item`). RC-029 was re-read in v2.3 pp53, 109 and 111, because the lineage marks it "not re-read" |
| AC-07 | Yes | RC-063 (S.1 mapping, citing lineage C-02 and v2.3 §15.9 p110) and RC-064 (document ID, lineage C-03). `S_roadmap.md` and `00_front.md` are unchanged |
| AC-08 | Yes | RC-065 lists M.3 and all 15 M.4 DDL sketches (sweep: 15 `CREATE TABLE`, 0 `tenant_id`) and points to V.3 rules 1–6, V.12, RC-059 and migrations 0001/0006. `M_data.md` is unchanged (Q-4) |
| AC-09 | Yes | `tests/contracts/test_registers_in_sync.py` passes. RECON status words are from the existing legend set |
| AC-10 | Yes | `tasks/CL-04b/evidence/BUILD_EVIDENCE.md`: 232 pages, no page under 25 words, 34 images, 0 "Error! Reference". The p. 187 tail disappeared because T.12 grew; no layout code changed (fragile) |
| AC-11 | Yes | 824 passed locally; ruff clean; CI run 47653604428 success. No production-code change |
| AC-12 | Yes | Requirement checklist and self-check below |

## Requirement checklist

| Req | Rule (source) | File | Test / check | Status |
|---|---|---|---|---|
| R-01 | "WP4A change sheet listing each superseded rule" (DCP-001 §7 D-07) | CS-001 | Index test; coverage table | Met |
| R-02 | "with a regression test per rule" (D-07) | `tests/db/test_wp4a_change_sheet.py`, `tests/contracts/test_wp4a_change_sheet_rules.py` | Per-row positive/negative; revert proofs (AC-03) | Met (W-18 not in S1, stated) |
| R-03 | N-40 "To be listed in the WP4A change sheet (CL-04b, register D-07)" (`CL-11b/DECISIONS.md`) | CS-001 W-01 | `test_n40_is_listed_with_the_owners_words`; W-01 tests | Met |
| R-04 | "the Appendix A corrections (RC-003, 006, 029, 030, 033, 035, 046)" (D-16) | `register_data.py` | `test_d16_rows_are_corrected_in_place_with_the_lineage_item` | Met |
| R-05 | "and the S.1 mapping corrections remain" (D-16) | RC-063, RC-040, RC-064 | Reviewer reads RC-063 against v2.3 §15.9 | Met; the corrected mapping is PROPOSED (OQ-4) |
| R-06 | CL-07-004 "`M_data.md` still shows pre-tenancy keys"; Q-4 "Correction rows only" | RC-065 | Register sync; sweep count | Met |
| R-07 | "the p.187 layout fix" (`CL-03-06/RESULT_r1.md`) | T.12 rows; evidence | AC-10 checks | Met (incidental, fragile) |
| R-08 | Rev 3.0 text corrected by errata (DCP-001 §8) | RC-063…RC-067 | `git diff --stat main` shows no edit to non-generated `src/*.md` | Met |
| R-09 | Nothing APPROVED without the owner; UNKNOWN never defaulted (CLAUDE.md) | all | AC-05; W-01 | Met |
| R-10 | Generated registers in sync | regenerated files | `test_registers_in_sync.py` | Met |
| R-11 | Original D-07 list covered (Q-3) | CS-001 coverage table | Index test (row set) | Met |

## Author self-check (5 points)

1. **Requirements against sources.** Each R-xx above quotes its source. WP4A, AIB, S1 and v2.3 wording in CS-001 and in the RC rows was checked against `pdftotext` output of the PDFs in the EWO repo (pages are PDF pages).
2. **Claims against code.** Every test named in CS-001 was checked to exist by the index test, which parses the sheet and the test files. Each status in a Decision cell was checked against the cited DECISIONS.md, DCP-001 or register row.
3. **Real paths.** The database tests go through the loader (`publish_package`), the structure, parameter and revision services, and the database catalog (for column and CHECK rules). Two direct-table attempts (W-13 grants) use the module role, as the module rule is a grant rule. The fixes are records, not code; the four revert proofs in AC-03 show that the new tests fail without the rules.
4. **Owner decisions word for word.** Q-1…Q-6 are in `DECISIONS.md` as relayed. N-40's words are pinned by a test.
5. **Defect-class sweeps.**
   - (a) Wrong v2.3 citations in RECON: RC-040 corrected (cites v2.3 §16). The same class exists in the ADR register (DR-002 alternative "48 deployable modules (v2.3)"); it was not edited, see OQ-3.
   - (b) Wrong Rev 3.0 section in RECON: RC-028 and RC-031 (F.10 → F.8) corrected.
   - (c) Unrecorded WP4A departures: grep of "WP4A" with deviation/discrepancy/NOT NULL/superseded/stale/conflict over `tasks/`, `migrations/`, `contracts/`, `src/`. Every hit is covered (N-40 W-01, N-31 W-02, PR-013 C-07, GB-03 W-04). A table-by-table comparison of WP4A §16.3 DDL with migrations 0002/0003 found one more departure, the bindable supertable, added as W-19.
   - (d) Display aliases in paths: found OQ-1.
   - (e) Pre-tenancy DDL in Part M: all 15 sketches listed in RC-065.

## finding_responses

No review findings yet (this is round 1). Author self-findings:

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| CL-04b-001 | MAJOR (owner question) | A configuration can put display aliases into paths: `instantiate` with `PHASE = ["U","V","W"]` gives `sys/inverter[1]/leg[U]` (reproduced locally on `8c68d37` with a throwaway test, not committed). This conflicts with AIB §5.3 rule 2 ("Index values are the canonical internal values of the index domain (A, B, C). Display aliases (U/V/W, L1/L2/L3) … never appear in paths") and with D-09 (APPROVED). N-47 (APPROVED) lets the configuration supply the values and does not limit them | Not fixed (packet: report before any fix). OQ-1 |
| CL-04b-002 | INFO | RC-018 states the SVPWM minimum as "586.89 V"; 415·√2 = 586.899 V, which rounds to 586.90 V (the register truncates). Found while writing the W-07 test | Not changed (outside the D-16 rows). For the owner or a later register task |
| CL-04b-003 | INFO | The p. 187 fix is incidental (see the evidence file) | Recorded |
| CL-04b-004 | INFO | New RC numbers RC-063…RC-068 may clash with rows added on other branches (RC-062 is on `task/S2-entry`; GD-01 may add rows) | Renumber at merge if needed; the index test and CS-001 cite RC-063/065/066/067 |

## verification_performed

| Kind | What | Evidence reference |
|---|---|---|
| UNIT_TEST_RUN | Full suite against PostgreSQL 16 (own cluster, port 5546) | 824 passed, 61 s |
| UNIT_TEST_RUN | CI | runs 47653140138 (`8c68d37`), 47653604428 (`f266e5a`) |
| UNIT_TEST_RUN | Revert proofs (AC-03, AC-04) | Local runs, files restored with `git checkout` |
| STATIC_REVIEW | WP4A, AIB, S1, v2.3 quotations against the PDFs | `pdftotext` of the EWO baseline/historical PDFs |
| BUILD | Master document build | `tasks/CL-04b/evidence/BUILD_EVIDENCE.md` |

## assumptions

- PDF page numbers are physical PDF pages, which is the same convention the lineage comparison uses.
- The corrected S.1 mapping in RC-063 is the author's reading of the v2.3 §15.9 exit intents. It is marked PROPOSED.

## open_questions

- **OQ-1 — display aliases from the configuration (CL-04b-001).**
  - Options:
    - (a) Limit index values to a set the package declares as canonical, so the configuration only selects among them and aliases stay a display attribute. This is a later code task, and the package format needs a "values" field next to "default".
    - (b) Accept that the configuration defines the canonical values for that design, and record it as a refinement of AIB §5.3.
    - (c) Defer to S4 (generalisation).
  - Impact: under (b), two designs may label the same phases differently in paths, which weakens cross-design path comparison. (a) changes N-47's scope.
- **OQ-2 — rest of lineage OD-F.** The lineage recommendation also asks for "a disposition for every WEAKENED or OMITTED row in §7": cybersecurity, Standards & Compliance, network segmentation and ER-001…012 (tenancy is covered by Part V). It also raises BOM phasing, C-06. DCP-001 D-16 names only the RC rows and S.1, so these were not done.
  - Options: (a) D-16 closes with this task; (b) a follow-up task records those dispositions.
- **OQ-3 — the same misattribution in the ADR register.** DR-002 "Alternatives" says "48 deployable modules (v2.3)", which is the RC-003 premise the lineage found false. DR-002 is APPROVED, so its text was not touched.
  - Options: (a) correct the alternative's wording only (record, not decision); (b) leave it.
- **OQ-4 — confirm the RC-063 S.1 mapping** (PROPOSED) and the new D-07/D-16 states in DCP-001 §7. Proposed: D-07 Closed and D-16 Closed when this branch is merged.

## human_decisions_required

| ID | Decision | Options | Recommendation | Blocking for |
|---|---|---|---|---|
| OQ-1 | Display aliases supplied by configuration | (a) canonical value set; (b) accept; (c) defer to S4 | (a), as a separate task | Nothing in CL-04b |
| OQ-2 | Remaining lineage OD-F dispositions | (a) close D-16 now; (b) follow-up task | (b) | D-16 closure state only |
| OQ-3 | DR-002 alternative wording | (a) correct; (b) leave | (a) | Nothing |
| OQ-4 | RC-063 mapping; D-07/D-16 states | confirm / amend | Confirm | DCP-001 §7 update |
