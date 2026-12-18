# RESPONSE_r2 — answer to REV-WT-4-DASHBOARD-R2 (fix round 2, branch `task/WT-4-DASHBOARD-FIX2`)

Author of the fix: Claude (Sonnet 5.5), a session separate from the reviewer. This is an answer, not an approval; the
fixes need an independent round-3 review (ADR-091). Mode A (tooling). The branch continues `task/WT-4-DASHBOARD-FIX1`
(fast-forward, no rebase).

## Findings

| Finding | Severity | Answer | Where |
|---|---|---|---|
| FND-001 | Major | **Fixed.** The server adds `wp_canon` (the `_canon` of the recorded `wp_id`) to every worktree record in `/api/worktrees`. The page lists, defaults and looks up reviews by it (`wtWp(w)`): one entry per package, canonical, the check the server answers is accepted, Approve enables, and the worktree card finds its review. The raw `meta.wp_id` is still shown as recorded. | `server.py` `_list_worktrees`; `index.html` `wtWp`, `wpList`, `defaultWp`, `drawWorktrees`; test `test_the_gate_panel_works_for_a_worktree_recorded_under_an_alias` (real server answers fed to the page in Node: list is `[WP-05-003-UI]`, gate "Ready", Approve not disabled, card shows its review) |
| FND-002 | Minor | **Fixed.** One test or more per surviving defect, through the public path (see the table below). | `tests/contracts/test_orchestrator.py` (end of file) |
| FND-003 | Minor | **Fixed (mapping), naming rule left to the owner.** `_ROUND_SUFFIX_RE` is `-(?:R\|FIX)\d+$`, so `task/WT-4-DASHBOARD-FIX1` is the wave task's checkout and gets no row. Only wave tasks are mapped; `S4-FIX`, `S4-NPCW-FIX`, `WT-30-FIX1`, `WT-4-DASHBOARD-FIX` (no number) are unchanged. | `server.py` `_ROUND_SUFFIX_RE`; test `test_a_fix_round_branch_has_no_row_of_its_own` |
| FND-004 | Minor | **Fixed.** One helper `_records_on(task, files)` (with `_wave_marks`) is used by the registry (`on_main`, `integrated`) and by the gate check (`merged`): a wave task is on a ref when `tasks/PH-05/<KEY>-RESULT*` or `RESULT*` in any of its folders is there; any other task when a file is in `tasks/<ID>/`. Effect: for a wave task `merged` now needs a result report, not any file of its folder (the registry's rule). | `server.py` `_records_on`; test `test_records_of_a_wave_task_on_main_mean_merged_in_the_registry_and_in_the_gate` (5 placements) |
| FND-005 | Minor | **Fixed.** `_review_task` / `_names_wave_review` read the ID from both name forms (`REV-<ID>-R<N>.md`, `REVIEW_claude_<ID>_r<N>.md`) through `_review_name_id`; in `tasks/PH-05/` such a review is the wave row's, never the stage's. | `server.py`; test `test_a_review_in_the_reviewer_template_name_lands_on_the_wave_row` (3 folders) |
| FND-006 | Minor | **Fixed, fails closed.** `reviews()` sorts by (task, round, file name, main-before-worktree) so the order is defined. `_latest_review` takes the files of the latest round (a same-name file in main and in a worktree is one report: the worktree's copy counts) and, if there are several, judges the first non-accepting one (ties by file name). The gate check adds a check `review_agree` when two files of the latest round exist, not ok when they disagree on accepting. The registry and overview use the same helper. The page's "latest verdict per task" table still takes the last file in server order; the gate panel uses the server's check. | `server.py` `_latest_review`, `_gate_check`, `_registry`, `overview`; test `test_two_reviews_of_the_same_round_in_two_folders_fail_closed` (both folder orders, then both accepting) |

## FND-002: the seven survivors, one by one

| Survivor | Killed by |
|---|---|
| N05 gate `merged` ignores alias folders | `test_records_of_a_wave_task_on_main_…` (5 placements, asked as `WP-…`, `WT-3`, `WT-3-UI`) |
| N11 `_removed_modes` no `_canon` | `test_a_worktree_recorded_under_an_alias_is_linked_to_its_work_package` (worktree recorded `WT-3-UI` Mode B, removed, gate says Mode B from "removed worktree") |
| N12 `linked` no `_canon` | same test (alias worktree is linked; the author cannot sign) |
| N13 sign-off keeps the request ID | `test_a_sign_off_is_stored_and_read_under_the_canonical_id` |
| N14 `overview` approved no `_canon` | same test (an old `WT-3-UI` APPROVE gives RELEASED; a REJECT does not) |
| N15 registry `marks` | `test_records_of_a_wave_task_on_main_…` |
| N18 `_task_folder_files` | `test_a_brief_in_any_folder_of_the_wave_task_counts_for_its_stage` (3 folders) |

## Open for the owner (not decided here)

1. **WP ID for WT-4.** A-08 named WT-1..WT-3 only. `WT-4-DASHBOARD` stays as the ID until the owner chooses
   `WP-05-004-DASHBOARD` or an exception recorded in ADR-091.
2. **Fix-branch naming rule.** The tool now maps both `-R<n>` and `-FIX<n>`; whether the process should fix one form
   (and write it down once) is the owner's call. Mapping both is harmless either way.

## Checks

`ruff check src tests migrations tools`: All checks passed. `tests/contracts/test_orchestrator.py` (includes the Node
page harness tests): 116 passed (97 before, 19 new). Full suite not run locally (ADR-091); CI runs it.

Planted defects, each alone in a fresh copy, run against the new tests: N05, N11, N12, N13, N14, N15, N18 KILLED (first
failing test: the one named above); page: raw `wp_id` in the list (F1), raw lookup on the card (F1b), server
`wp_canon` empty (F1c) KILLED; `-FIX` not mapped (F3), `-FIX` without a digit mapped (F3b) KILLED; PH-05 result mark
dropped (F4) KILLED; `REVIEW_claude_` name form dropped (F5) KILLED; accepting file judged first (F6), no agree check
(F6b), peers taken from all rounds (F6c), agree always true (F6d) KILLED. F1b and F3b survived the first run and got
the card assertion and the digit-less assertion, then were KILLED.
