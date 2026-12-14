# OPS-CI-TIMEOUT — CI fails fast instead of hanging — pre-build brief

| Field | Value |
|---|---|
| Asked by | Owner, 14 Dec 2026 (Duet chat): `pytest-timeout` and/or sharding so `ci / test` fails fast with a traceback instead of hanging or taking 20+ minutes |
| Brief written | Claude in the Duet channel "peep-platform", 14 Dec ~16:15 IST |
| Record | DR-088 (next free number; DR-082…086 are reserved for S4 tasks, DR-087 is OPS-CI-FAST) |
| Kind | Operations only: no `src/`, `migrations/`, `contracts/` or package change; no test selection change |

## 1. What we have

- No job in `.github/workflows/ci.yml` has `timeout-minutes`, so a hang runs to GitHub's 6-hour job limit. The PR #55
  re-run sat on "bringing up nodes..." with no output.
- No per-test limit: a test that blocks (a lock wait, a socket) shows nothing until the job is killed, and the log then
  holds no traceback.
- `tools/ci/run_tests.sh auto` already runs the suite over every core of the runner (pytest-xdist, DR-087). OPS-CI-FAST
  expected about 14–20 min for `ci / test` on a code PR on the 4-vCPU runner.

## 2. Scope

| File | Change |
|---|---|
| `.github/workflows/ci.yml` | `timeout-minutes` on each job, nothing else |
| `pyproject.toml` | `pytest-timeout` in the `dev` extra; `timeout = <seconds>` in `[tool.pytest.ini_options]` |
| `tools/ci/run_tests.sh` | `--durations=20` on both parts |
| `tests/contracts/test_ops_ci_timeout.py` | new: every job has its limit, the per-test setting, the durations flag, a hung test fails with its stack |
| Records | `docs/adr/DR-088.md`, `tasks/OPS-CI-TIMEOUT/`, registers, `tasks/README.md` "Running tests", HANDOFF, `status.py` |

## 3. Questions (recommended option first)

| Q | Question | Options |
|---|---|---|
| Q1 | Per-test limit | (a) `pytest-timeout`, 300 s per test (slowest local DB tests about 20 s, so only real hangs are caught); (b) 120 s |
| Q2 | Job limits | (a) `timeout-minutes` test 45, ui 20, stack 30, scope 5; (b) only on `test` |
| Q3 | Slowest tests in the log | (a) `--durations=20` on both parts of `run_tests.sh`; (b) leave it out |
| Q4 | Sharding | (a) not now: xdist already uses every core, more runners each start PostgreSQL and install; revisit with the durations list; (b) two runners now, by test folder |
| Q5 | Process | (a) build and review in the chat one after the other (review not independent); the PR's own full CI run is the proof |
