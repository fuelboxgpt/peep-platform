# Review — OPS-CI-HIST — fix round: contract tests for the full-history CI lines and the skip helper — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (task review, `task-reviewer`, Opus), no part in the authoring (DR-061, DR-074); 2026-12-15 |
| Reviewed branch / commit | `task/OPS-CI-HIST` at `079c581` (fix commit on top of `b136663`, which round 1 reviewed). Scope: the diff `b136663..079c581` (1 file, `tests/contracts/test_ops_ci_fast.py`, +30 lines) and the closure of PR-OPS-CI-HIST-001 and -002. Reviewed in a detached worktree `/tmp/rev2-OPS-CI-HIST` (removed after the review) |
| Inputs read | The fix diff and `tests/contracts/test_ops_ci_fast.py` (the new tests and `_workflow()`, which uses `pytest.importorskip("yaml")`). Touched files: `.github/workflows/ci.yml` (read by the new workflow test); `tests/contracts/_history.py` (its source text is checked by the new workflow test); the nine `tests/contracts/test_s4{bat,dcdc,fix,ldr,np,npcw,rec,topo,var}_packages.py` (parsed by the new AST test: the change-set functions and their imports); `pyproject.toml` (to check that PyYAML is a dev dependency, so the workflow test cannot skip in CI); `tests/conftest.py` (the `PEEP_SHARD` file round-robin, to re-run the author's shard claim). My round-1 review `REVIEW_claude_OPS-CI-HIST_r1.md` (for the list of findings and D7–D12 only), `tasks/OPS-CI-HIST/TASK_BRIEF.md` §KB, the review template. Read after my own runs: the author's result `tasks/OPS-CI-HIST/RESULT_r1.md` (uncommitted, covers `b136663` only) and the author's suite log `/tmp/cihist_suite2.log` |
| Outcome | **ACCEPT_WITH_OBSERVATIONS**. PR-001 is closed: D9–D12 are all killed now. PR-002 is closed for what round 1 asked: D7 and D8 are killed. The new AST check still lets two skip routes through: a `@pytest.mark.skipif` / `@pytest.mark.skip` decorator, and a module-level `pytestmark`. A test with either would skip silently in CI even with the flag set (PR-007, MINOR). The author's full suite on `079c581` passes (`exit=0`). |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | Full suite, **author's run** on `079c581` (main tree HEAD `079c581`; log `/tmp/cihist_suite2.log`, header `== parallel part (shard 1/1): pytest -q -n 2 -m 'not serial'`). Following the caller's instruction, I did not start a suite of my own | Parallel part: `3625 passed, 267 skipped in 2968.13s (0:49:28)`. Serial part: `3 passed, 3892 deselected in 2.75s`. `exit=0`. No FAILED or ERROR lines. 3625 = 3615 (round 1) + the 10 new tests, and 3625 + 267 + 3 = 3895, which matches my `--collect-only tests` count (`3895 tests collected`). Note: the main tree also holds uncommitted edits to `tasks/HANDOFF.md` and `tools/dashboard/status.py` that are not part of the branch. Both are records-list paths |
| 1b | `PEEP_REQUIRE_HISTORY=1 pytest -q tests/contracts tests/golden` (reviewer, worktree, full history) | `833 passed in 55.02s` (round 1: 823; +10 new) |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 2b | `git diff b136663..079c581 --check` | no output, exit 0 |
| 3 | `python -m peep.api.openapi --check` | Not re-run: the fix touches no `src/` file (round 1: `openapi: up to date`) |
| 4 | register IDs: duplicates | The fix makes no register change |
| 5 | migration chain, one head | The fix makes no migration change |
| 6 | New tests alone: `pytest tests/contracts/test_ops_ci_fast.py -k "full_history or history_helper"` | `10 passed, 53 deselected` |

## Known bug types (from the brief)

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| KB-A (a history test skips silently) | (ii) depth-1 clone of `task/OPS-CI-HIST` (`079c581`) + `PEEP_REQUIRE_HISTORY=1`, nine change-set tests | `9 failed, 255 deselected` | D7, D8 (round-1 survivors of the shared test) | The shared test still does not reach those branches. The new contract test now catches them (table below). In the same clone the new tests give `10 passed`, so they do not depend on the history |
| KB-A | The new static test `test_change_set_tests_skip_only_through_the_history_helper` | `9 passed` | N1, N2, N12 (skip by decorator or `pytestmark`) | **No**: see PR-007. Shown silent in a real run: with N1 planted, `PEEP_REQUIRE_HISTORY=1 pytest -rs …test_s4var… -k change_set` (git hidden from PATH) gives `SKIPPED [1] tests/contracts/test_s4var_packages.py:302: git missing` / `1 skipped` |

## Probes (P1…P8, `tasks/README.md`)

| Probe type | What was tried | Real output | Defect? |
|---|---|---|---|
| P1 Missing input | Is the new workflow test skippable? `_workflow()` calls `pytest.importorskip("yaml")` | `pyproject.toml` dev extra holds `"pyyaml>=6"`, and CI installs `.[dev]`, so it cannot skip in CI | No |
| P1 Missing input | New tests in a depth-1 clone + flag | `10 passed` (they read files only, not history) | No |
| P2 Prefix selection | Does the `test_change_set_` prefix select exactly the intended function in each file? | `assert len(funcs) == 1` passes for all nine files. Each file's selected function matches the one round 1 identified (bat `…only_the_three_kernels`, rec `…has_no_code`, topo `…touches_no_core_code`, etc.); `ldr` uses the full name. A rename or a second `test_change_set_*` fails loudly (`len != 1`) and does not pass vacuously | No |
| P2 Brittleness | `PEEP_REQUIRE_HISTORY: 1` (YAML int instead of string) in `ci.yml` (N9) | the workflow test FAILS (`1 == "1"` is False), although GitHub would export `"1"` either way | Brittle but loud; OBSERVATION (PR-009) |
| P8 Seam | `ast.walk(funcs[0])` also walks the decorator list, but the check is `n.endswith("skip")` on call names | `pytest.mark.skipif(...)` ends with `skipif`; bare `@pytest.mark.skip` is not a Call; a module-level `pytestmark = pytest.mark.skipif(...)` is outside the function | Yes: PR-007 |
| P8 Seam | String check on `_history.py` | It is satisfied by the exact text anywhere in the file, including a comment (N8), and it does not test the behaviour (N7) | Partly: PR-008 (OBSERVATION; the KB-A shared test catches both) |
| P8 Seam | Shard placement (author claim) | Full `--collect-only tests` per `PEEP_SHARD=k/3`: shard 1 `dcdc ldr rec`; shard 2 `npcw topo` (+ the 9 new AST tests); shard 3 `bat fix np var` | No |
| P3–P7 | Not applicable (no data, API, freeze or formula) | — | — |

## Planted defects (reviewer's own, one at a time in the detached worktree, `git checkout -- .` after each)

D7–D12 are the round-1 defects, re-run against the new tests (`pytest tests/contracts/test_ops_ci_fast.py test_ops_ci_shard.py test_ops_ci_timeout.py`). N1–N12 are new defects aimed at the new tests (`-k "full_history or history_helper"`).

| # | Defect planted | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| D7 | `test_s4rec`: not-a-checkout call → `pytest.skip(` | ci_fast/shard/timeout | KILLED (`1 failed, 75 passed`; round 1: survived the contract tests) | `test_change_set_tests_skip_only_through_the_history_helper[rec]` |
| D8 | `test_s4np`: git-missing call → `pytest.skip(` | same | KILLED (`1 failed, 75 passed`) | `…history_helper[np]` |
| D9 | `ci.yml`: `PEEP_REQUIRE_HISTORY` → `PEEP_REQUIRE_HIST` | same | KILLED (round 1: SURVIVED) | `test_workflow_test_job_checks_out_full_history_and_requires_it` |
| D10 | `ci.yml`: value `"1"` → `"0"` | same | KILLED (round 1: SURVIVED) | same |
| D11 | `ci.yml`: test job `fetch-depth: 0` → `1` | same | KILLED (round 1: SURVIVED) | same |
| D12 | `ci.yml`: the test job's `with: fetch-depth: 0` commented out | same | KILLED (round 1: SURVIVED) | same |
| N1 | `test_s4var`: `@pytest.mark.skipif(True, reason="x")` on the change-set function | new tests | **SURVIVED** (`10 passed`) | — |
| N2 | `test_s4var`: bare `@pytest.mark.skip` on the change-set function | new tests | **SURVIVED** (`10 passed`) | — |
| N12 | `test_s4np`: module-level `pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="no git")` | new tests | **SURVIVED** (`9 passed`) | — |
| N3 | `test_s4bat`: shallow branch `skip_without_history(` → `return (` | new tests | SURVIVED (out of reach of a name check; the KB-A shared test catches it) | — |
| N4 | `test_s4topo`: shallow branch → `raise pytest.skip.Exception(` | new tests | SURVIVED (the name ends in `Exception`) | — |
| N5 | `test_s4fix`: shallow branch → `pytest.xfail(` | new tests | SURVIVED | — |
| N10 | `test_s4rec`: → `getattr(pytest, "skip")(` | new tests | SURVIVED (contrived) | — |
| N11 | `test_s4dcdc`: `pytest.importorskip("nonexistent_git_module") or skip_without_history(…)` | new tests | KILLED | `…history_helper[dcdc]` |
| N6 | `ci.yml`: step-level `PEEP_REQUIRE_HISTORY: "0"` added to the "Full test suite" step (overrides the job env) | new tests | SURVIVED (contrived) | — |
| N7 | `_history.py`: `… == "1":` → `… == "1" and False:` | new tests | SURVIVED (the KB-A shared test catches it) | — |
| N8 | `_history.py`: reads `PEEP_REQUIRE_HISTORYY`, with the exact pinned string in a trailing comment | new tests | SURVIVED (the KB-A shared test catches it) | — |
| N9 | `ci.yml`: `"1"` → `1` (int) | new tests | KILLED (brittle: GitHub would export "1" either way) | workflow test |

All six round-1 survivors in scope (D7–D12) are killed. Among the new defects, N1, N2 and N12 matter (PR-007). They are ordinary ways to skip a test, and they bring back exactly the silent skip that PR-OPS-OI196-001 was about. The KB-A shared test (ii) would catch them, but the shared test is a manual check and does not run in CI.

## Author's pre-hand-over check re-run

`RESULT_r1.md` covers `b136663` only. There is no result report for the fix commit.

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| KB-A (ii) depth-1 clone + flag → all 9 change-set tests FAILED | On `079c581`: `9 failed, 255 deselected` | Yes |
| Shard placement: 1 DCDC, LDR, REC; 2 NPCW, TOPO; 3 BAT, FIX, NP, VAR | Full-suite `--collect-only` per shard: identical | Yes |
| KB-A (i) "nine S4 package files + `test_ops_ci_fast.py` + `test_wp4a_change_sheet_index.py` → 367 passed" (on `b136663`) | That file set collects `361 tests` on `b136663`; on `079c581` it gives `371 passed` (= 361 + 10) | **No** (count differs by 6; the result is still a pass). See PR-010 |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-OPS-CI-HIST-001 | MINOR | `ci.yml` job `test`; `test_ops_ci_fast.py` | Round 1: no contract test pinned the env flag and `fetch-depth: 0`. Now `test_workflow_test_job_checks_out_full_history_and_requires_it` pins both, plus the name and value in `_history.py` | D9–D12 KILLED | — | r1 | VERIFIED_CLOSED |
| PR-OPS-CI-HIST-002 | OBSERVATION | change-set skip ladders | Round 1: a not-a-checkout or git-missing call site that goes back to `pytest.skip` passed the shared test. The new AST test catches it | D7, D8 KILLED; N11 (`importorskip`) KILLED | — | r1 | VERIFIED_CLOSED (for the scope round 1 asked; see PR-007 for what remains) |
| PR-OPS-CI-HIST-007 | MINOR | `tests/contracts/test_ops_ci_fast.py::test_change_set_tests_skip_only_through_the_history_helper` | The docstring says "every skip in the nine change-set tests goes through skip_without_history", but the check only rejects call names that end in `skip`. Three common ways to skip pass it: `@pytest.mark.skipif(...)` (the name ends in `skipif`), bare `@pytest.mark.skip` (not a Call), and a module-level `pytestmark = pytest.mark.skipif(...)` (outside the function). Each of these skips silently in CI with `PEEP_REQUIRE_HISTORY=1`, because a marker skip never goes through the helper. Less likely routes also pass: `pytest.xfail`, `raise pytest.skip.Exception` | N1, N2, N12 SURVIVED. With N1 planted and the flag set: `SKIPPED [1] tests/contracts/test_s4var_packages.py:302: git missing` | (a) Over every node in the function, including `decorator_list` (`ast.Attribute` and `ast.Name`, not only Calls), reject any dotted name containing `skip` or `xfail` other than `skip_without_history`. (b) Also assert that the module has no top-level `pytestmark` assignment that names `skip`/`skipif`/`xfail`. Or check at run time: in a collection hook, assert that the nine collected items have no `skip`/`skipif`/`xfail` marker (`item.iter_markers`). That also covers markers added in a conftest | — | NEW |
| PR-OPS-CI-HIST-008 | OBSERVATION | same file, `test_workflow_test_job_checks_out_full_history_and_requires_it`, last assert | The `_history.py` check is a substring match on the source text. The exact text in a comment satisfies it while the code reads another name (N8), and a dead condition passes too (N7). The KB-A shared test catches both, so nothing slips into CI unnoticed today; but a behavioural check is just as cheap | N7, N8 SURVIVED the new tests | A behavioural unit test of `skip_without_history`: `monkeypatch.setenv("PEEP_REQUIRE_HISTORY", "1")` → `pytest.raises(pytest.fail.Exception)`; `delenv` → `pytest.raises(pytest.skip.Exception)`. Keep the name check against `ci.yml` by importing a module constant (e.g. `_history.FLAG`) instead of matching text | — | NEW |
| PR-OPS-CI-HIST-009 | OBSERVATION | same test | Brittle in two loud ways and one silent one: (i) `PEEP_REQUIRE_HISTORY: 1` (YAML int) fails the test, although GitHub exports `"1"`; (ii) a second `actions/checkout` step in `test` fails `len(checkout) == 1`; (iii) a step-level `env` that overrides the flag to `"0"` is not seen (N6, contrived) | N9 KILLED, N6 SURVIVED | Optional: compare `str(...)`; also assert that no step `env` in `test` redefines `PEEP_REQUIRE_HISTORY` | — | NEW |
| PR-OPS-CI-HIST-010 | OBSERVATION | `tasks/OPS-CI-HIST/RESULT_r1.md` | (a) The KB-A (i) count "367 passed" does not reproduce for the file set named: that set collects 361 tests on `b136663` (371 on `079c581`). (b) There is no result report for the fix commit yet. (c) Cosmetic: the diff leaves three blank lines before the new workflow test and one blank line before `test_dev_extra_…` (PEP 8 E303/E302; `ruff` passes because those rules are not selected) | `--collect-only` → `361 tests collected`; run → `371 passed` | Correct the count (or name the extra file), and add a result for `079c581` quoting `3625 passed, 267 skipped` + `3 passed`, `exit=0`. Fix the blank lines when the test is next touched | — | NEW |
| PR-OPS-CI-HIST-003…006 | — | — | Out of scope this round (round-1 observations; 003 already VERIFIED_CLOSED) | — | — | r1 | not re-checked |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| PR-001 correction: the `ci.yml` flag and `fetch-depth: 0` are pinned by a contract test | MET | D9–D12 killed |
| PR-002 correction: a static check that the change-set functions call no `pytest.skip` | MET (as worded in round 1); PARTIAL against the test's own docstring ("every skip") | PR-007 |
| Full suite passes | MET | author's run on `079c581`: `3625 passed, 267 skipped` + `3 passed`, `exit=0` |
| `tests/contracts tests/golden`, ruff | MET | `833 passed`; `All checks passed!` |

## Validation-claims check

The fix commit message claims the two findings are addressed. For the findings as worded in round 1, that holds (D7–D12 killed). There is no result report for the fix yet. Round 1's KB-A (i) count (367) does not reproduce (PR-010). No test claim was made without evidence.

## Items the reviewer could not verify

- PR CI run for `079c581` (not seen).
- Windows behaviour (unchanged from round 1; out of scope).

## Decisions the reviewer believes need the owner

- **PR-007: close the marker-skip gap now, or later?** (a) *Recommended:* now, in this task. It is a few lines in the AST test (reject any `skip`/`skipif`/`xfail` name, including decorators and a module `pytestmark`), or a marker check at collection time. Then the static check matches its docstring, and no ordinary way of skipping can bring back the silent skip in CI. (b) Merge as is and carry PR-007 (with PR-008) to the OI-195 test-maintenance task. Meanwhile a `skipif` added to one of the nine tests would skip silently in CI. Only the manual KB-A shared test (ii) would notice it.
