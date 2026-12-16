# RESPONSE_r1 — answer to REV-WT-4-DASHBOARD-R1 (fix round 1, branch `task/WT-4-DASHBOARD-FIX1`)

Author of the fix: Claude (Sonnet 5.5), a session separate from the reviewer. This is an answer, not an approval; the
fixes need an independent round-2 review (ADR-091). Mode A (tooling).

## Where the mapping lives (FND-001, FND-002, FND-008)

One table: `WAVE` in `tools/orchestrator/server.py`. Each entry has the canonical `id`, the old worktree-style `legacy`
ID and the short `key`:

| canonical `id` (row, gate, review key) | `legacy` | `key` |
|---|---|---|
| `WP-05-001-CORE` | `WT-1-CORE` | `WT-1` |
| `WP-05-002-STANDARDS` | `WT-2-STANDARDS` | `WT-2` |
| `WP-05-003-UI` | `WT-3-UI` | `WT-3` |
| `WT-4-DASHBOARD` (no WP ID assigned yet) | `WT-4-DASHBOARD` | `WT-4` |

`_wave_entry` / `_canon` resolve any of these, with or without a round suffix (`-R2`). Everything that takes a task name
from a folder, a review file name, a branch, a worktree record or a request goes through `_canon`.

## Findings

| Finding | Severity | Answer | Where |
|---|---|---|---|
| FND-001 | Major | **Fixed.** A review belongs to the wave task its own file name names (`REV-WT-4-R1.md`, `REV-WT-4-DASHBOARD-R1.md`, `REV-WP-05-003-UI-R1.md`), wherever it is filed, never to the stage folder `PH-05`; so the wave row shows its verdict and open findings, the wave's gate check finds its review, and the stage's gate check no longer takes a worktree review as its latest round. | `_review_task`, `_names_wave_review`, `_parse_review`; test `test_a_wave_review_lands_on_the_wave_row_wherever_it_is_filed` (7 placements), `test_a_stage_review_still_counts_for_the_stage_and_a_wave_one_does_not` |
| FND-002 | Major | **Fixed.** `tasks/WT-n/`, `tasks/WT-n-<TOPIC>/` and `tasks/WP-05-00n-<TOPIC>/` are all folders of the same wave row (folder names are canonicalised); no stray "Planned" row. The wave row's review flag no longer drops `REV-WT-*` files. | `_registry` (folders), same tests |
| FND-003 | Minor | **Fixed.** `/api/gates/check` returns `merged_reviewed` (merged and the latest review accepting with 0 open Blocker/Major). The page shows "Merged without an independent review on record" (red) unless it is true; the green "Closed" text needs it. `merged` also matches the wave task's alias folders. | `_gate_check`, `index.html` `drawGate`; test `test_a_merged_task_without_an_accepting_review_is_not_closed_as_reviewed` |
| FND-004 | Minor | **Fixed.** `task/<wave ID>-R<n>` maps to the wave task in `_task_of`, so a round branch in any worktree is that task's checkout, not a row. Only wave tasks are mapped; other `-R2` names are left alone. | `_task_of`; test `test_a_round_two_branch_has_no_row_of_its_own` |
| FND-005 | Minor | **Fixed.** Each surviving defect is now killed (checked by planting it again in a copy of `server.py`): M07 `test_a_failing_git_call_is_an_error_never_zero_changes` (real failure and each of the three git calls); M08 `test_a_merged_task_without_…` (`S1-OLD` vs `S1-OLDER`); M10 `test_a_stage_is_done_only_when_every_wave_task_is_done`; M15 `test_a_session_in_the_checkout_of_a_done_task_does_not_make_it_running_live`; M16 the two review tests above. | `tests/contracts/test_orchestrator.py` |
| FND-006 | Minor | **Answered, no code.** ADR-091 records the owner's rules: every task is independently reviewed, the agent merges into `dev/PH-05` after the review passes and CI is green, and CI on the pull request is the full-suite run. This round follows them: a pull request into `dev/PH-05`, not merged here. | ADR-091 |
| FND-007 | Minor | **Fixed (records).** D-8 and D-9 corrected in `tasks/PH-05/WT-4-RESULT.md` §2 (and the §5 line). D-12 left as it is: it waits for an owner answer. | `WT-4-RESULT.md` |
| FND-008 | Minor | **Answered by A-08** (`tasks/PH-05/OWNER-ANSWERS-R1.md`): `WP-05-001-CORE`, `WP-05-002-STANDARDS`, `WP-05-003-UI`; records and reviews in `tasks/<WP_ID>/`. `WAVE` now carries those IDs (table above); the roadmap, its merge-order edges, the registry rows and the gate use them. WT-4 keeps `WT-4-DASHBOARD` until the owner assigns it a WP ID. `WT-n` stays accepted as an alias. | `WAVE`, `ROADMAP_EDGES` |

## Effects to know

- Row IDs of the three WP tasks changed from `WT-n-<TOPIC>` to `WP-05-00n-<TOPIC>` (roadmap node IDs, `/api/project`,
  gate `wp_id`). A gate record already written under the old ID is read through the same mapping (`overview`).
  `/api/gates/check?wp_id=WT-3` is accepted and answers for `WP-05-003-UI`.
- `tools/orchestrator/` does not move any file; WT-1's records stay in `tasks/WT-1/` until its own fix round moves
  them, and the tool reads them from either place.

## Checks (see the commit messages for which tests ran)

`ruff check src tests migrations tools`: All checks passed. `tests/contracts/test_orchestrator.py`: see the last commit
message. CI on the pull request runs the full suite.
