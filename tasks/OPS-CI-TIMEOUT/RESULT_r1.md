# Result — OPS-CI-TIMEOUT — CI fails fast instead of hanging (DR-088) — round 1

| Field | Value |
|---|---|
| Built by | Claude in the Duet channel "peep-platform", 2026-12-14 (no sub-agents, owner rule) |
| Branch / head | `task/OPS-CI-TIMEOUT`: `baeaa55` (code) and one records commit, on `c2d6fe7` (`task/status-s4-var`, the PR #57 records) |
| Owner answers | Q1–Q5 (a), 14 Dec 16:18 IST (`DECISIONS.md`) |
| Kind | Operations only: no `src/`, migration, contract or package change; no test added to or removed from the suite's selection |

## What was built

| Owner answer | Built in |
|---|---|
| Q1 (a) per-test limit 300 s | `pyproject.toml`: `pytest-timeout>=2.3` in `dev`; `timeout = 300`; no method pinned (OPSCIT-N-01) |
| Q2 (a) job limits | `.github/workflows/ci.yml`: `timeout-minutes` scope 5, test 45, ui 20, stack 30 |
| Q3 (a) slowest tests | `tools/ci/run_tests.sh`: `--durations=20` on the parallel and the serial part |
| Q4 (a) no sharding | nothing |
| Q5 (a) process | this report; `REVIEW_claude_OPSCIT_r1.md` |

New test file `tests/contracts/test_ops_ci_timeout.py` (5 tests): the four job limits and no job without one; the
per-test setting 300 s with no method; both `run_tests.sh` parts carry `--durations=20`; a test that sleeps 30 s under a
1 s limit fails with "Timeout" and its `time.sleep` stack while the next test still passes, plain and under `-n 2`.

## Checks run (14 Dec, Duet chat; owner rule DR-087: targeted tests, the PR's CI runs the full suite)

| # | Command | Real output |
|---|---|---|
| 1 | `pytest -q tests/contracts tests/golden` | `740 passed in 33.58s` |
| 2 | `bash tools/ci/run_tests.sh 4 tests/db/test_ops_ci_fast.py tests/db/test_hardening.py` (PostgreSQL 16) | parallel `48 passed in 12.45s`, serial `3 passed, 48 deselected in 0.82s`, each with its "slowest 20 durations" list |
| 3 | `pytest -q tests/contracts/test_ops_ci_timeout.py tests/contracts/test_ops_ci_fast.py` | `57 passed in 22.29s` |
| 4 | `ruff check src tests migrations tools` / `python -m peep.api.openapi --check` | `All checks passed!` / `openapi: up to date` |

Full suite: not run here (owner rule). This PR changes `ci.yml` and `pyproject.toml`, so its CI takes the full path,
and that run is the proof: it must pass inside the new 45-minute limit and print the two durations lists.

## Requirement checklist

| Rule | File | Test |
|---|---|---|
| Every CI job has a time limit (Q2) | `ci.yml` | `test_every_ci_job_has_its_time_limit` |
| A hung test fails with a traceback, and the run goes on (Q1) | `pyproject.toml` | `test_the_per_test_limit_is_300_seconds_with_no_method_pinned`, `test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None/2]` |
| Each part lists its 20 slowest tests (Q3) | `run_tests.sh` | `test_both_parts_of_run_tests_list_the_slowest_tests`; OPS-CI-FAST's `run_tests` tests still pass |

Gaps: none known. The 45-minute limit rests on the OPS-CI-FAST estimate of 14–20 min for the suite plus install and
the GD-01 spike; the PR's run gives the first real figure.
