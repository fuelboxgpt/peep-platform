# RESULT r2 — S6-BOM fix round 1 (answers REV-S6-BOM-R1)

Author: builder, 2026-12-18. Branch `task/S6-BOM`. Base of this round: `d0310df`. All test data are FIXTURE.

## 1. Owner answers applied (recorded in DECISIONS.md and the register)
| Answer | Applied as |
|---|---|
| A-84 (OI-251, replaces A-78) | Mode B: an alternate is approved only by a member with APPROVER (and a person, A-26) who did not add it; same `rbac.require_role` / `require_person` path as other Mode B approvals; database triggers refuse the same. Mode A unchanged. N-07 superseded |
| A-85 (PR-002) | `waive_lifecycle`: Mode B only APPROVER; Mode A anyone; trigger in the database |
| A-86 (PR-003) | regenerate and MANUAL line part edit set the line's APPROVED alternates to UNAPPROVED (`approval_record_id` NULL); approval records stay |
| A-79 | no end date; lifecycle events insert-only (unchanged) |
| A-68 / PR-004 | read-only BOM page built |
| A-80 | nothing to do here |

Register: OI-251 and OI-252 now APPROVED (A-84; A-79, A-85), OI-254 CLOSED (page built), ADR-107 row and text updated. Only my block (OI-251, 252, 254, ADR-107); registers rebuilt; no ID duplicates (ADR [], OPEN [], RECON []).

## 2. Per-finding table
| Finding | Status | What was done | Evidence |
|---|---|---|---|
| PR-001 (KB-6 assertion) | FIXED | compares `(change, path)` pairs of the 3-tuples; adds "p/c unchanged" and the leftover-pairing case p/f (c1->c3 only), which kills positional pairing | `test_diff_is_order_independent` PASSED with `PEEP_TEST_DSN` set (output in section 4); planted P1 KILLED |
| PR-002 (waiver role) | FIXED (A-85) | service + trigger `bom.tr_modeb_approver` | `test_mode_b_waiver_needs_an_approver_and_mode_a_stays_open`; Mode A open in `test_lifecycle_events_validation_and_waiver` |
| PR-003 (alternate outlives its part) | FIXED (A-86) | `_unapprove_alternates` in regenerate and manual part edit | `test_a_changed_main_part_returns_approved_alternates_to_unapproved`, `test_a_manual_line_part_edit_returns_its_alternates_to_unapproved` (a note/quantity edit keeps the approval; the old approval record stays; re-approval gives a new record) |
| PR-004 (BOM page) | FIXED (A-68) | `ui/src/pages/Bom.tsx`, route `#/revisions/<id>/bom`, link on the variant page, types appended to `ui/src/api.ts`, `ui/src/bom.test.tsx` (8 tests: lines, FIXTURE labels, alternate approval state, effectivity UNKNOWN, validation, stale, empty, refused, cost incomplete/complete, other design) | tsc, eslint, vitest (section 4) |
| PR-005 (concurrent snapshot import) | FIXED | `INSERT ... ON CONFLICT (tenant_id, label) DO NOTHING RETURNING` -> RESOURCE_EXISTS (409) | `test_concurrent_snapshot_imports_give_one_snapshot_and_clean_409s` (4 callers: `[201, 409, 409, 409]`, one snapshot) |
| PR-006 (five survivors) | FIXED | tests for M02 (KB-1 now asserts child effectivity, approved alternate, and `serialise(parent) == serialise(child)`), M12, M15 (also add_alternate and waive), M17, M19 | all five KILLED (section 3) |
| PR-007 (U lines in cost) | FIXED | `not_evaluated_a/b` list lines with effectivity U or E; `complete: false`, delta null; F lines are left out and stay complete | `test_cost_names_the_lines_it_could_not_decide_and_is_not_complete` |
| PR-008 (impact "COMPLETE") | FIXED | `completeness` is PARTIAL while `not_covered` is not empty; the preview's value is `analysis_completeness`; test uses a design with a current stored run | `test_part_changed_impact_is_partial_and_names_what_a_stored_run_would_stale` |
| PR-009 (T-BOM numbering) | FIXED | test comments follow H.11 (01 generate, 03 impact, 04 waiver, 05 unapproved alternate, 06/07 effectivity, 08 same-snapshot, 09 frozen edit, 10 AI proposal); T-BOM-08 test added | `test_same_snapshot_attributes_the_whole_delta_to_the_design`; the RESULT_r1 checklist is superseded by this table |
| PR-010 (Mode B tests) | FIXED | Mode B world (frozen revision, variant set to Mode B, child draft, two persons, roles via the role service) with alternate approval, waiver, generate by AUTHOR and by an approver without AUTHOR; database-level checks by direct SQL | three `test_mode_b_*` tests |
| PR-011 (shared tests after code) | ACCEPTED (known) | unchanged; this round writes each new test and re-plants its defect to show it fails | section 3 |
| PR-012 (OI-251 rationale) | FIXED | OI-251 rewritten for A-84 (Mode B already needs two people, A-22); N-07 superseded | register, DECISIONS.md |

OBSERVATIONS
| OBS | Disposition |
|---|---|
| PR-013 error_codes.json re-serialised | FIXED: the one `\u00a7` restored to `§`; the diff against the base is now only the added codes |
| PR-014 CSV BOM / leading spaces | PARTLY: leading spaces before `=`, `+`, `-`, `@` are now prefixed (test + planted defect KILLED). A UTF-8 byte-order mark for Excel is NOT added: it changes the file format for other readers; open for the owner/lead (suggest `encoding=utf-8-sig` as an option in S6-INTEG) |
| PR-015 child keeps alternates, not waivers | RECORDED in ADR-107 section 1 |
| PR-016 waivers/proposals on a FROZEN revision | RECORDED in ADR-107 section 1 |
| PR-017 DR-023.md missing | FIXED: `docs/adr/DR-023.md` points to A-71, ADR-106, ADR-107 |
| PR-018 `test_the_real_decision_register_is_summarised` fails on base | not this task; this run it passed, only the known `test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` fails (also on base) |

New decisions (PROPOSED, DECISIONS.md): N-14 approving an alternate needs APPROVER, not AUTHOR (an AUTHOR-only write rule would add a rule the owner did not give); N-15 new column `bom_alternate.added_by` and two triggers in migration 0038 (edited in place; the branch is not merged); N-16 reuse of the rbac functions; N-17 an alternate equal to the new main part is kept, only unapproved; N-18 `would_stale_rules` lists the rule instance id, not "TC-03" (the analysis module reports it so; H.11 T-BOM-03 asks for names: open point, not changed here).

LESSONS candidate (also LS-23 of the review): an approval or waiver names what it approves and lapses when that changes; every release-exception route applies the Mode B role rule. Lessons checked for this change: LS-01 (every new test planted, section 3), LS-03 (content hash and copy: M02 test), LS-04 (second tenant test of round 1 stays), LS-05/09 (H.11 numbering, done-when), LS-06 (A-84..86 recorded, status words from the owner answers), LS-07 (ADR-107, register, route summaries, OI rows swept; openapi regenerated for the two summaries), LS-08 (ruff by hook; own tests only), LS-10 (U is never F in cost), LS-11 (every number below was run), LS-12 (snapshot race gives a catalogued 409), LS-13 (two-caller snapshot test), LS-14 (rule in service and database, Mode B tests), LS-15 (UI: stale/empty/other design/refused), LS-17 (neighbour cases: part edit without part change keeps approval; Mode A stays open), LS-19 (UI shows text only, eslint rule), LS-22 (largest new test about 40 s).

## 3. Pre-hand-over checks: planted defects (each alone, fresh `git archive HEAD | tar -x`, tests run with `PEEP_TEST_DSN` set)
| # | Defect | Result | First failing test |
|---|---|---|---|
| 1 | KB-6: diff pairs by position (`m = None`) | KILLED | test_diff_is_order_independent |
| 2 | PR-005: label conflict overwrites (`DO UPDATE`) | KILLED | test_concurrent_snapshot_imports_give_one_snapshot_and_clean_409s |
| 3 | M02: effectivity not copied to the child | KILLED | test_bom_change_changes_revision_hash_and_copies_to_child |
| 4 | M12: future-dated event in force | KILLED | test_a_future_dated_lifecycle_event_is_not_in_force_today |
| 5 | M15: person check removed on approve | KILLED | test_a_service_actor_cannot_add_or_approve_an_alternate |
| 6 | M17: factor ignored | KILLED | test_quantity_factor_multiplies_the_count_and_survives_regeneration |
| 7 | M19: U lines not listed in cost | KILLED | test_cost_names_the_lines_it_could_not_decide_and_is_not_complete |
| 8 | PR-007: `complete` ignores not-evaluated lines | KILLED | same test |
| 9 | PR-008: completeness copies the preview value | KILLED | test_part_changed_impact_is_partial_and_names_what_a_stored_run_would_stale |
| 10 | A-86 regenerate does not unapprove | KILLED | test_a_changed_main_part_returns_approved_alternates_to_unapproved |
| 11 | A-86 manual part edit does not unapprove | KILLED | test_a_manual_line_part_edit_returns_its_alternates_to_unapproved |
| 12 | A-84 service: adder may approve (`if False`) | KILLED | test_mode_b_alternate_is_approved_by_an_approver_who_did_not_add_it (service message asserted, so the trigger does not hide it) |
| 13 | A-84 service: no APPROVER check | KILLED | same |
| 14 | A-84 database: role trigger off | KILLED | same |
| 15 | A-84 database: independence trigger off | KILLED | same |
| 16 | `added_by` stored as a random id | KILLED | same |
| 17 | N-14: approve requires AUTHOR | KILLED | same |
| 18 | A-85 waiver: no role check in the service | KILLED | test_mode_b_waiver_needs_an_approver_and_mode_a_stays_open |
| 19 | Mode A closed (`mode_b = True`) | KILLED | test_alternates_proposal_approval_and_ai_limits |
| 20 | T-BOM-08: price change computed wrongly | KILLED | test_same_snapshot_attributes_the_whole_delta_to_the_design |
| 21 | PR-014: leading spaces not looked through | KILLED | test_export_csv_is_injection_safe_and_marks_unknown |
| 22 | PR-010: AUTHOR check removed from the edit gate | KILLED | test_mode_b_bom_writes_need_author_and_approval_does_not |
| 23 | UI: UNKNOWN effectivity shown as "in this variant" | KILLED | bom.test.tsx "shows lines, FIXTURE labels ..." |
| 24 | UI: incomplete cost shown as complete | KILLED | bom.test.tsx "shows a total only when the cost is complete ..." |
| 25 | UI: alternate status always APPROVED | KILLED | bom.test.tsx "shows lines, FIXTURE labels ..." |
25 of 25 KILLED, none SURVIVED. Planted copies: `/tmp/plant-r2-*`; script `/tmp/plantr2/plant.sh`.

## 4. Runs (final commit)
| Command | Real output |
|---|---|
| `PEEP_TEST_DSN=postgresql://postgres:postgres@localhost:5432/postgres pytest -v tests/db/test_s6bom_api.py -k order_independent` | `tests/db/test_s6bom_api.py::test_diff_is_order_independent PASSED` / `1 passed, 31 deselected in 8.58s` |
| `pytest -q tests/db/test_s6bom_api.py` (DSN set) | `32 passed in 223.70s (0:03:43)` |
| `pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` | `1 failed, 1422 passed, 1 skipped in 151.11s`: only `test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` (also on the base) |
| `cd ui && npx tsc --noEmit` / `npx eslint .` | no output (clean) |
| `npx vitest run` | `Test Files  9 passed (9)` / `Tests  226 passed (226)` |
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| register duplicates | `ADR [] OPEN [] RECON []` |
| migration chain | one head (0038 revises 0031, 0039 revises 0038; unchanged; `tests/contracts` passes) |
The full suite was not run locally (shared machine, ADR-091); CI runs it on the pull request.

## 5. Shared-file edits added this round (merge-conflict watch)
`contracts/openapi/peep-api.v1.json` (two route summaries), `contracts/errors/error_codes.json` (the `§` restored, no new code), `ui/src/route.ts`, `ui/src/App.tsx`, `ui/src/api.ts` (types appended), `ui/src/pages/Variant.tsx` (one link), `docs/architecture/registers/register_data.py` (OI-251, OI-252, OI-254, ADR-107) with rebuilt xlsx/csv and `docs/architecture/src/T_governance.md`, migration `0038_s6bom_bom.sql` (edited in place: `added_by`, two triggers, N-15).

## 6. Not done / open
- UTF-8 byte-order mark for the CSV export (PR-014 second half): needs an owner/lead choice.
- `would_stale_rules` names a rule instance id, not "TC-03" (N-18).
- Behaviour on a 2-person Mode B install with a one-role member: the second person approves without AUTHOR (N-14); say so if the owner wants AUTHOR as well.
