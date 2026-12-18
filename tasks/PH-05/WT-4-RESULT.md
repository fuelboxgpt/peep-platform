# WT-4-DASHBOARD — result (Control Tower: live radar, all tasks, roadmap)

Worktree `C:\PEEP\worktrees\wt-4`, branch `task/WT-4-DASHBOARD`, rebased onto `dev/PH-05` `01b7597` on 2026-12-16
(first cut from `task/PH-05-CONTRACT` `2d77704`). Owner request
2026-12-16. Model: Fable. Scope: `tools/orchestrator/server.py`, `tools/orchestrator/index.html` and their test file;
`ui/` untouched. Everything added is read-only: no new write endpoint, no git command that changes anything.

This report is a claim, not an approval. Nothing here is APPROVED.

## 1. What was built

| Request | Built | Where |
|---|---|---|
| 1. Live AI tasks radar, top of tabs 1 and 2 | `GET /api/radar`: opens only transcript files modified in the last 60 minutes, matches each session to the checkout its events ran in (main checkout and every git worktree), runs `git status --short` and `git diff --numstat HEAD` per checkout. One card per session: checkout, branch, task ID, model and tier of the latest verified response, elapsed and active time, last tool action, uncommitted files and +LOC / −LOC. LIVE = written to within 5 minutes, IDLE within 60. Below the cards, a table of every checkout with its git state. The page reads the radar again every 10 s while visible (60 s while hidden) | `server.py` "live radar"; `index.html` `drawRadar` |
| 2. All tasks, filterable; statistics bar | `GET /api/project`: every folder under `tasks/` of any checkout (58 today), the four wave worktrees, and any worktree task without a folder. Status badge, compliance mode, model used, records, branch. Search box and filters for status, mode and phase. Statistics tiles counted from the files. `GET /api/throughput`: tokens, sessions and active hours of all sessions run inside the repository or the worktree root, and the model tiers per task | `server.py` "project view"; `index.html` `drawStats`, `drawRegistry` |
| 3. Roadmap and dependency map | Inline SVG in tab 1: S0–S4 → PH-05-GOV → PH-05-CONTRACT → WT-2 / WT-1 / WT-3 / WT-4 → Pilot #2 → Pilot #3. Solid arrows = must be complete first; dashed = merge order inside the wave (stage plan §3). Each box shows a computed completion bar. Clicking a box (or Enter / Space on it) highlights its upstream and downstream arrows and opens a panel with what it waits for, what waits for it, its open tasks, and a button that filters the task list | `server.py` `ROADMAP`, `_roadmap`; `index.html` `drawRoadmap` |
| 3b. Item map and planned vs actual (owner request, 2026-12-16, second round) | `GET /api/plan` runs `tools/dashboard/status.py` in a temporary folder (only when the file changed) and returns its graph and phase rows, without the script's source. Tab 1 draws the item dependency map (110 items, S0–S9, filter by phase, focus on one item with everything it needs and everything that needs it) and the planned-vs-actual chart of the ten phases with a today line. Both are labelled as the hand-kept record they are | `server.py` "recorded plan"; `index.html` `drawPlanMap`, `drawGantt` |
| 4. Hardening | All new markup goes through the existing `html\`…\`` tag and `setHTML()`; no second sink. Of a tool call only the name and one short label (`description`, `file_path`, `pattern`, …) are shown — never a shell command line, a prompt or file content. A failing git call is reported as an error, never as "0 changes" | `_tool_detail`, `_git_state` |

### How a status is inferred (stated on the page too)

| Status | Rule |
|---|---|
| Done | the task's records are on `main` (only the owner merges) |
| In Review | a result report or a review exists, not on `main` yet |
| In Progress | its branch has commits no other local branch has, or its checkout has uncommitted changes |
| Planned | none of these |
| Running Live | not Done, and a LIVE session in its checkout; completion stays that of the status underneath |

Completion: Planned 0 %, In Progress 40 %, In Review 75 %, Done 100 %; a milestone is the average of its tasks. These
steps are a convention of this page (a reading aid), not a measurement of remaining work.

Mode: recorded worktree metadata if any; tasks before PH-05 are GENERAL_PE (ADR-089 item 4); otherwise "not recorded"
(never defaulted).

## 2. Discrepancies recorded (not resolved silently)

- **D-1 The request's figures are not hard-coded; the files give different numbers.** Measured 2026-12-16 on
  `task/PH-05-CONTRACT`: 22 migration files numbered up to 0028 (request: 28), 96 tables from `CREATE TABLE` (request:
  93+), 89 register rows and 65 files in `docs/adr` (request: 90), 1,372 test functions in 95 files, parametrised cases
  counted once (request: 1,220+). The page shows what it counts and says how.
- **D-2 PH-05-CONTRACT was not merged when this was built** (it has been since: PR #75, `01b7597`; the page turned to
  100 % by itself). At build time: The request calls it merged; `main` and `origin/main` are at `caedc5e` (PR #74)
  and do not contain `2d77704`. The roadmap therefore shows it at 75 % (In Review), and the wave boxes say they are
  still waiting on it. It turns 100 % by itself once its records are on `main`.
- **D-3 WT-4 is not in the ADR-090 stage plan**, which defines three worktrees with zero file overlap. WT-4 touches
  only `tools/orchestrator/` and its test, which no other worktree owns, so the zero-overlap rule holds. The stage plan
  and ADR-090 were not edited (locked / owner's); the page labels WT-4 "owner request of 2026-12-16".
- **D-4 Branch base.** The stage plan has worktrees branch off `dev/PH-05`, which does not exist yet (it follows the
  merge of PR #75). This branch was cut from `task/PH-05-CONTRACT` `2d77704`. `dev/PH-05` now exists (`01b7597`) and
  was three commits ahead of that base. **Rebased onto `dev/PH-05` on 2026-12-16** (owner's go-ahead; no conflicts,
  the three commits touch `tasks/PH-05/STAGE_PLAN.md`, `tests/api/test_api_contract.py` and `tests/db/test_s2st_api.py`
  only). The orchestrator tests were run again after the rebase: 83 passed.
- **D-5 Pilot #2 and Pilot #3** are named as in the request. No stage plan or work package exists for them in the
  repository, so both compute to 0 % and the page says why.
- **D-6 Test scope and time.** CLAUDE.md (DR-087) requires the full suite before a commit that touches code. The
  request said to run only `pytest tests/contracts/test_orchestrator.py`; that instruction was followed and the full
  suite was not run for the first commit. The "under 15 seconds" target is not met: the unchanged file already takes about 97 s on this
  computer (each test builds a git repository; git subprocesses are slow on Windows).
- **D-7 "Cumulative AI throughput" covers only the transcripts still on this computer** (4 sessions today). Earlier
  S0–S4 sessions are not there, so their tasks show "no transcript on this computer" under Model used.

- **D-8 Full suite: started, not finished.** On the owner's later request the full suite was started on `7367b6e`
  (`tools/ci/run_tests.sh 4`, throwaway `postgres:16` container on port 5591, `PEEP_REQUIRE_DB=1`). It was stopped from
  outside this session after about 55 minutes, about 66 % through the parallel part, with **2 failures whose names were
  not printed yet**; the serial part never ran. So there is no full-suite result for this branch, and the two failures
  are not identified. That run was on the old base, which lacked two CI fixes to `tests/api/test_api_contract.py` and
  `tests/db/test_s2st_api.py` that `dev/PH-05` has; whether those were the two failures is not known. The container was
  removed. Earlier full runs in the records were on Linux with a local socket.
  **Corrected 2026-12-16 (REV-WT-4-DASHBOARD-R1 FND-007; fix round 1):** "no full-suite result for this branch" is
  overtaken. CI ran the full suite on pull request #76 and on pull request #77, both green (`scope`, `test (1)`,
  `test (2)`, `test (3)`, `ui`, `stack` = SUCCESS), and the owner accepted CI on the pull request as the full-suite run
  (ADR-091; DR-087 amendment). The 2 unnamed failures of the stopped local run were not identified; D-11 names the two
  Windows-only failures.
- **D-11 Two contract tests fail on this Windows computer, with or without this change.** After the rebase,
  `pytest -q tests/contracts tests/golden -n 4`: 1019 passed, 1 skipped, **2 failed** — both cases of
  `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging`. The same test
  fails in the unchanged `dev/PH-05` checkout (`01b7597`): the timeout stops the whole inner run instead of failing
  one test and going on. Not fixed here (outside WT-4's files); it is probably the pair of failures seen in D-8, but
  that is not confirmed.
- **D-9 The recorded plan names an item it does not list:** in `tools/dashboard/status.py`, `S2-REL` depends on
  `OD-06`, which has no row in `GRAPH`. The file was not changed; the page says under the map that this one
  dependency is not drawn.
  **Corrected 2026-12-16 (FND-007):** `OD-06` is listed in `status.py`, as a decision (`status.py:326`, APPROVED /
  DONE, DR-062). What it lacks is a row in the item graph `GRAPH` that `S2-REL` (`status.py:392`) depends from. So the
  plan does not name an item it does not list; it has a dependency on a decision that is not drawn as an item.
- **D-10 Two sources, kept apart.** The item map and the planned-vs-actual chart show what is typed into `status.py`
  (last changed in git 2026-12-15); the 9-milestone roadmap, the task list and the radar are read from git. The two
  can disagree; the page labels each.

## 3. Known limits

- A session is matched by the folder it runs in. A session started in the main checkout that works in another folder by
  command (as this one did) shows under the main checkout's branch.
- A branch that another local branch was cut from has no commits "of its own" any more; it then reads Planned until it
  has uncommitted changes or a result report.
- The radar runs three git commands per checkout on every poll (about 0.7 s for two checkouts here).
- The older transcript parser functions are unchanged in behaviour; the parser now also keeps the last tool action,
  the last model and the tokens per branch.

## 4. Verification

- `pytest -q tests/contracts/test_orchestrator.py`: 83 passed in 142 s (second commit; 81 in the first). The unchanged
  file, 77 tests, took 97 s. Six tests are new.
- New tests: radar (LIVE / IDLE / expired, folder matching, git counts, no command line in the output); status of
  every task kind, Running Live, the stage plan row, the roadmap nodes, edges and percentages, Done only after a merge
  into `main`; statistics counted from files and unknown when a folder is missing; throughput by branch.
- The page test that feeds hostile strings into every API answer now covers the three new endpoints (41 more values),
  including the milestone detail panel; the attribute allow-list was extended only by SVG geometry and accessibility
  attributes.
- `ruff check tools tests/contracts/test_orchestrator.py`: clean.
- Looked at in a browser on `127.0.0.1:8097`: radar cards, statistics, roadmap selection and the task list render; no
  console errors.

## 5. Not done

- No completed local full-suite run (D-6, D-8; CI on pull requests #76 and #77 is green, see the D-8 correction). No push, no pull request. No independent
  review yet.

## 6. Round 2 — owner's list of confusions (2026-12-16), branch `task/WT-4-DASHBOARD-R2` off `dev/PH-05` `75dcce7`

| Confusion | Cause | Change |
|---|---|---|
| S5 and PH-05 both used | Two names for one phase (ADR-089 (2): S5 = PH-05); the page mixed them | Every phase label reads `PH-05 (S5)`; S0–S4 carry their fixed codes (`PH-00-SPIKE` …); titles say PH-00 to PH-09 (S0 to S9) |
| Planned vs actual shows 0 %, no colour for work in progress | `tools/dashboard/status.py` still records S5 as not started | The PH-05 row is read from git: start day, amber bar, completion; the text says what the record still says |
| S4 and S5 out of order in the item map | Columns were placed by dependency depth only, so S5 items that need S3 sat left of S4 | One block of columns per phase, in phase order, with a phase heading |
| WT-1…WT-4 not listed under S5 / PH-05 | They are not in `status.py` | PH-05-GOV, PH-05-CONTRACT and the four worktree tasks are added to the map from git, marked ⎇ |
| Radar shows no task ID | The main checkout is on `dev/PH-05`, not a `task/…` branch | A `dev/<PHASE>` branch names its phase (`PH-05`), labelled as the integration branch |
| V-model tracker: purpose unclear, and empty | It listed only worktrees made by its own launcher | A plain note on what it is for; the wave worktrees made by hand are listed by their `task/<ID>` branch |
| Finished tasks show "Gate locked" | The gate check only knows sign-offs made in this tool | Work whose records are on `main` shows "Closed — already merged"; the approve rules are unchanged |
| WT-4 merged but still "In Review" | "Done" means on `main`; #76 went into `dev/PH-05` | New status **Integrated** (90 %): merged into `dev/PH-05`, not on `main` yet |

- **D-12 The recorded S5 scope is not what PH-05 is building.** `status.py` describes S5 as "Hardening and migration"
  (S5-LOCKE, S5-MIG, S5-HARD, five open owner decisions). PH-05 as planned in `tasks/PH-05/STAGE_PLAN.md` builds the
  dual-mode compliance work. Both now appear in the PH-05 (S5) block of the map. `status.py` was not edited; which
  of the recorded S5 items still belong to PH-05 is the owner's decision.
- Checks: `pytest -q tests/contracts/test_orchestrator.py` 83 passed (134 s), ruff clean, page checked in the browser
  against the real repository. No full-suite run (D-8, D-11 unchanged).
