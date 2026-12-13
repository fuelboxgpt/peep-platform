# Review — OPS-CI-FAST — faster CI and a records-only local check (DR-087) — round 1

| Field | Value |
|---|---|
| Reviewer | Claude in the owner's Duet channel "peep-platform", 2026-12-13. **Not a separate agent:** the owner asked for no sub-agents (13 Dec 17:57 IST) and for this review to run sequentially in the chat. The reviewer had no part in building the branch (built by Claude Code session …AJew), but it also wrote `RESULT_r1.md` from the commits. Owner to judge whether this meets DR-061 / DR-074 independence |
| Reviewed | `task/OPS-CI-FAST` head `1e2066c`; change set `20b5768..1e2066c` (22 files) |
| Inputs read | the whole diff of `.github/workflows/ci.yml`, `tools/ci/change_scope.sh`, `tools/ci/run_tests.sh`, `tests/db/conftest.py`, `tests/db/api_support.py`, `tests/db/test_shipped.py`, `tests/db/test_hardening.py`, `tests/db/test_knowledge.py`, `pyproject.toml`, `CLAUDE.md`; `PROPOSAL.md`, `DECISIONS.md`; test names of both new test files |
| Outcome | **ACCEPT_WITH_FIXES** — 0 critical, 0 major, 2 minor, 3 observations |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | `pytest -q tests/contracts tests/golden` | `517 passed in 21.30s` |
| 2 | `pytest -q tests/db/test_ops_ci_fast.py` | `4 passed in 8.85s` |
| 3 | `bash tools/ci/run_tests.sh 4 tests/db/test_hardening.py tests/db/test_knowledge.py tests/db/test_ui01b_api.py` | `134 passed` + `6 passed, 134 deselected` |
| 4 | `pytest -q -n 2 tests/db/test_hardening.py` | `ERROR: 3 tests marked 'serial' were selected in a pytest-xdist worker` |
| 5 | `bash tools/ci/run_tests.sh 2 tests/db/test_hardening.py::test_019_migration_refuses_unsafe_existing_roles` | `1 passed` then `run_tests.sh: parallel part exit 5, serial part exit 0` → exit 1 (PR-OPSCIF-001) |

## Planted defects (each alone, then restored)

| # | Plant | Result |
|---|---|---|
| p1 | `change_scope.sh` from main (OPS-CI version) | KILLED: `10 failed, 39 passed` (`tests/contracts/test_ops_ci_fast.py`) |
| p2 | records pattern `tools/dashboard/*` widened to `tools/*` | KILLED: `4 failed, 45 passed` |
| p3 | `run_tests.sh`: exit-5 handling of the serial part removed | SURVIVED: `49 passed` (PR-OPSCIF-002) |
| p4 | `tests/db/conftest.py`: `@pytest.hookimpl(trylast=True)` → `tryfirst=True` | SURVIVED in both new test files (`49 passed`, `4 passed`); but `run_tests.sh 2 tests/db/test_hardening.py` then stops with the `serial … in a pytest-xdist worker` UsageError although `-m "not serial"` is given, so CI would fail loudly (PR-OPSCIF-002) |

## Findings

| ID | Severity | Where | Finding | Suggested fix | Status |
|---|---|---|---|---|---|
| PR-OPSCIF-001 | MINOR | `tools/ci/run_tests.sh` | Exit 5 ("no tests selected") is accepted for the serial part only. A run of a subset that holds only `serial` tests fails (run 5). CI's full run is not affected | Treat 5 as success in either part, fail only when both parts select nothing | FIXED (RESPONSE_r1.md) |
| PR-OPSCIF-002 | MINOR | `tests/contracts/test_ops_ci_fast.py` | Plants p3 and p4 survive: no test runs `run_tests.sh` on a selection where one part is empty, and none checks that the guard runs after `-m` deselection (`-n 2 -m "not serial"` over a file with serial tests must pass). p4 would break every CI run, loudly | Add both cases to the contract test (the second can run on a contracts-only file with a `serial` marker, no database) | FIXED (RESPONSE_r1.md) |
| PR-OPSCIF-003 | OBSERVATION | `.github/workflows/ci.yml` | `ui` and `stack` are now skipped on records PRs. GitHub counts a skipped job as passing a required status check, so branch protection keeps working; noted in case a check is later made to depend on their artifacts | None | NEW |
| PR-OPSCIF-004 | OBSERVATION | `test_knowledge.py` r03/r04/r06 | Marked `serial` so they no longer fail after `test_ui01b_api.py`; the order dependence itself is not fixed (OI-202, S4-FIX). A plain `pytest -q` still has the old order risk | None for this task; keep OI-202 on S4-FIX | NEW |
| PR-OPSCIF-005 | OBSERVATION | `tasks/HANDOFF.md` §6 | Still says "Full suite ~7 min" and shows only `pytest -q`; DR-087 adds `bash tools/ci/run_tests.sh [workers]` | Update §6 in the register-rebuild commit | NEW |

## Acceptance

Q1–Q3 and N-01…N-07 are built as answered (`RESULT_r1.md` table checked against the diff). Nothing under `src/`,
`migrations/` or `packages/` changed. Merge-ready after PR-OPSCIF-001 and -002 are fixed (owner OK needed: they change
test and tool files) or accepted as open, and after the register rebuild on top of the S4-LDR merge.
