# OPS-CI-HIST — result r1 (author)

Code commit `b136663` on `task/OPS-CI-HIST` (base main `c817884`), PR #69.

## Checks (author)
| Check | Result |
|---|---|
| KB-A (i) full history + `PEEP_REQUIRE_HISTORY=1`: nine S4 package files + `test_ops_ci_fast.py` + `test_wp4a_change_sheet_index.py` | 367 passed — correction (PR-OPS-CI-HIST-010a): that run used the glob `test_s4*_packages.py`, which also takes `test_s4lout_packages.py`; the nine named files + the two others collect 361 on `b136663` |
| KB-A (ii) depth-1 clone + flag | all 9 change-set tests FAILED |
| KB-A (iii) depth-1 clone, no flag | 9 skipped (local behaviour unchanged) |
| `ruff check src tests migrations tools` | all checks passed |
| Full suite `tools/ci/run_tests.sh 2` with `PEEP_REQUIRE_HISTORY=1` on `b136663` | 3615 passed, 267 skipped (41 min) + serial 3 passed, exit 0 |
| PR #69 CI run 49405418678 (`b136663`) | scope, stack, ui, test (1)/(2)/(3) all success: 736 + 1667 (267 skipped) + 1212 passed, serial 3; log shows `fetch-depth: 0` and `PEEP_REQUIRE_HISTORY: 1` |
| Which shard runs which change-set test (`PEEP_SHARD=k/3 --collect-only`) | 1: DCDC, LDR, REC; 2: NPCW, TOPO; 3: BAT, FIX, NP, VAR — all nine ran with the flag on, so none skipped |

+1 test against the OPS-OI196 count (3614): `test_change_scope_handles_quoted_and_odd_file_names` was split in two.
The first local run failed at once because PostgreSQL had stopped with an earlier session restart (connection
refused, not a test failure); the run above is complete. Windows: the owner re-runs `pytest -q tests/contracts -k
change` after the merge (expected 0 failed); CI has no Windows runner.
