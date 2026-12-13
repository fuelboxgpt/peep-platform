# Response — OPS-CI-FAST — review round 1 (DR-087)

Owner OK to fix both minor findings: 2026-12-13 18:33 IST (Duet chat: "you have my OK to fix both `PR-OPSCIF-001` …
and `PR-OPSCIF-002` …"). Fixed in the Duet chat, sequentially, no sub-agent.

| Finding | Change | Evidence (quoted) |
|---|---|---|
| PR-OPSCIF-001 | `tools/ci/run_tests.sh`: exit 5 ("no test selected") counts as success in either part; a run where neither part selects a test fails with `run_tests.sh: no test selected in either part` | `run_tests.sh 2 tests/db/test_hardening.py::test_019_…` (serial test only): parallel part selects nothing, `1 passed`, exit 0 |
| PR-OPSCIF-002 | `tests/contracts/test_ops_ci_fast.py`: `test_run_tests_accepts_a_selection_with_only_serial_tests`, `test_run_tests_fails_when_neither_part_selects_a_test`, `test_the_serial_guard_runs_after_marker_deselection` (`-n 1 -m "not serial"` over a selection that collects a serial test) | plant p3 (exit-5 handling of the parallel part removed): `1 failed, 51 passed`; plant p4 (`trylast` → `tryfirst`): `1 failed, 51 passed`; restored: `52 passed` |

Checks after the fix: `pytest -q tests/contracts tests/golden` → `520 passed`; `pytest -q tests/db/test_ops_ci_fast.py`
→ `4 passed`; `ruff check tools tests/contracts/test_ops_ci_fast.py` → `All checks passed!`. Full suite not run in the
chat (owner rule 13 Dec); the PR's CI run (`run_tests.sh auto`) is the full-suite evidence.

PR-OPSCIF-003, -004: observations, no change. PR-OPSCIF-005: handoff §6 updated in the register-rebuild commit.
