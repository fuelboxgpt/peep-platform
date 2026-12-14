# OPS-CI-SHARD on task/S4-BAT — `ci / test` on three runners

Owner request 2026-12-14 18:10 IST: the first CI run of `task/S4-BAT` stopped at the 45-minute `test` limit
(OPS-CI-TIMEOUT, DR-088) while tests were still running, so the suite is split before S4-BAT merges.

- `.github/workflows/ci.yml`: the `test` job is a matrix `shard: [1, 2, 3]`, `fail-fast: false`, `timeout-minutes: 45`
  per shard. The full-suite step sets `PEEP_SHARD: "${{ matrix.shard }}/3"`. ruff, the OpenAPI check, the records-only
  check and the GD-01 spike run on shard 1 only. Checks now report as `test (1)`, `test (2)`, `test (3)`.
- `tests/conftest.py` (new): with `PEEP_SHARD=k/N` pytest keeps only the test files at sorted positions k-1 mod N
  (round-robin by file, after `-m` deselection); unset or `1/1` keeps everything. Deterministic, so every xdist worker
  of a runner collects the same tests.
- `tools/ci/run_tests.sh`: passes `PEEP_SHARD` to the parallel part; the serial part runs on shard 1 only.
- Tests: new `tests/contracts/test_ops_ci_shard.py` (matrix shape, one-off steps on shard 1, the split of the real
  suite into three disjoint shards covering it, `run_tests.sh` per shard); `test_ops_ci_fast.py` and
  `test_ops_ci_timeout.py` updated for the matrix job. Collection check: 963 + 1341 + 1496 parallel tests + 6 serial
  = 3806, the whole suite.
- Local run (DR-087): `pytest -q tests/contracts tests/golden` 777 passed; ruff clean.
- Not yet decided: DR-088 is extended by this change; no new DR number was used. If branch protection on `main`
  requires a check named `test`, it must be changed to `test (1)`, `test (2)` and `test (3)`.

## Fix after the first sharded run (owner report 2026-12-14 18:35 IST)

The sharded CI ran in 9 min 55 s. `test (2)` and `test (3)` failed only in `tests/contracts/test_ops_ci_fast.py`: its
nested `run_tests.sh` and `pytest` subprocesses inherited `PEEP_SHARD=2/3` / `3/3`, so they filtered files and skipped
the serial part. `_clean_env` in `test_ops_ci_fast.py` and `test_ops_ci_timeout.py` now drops `PEEP_SHARD`. Checked with
every test of the three CI contract files run under an inherited `PEEP_SHARD=2/3` (`--noconftest`): 65 passed (6 failed
before the fix); each of `PEEP_SHARD=1/3, 2/3, 3/3` over `test_ops_ci_fast.py test_ops_ci_shard.py tests/golden`
passed; contracts+golden 777 passed.
