# OPS-CI-HIST — result r2 and r3 (author, fix rounds)

## Round 1 → fix `079c581` (PR-OPS-CI-HIST-001 MINOR, -002 observation)
- `test_ops_ci_fast.py::test_workflow_test_job_checks_out_full_history_and_requires_it`: pins `PEEP_REQUIRE_HISTORY: "1"`
  in the `test` job env, `fetch-depth: 0` on its one checkout step, and the same name and value in `_history.py`.
- `test_change_set_tests_skip_only_through_the_history_helper[9 tasks]`: AST check that each change-set function skips
  only through `skip_without_history`.
- Planted: flag line deleted from ci.yml → 1 failed; one NP skip reverted to `pytest.skip` → 1 failed.
- Full suite on `079c581` (`PEEP_REQUIRE_HISTORY=1`): 3625 passed, 267 skipped (49 min) + serial 3 passed, exit 0.
  PR CI on `079c581`: success.
- Review r2: ACCEPT_WITH_OBSERVATIONS; 001 and 002 VERIFIED_CLOSED; new MINOR PR-007 (marker skips pass the check).

## Round 2 → fix `45999a9` (PR-OPS-CI-HIST-007 MINOR, -010c)
- The check walks every name in the function, decorators included, and rejects any name with `skip` or `xfail`
  other than `skip_without_history`; it also rejects a module-level `pytestmark` naming skip/xfail. Blank lines fixed.
- Planted in `test_s4var_packages.py`, each alone: `@pytest.mark.skipif` (N1), bare `@pytest.mark.skip` (N2),
  module `pytestmark = pytest.mark.skipif(...)` (N12), `pytest.xfail`, `raise pytest.skip.Exception` → each 1 failed;
  clean → 9 passed.
- KB-A (i) file set (nine files + `test_ops_ci_fast.py` + `test_wp4a_change_sheet_index.py`): 371 collected.
- Full suite on `45999a9` (`PEEP_REQUIRE_HISTORY=1`): 3625 passed, 267 skipped (42 min) + serial 3 passed, exit 0.
  PR CI on `45999a9`: success.
- Review r3: ACCEPT_WITH_OBSERVATIONS; 007 and 010 VERIFIED_CLOSED; new MINOR PR-011 (a skip marker reached through a
  module-level variable, e.g. `@requires_git`, passes the name check). Reviewer recommends carrying it to OI-195 with a
  run-time marker check (`item.iter_markers()`); owner to decide (carry, or one more fix round now).

## Not taken in this task (observations for OI-195)
PR-011 if the owner carries it, PR-012 (substring rule rejects a legitimate name like `skipped_paths`; loud), PR-008 (helper check is a text match; the KB-A shared test covers it), PR-009 (workflow test brittle on a YAML int /
a second checkout step; loud failures), PR-004 (Windows: symlink test, Git Bash on PATH), PR-006 (skip location shows
`_history.py`).
