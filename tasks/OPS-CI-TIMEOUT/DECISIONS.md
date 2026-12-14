# OPS-CI-TIMEOUT — owner decisions

Asked on one question card (Duet chat, 2026-12-14 ~16:15 IST); questions as in `PROPOSAL.md` §3. Owner words,
2026-12-14 16:18 IST: "Approved: all (a) (1a 2a 3a 4a 5a) — go ahead and build OPS-CI-TIMEOUT (DR-088)."

| Q | Owner answer | What is built |
|---|---|---|
| Q1 | **(a)** | `pytest-timeout>=2.3` in the `dev` extra; `timeout = 300` in `[tool.pytest.ini_options]` |
| Q2 | **(a)** | `timeout-minutes`: `scope` 5, `test` 45, `ui` 20, `stack` 30 |
| Q3 | **(a)** | `--durations=20` on both parts of `tools/ci/run_tests.sh` |
| Q4 | **(a)** | no sharding |
| Q5 | **(a)** | built and reviewed in the chat; the PR's own CI run is the full-suite proof |

## Builder proposals (answered 2026-12-14 20:01 IST: "OPSCIT-N-01 to N-03: Approved — keep (a) / as built so DR-088 moves from PROPOSED to ACCEPTED")

| ID | Question in plain words | Options (built option first) | Impact of each | Owner answer |
|---|---|---|---|---|
| OPSCIT-N-01 | Which way does pytest-timeout stop a test? | (a) no method set: SIGALRM on Linux (the failing test gets its traceback and the run goes on), a watchdog thread on Windows, where SIGALRM does not exist; (b) pin `timeout_method = "signal"` | (a) works on your Windows machine and in CI; (b) a local `pytest` on Windows would stop with a configuration error | **(a)** approved as built, 2026-12-14 20:01 IST |
| OPSCIT-N-02 | Keep the hang check as a committed contract test? | (a) yes: `test_a_hung_test_fails_with_a_traceback_instead_of_hanging` runs a 1 s limit on a test that sleeps, plain and under `-n 2` (about 3 s; it also runs on records-only PRs); (b) a one-off check, not committed | (a) a later change that drops the plugin or breaks it under xdist fails at once; (b) nothing guards it | **(a)** approved as built, 2026-12-14 20:01 IST |
| OPSCIT-N-03 | Does the 300 s count fixture setup too? | (a) yes, the plugin default: setup, call and teardown of one test together (each worker's migration is about 2 s of the first test's setup); (b) the test body only (`timeout_func_only`) | (a) a hung fixture (a lock wait in setup) is caught too; (b) a hung fixture would run to the 45-minute job limit | **(a)** approved as built, 2026-12-14 20:01 IST |
