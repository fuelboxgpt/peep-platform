# RESULT r3 — S6-BOM fix round 2 (answers REV-S6-BOM-R2)

Builder, 2026-12-18. Branch `task/S6-BOM`; base of this round `5810d44`. All test data are FIXTURE.

## 1. Owner answers (18 Dec 2026), recorded in DECISIONS.md and the register
| Answer | Applied as |
|---|---|
| A-89 | the CSV export starts with one UTF-8 byte-order mark; `charset=utf-8` in the header |
| A-91 (PR-019) | an approval copied into a child draft counts only if it meets the child's mode rule; in Mode B: given by an APPROVER who is a person, who did not add it, on a record of that alternate; otherwise the alternate is UNAPPROVED in the child (`approval_record_id` NULL). In the copy (`bom.revision_port.copy_rows`) and in the database (trigger on INSERT and UPDATE) |
| A-92 | APPROVER alone approves in Mode B; N-14 is APPROVED |
Register: OI-251 text and ADR-107 row/text updated; registers rebuilt, no duplicate IDs.

## 2. Per-finding table
| Finding | Status | What was done | Test | Re-plant |
|---|---|---|---|---|
| PR-019 (MAJOR) copy bypasses A-84 | FIXED (A-91) | SQL function `bom.alternate_approval_problem` is the one rule (record exists, is for that main part and alternate, approver is not the adder, holds APPROVER, is a person); `copy_rows` copies a failing approval as UNAPPROVED; trigger `tr_modeb_alternate` refuses a violating INSERT or approval change; `content.serialise(copied_to=)` + `_verify_copy` compare the copy as copied (otherwise the platform's copy verification refused the intended difference, N-19) | `test_an_approval_copied_into_a_mode_b_child_counts_only_if_it_meets_the_mode_b_rule[True/False]`: Mode A approval by the adder, variant set to Mode B, child: UNAPPROVED and ALTERNATE_UNAPPROVED fires; a valid independent approval survives with the same record; a person without APPROVER lapses; the parent stays APPROVED; direct SQL INSERTs and UPDATEs refused | KILLED (rows 1-9 of section 3) |
| PR-020 DR-023 closure gate | FIXED | gate `S6 entry` as the register | `tests/contracts/test_registers_in_sync.py::...[DR-023]`; `pytest -q tests/contracts tests/golden tests/api/test_api_contract.py`: `1 failed, 1423 passed, 1 skipped`, the one failure is the known `test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` (also on base 3278c2f). `test_the_real_decision_register_is_summarised` passes here (it failed identically on base only in the reviewer's environment) | KILLED (row 19) |
| PR-021 reuse the independence check and code | FIXED | adder case raises REVIEW_INDEPENDENCE_VIOLATION in the service and in the trigger; missing role, person or record stays APPROVAL_POLICY_VIOLATION (N-20) | `test_mode_b_alternate_is_approved_by_an_approver_who_did_not_add_it` (HTTP 403 REVIEW_INDEPENDENCE_VIOLATION and the same code from the database) | KILLED (rows 10, 11) |
| PR-022 three survivors | FIXED | tests: undecided line on side B makes the cost incomplete (delta, design and price change null); an effectivity that evaluates to an error (E) is listed in `not_evaluated_b`, not left out; page shows E as an error; the list is labelled "UNKNOWN or in error" | `test_cost_is_incomplete_for_an_undecided_line_on_side_b_and_for_an_error_line`; vitest "shows a line whose effectivity is an error as an error..." and the extended first test | KILLED (rows 14, 15, 20) |
| PR-023 stale BOM cost | FIXED | `cost.stale_a/stale_b`; `complete` false (no delta) when either BOM is stale; the page says "This BOM is out of date" in the cost box | `test_the_cost_of_a_stale_bom_says_so_and_is_not_complete`; vitest "says when the cost is of an out-of-date BOM" | KILLED (rows 12, 13, 21) |
| PR-024 (OBS) NBSP etc. | FIXED | `_safe_cell` looks through all leading white space (NBSP, U+3000, newline, CR LF), text cells are otherwise untouched; the byte-order mark is A-89 | `test_export_csv_is_injection_safe_and_marks_unknown`; `test_export_starts_with_a_utf8_byte_order_mark_and_keeps_special_characters` (µ, °, ±, Ω, ü survive, one mark only, two exports byte-identical) | KILLED (rows 16, 17) |
| PR-025 (OBS) trigger holes | FIXED | the approval must belong to that alternate (same main part and alternate part); `added_by` cannot change (UPDATE refused) | same A-91 test (cases: record of another alternate, record of another main part, no record, `added_by` update) | KILLED (rows 4, 5, 6) |
| PR-026 (OBS) function owner | FIXED | the three functions are owned by `peep_integrity` (grant create, alter owner, revoke create, as 0029) | `test_the_mode_b_functions_are_owned_by_peep_integrity_like_the_other_ones` | KILLED (row 18) |
| PR-027 (OBS) own main part as alternate | RECORDED, unchanged (N-17); ALTERNATE_UNAPPROVED still blocks release | — | — | — |
| Shared-test CI fixes (S7-CAT) | DONE | `snapshot_id` added to the 404 sweep's name list and `{kind}` filled with `ENGINEERING`; the `("0031",)` assertion replaced byte-identically with the text of task/S7-CAT 9e36d1a (`ScriptDirectory.from_config(cfg).get_current_head()`) | both pass: see section 4 | — |

Decision for the owner to confirm (N-19): "meets the Mode B rule" is judged at copy time with the roles the approver holds then; the role at approval time is not recorded. An approver whose APPROVER role was removed later has the approval lapse in a Mode B child.

## 3. Planted defects (fresh `git archive HEAD | tar -x` per defect; `PEEP_TEST_DSN` set)
| # | Defect | Result | First failing test |
|---|---|---|---|
| 1 | copy: Mode B downgrade off (`if False`) | KILLED | test_an_approval_copied_into_a_mode_b_child...[True] |
| 2 | database: trigger only on UPDATE (no INSERT) | KILLED | same |
| 3 | verification: `_lapsing` gives nothing (copy differs from parent, COPY_VERIFICATION_FAILED) | KILLED | same |
| 4 | approval record may be for another alternate | KILLED | same |
| 5 | approval record may be for another main part | KILLED | same |
| 6 | `added_by` may change | KILLED | same |
| 7 | database: adder check off | KILLED | same |
| 8 | database: APPROVER role check off | KILLED | same [False] |
| 9 | (first try: `AND (false OR OLD.status ...` is an equivalent change: OLD is NULL on INSERT, so the check still runs; replaced by row 2) | equivalent | — |
| 10 | service: wrong code for the adder (APPROVAL_POLICY_VIOLATION) | KILLED | test_mode_b_alternate_is_approved_by_an_approver_who_did_not_add_it |
| 11 | database: wrong code for the adder | KILLED | same A-91 test |
| 12 | cost: stale BOM still complete | KILLED | test_the_cost_of_a_stale_bom_says_so_and_is_not_complete |
| 13 | cost: `stale_a` always false | KILLED | same |
| 14 | cost: side-B undecided line ignored | KILLED | test_cost_is_incomplete_for_an_undecided_line_on_side_b_and_for_an_error_line |
| 15 | cost: E lines left out (only U listed) | KILLED | same |
| 16 | CSV: only ASCII spaces looked through | KILLED | test_export_csv_is_injection_safe_and_marks_unknown |
| 17 | CSV: no byte-order mark | KILLED | test_export_starts_with_a_utf8_byte_order_mark_and_keeps_special_characters |
| 18 | `tr_modeb_alternate` left owned by peep_owner | KILLED | test_the_mode_b_functions_are_owned_by_peep_integrity_like_the_other_ones |
| 19 | DR-023.md gate back to `S6-BOM` | KILLED | tests/contracts/test_registers_in_sync.py::test_adr_file_status_and_gate_match_the_register[DR-023] |
| 20 | UI: E shown as "in this variant" | KILLED | bom.test.tsx (two tests) |
| 21 | UI: stale-cost notice removed | KILLED | bom.test.tsx "says when the cost is of an out-of-date BOM" |
| 22 | A-92: approve requires AUTHOR (`if True`) | KILLED | test_mode_b_alternate_is_approved_by_an_approver_who_did_not_add_it |
All meaningful plants KILLED; none SURVIVED. Script `/tmp/plantr2/run_r3.sh`, copies `/tmp/plant-r2-r3-*`.

## 4. Runs on the final tree (`PEEP_TEST_DSN=postgresql://postgres:postgres@localhost:5432/postgres`, `PYTHONPATH=<wt>/src:<wt>`)
| Command | Real output |
|---|---|
| `pytest -q tests/db/test_s6bom_api.py tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id "tests/db/test_ph05_stage_r1_fix1.py::test_p5_an_upgrade_from_0030_names_the_asil_writers_of_existing_tag_changes_as_authors"` | `40 passed in 229.66s (0:03:49)` |
| `pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` | `1 failed, 1423 passed, 1 skipped in 145.27s`; the one failure is `test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` (known; also on base) |
| `cd ui && npx tsc --noEmit`, `npx eslint .`, `npx vitest run` | clean, clean, `Test Files 9 passed (9)`, `Tests 228 passed (228)` |
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| register duplicates | `ADR [] OPEN [] RECON []` (registers rebuilt) |
| migration chain | one head; the upgrade from 0030/0031 to head runs inside the p5 test above (0038 edited in place, see N-15) |
Full suite not run locally (ADR-091); CI runs it.

## 5. Shared-file edits added this round
`src/peep/revision/content.py` (`serialise(..., copied_to=None)`), `src/peep/revision/service.py` (one line in `_verify_copy`), `tests/db/test_s2st_api.py` (404 sweep names), `tests/db/test_ph05_stage_r1_fix1.py` (head assertion, as S7-CAT 9e36d1a: expect an identical hunk, no conflict), `migrations/sql/0038_s6bom_bom.sql` (edited in place again), `ui/src/api.ts` (`BomCost.stale_a`), register rows OI-251 and ADR-107 with rebuilt files.

## 6. Lessons checked
LS-01 (every change planted), LS-03 (serialise vs copy), LS-07 (ADR-107, register, DECISIONS swept), LS-10 (E is never F), LS-11 (every number above was run), LS-14 and LS-17 (the copy path was the neighbour of the A-86 fix; now closed in service and database), new LS-23: a record copied into a child draft carries its approval only if it meets the child's mode rule; an approval or waiver names what it approves and lapses when that changes; every release-exception route applies the Mode B role rule.

## 7. Round-3 fixes (answers REV-S6-BOM-R3, ACCEPT_WITH_OBSERVATIONS)
Date correction: owner answers A-89, A-91, A-92 and A-95 were given on 18 Dec 2026; the dates in DECISIONS.md, this file and the register rows are corrected (section 1 above and the heading read 18 Dec). The wording "closed in service and database" in the PR-025 row of section 2 is replaced by this section: the database path is closed by PR-028 below.

| Finding | Fix | Test | Re-plant |
|---|---|---|---|
| A-95 | N-19 recorded APPROVED (owner A-95): the APPROVER role is judged at copy time | DECISIONS.md | n/a |
| PR-028 (MINOR) a row changed behind the service counted APPROVED | `validate` in Mode B asks `bom.alternate_approval_problem` for every APPROVED alternate; a failing one gives ALTERNATE_UNAPPROVED ("no approval record that meets the rules of this revision"). The trigger also re-checks when the line or the alternate part of an APPROVED row changes (N-22) | `test_a_row_changed_behind_the_service_is_not_counted_approved_in_mode_b`: direct updates as `peep_bom` of the alternate part, of the line, and of the approval record are refused (APPROVAL_POLICY_VIOLATION); a direct change of the line's main part is accepted by the database but the release check then reports the alternate (2 ALTERNATE_UNAPPROVED, was 1) | validate reads status only: KILLED; trigger without line clause: KILLED; without alternate-part clause: KILLED |
| PR-029 (MINOR) P1 | record swap on an APPROVED row re-checked | same test (`approval_record_id` set to the record of another main part is refused) | trigger without the record clause: KILLED |
| PR-029 P4 | PERSON check | `test_an_approval_by_a_non_person_approver_does_not_survive_the_copy_into_mode_b` (a SERVICE account holding APPROVER approves in Mode A; in the Mode B child the alternate is UNAPPROVED) | rule without the PERSON check: KILLED |
| PR-029 P15 | `stale_b` reports side B | `test_cost_of_a_fresh_a_and_a_stale_b_flags_only_side_b` (`stale_a` false, `stale_b` true, not complete) | `"stale_b": a.stale`: KILLED |
| PR-031 (OBS) | `_safe_cell` looks through white space, U+FEFF, zero-width characters (U+200B-U+200D, U+2060) and treats full-width ＝ ＋ － ＠ as formula starts | `test_export_csv_is_injection_safe_and_marks_unknown` (cells `\ufeff=1+1`, `\u200b@x`, `＝1+1`, ` \u200b＋2`, `－3`, `＠y`; plain text untouched) | without full-width ＝: KILLED; without U+FEFF: KILLED |
| PR-030 (OBS) | owner question answered (A-95) | — | — |

8 of 8 round-3 plants KILLED (script `/tmp/plantr2/run_r4.sh`).

Runs on the final tree (`PEEP_TEST_DSN` set, `PYTHONPATH=<wt>/src:<wt>`): `pytest -q tests/db/test_s6bom_api.py tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id tests/db/test_ph05_stage_r1_fix1.py::test_p5_an_upgrade_from_0030_... tests/db/test_revision.py` gave `74 passed in 258.80s (0:04:18)`; UI `tsc` and `eslint` clean, vitest `Test Files 9 passed (9)`, `Tests 228 passed (228)`; ruff `All checks passed!`; `openapi: up to date`; registers rebuilt. `tests/contracts tests/golden` last run in round 2 (`1 failed, 1423 passed, 1 skipped`, the known plan test); re-run after this round: `1 failed, 1423 passed, 1 skipped in 135.44s` (only the known plan test).
