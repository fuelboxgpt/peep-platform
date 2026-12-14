# OPS-CI-HIST — change-set tests run in CI; two Windows-only test failures

Owner answers 2026-12-15 03:29 IST (review of OPS-OI196): **Q1 (a)** CI checks out the full history so the change-set
tests run (PR-OPS-OI196-001); **Q2 (a)** silent skips (PR-002) and subject-only matching (PR-004) go into the OI-195
test-maintenance task. 03:37 IST: **build OPS-CI-HIST now, including the two Windows test fixes**.

## 1. CI full history (PR-OPS-OI196-001)
- `.github/workflows/ci.yml`, job `test` (all three shards; the nine test files are spread round-robin by file):
  checkout `fetch-depth: 0`; job env `PEEP_REQUIRE_HISTORY: "1"`.
- New `tests/contracts/_history.py::skip_without_history(reason)`: skips as before, but fails when
  `PEEP_REQUIRE_HISTORY=1`. Every skip inside the change-set test of the nine S4 package test files
  (`test_s4{bat,dcdc,fix,ldr,np,npcw,rec,topo,var}_packages.py`) goes through it. Locally nothing changes.
- The `scope` job keeps `fetch-depth: 2` (it only diffs HEAD^1..HEAD).

## 2. Windows-only failures (owner's run on C:\PEEP\peep-platform, 15 Dec)
- `test_ops_ci_fast.py::test_change_scope_handles_quoted_and_odd_file_names` created a file with a newline in its name
  (OSError 22 on Windows). Split: the non-ASCII cases stay in that test (every OS); the newline, tab and `"` cases move
  to `test_change_scope_handles_newline_tab_and_quote_file_names`, skipped on Windows with a reason (none of these
  characters is allowed in a Windows file name). No case is removed.
- `test_wp4a_change_sheet_index.py::test_every_change_sheet_test_is_named_by_its_row` compared `str(relative path)`
  (backslashes on Windows) to sheet paths written with `/`. Now `.as_posix()`.

## Known bug types and shared tests
- KB-A: a history-reading test that skips silently where it should check. Shared test: the nine change-set tests in
  (i) a full-history checkout with the flag → pass; (ii) a depth-1 clone with the flag → all nine FAIL; (iii) a depth-1
  clone without the flag → all nine skip.
- KB-B: a test that only works on POSIX paths or file names. Shared test: the two tests above (Windows: owner re-runs
  `pytest -q tests/contracts -k change` after the merge; expected 0 failed).

## Done when
Full suite passes; (i)–(iii) shown; independent task-reviewer ACCEPT; in the PR's own CI run each shard log shows the
change-set tests passed, not skipped; owner merges.
