# PH-05-GOV — result of fix round r1 and the four-tab Control Tower

| Field | Value |
|---|---|
| Branch / base | `task/PH-05-GOV`, on top of `a7f5f7b` |
| Author | Claude Fable session (builder), 2026-12-15 |
| Answers | review `REVIEW_claude_PH-05-GOV_r1.md` (REWORK_REQUIRED: 3 MAJOR, 6 MINOR, 3 OBSERVATION); owner answers 1a 2a 3a 4a (`DECISIONS.md`) |
| State | **COMMITTED on `task/PH-05-GOV` 2026-12-16; push, pull request and merge into `main` approved by the owner** (fast-track closeout, `DECISIONS.md` §4). The full suite was **not** completed on this computer; by owner decision the full-suite check is the Linux CI run on the pull request (§5, §7). Fix round r1 has had no independent review r2 |

## 1. What changed

| File | Change |
|---|---|
| `tools/orchestrator/index.html` | rewritten: four tabs, collapsible sections, all markup through one escaping template tag |
| `tools/orchestrator/server.py` | strict gate, verified telemetry, quoted launch commands, loopback constant, read-only endpoints `GET /api/overview`, `/api/gates/check`, `/api/adrs`; page served with a content-security policy |
| `tests/contracts/test_orchestrator.py`, `tests/contracts/_orchestrator_page_harness.js` | rewritten / new: 72 tests; the page's own script is run in Node against hostile data |
| `tests/contracts/test_registers_in_sync.py` | duplicate-ID checks on raw ID lists, for every register list |
| `docs/architecture/registers/build_registers.py` | writes the same line ends on every system (builder note N-06) |
| `docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md`, `register_data.py` row `ADR-089`, generated `ADR.csv`, `T_governance.md`, `PEEP_Registers.xlsx` | §6a owner answers; §8 worktrees and branches, who may commit, the Human Gate |
| `.claude/skills/peep-vmodel-author/SKILL.md`, `.claude/skills/peep-i3-reviewer/SKILL.md` | aligned with the repository rules and ADR-089 |
| `tasks/PH-05-GOV/TASK_BRIEF.md`, `DECISIONS.md`, `RESULT.md` | new |

## 2. Answer to every finding of review r1

| Finding | Severity | Answer | Evidence (test in `tests/contracts/`) |
|---|---|---|---|
| PR-PH-05-GOV-001 | MAJOR | **Fixed.** `escapeHtml()` escapes `& < > " ' \``; markup is built only by the `html` template tag, which escapes every value, and written only by `setHTML()`, the single `innerHTML` in the file. Events are delegated (`data-act`); there is no inline handler. The page is served with a policy that runs only its own script (sha-256). | `test_page_writes_markup_only_through_the_escaping_template_tag`, `test_page_escapes_every_value_that_comes_from_the_repository_or_a_person`, `test_escape_helper_and_markup_sink_behave_strictly`, `test_page_is_served_with_a_policy_that_runs_only_its_own_script` |
| -002 | MAJOR | **Fixed** (owner answer 3a). The server finds the latest review round itself; a named older file is refused. The Mode B author rule no longer depends on the caller naming the worktree. | `test_the_gate_always_judges_the_latest_review_round`, `test_mode_b_author_cannot_sign_even_without_naming_the_worktree`, `test_mode_b_is_refused_when_the_author_or_the_task_folder_cannot_be_verified` |
| -003 | MAJOR | **Fixed.** IDs are checked as raw lists: a repeated ID in any of the eleven register lists fails, as does an `ADR`/`DR` number used twice. | `test_register_ids_are_unique`, `test_adr_and_dr_share_one_number_space`, `test_the_number_space_check_sees_planted_duplicates`, `test_a_duplicate_row_planted_in_the_register_fails_the_real_checks` |
| -004 | MINOR | **Fixed.** The gate needs an explicit accepting verdict. Which words count: builder note N-01. | `test_the_gate_needs_an_explicit_accepting_verdict` |
| -005 | MINOR | **Fixed.** One test per surviving plant (§4). | §4 |
| -006 | MINOR | **Fixed.** Model and tokens are read only from verified assistant responses (own message id, model name, token usage); mismatch is judged on output-token shares. | `test_model_and_tokens_come_only_from_verified_model_responses`, `test_one_message_on_the_planned_tier_does_not_hide_a_tier_mismatch`, `test_tier_mismatch_is_judged_on_output_token_shares` |
| -007 | MINOR | **Fixed.** The command is `wt.exe -d "<path>" cmd /k claude --model <model>`; a folder whose name or path a shell could interpret is listed as "foreign" with no command; a model name from the environment must be a plain model name. | `test_launch_command_is_a_quoted_windows_terminal_command`, `test_no_launch_command_for_a_path_a_shell_could_interpret`, `test_a_hand_made_worktree_folder_is_listed_as_foreign_without_commands`, `test_a_model_name_from_the_environment_cannot_carry_a_command` |
| -008 | MINOR | **Fixed.** Both skills: CI lint scope, migration pair (SQL + Alembic wrapper), ADR-089 paths; the author skill allows commits on the own task branch (owner answer 4a). | `test_skills_and_adr_state_the_repository_rules` |
| -009 | MINOR | **Partly fixed.** Brief, decisions and result report exist. "Committed without a green full suite" is not repeated: this round is not committed (§5). | — |
| -010 | OBS | (a) ADR-089 §8 now says the sign-off log is a local convenience record and that the Mode B approval record is database work of PH-05. (b) **Fixed:** only an explicit verdict line is read. | `test_only_an_explicit_overall_verdict_is_read` |
| -011 | OBS | **Not changed** (pre-existing): no test compares `PEEP_Registers.xlsx`. | — |
| -012 | OBS | **Not changed:** the log is append-only by convention; §8 says it is not audit evidence. | — |

## 3. Control Tower (four tabs)

1. **Overview & V-Model** — counts, the two modes side by side (Mode A `GENERAL_PE`, Mode B
   `AUTOMOTIVE_ISO26262_ASPICE`) with the work packages in each, a V-REQ … V-SYS tracker, a per-work-package table.
   The stage is inferred from the task records and labelled so (builder note N-03).
2. **Worktrees & 1-Click Terminal Launcher** — active worktrees; Opus / Fable / Sonnet buttons that copy the quoted
   Windows Terminal command; lint / OpenAPI / test commands; status and diff; create and remove.
   The page copies commands; it never starts a program (builder note N-04).
3. **AI Benchmarks & Telemetry** — +LOC / −LOC, radon complexity before → after, active and wall time, sessions,
   websites and searches, the model token mix with an on-plan / off-plan mark.
4. **Reviews, ADRs & Human Gates** — sign-off form with the server's checks listed one by one, latest verdict per
   task, findings inspector, decision-register summary with search, sign-off log.

Looked at in a browser (headless Edge) with two demonstration worktrees in a scratch folder: all four tabs render under
the policy; nothing was created in the owner's repository or worktree folder.

## 4. Planted defects (each alone in a scratch copy, bytecode cache off)

The nine that survived review r1, then twelve new ones in the changed code. All 23 runs: **KILLED**.

| Plant | Defect | Result | First failing test |
|---|---|---|---|
| 3 | `uvicorn.run(host="0.0.0.0")` (also 3b: `HOST = "0.0.0.0"`) | KILLED | `test_server_listens_on_loopback_only` |
| 4 | `_wt_path` containment check `if False` | KILLED | `test_worktree_path_must_stay_inside_the_root` |
| 7 | `_inside` prefix match without `/` | KILLED | `test_sibling_worktrees_whose_names_share_a_prefix_do_not_share_sessions` |
| 8 | `"CRITICAL": "Minor"` | KILLED | `test_a_legacy_critical_finding_is_a_blocker` |
| 13 | idle gaps counted as active time | KILLED | `test_idle_gaps_are_not_counted_as_active_time` |
| 15 | branch name written unescaped (also 15b: template stops escaping) | KILLED | `test_page_writes_markup_only_through_the_escaping_template_tag` |
| 16 | `escapeHtml` without `<` `>` | KILLED | same |
| 17b | `DR-001` → `DR-002` (regenerated) | KILLED | register file alone: `test_adr_file_status_and_gate_match_the_register` and others |
| 18b | `DR-001` → `ADR-089` (regenerated) | KILLED | same |
| N1 | verdict check always true | KILLED | `test_the_gate_needs_an_explicit_accepting_verdict` |
| N2 | gate judges the first round | KILLED | `test_gate_refuses_approve_with_open_major_and_author_signing_in_mode_b` |
| N3 | author never equals signer | KILLED | same |
| N4 | role of the record not checked | KILLED | `test_model_and_tokens_come_only_from_verified_model_responses` |
| N5 | mismatch only when the planned tier is absent | KILLED | `test_one_message_on_the_planned_tier_does_not_hide_a_tier_mismatch` |
| N6 | `$` allowed in a launch path | KILLED | `test_no_launch_command_for_a_path_a_shell_could_interpret` |
| N7 | policy allows inline script | KILLED | `test_page_is_served_with_a_policy_that_runs_only_its_own_script` |
| N8 | removed Mode B worktree forgotten | KILLED | `test_mode_b_is_refused_when_the_author_or_the_task_folder_cannot_be_verified` |
| N9 | named older review accepted | KILLED | `test_the_gate_always_judges_the_latest_review_round` |
| N10 | missing author not noticed | KILLED | `test_mode_b_is_refused_when_the_author_or_the_task_folder_cannot_be_verified` |
| N11 | zero-token record counted | KILLED | `test_model_and_tokens_come_only_from_verified_model_responses` |
| N12 | duplicate-ID check returns nothing | KILLED | `test_the_number_space_check_sees_planted_duplicates` |

## 5. Test runs (real output, Windows 11, Python 3.15.2)

| Command | Result |
|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` |
| `PYTHONPATH=src python -m peep.api.openapi --check` | `openapi: up to date` |
| `pytest -q tests/contracts/test_orchestrator.py tests/contracts/test_registers_in_sync.py` | 209 passed |
| `pytest -q tests/contracts tests/golden` | **2 failed, 1007 passed, 1 skipped** (244.83 s) |
| `bash tools/ci/run_tests.sh 4` (throwaway PostgreSQL 16 on port 5591), 2026-12-15 | **NOT COMPLETED**: stopped at 63 % of the parallel part when the computer ran low on memory; two `F` up to then (at 51 %), no test names in the cut-off log; the serial part did not run |
| `bash tools/ci/run_tests.sh 2` (same database), 2026-12-16 00:12 IST | **NOT COMPLETED**: stopped by the owner at about 61 % of the parallel part (fast-track closeout); two `F` up to then (at 44 %), no test names in the cut-off log; the serial part did not run |
| Closeout 2026-12-16 00:38 IST: `pytest -q tests/contracts/test_orchestrator.py tests/contracts/test_registers_in_sync.py` | 209 passed (100.12 s) |
| Closeout: `ruff check src tests migrations tools`; `python -m peep.api.openapi --check` | `All checks passed!`; `openapi: up to date` |
| Full suite | **Delegated to Linux CI on the pull request** (owner, 2026-12-16; `ci.yml` runs on pull requests, not on a bare branch push). Not run to the end locally |

**The two failures** are `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]`
and `[2]` (task OPS-CI-FAST). This round does not touch that file, `pyproject.toml` or `tests/conftest.py`; the test
runs pytest in an empty temporary folder, so nothing of this task can reach it. On Windows `pytest-timeout` ends the
whole process when a test hangs (with `-n 2`: "worker 'gw0' crashed"), so the output the test expects is not produced.
Not checked at `main`; not fixed here (outside the scope of this task). Owner, 2026-12-16: they stay untouched and are
named here and in the commit message. In both cut-off full runs the two `F` are consistent with these two tests, but
the logs hold no names, so that is not proven.

**Also found:** `test_generated_markdown_matches_register_data[T_governance.md]` and `[Y_appendix_A.md]` failed on this
computer at `a7f5f7b` (checked with the changes stashed), because the generator wrote Windows line ends. Fixed in the
generator (builder note N-06); both pass now.

Not run: `alembic upgrade head` on an empty database (no migration is added), the UI build (`ui/` is not touched),
`tools/dashboard/status.py` (it has no row for this task).

## 6. Builder notes for the owner

PH05GOV-N-01 … N-06 in `DECISIONS.md` §3: all **APPROVED** by the owner on 2026-12-16, as built (option a).

The 23 planted-defect runs of §4 are those of 2026-12-15; they were not repeated at the closeout. The only code change
since then is one word in a docstring of `tools/orchestrator/server.py` (builder note number N-02 → N-03).

## 7. Owner answers at the closeout (2026-12-16, `DECISIONS.md` §4)

1. **Full suite:** not run to the end on this computer. The owner first chose a run with 2 workers (00:10 IST), then
   stopped it and chose the fast-track closeout (~00:35 IST): only the targeted tests locally (209 passed), the full
   suite in Linux CI on the pull request. This is the owner's exception to DR-087 for this commit.
2. **The two Windows-only failures of `test_ops_ci_timeout.py`:** accepted for this commit, left untouched, named here
   and in the commit message. No open-issue row was added.
3. **Push, pull request and merge into `main`:** approved by the owner. No independent review r2 of fix round r1 was
   made before the merge.

Throwaway Docker container `peep-test-pg-r2` removed.
