# OPS-CI-FAST — faster CI and a records-only local check (PROPOSED)

| Field | Value |
|---|---|
| Status | **OWNER DECISIONS ANSWERED (2026-12-13 01:33 IST)**: Q1–Q3 all option (a) (`DECISIONS.md`). This file is the task brief; the builder may start |
| Written by | Claude (lead), session …AJew, 2026-12-13 |
| Kind | Operations task, like OPS-LF (#40) and OPS-CI (#42): no product code, no migration, no package file |
| Touches if approved | `tools/ci/change_scope.sh`, `.github/workflows/ci.yml`, `pyproject.toml` (dev extra), `tests/db/conftest.py` (roles created once), `CLAUDE.md` (test rule), `tasks/README.md` (process note) |
| Register IDs | DR-087 (records the CLAUDE.md rule change, Q3 a); OI-202…203; RC-202…203; no migration — the next free numbers after the S4 plan's reservations (S4-FIX moved to DR-086 by S4-LDR Q1 a) |

## 1. What is slow today (measured)

| Run | Where | Time | Source |
|---|---|---|---|
| Full suite, one process | this session, 4 CPUs, PostgreSQL 16 | **35 min 7 s** (3169 passed, 267 skipped) | 12 Dec, S4-PLAN tree |
| `ci / test`, PR #43 (only `tools/dashboard/status.py` changed) | GitHub runner | **33 min 48 s** | Actions run 48989942251 |
| `ci / test`, PR #44 (records + `tools/dashboard/status.py`) | GitHub runner | **53 min 53 s** | Actions run 49011943626 |
| `ci / ui`, `ci / stack` | GitHub runner | 0.5–2.5 min each | same runs |

**Why #43 and #44 ran the full suite:** `tools/ci/change_scope.sh` (OPS-CI) calls a change "records" only when every
file is under `tasks/`, under `docs/` or a `*.md` at the root. `tools/dashboard/status.py` is none of these, so both
PRs ran all 35+ minutes although no product code changed.

## 2. Measured alternatives (this session, 2026-12-13)

| Check | Time | Result |
|---|---|---|
| Full suite with `pytest -n 4` (pytest-xdist 3.9), **fresh** PostgreSQL cluster (no roles yet, as on a CI runner) | **14 min 8 s** | 3169 passed, 267 skipped — same counts as the serial run |
| `pytest -q tests/contracts tests/golden` (registers in sync, ADR status and closure gate, shipped packages, golden vectors) | **4 s** | 467 passed |
| `python3 tools/dashboard/status.py <tmp-dir>` | 1 s | 7 JSON files |

Each test session already creates its own database (`tests/db/conftest.py`, `peep_test_<uuid>`), so workers do not
share data. **One risk found:** migration 0001 creates the cluster-wide roles with check-then-create (`IF NOT EXISTS
… CREATE ROLE`). Two workers that migrate at the same moment on a fresh cluster can both see "no role" and one fails
with a duplicate-role error. It did not happen in the measured run. The proposal removes the race rather than relying
on timing.

**Expected CI time:** GitHub's standard Linux runner has 4 vCPUs, like this session. The measured 2.5× speed-up
gives about **14–20 min** for `ci / test` on a code PR, not 8–10 min. Getting to 8–10 min would need a larger
runner (paid) or splitting the suite across two parallel jobs. That is option (b) of Q2.

## 3. Proposed change

1. **Records-only scope** (`tools/ci/change_scope.sh`): also count as records `tools/dashboard/**`, any `*.md`, and
   `*.svg` under `tasks/` or `docs/`. On a records-only PR, `ci / test` keeps its **4-second** contract + golden
   check plus `python tools/dashboard/status.py "$RUNNER_TEMP/dash"`, and skips the full suite and the GD-01 spike (as
   today). `ci / ui` and `ci / stack` are skipped on records-only PRs through the same scope output.
   *Why not `paths-ignore` on the whole workflow:* it would also skip the contract tests that keep
   `docs/architecture/registers` in sync with the ADR files and the closure gate. A records PR that breaks a register
   would then merge green. `main` has no branch protection today (checked 2026-12-13), so either way a skipped check
   cannot block a merge.
2. **Parallel tests** (code PRs and every push to `main`): add `pytest-xdist` to the `dev` extra and run
   `pytest -q -n auto` in `ci / test`. `tests/db/conftest.py` creates the cluster roles once, in the controller
   process before workers start, with a short lock, so the 0001 race cannot occur. Nothing under `src/` or
   `migrations/` changes. Tests that cannot run in parallel get a marker and run serially after the parallel part,
   for example `test_knowledge.py` r03/r04/r06, which are order-dependent (PR-S4LOUT-006). None failed in the
   measured run.
3. **Local rule** (`CLAUDE.md`, `tasks/README.md`): `pytest -q` must still pass before every commit **that touches
   anything outside the records list of item 1**. A records-only commit (`tasks/`, `docs/`, `tools/dashboard/`,
   `*.md`, `*.svg` under `tasks/`/`docs/`) instead runs `pytest -q tests/contracts tests/golden` and
   `python3 tools/dashboard/status.py <tmp-dir>` (about 5 s), and says so in the commit message. Locally the full
   suite may run with `-n auto`.

## 4. Owner questions (one card)

| Q | Question in plain words | Options (recommended first) | Impact of each | Owner answer (date) |
|---|---|---|---|---|
| Q1 | When a pull request only changes records, what should CI still run? | (a) the 4-second contract and golden-vector check plus the dashboard generator; skip the full suite, the web UI build and the install test; (b) nothing at all (skip the whole workflow for those paths) | (a) a broken register or ADR status is still caught; records PRs finish in about 1–2 min; (b) slightly faster, but a broken register can merge unnoticed || **(a)** — owner, 2026-12-13 01:33 IST |
| Q2 | How should code pull requests get faster? | (a) run the tests in parallel on the standard runner (about 14–20 min instead of 34–54); (b) also split the suite into two parallel jobs (about 8–12 min, twice the runner minutes); (c) leave CI serial | (a) one small change, free; (b) closest to your 8–10 min target, more CI minutes and a little more upkeep; (c) no change || **(a)** — owner, 2026-12-13 01:33 IST |
| Q3 | Should a records-only commit skip the 35-minute local suite? | (a) yes: run the 5-second contract, golden-vector and dashboard check instead, and change the working rule in `CLAUDE.md` to say so (recorded as a decision record); (b) yes, but only the dashboard check, as you wrote; (c) no, keep the full suite before every commit | (a) records commits take seconds and register mistakes are still caught; (b) fastest, but a broken register is found only in CI; (c) safest, slowest || **(a)** — owner, 2026-12-13 01:33 IST |

## 5. Shared tests (if built)

| KB | Bug type | Shared test | What it asserts |
|---|---|---|---|
| KB-1 | A code file is treated as a record and skips the suite | `tests/contracts/test_ops_ci_fast.py::test_change_scope_classifies_paths` | `src/…`, `migrations/…`, `packages/…`, `tools/packages/…`, `ui/…`, `.github/…` → full; `tasks/…`, `docs/…`, `tools/dashboard/status.py`, `README.md`, `tasks/x/y.svg` → records; an empty or unreadable list → full |
| KB-2 | Parallel workers race on role creation | `tests/db/test_ops_ci_fast.py::test_roles_exist_before_workers_migrate` | on a fresh database cluster the roles exist before any worker runs `alembic upgrade head` |
| KB-3 | A test passes only in a fixed order | CI runs the full suite with `-n auto` | same pass count as the serial run (3169 at `28a630b`) |
