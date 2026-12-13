# Result — OPS-CI-FAST — faster CI and a records-only local check (DR-087) — round 1

| Field | Value |
|---|---|
| Built by | Claude Code session …AJew, 2026-12-13 (commits `367d2b0`, `8c1327c`, `1e2066c`) |
| Report written by | Claude in the owner's Duet channel "peep-platform", 2026-12-13, from the commits and the checks below (the building session stopped at a usage limit before writing it) |
| Branch / head | `task/OPS-CI-FAST` at `1e2066c`, based on `20b5768` (`task/S4-records`, merged in PR #45) |
| Owner answers | Q1–Q3 (a), 13 Dec 01:33 IST; OPSCIF-N-01…N-07 (a), 13 Dec 17:57 IST (`DECISIONS.md`) |
| Kind | Operations only: no product code under `src/`, no migration, no package file |

## What was built

| Owner answer | Built in |
|---|---|
| Q1 (a) records-only scope widened to `tools/dashboard/`, any `*.md`, everything under `tasks/` and `docs/` (incl. `*.svg`); records PRs run contracts + golden + the dashboard generator; GD-01 spike, `ui`, `stack` skipped | `tools/ci/change_scope.sh`, `.github/workflows/ci.yml` (new `scope` job; `ui`/`stack` `needs: scope` and `if:`) |
| Q2 (a) `pytest -n auto` in `ci / test`; cluster roles created once before workers migrate | `pyproject.toml` (dev extra `pytest-xdist>=3.5`, marker `serial`), `tests/db/conftest.py` (`cluster_role_lock`, `migrate_new_database`), `tests/db/api_support.py` (`app_login`), `tools/ci/run_tests.sh` |
| Q3 (a) records-only local rule | `CLAUDE.md`, `tasks/README.md` "Running tests", `.claude/agents/builder.md`; DR-087 (PROPOSED); OI-202 (order-dependent knowledge tests, PR-S4LOUT-006) |
| N-01 (a) | `tools/ci/run_tests.sh`; xdist-worker guard in `tests/db/conftest.py` |
| N-02 (a) | lock around the whole `alembic upgrade head`, `api_support.app_login` and `deploy.prepare` in `test_shipped.py` |
| N-03 (a) | six tests marked `serial` (`test_hardening.py` 001 ×2, 019; `test_knowledge.py` r03, r04, r06) |
| N-04 (a) | `change_scope.sh`: `--no-renames`, `-z`, `core.quotePath=false`, `--no-relative`, whole repository, option-like refs refused |
| N-05 (a) | records PRs still install the package and run ruff and the openapi check |
| N-06 (a) | separate `scope` job |
| N-07 (a) | any `*.md` anywhere counts as records |

New tests: `tests/contracts/test_ops_ci_fast.py` (scope script, workflow shape, marker, guard, `run_tests.sh`),
`tests/db/test_ops_ci_fast.py` (roles before workers, concurrent migrations, concurrent logins, locked path).

## Checks run (13 Dec, Duet chat; owner rule: no 35-minute local suite here — GitHub CI runs it)

| # | Command | Real output |
|---|---|---|
| 1 | `pytest -q tests/contracts tests/golden` | `517 passed in 21.30s` |
| 2 | `pytest -q tests/db/test_ops_ci_fast.py` (PostgreSQL 16, fresh cluster) | `4 passed in 8.85s` |
| 3 | `bash tools/ci/run_tests.sh 4 tests/db/test_hardening.py tests/db/test_knowledge.py tests/db/test_ui01b_api.py` | parallel `134 passed in 20.61s`; serial `6 passed, 134 deselected in 1.71s` (this is the order that broke r03/r04/r06 before, PR-S4LOUT-006) |
| 4 | `pytest -q -n 2 tests/db/test_hardening.py` (serial tests selected inside workers) | `ERROR: 3 tests marked 'serial' were selected in a pytest-xdist worker …` (guard works) |
| 5 | `change_scope.sh origin/main origin/task/OPS-CI-FAST` / `… origin/task/S4-LDR` / `20b5768^ 20b5768` | `full` / `full` / `records` |

Full suite: not run in this chat (owner instruction 13 Dec). The building session measured `pytest -n 4` on a fresh
cluster at 14 min 8 s, 3169 passed, 267 skipped (`PROPOSAL.md` §2, on the S4-PLAN tree). The PR's own CI run is the
full-suite evidence for this branch.

## Author self-check (5 points)

1. Scope: operations only; `git diff --name-only 20b5768..1e2066c -- src migrations packages` is empty.
2. Owner answers: each built as answered; table above.
3. Tests that fail without the change: with the OPS-CI `change_scope.sh` from main put back,
   `tests/contracts/test_ops_ci_fast.py` gives `10 failed, 39 passed` (checked 13 Dec in the Duet chat).
4. Registers: DR-087 PROPOSED, OI-202 open; numbers outside the S4 plan's reserved ranges.
5. Open after this round: review findings in `REVIEW_claude_OPSCIF_r1.md`; register rebuild after S4-LDR merges
   (both add a DR row: `PEEP_Registers.xlsx`, `ADR.csv`, `register_data.py`, `T_governance.md`).
