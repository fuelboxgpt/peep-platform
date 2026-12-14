# Review — OPS-CI-TIMEOUT — round 1

| Field | Value |
|---|---|
| Reviewer | Claude in the Duet channel "peep-platform", 2026-12-14. **Not independent:** the same chat built the change; owner answer Q5 (a) (no sub-agents) |
| Reviewed | `c2d6fe7..baeaa55` (4 files) |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** — 0 critical, 0 major, 0 minor, 3 observations |

## Planted defects (each alone, then restored with `git checkout`)

| # | Defect | `pytest -q tests/contracts/test_ops_ci_timeout.py` |
|---|---|---|
| P1 | `timeout-minutes: 45` removed from `test` | `1 failed, 4 passed` |
| P2 | `timeout = 3000` | `1 failed, 4 passed` |
| P3 | `timeout_method = "signal"` added | `1 failed, 4 passed` |
| P4 | `--durations=20` dropped from the serial part | `1 failed, 4 passed` |
| P5 | `pytest-timeout` dropped from the `dev` extra | `1 failed, 4 passed` |

## Observations

- PR-OPSCIT-001: the GD-01 spike tests and the records-only check run plain `pytest`, so they get the 300 s limit too
  (from `pyproject.toml`) but no durations list. Fine: both are short.
- PR-OPSCIT-002: a test that blocks inside C code without returning to Python (a stuck socket read in a driver) may not
  see SIGALRM at once; the 45-minute job limit is the backstop. No such hang is known.
- PR-OPSCIT-003: the 45-minute `test` limit is about twice the OPS-CI-FAST estimate; if the PR's run is near it, raise
  it in a records-free follow-up rather than lowering the per-test limit.
