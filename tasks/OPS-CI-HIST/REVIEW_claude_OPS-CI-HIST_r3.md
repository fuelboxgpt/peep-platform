# Review — OPS-CI-HIST — fix round: the skip check also rejects skip/xfail markers and a skipping pytestmark — round 3

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (task review, `task-reviewer`, Opus), no part in the authoring (DR-061, DR-074); 2026-12-15 |
| Reviewed branch / commit | `task/OPS-CI-HIST` at `45999a9` (fix commit on top of `079c581`, which round 2 reviewed). Scope: the diff `079c581..45999a9` (1 file, `tests/contracts/test_ops_ci_fast.py`, +8 −5) and the closure of PR-OPS-CI-HIST-007 and -010c. Reviewed in a detached worktree `/tmp/rev3-OPS-CI-HIST` |
| Inputs read | The fix diff and `tests/contracts/test_ops_ci_fast.py` around the changed test. Touched files: the nine `tests/contracts/test_s4{bat,dcdc,fix,ldr,np,npcw,rec,topo,var}_packages.py` (the new AST check parses them; I read their imports and change-set functions); `tests/contracts/_history.py` (the helper the check whitelists). My round-2 review `REVIEW_claude_OPS-CI-HIST_r2.md` (findings and planted defects N1–N12 only), the review template. Read after my own runs: the author's `tasks/OPS-CI-HIST/RESULT_r2.md` (uncommitted) and the author's suite log `/tmp/cihist_suite3.log` |
| Outcome | **ACCEPT_WITH_OBSERVATIONS**. PR-007 is closed for every route round 2 named: N1, N2, N12, `pytest.xfail` (N5) and `raise pytest.skip.Exception` (N4) are all killed now, and the blank-line slip (PR-010c) is fixed. A name check still misses a skip marker that reaches the function through a module-level alias: `requires_git = pytest.mark.skipif(...)` then `@requires_git` passes the check and skips silently in CI with the flag set (PR-011, MINOR). Two loud false positives are possible (PR-012, OBSERVATION). The author's full suite on `45999a9` passes (`exit=0`) |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | Full suite, **author's run** on `45999a9` (main tree HEAD `45999a9c961f…`; log `/tmp/cihist_suite3.log`, header `== parallel part (shard 1/1): pytest -q -n 2 -m 'not serial'`). Following the caller's instruction, I did not start a suite of my own | Parallel part: `3625 passed, 267 skipped in 2535.25s (0:42:15)`. Serial part: `3 passed, 3892 deselected in 2.25s`. `exit=0`. No FAILED or ERROR lines. Same counts as round 2 (the fix adds no test, it changes the nine parametrised cases); 3625 + 267 + 3 = 3895 = my `--collect-only tests` (`3895 tests collected`). The main tree also holds uncommitted edits to `tasks/HANDOFF.md` and `tools/dashboard/status.py` (records-list paths, not on the branch) |
| 1b | `PEEP_REQUIRE_HISTORY=1 pytest -q tests/contracts tests/golden` (reviewer, worktree, full history) | `833 passed in 78.34s (0:01:18)` (round 2: 833) |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 2b | `git diff 079c581..45999a9 --check`; `ruff check --preview --select E301,E302,E303,E305 tests/contracts/test_ops_ci_fast.py` | no output, exit 0; `All checks passed!` (PR-010c fixed: two blank lines before the workflow test and before `test_dev_extra_…`) |
| 3 | `python -m peep.api.openapi --check` | Not run: the fix touches no `src/` file |
| 4 | register IDs: duplicates | The fix makes no register change |
| 5 | migration chain, one head | The fix makes no migration change |
| 6 | New tests alone: `pytest tests/contracts/test_ops_ci_fast.py -k "full_history or history_helper"` | `10 passed, 53 deselected in 0.11s` |

## Known bug types (from the brief)

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| KB-A (a history test skips silently) | The static test `test_change_set_tests_skip_only_through_the_history_helper` (the in-CI guard for KB-A that this fix extends) | `9 passed` | N1, N2, N12, N4, N5 (round-2 survivors); R6, R7, R9 (new marker routes) | **Yes** for all of them (table below) |
| KB-A | same | same | R1 (decorator through a module-level marker alias), R2/R3 (`pytestmark` through an alias or `+=`) | **No**: PR-011. Shown silent in a real run: with R1 planted and git hidden from PATH, `PEEP_REQUIRE_HISTORY=1 pytest -rs tests/contracts/test_s4var_packages.py -k change_set` gives `SKIPPED [1] tests/contracts/test_s4var_packages.py:303: no git` / `1 skipped, 60 deselected`, while `-k history_helper` gives `9 passed` |

The KB-A shared test (ii) (depth-1 clone + flag) is unchanged by this fix and was not re-run this round (round 2: `9 failed`).

## Probes (P1…P8, `tasks/README.md`)

| Probe type | What was tried | Real output | Defect? |
|---|---|---|---|
| P2 Vacuity | Does every one of the nine cases still select one function and see the helper? | `len(funcs) == 1` and `"skip_without_history" in names` hold for all nine (`9 passed`); every function calls the helper by its bare name (grep: 4 call sites in seven files, 3 in `ldr` and `topo`) | No |
| P2 False positive | A legitimate local name containing `skip` in a change-set function: `skipped_paths = []` added to `test_s4var` | `AssertionError … assert not ['skipped_paths']` / `1 failed` | Loud false positive; OBSERVATION (PR-012) |
| P2 False positive | The helper called through its module: `from . import _history` + `_history.skip_without_history(…)` in `test_s4rec` | `assert not ['_history.skip_without_history']` / `1 failed` | Loud false positive; OBSERVATION (PR-012) |
| P8 Seam | Decorator or `pytestmark` that names the marker through a module-level variable (R1, R2) | Both pass the check (`10 passed`); R1 skips silently at run time (quoted above) | Yes: PR-011 |
| P8 Seam | `pytestmark += [...]` (an `ast.AugAssign`, not `Assign`/`AnnAssign`) (R3) | passes the check (`10 passed`) | Yes: PR-011 (contrived) |
| P8 Seam | Indirect calls: `from pytest import skip as _bail` (R4), a module helper `_no_history()` that calls `pytest.skip` (R5), `getattr(pytest, "skip")` (N10) | all pass the check | Contrived; out of reach of a name check; the KB-A shared test (ii) catches them. Noted under PR-011 |
| P8 Seam | `pytestmark: list = [pytest.mark.skip(...)]` (AnnAssign) (R7) | caught (`1 failed`) | No |
| P1, P3–P7 | Not applicable (no data, API, freeze or formula) | — | — |

## Planted defects (reviewer's own, one at a time in the detached worktree, `git checkout -- .` after each; driver `/tmp/rev3-scripts/plant.py`)

Tests run for each: `pytest tests/contracts/test_ops_ci_fast.py -k "full_history or history_helper"`.

| # | Defect planted | KILLED / SURVIVED | First failing test |
|---|---|---|---|
| N1 | `test_s4var`: `@pytest.mark.skipif(True, reason="x")` on the change-set function | KILLED (r2: SURVIVED) | `…history_helper[var]` |
| N2 | `test_s4var`: bare `@pytest.mark.skip` | KILLED (r2: SURVIVED) | `…history_helper[var]` |
| N12 | `test_s4np`: module `pytestmark = pytest.mark.skipif(shutil.which("git") is None, …)` | KILLED (r2: SURVIVED) | `…history_helper[np]` |
| N4 | `test_s4topo`: shallow branch → `raise pytest.skip.Exception(` | KILLED (r2: SURVIVED) | `…history_helper[topo]` |
| N5 | `test_s4fix`: shallow branch → `pytest.xfail(` | KILLED (r2: SURVIVED) | `…history_helper[fix]` |
| N10 | `test_s4rec`: not-a-checkout call → `getattr(pytest, "skip")(` | SURVIVED (contrived; string, not a name) | — |
| R1 | `test_s4var`: module `requires_git = pytest.mark.skipif(shutil.which("git") is None, …)`; `@requires_git` on the function | **SURVIVED** | — |
| R2 | `test_s4np`: module `_NOGIT = pytest.mark.skipif(…)`; `pytestmark = [_NOGIT]` | **SURVIVED** | — |
| R3 | `test_s4np`: `pytestmark = []` then `pytestmark += [pytest.mark.skipif(…)]` | SURVIVED (contrived) | — |
| R4 | `test_s4rec`: `from pytest import skip as _bail`; not-a-checkout call → `_bail(` | SURVIVED (contrived) | — |
| R5 | `test_s4bat`: module helper `def _no_history(reason): pytest.skip(reason)`; shallow call → `_no_history(` | SURVIVED (out of reach of a name check) | — |
| R6 | `test_s4fix`: `@pytest.mark.xfail(reason="x")` on the function | KILLED | `…history_helper[fix]` |
| R7 | `test_s4topo`: `pytestmark: list = [pytest.mark.skip(reason="x")]` | KILLED | `…history_helper[topo]` |
| R8 | `test_s4dcdc`: git-missing call → `pytest.importorskip("git_missing")` | KILLED | `…history_helper[dcdc]` |
| R9 | `test_s4var`: `@pytest.mark.skipif(sys.platform != "nope", …)` | KILLED | `…history_helper[var]` |
| R10 | `test_s4ldr`: shallow call → `return skip_without_history.__name__ and None or skip_without_history(…)` | KILLED (`skip_without_history.__name__` is rejected) | `…history_helper[ldr]` |
| R11 | `test_s4var`: first line of the function → `pytest.skip('always')` | KILLED | `…history_helper[var]` |

17 defects: 11 killed, 6 survived. All five round-2 survivors that the fix aimed at are killed. Of the survivors, R1 and R2 are ordinary pytest style (a named marker reused on a test or in `pytestmark`), and R1 is a decorator, which the new comment says is covered ("decorators included"). R3, R4, R5 and N10 are indirections that no name check can follow; the KB-A shared test (ii) catches them.

## Author's pre-hand-over check re-run

| Author entry (`RESULT_r2.md`, round 2 → fix `45999a9`) | Re-run result | Reproduces? |
|---|---|---|
| N1, N2, N12, `pytest.xfail`, `raise pytest.skip.Exception` → each 1 failed; clean → 9 passed | N1, N2, N12 each `1 failed, 9 passed`; `pytest.xfail` (in `fix`) and `raise pytest.skip.Exception` (in `topo`) each `1 failed`; clean `-k history_helper` → `9 passed` | Yes |
| KB-A (i) file set (nine files + `test_ops_ci_fast.py` + `test_wp4a_change_sheet_index.py`): 371 collected | `371 tests collected in 0.42s` | Yes (closes PR-010a) |
| Full suite on `45999a9`: "SEE_SUITE3" | The log now ends `3625 passed, 267 skipped` + `3 passed, 3892 deselected`, `exit=0` | Yes (the placeholder in `RESULT_r2.md` should be filled with these counts) |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-OPS-CI-HIST-007 | MINOR | `tests/contracts/test_ops_ci_fast.py::test_change_set_tests_skip_only_through_the_history_helper` | Round 2: `@pytest.mark.skipif`, bare `@pytest.mark.skip`, a module `pytestmark`, `pytest.xfail` and `raise pytest.skip.Exception` passed the check. The check now walks every `Name`/`Attribute` in the function (decorators included) and rejects a skipping `pytestmark` | N1, N2, N12, N4, N5 KILLED; R6–R9, R11 KILLED | — | r2 | VERIFIED_CLOSED (for every route round 2 named; see PR-011 for what remains) |
| PR-OPS-CI-HIST-010 | OBSERVATION | `RESULT_r1.md`; `test_ops_ci_fast.py` blank lines | (a) The KB-A (i) count is corrected to 371 and reproduces. (b) A result report for the fix rounds exists (`RESULT_r2.md`). (c) The blank lines are fixed. Left: `RESULT_r2.md` still says "Full suite on `45999a9`: SEE_SUITE3" | `371 tests collected`; `git diff --check` clean; ruff E30x (preview) `All checks passed!`; suite log `exit=0` | Fill in the suite counts (`3625 passed, 267 skipped` + `3 passed`, `exit=0`) | r2 | VERIFIED_CLOSED (placeholder fill is a records edit) |
| PR-OPS-CI-HIST-011 | MINOR | same test | The check matches names textually, so a skip marker reached through a module-level variable passes: `requires_git = pytest.mark.skipif(shutil.which("git") is None, reason="no git")` then `@requires_git` on the change-set function (R1), or `pytestmark = [_NOGIT]` (R2), or `pytestmark += [...]` (R3, an `AugAssign`, which the `pytestmark` filter does not look at). R1 and R2 are common pytest style, and R1 is a decorator, which the new comment says is covered. Each skips silently in CI with `PEEP_REQUIRE_HISTORY=1`. Indirect calls (R4 import alias, R5 module helper, N10 `getattr`) also pass; no name check can follow those, and the KB-A shared test (ii) catches them | R1, R2, R3 SURVIVED. With R1 and git hidden from PATH: `SKIPPED [1] tests/contracts/test_s4var_packages.py:303: no git`, while the check gives `9 passed` | Preferred (as round 2 offered): a run-time check on the collected items — e.g. in `tests/conftest.py` `pytest_collection_modifyitems`, when `PEEP_REQUIRE_HISTORY=1`, fail if any of the nine change-set items has a `skip`/`skipif`/`xfail` marker (`item.iter_markers()`). That covers R1–R3 and markers added by a conftest, whatever the spelling. Cheaper alternative: in the AST test, also reject decorators and `pytestmark` values (including `AugAssign`) that name a module-level variable whose assigned value names `skip`/`xfail` | — | NEW |
| PR-OPS-CI-HIST-012 | OBSERVATION | same test | The substring rule rejects legitimate names: a local `skipped_paths` in a change-set function, or the helper called as `_history.skip_without_history(...)` (its own module path) both fail the test. Both failures are loud, so nothing slips through; they only cost a confusing red test later | `assert not ['skipped_paths']`; `assert not ['_history.skip_without_history']` | Optional: compare the last dotted component against a fixed set (`skip`, `skipif`, `xfail`, `importorskip`, `Skipped`, `Exception` under `skip`), and accept any name ending in `.skip_without_history` | — | NEW |
| PR-OPS-CI-HIST-008, -009 | OBSERVATION | — | Not touched by this fix; the author carries them to OI-195 (`RESULT_r2.md`) | — | — | r2 | not re-checked |
| PR-OPS-CI-HIST-003…006 | — | — | Out of scope this round | — | — | r1 | not re-checked |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| PR-007 correction: decorator and `pytestmark` skips, `xfail` and `skip.Exception` are rejected | MET | all five named routes killed |
| The static check matches its comment ("any other skip or xfail route, decorators included") | PARTIAL | a decorator through a marker alias passes (PR-011) |
| PR-010c blank lines | MET | |
| Full suite passes | MET | author's run on `45999a9`: `3625 passed, 267 skipped` + `3 passed`, `exit=0` |
| `tests/contracts tests/golden` with the flag, ruff | MET | `833 passed`; `All checks passed!` |

## Validation-claims check

`RESULT_r2.md` claims five planted routes each fail the check and the clean run passes; both reproduce. The 371 count reproduces. The full-suite entry was a placeholder at hand-over; the log has since finished with `exit=0`. No test claim was made without evidence.

## Items the reviewer could not verify

- PR CI run for `45999a9` (not seen).
- Windows behaviour (out of scope).

## Decisions the reviewer believes need the owner

- **PR-011: close the marker-alias gap now, or carry it?** (a) *Recommended:* carry it to the OI-195 test-maintenance task together with PR-008, -009 and -012, and fix it there with the run-time marker check (a few lines in a collection hook), which also makes the AST name list unnecessary. Impact: until then, a named marker such as `@requires_git` added to one of the nine tests would skip silently in CI; only the manual KB-A shared test (ii) would notice. (b) Fix it now in this task (one more fix round, about 10 lines plus a full suite, ~45 min). Impact: the CI guard then matches its comment before merge.
