# Review — OPS-CI-HIST — CI full history for the change-set tests; two Windows test fixes — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (task review, `task-reviewer`, Opus), no part in the authoring (DR-061, DR-074); 2026-12-15 |
| Reviewed branch / commit | `task/OPS-CI-HIST` at `b136663` (one commit on `main` `c817884`); reviewed in a detached worktree `/tmp/rev-OPS-CI-HIST` |
| Inputs read | Change set (`git diff main...task/OPS-CI-HIST`, 14 files) and every changed file in full: `.github/workflows/ci.yml`, `tests/contracts/_history.py`, `tests/contracts/test_ops_ci_fast.py`, the nine `tests/contracts/test_s4{bat,dcdc,fix,ldr,np,npcw,rec,topo,var}_packages.py` (the change-set test functions and their `_git` helpers), `tests/contracts/test_wp4a_change_sheet_index.py`, `tasks/OPS-CI-HIST/TASK_BRIEF.md`. Touched files: `tests/contracts/__init__.py` (the relative import `from ._history import` needs `tests/contracts` to be a package); `tests/contracts/test_ops_ci_shard.py`, `test_ops_ci_timeout.py` (the other contract tests that read `ci.yml`, to see whether any pins the new lines); `tests/db/conftest.py` (how `PEEP_REQUIRE_DB` is parsed, for flag consistency); `tools/ci/run_tests.sh` (named by the CI step). For observation PR-OPS-CI-HIST-004 only (POSIX-only test assumptions, asked by the caller): the `relative_to`/`symlink_to`/`bash` hits of a `grep` over `tests/` (`tests/api/test_ui_files.py`, `tests/api/test_api_contract.py`, `tests/contracts/test_code_sweep.py`, `test_wp4a_change_sheet_rules.py`, `test_schemas.py`, `test_s4fix_no_topology_strings.py`). `CLAUDE.md`, `tasks/README.md` (probe types), the review template. The author's suite log `/tmp/cihist_suite.log`. The author's `RESULT_r1.md` (uncommitted, main tree), read only after my own runs and probes were written down. |
| Outcome | **ACCEPT_WITH_OBSERVATIONS**. The change does what the brief asks and the KB-A shared test passes in all three setups. The author's first full-suite run lost its database. The re-run after PostgreSQL was restarted passes (`exit=0`, PR-OPS-CI-HIST-003). |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | Full suite, **author's re-run** after PostgreSQL was restarted (`PEEP_REQUIRE_HISTORY=1 bash tools/ci/run_tests.sh`, log `/tmp/cihist_suite.log` rewritten; `pg_isready` → `accepting connections`). I did not start a suite of my own | Parallel part: `3615 passed, 267 skipped in 2458.99s (0:40:58)`. Serial part: `3 passed, 3882 deselected in 2.58s`. `exit=0`. No FAILED or ERROR lines. With the flag set, none of the nine change-set tests can be among the skips (a skip would have been a failure) |
| 1a | Full suite: the author's **first** run (`PEEP_REQUIRE_HISTORY=1 bash tools/ci/run_tests.sh`, log `/tmp/cihist_suite.log`). I did not start a second full suite. | Parallel part: `2620 passed, 267 skipped, 995 errors in 95.78s (0:01:35)`. Serial part: `3 errors`. `run_tests.sh: parallel part exit 1, serial part exit 1` / `exit=1`. All 998 errors are in `tests/db/` and all are `psycopg.OperationalError: connection is bad: connection to server on socket "/tmp/pg/.s.PGSQL.5544" failed: Connection refused`. `pg_isready -h /tmp/pg -p 5544` → `no response`. The last line of the PostgreSQL log is at 03:05:05 (a checkpoint) and there is no shutdown message, so the server was gone before the suite started. 0 FAILED, and no error outside `tests/db`. Void, replaced by run 1 (PR-OPS-CI-HIST-003). |
| 1b | `PEEP_REQUIRE_HISTORY=1 pytest -q tests/contracts tests/golden` (reviewer, worktree) | `823 passed in 58.40s` |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` (exit 0) |
| 4 | register IDs: duplicates | No change to `docs/architecture/registers/` in the change set. The register contract tests are part of run 1b, which passed. |
| 5 | migration chain, one head | No change to `migrations/` in the change set. Not separately re-checked. |

Note: `import peep` resolves to `/home/claude/peep-platform/src` (an editable install from the main tree, where the same branch is checked out). The change set touches no `src/` file, so this has no effect on the results.

## Known bug types (from the brief)

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| KB-A (a history test skips silently) | Nine change-set tests: (i) full history + flag | `9 passed, 261 deselected` (all nine listed PASSED) | D1–D6 below (the helper ignores the flag or skips; a shallow-branch call site goes back to `pytest.skip`) | Yes. (ii) expects 9 failed and got `9 skipped` (D1–D3), `9 xfailed` (D4), or `8 failed, 1 skipped` (D5, D6) |
| KB-A | (ii) `git clone --depth 1 file://…` + `PEEP_REQUIRE_HISTORY=1` | `9 failed, 261 deselected`; e.g. `Failed: PEEP_REQUIRE_HISTORY=1 but shallow checkout without the complete S4-TOPO history` | D7, D8 (a call site in the not-a-checkout branch or the git-missing branch goes back to `pytest.skip`) | **No**: setup (ii) never reaches those branches (`9 failed` both times). My archive and no-git probes catch them (`8 failed, 1 skipped`). See PR-OPS-CI-HIST-002 |
| KB-A | (iii) the same clone without the flag | `9 skipped`, each with its task-specific reason | — | — |
| KB-B (POSIX-only path or file name) | The two changed tests (owner re-runs them on Windows) | Linux: pass. A Windows path simulated with `PureWindowsPath` gives `'tests\\contracts\\test_x.py'` from `str()` and `'tests/contracts/test_x.py'` from `.as_posix()`. The sheet regex is `` `(tests/[\w/]+\.py)::…` ``, so `.as_posix()` is correct | D13 (`.as_posix()` reverted), D14 (skipif inverted) | No on Linux, as expected. KB-B can only be caught by the owner's Windows run (NOT_VERIFIABLE here) |

## Probes (P1…P8, `tasks/README.md`)

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P1 Missing input | `git archive` copy (not a checkout) + flag | `Failed: PEEP_REQUIRE_HISTORY=1 but not a git checkout (e.g. a git-archive copy)`, 9 failed. Same copy without the flag: `9 skipped` | No |
| P1 Missing input | `git` not on `PATH` (PATH holding only python/pytest/bash) + flag | 9 × `Failed: PEEP_REQUIRE_HISTORY=1 but git is not installed here` | No |
| P2 Invalid flag values | Depth-1 clone with `PEEP_REQUIRE_HISTORY` = `true`, `0`, empty, `yes`, ` 1` | `9 skipped` in every case. Only the exact `"1"` enforces, which matches `PEEP_REQUIRE_DB` in `tests/db/conftest.py` | No (consistent, by design) |
| P2 Boundaries of depth | `--depth 3`, `--depth 8` + flag | `9 failed` each time | No |
| P2 Boundaries of depth | `--depth 40` + flag (the oldest task commit is 94 commits back in rev-list count; merge parents bring the task branches in) | `9 passed`: each test checks only that its own task commits are present and not at the shallow boundary | No (the test reads exactly the commits it needs) |
| P8 Cross-feature seam | `ci.yml`: the job-level `env` and the checkout `with` apply to all three shards and to the records-only step (shard 1 runs `pytest -q tests/contracts tests/golden` there). `scope` keeps `fetch-depth: 2`. `ui` and `stack` are unchanged and have no history test. History size is 16.56 MiB pack, 507 commits, so `fetch-depth: 0` costs little | Read and confirmed | No |
| P8 | Is there any `pytest.skip` left in the nine files? | `grep "pytest.skip\|importorskip\|skipif" tests/contracts/test_s4*_packages.py` → no hits. The only other git readers in `tests/` are the throwaway-repo tests in `test_ops_ci_fast.py` | No |
| P3–P7 | Not applicable (no data, API, freeze or formula in the change) | — | — |

## Planted defects (reviewer's own, one at a time in a copy, reverted after each)

| # | Defect planted (one line, alone in a copy) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| D1 | `_history.py`: `== "1"` → `== "true"` | KB-A (ii) | KILLED (`9 skipped` where 9 failed are expected) | all nine change-set tests (expected FAIL, got SKIP) |
| D2 | `_history.py`: the `pytest.fail(...)` line → `pass` (skips despite the flag) | KB-A (ii) | KILLED (`9 skipped`) | same |
| D3 | `_history.py`: reads `PEEP_REQUIRE_HISTORYY` (name mismatch with ci.yml) | KB-A (ii) | KILLED (`9 skipped`) | same |
| D4 | `_history.py`: `pytest.fail` → `pytest.xfail` | KB-A (ii) | KILLED (`9 xfailed`) | same |
| D5 | `test_s4bat`: shallow skip back to `pytest.skip` | KB-A (ii) | KILLED (`8 failed, 1 skipped`) | `test_s4bat…::test_change_set_code_is_only_the_three_kernels` skipped |
| D6 | `test_s4topo`: shallow skip back to `pytest.skip` | KB-A (ii) | KILLED (`8 failed, 1 skipped`) | `test_s4topo…::test_change_set_touches_no_core_code` skipped |
| D7 | `test_s4rec`: not-a-checkout skip back to `pytest.skip` | KB-A (ii); my P1 archive probe | SURVIVED the shared test (`9 failed`); KILLED by the archive probe (`8 failed, 1 skipped`) | — / `test_s4rec…::test_change_set_has_no_code` skipped |
| D8 | `test_s4np`: git-missing skip back to `pytest.skip` | KB-A (ii); my P1 no-git probe | SURVIVED the shared test; KILLED by the no-git probe (`8 failed, 1 skipped`) | — / `test_s4np…` skipped |
| D9 | `ci.yml`: env `PEEP_REQUIRE_HISTORY` → `PEEP_REQUIRE_HIST` | `test_ops_ci_fast/shard/timeout.py` | SURVIVED (`66 passed`) | — |
| D10 | `ci.yml`: env value `"1"` → `"0"` | same | SURVIVED (`66 passed`) | — |
| D11 | `ci.yml`: test job `fetch-depth: 0` → `1` | same | SURVIVED (`66 passed`) | — |
| D12 | `ci.yml`: the `with: fetch-depth: 0` block removed from the test job | same | SURVIVED (`66 passed`) | — |
| D13 | `test_wp4a_change_sheet_index.py`: `.as_posix()` reverted to `str(...)` | that file | SURVIVED (`44 passed`, Linux only; the defect only shows on Windows) | — |
| D14 | `test_ops_ci_fast.py`: skipif inverted (`os.name != "nt"`) | that file | SURVIVED (`52 passed, 1 skipped`; the new test silently never runs on Linux) | — |
| D15 | `test_ops_ci_fast.py`: the `"quoted".md` / `tab\there.md` case deleted from the split test | that file | SURVIVED (`53 passed`) | — |

D11 and D12 would not be silent in a real CI run: with the flag still set, the nine tests would fail loudly. D9 and D10 bring back the silent skip that PR-OPS-OI196-001 was about, and no test notices them (PR-OPS-CI-HIST-001).

## Author's pre-hand-over check re-run

`RESULT_r1.md` appeared in the main tree (uncommitted) after my runs. I chose three of its entries, re-ran them, and also re-ran the brief's (ii) and (iii):

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| KB-A (i): nine S4 files + `test_ops_ci_fast.py` + `test_wp4a_change_sheet_index.py` with the flag → `367 passed` | `367 passed in 28.58s` | Yes |
| Shard split (`PEEP_SHARD=k/3 --collect-only`): 1 DCDC, LDR, REC; 2 NPCW, TOPO; 3 BAT, FIX, NP, VAR | Collected over the whole suite as CI does: identical. (Collecting with `-k` or only `tests/contracts` gives a different split, because round-robin runs over the collected files; the author's method is the right one) | Yes |
| PR #69 CI run 49405418678: all jobs success; log shows `fetch-depth: 0` and `PEEP_REQUIRE_HISTORY: 1` | `gh run view`: `conclusion: success`, headSha `b136663e…`; the log has `test (1) … fetch-depth: 0` and `PEEP_REQUIRE_HISTORY: 1`; `scope` `fetch-depth: 2`; `ui`/`stack` `fetch-depth: 1`; 0 `SKIPPED … S4-` lines | Yes |
| Brief (ii) / (iii) | `9 failed` / `9 skipped` | Yes |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-OPS-CI-HIST-001 | MINOR | `.github/workflows/ci.yml` job `test`; `tests/contracts/test_ops_ci_fast.py` | No contract test pins the two new workflow lines, although the earlier OPS-CI tasks pin their own `ci.yml` lines (`test_workflow_test_job_runs_the_parallel_suite_or_the_records_check`). If the env flag is dropped or renamed, CI goes back to silent skips and every test still passes. | D9 and D10 SURVIVED (`66 passed`); D11 and D12 survived too, though CI itself would show those | In `test_workflow_test_job_runs_…`, assert `wf["jobs"]["test"]["env"]["PEEP_REQUIRE_HISTORY"] == "1"` and that the `actions/checkout` step of `test` has `with.fetch-depth == 0`. Optionally assert that the name in `_history.py` equals the `ci.yml` key | — | NEW |
| PR-OPS-CI-HIST-002 | OBSERVATION | Brief §KB-A shared test | Setup (ii) only reaches the shallow-clone branch. A call site in the git-missing or not-a-checkout branch that goes back to `pytest.skip` passes the shared test. In CI these branches cannot happen (CI has git and a checkout), so the practical risk is low | D7 and D8: shared test `9 failed` both times; archive and no-git probes `8 failed, 1 skipped` | For the OI-195 test-maintenance task: a static check (AST or grep) that the nine change-set functions call no `pytest.skip`, or a shared fixture that removes the nine copies of the skip ladder | — | NEW |
| PR-OPS-CI-HIST-003 | OBSERVATION (evidence, not code) | Validation run 1 | The author's first full-suite run was void: PostgreSQL on `/tmp/pg:5544` was down for the whole run. After a restart, the re-run passes (run 1) | `2620 passed, 267 skipped, 995 errors` + `3 errors`, `exit=1`; all 998 errors are `tests/db` `Connection refused`; `pg_isready` → `no response`. No test outside `tests/db` failed, and the change set touches nothing under `tests/db` or `src/` | Quote the re-run (run 1), not the first run, in the result report | — | VERIFIED_CLOSED (re-run `exit=0`) |
| PR-OPS-CI-HIST-004 | OBSERVATION | `tests/` (Windows) | Other POSIX-only assumptions that may fail on the owner's Windows run: (a) `tests/api/test_ui_files.py::test_symlink_out_of_the_assets_folder_is_not_followed` calls `symlink_to`, which on Windows needs Developer Mode or admin rights (otherwise OSError WinError 1314), and it has no guard; (b) `test_ops_ci_fast.py` and `test_ops_ci_shard.py` run `bash` (Git Bash must be on PATH). The `str(x.relative_to(ROOT))` uses in `test_api_contract.py`, `test_code_sweep.py`, `test_wp4a_change_sheet_rules.py` and `test_s4fix_no_topology_strings.py` only build failure messages and are harmless. `test_schemas.py` already replaces `\\` | grep over `tests/` (see Inputs read) | Owner: run `pytest -q tests/api/test_ui_files.py` on Windows. If it fails, add a skip, or skip on `OSError` from `symlink_to` | — | NEW |
| PR-OPS-CI-HIST-005 | OBSERVATION | `test_ops_ci_fast.py` split | No case is lost in the split: the old test had six commit/assert pairs, the new tests have 2 + 4, identical in text. The skip reason is correct: newline and tab (control characters 1–31) and `"` are all reserved in Windows file names. On Linux nothing would show an inverted skipif or a dropped case (D14, D15), so this was checked by reading the diff | `git show main:` vs branch, lines 115–134 | None | — | NEW |
| PR-OPS-CI-HIST-006 | OBSERVATION | `tests/contracts/_history.py` | The author's result report claims all reproduce (see the re-run table above). Cosmetic: in `-rs` output the skip location is `tests/contracts/_history.py:17`, not the calling test. The reason still names the task, so this is cosmetic | `SKIPPED [1] tests/contracts/_history.py:17: shallow checkout without the complete S4-BAT history` | None required. If wanted, the helper could raise the skip with the caller's location | — | NEW |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| §1 `ci.yml` job `test`: `fetch-depth: 0` and env `PEEP_REQUIRE_HISTORY: "1"` on all three shards; `scope` keeps depth 2 | MET | Job-level settings, so they also cover the records-only step |
| §1 `_history.skip_without_history`, and every skip of the nine change-set tests goes through it | MET | 9 files; no `pytest.skip` left in any of them |
| §2 split of the odd-file-name test, Windows skip with reason, no case removed | MET | PR-005 |
| §2 `.as_posix()` in the sheet comparison | MET (logic); NOT_VERIFIABLE on Windows here | simulated with `PureWindowsPath` |
| KB-A (i)–(iii) shown | MET | reviewer re-run |
| Full suite passes | MET | author's re-run: `3615 passed, 267 skipped` + `3 passed`, `exit=0` (run 1) |
| PR CI: each shard log shows the change-set tests passed | MET (indirectly) | run 49405418678 is a success with the flag and full history on every shard; a skip would have been a failure, and there are 0 `SKIPPED … S4-` lines |

## Validation-claims check

The commit message makes no test claim. The checked claims of `RESULT_r1.md` reproduce. Nothing was claimed without evidence. The first full-suite run failed for an environment reason. The re-run passes (PR-003).

## Items the reviewer could not verify

- Windows behaviour of the two fixed tests and of the tests named in PR-004 (Linux only here).
- The CI log at `-q` level does not name each passing test, so 'passed' is inferred from success with the flag set.

## Decisions the reviewer believes need the owner

None blocking. One small choice for the record:

- **PR-001: pin the new `ci.yml` lines with a contract test?** (a) *Recommended:* yes, in this task. Two asserts in the existing workflow test; then losing the flag can no longer be silent. (b) Leave it to the OI-195 test-maintenance task: low risk meanwhile, because removing `fetch-depth` alone would already fail CI loudly; only losing the flag would not.
