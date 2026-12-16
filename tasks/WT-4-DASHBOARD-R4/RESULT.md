# WT-4-DASHBOARD-R4 — result report

Date: 2026-12-16. Branch `task/WT-4-DASHBOARD-R4` from `origin/dev/PH-05` (`73fd74b`). Not merged, not pushed.
Author: Claude (AI). Status: handed over for independent review. Nothing here is APPROVED.

Changed: `tools/orchestrator/server.py`, `tools/orchestrator/index.html`, `tools/orchestrator/id_map.json` (new),
`tests/contracts/test_orchestrator.py`, `tasks/WT-4-DASHBOARD-R4/` (design note, decisions, this report).
No file under `src/` was touched.

## 1. The ten owner problems

| No. | Problem | Confirmed in the code | What was done |
|---|---|---|---|
| 1 | Worktrees view and terminal launches | Yes | Tab removed; the server's create, remove and launch functions removed (owner answer D-4). Branch and uncommitted count are columns of the radar table and of the task list. |
| 2 | Radar cards too big | Yes | One compact table: sortable columns, text and state filter, state chip, row click opens details (session, model, changed files). Refresh every 10 s as before. |
| 3 | Names and IDs do not match the work | Yes (WT-2-STANDARDS vs `tasks/WP-05-002-STANDARDS`) | `tools/orchestrator/id_map.json` is the one source: task ID, work-package ID, node, phase, branches, worktrees, folders, aliases, title. Every view resolves names through it. Fix and review rounds are listed under their parent task, never as tasks. Search finds a task by ID, alias, node, branch, title or round. A branch or folder the map does not know is shown as found and flagged "needs a map entry"; nothing is guessed. |
| 4 | "Work packages by stage" uses other names | Yes | It lists the same tasks, IDs and statuses as the task list (tested as equal). |
| 5 | V-model tracker is not a V | Yes | Drawn as a V: left arm down (V-REQ, V-ARCH, V-DESIGN), V-IMPL at the point, right arm up (V-UNIT, V-INT, V-SYS), pair lines, then RELEASED and MERGED. A click on a stage lists its work packages and status. V-ARCH is marked "not inferred": no record says an architecture stage was passed. |
| 6 | Which branch is the data from | Yes: fixed to the checked-out folder | Source-ref selector above the tabs (integration, main, phase and task branches, read from git). Default by rule: records from the integration branch (highest `dev/PH-NN`, GitHub's copy when present), live state from the worktrees. Every section shows ref, commit, commit date and read time, and a warning when the local branch differs from GitHub's. |
| 7 | Verdicts and sign-offs lack IDs | Yes | Both tables show task ID, work-package ID, node and round, with a button that opens the review file as text inside the page (the page has no links by its security rule). |
| 8 | Signer blank, gate opens | Partly: see section 2 | A sign-off without a signer is refused by the server (422) and both buttons are disabled on the page. |
| 9 | Benchmarks per task | Yes: per worktree before | One row per task ID of the map; the task's checkouts and its fix and review rounds count into it. |
| 10 | WT-2 shows 0 % | Yes: `_own_commits` | Removed. Commits are counted ahead of the integration ref, whatever other branch also has them, and records are found through the map. On the real repository WP-05-002-STANDARDS now reads Integrated, 100 %, review round 3 PASS. |

## 2. Findings (recorded, not hidden)

| ID | Severity | Finding | State |
|---|---|---|---|
| R4-FND-001 | Major | **Defect against the sign-off rule** (ADR-089 §8, "A person signs"): a REJECT with a signer of spaces only was written to the sign-off log with an empty signer. An APPROVE with a blank signer could not be reproduced: the server refused it. | Fixed: APPROVE and REJECT both need a name (2–80 characters, at least one letter). Tested with nine blank or non-name signers for both decisions: 422, nothing logged. Old log lines without a signer are shown with a "no signer recorded" chip. |
| R4-FND-002 | Major | For work already on `main` the page showed a green "Closed — already merged" box whatever the signer field or the review said. This is what read as "the gate opens with a blank signer". No sign-off was recorded by it. | Fixed: a neutral note "Already merged — no sign-off recorded"; merged work without an accepting review is flagged on the task list. |
| R4-FND-003 | Minor | A review whose heading `## 6. Gate status` stands above the line `Gate status: PASS` was read as "no verdict" (round 3 of WP-05-002-STANDARDS). | Fixed: a heading is not a verdict line. |
| R4-FND-004 | Minor | The gate check could be pointed at another ref through the request. | Fixed: the gate is always judged on the default source; the selector cannot steer a sign-off. |
| R4-FND-005 | Info | The real repository shows `WT-4-DASHBOARD` as "merged without an accepting independent review on record". The dashboard reports it; it is a fact for the owner, not changed here. | Open, owner. |
| R4-FND-006 | Minor | ADR-089 §8 says the tool "creates and removes local task worktrees"; after D-4 it does not. A test still asserts the ADR sentence. | Open: DECISIONS.md P-2, needs an ADR amendment. |

## 3. Rules kept

- Read-only: the only write route is `POST /api/gates` (the local sign-off log), as before. Tested.
- UNKNOWN stays unknown: an unrecorded mode is "not recorded", an unknown task is flagged, an absent plan or register
  says where it is missing. No status is APPROVED by the tool.
- The page stays self-contained, with one script under the content security policy and escaping of every value
  (the hostile-data page test was rebuilt for the new data shapes).

## 4. Tests run

- `ruff check tools/orchestrator tests/contracts/test_orchestrator.py`: all checks passed.
- `pytest tests/contracts/test_orchestrator.py -n 6`: 90 passed, 2 failed; the 2 were wrong expectations in the new
  tests, corrected, and those 2 rerun alone: passed. **The whole file was not rerun once more after that last
  correction** (4.5 minutes a run on Windows). The full suite is left to CI on the pull request (ADR-091).
- New tests: ID map (valid, every name resolves to one ID, a broken map is reported), source ref (default by rule,
  a view reads from the ref asked for, statistics from that commit, file served only from `tasks/`), signer rule,
  sign-off line carries IDs and round, only one write route, problem 10, stages equal to the task list, reviews with
  IDs, verdict heading, benchmarks per task ID, plan from the ref, and three page tests.

## 5. Not done, not verified

- Browser check: the first tab (source bar, radar table, the V) was seen working on a private port. Tabs 2 and 3,
  the ref switch and the file viewer were checked only through the Node page tests, not by eye in a browser.
- Speed: git costs about 1 s a call on this computer. First load of a view: radar 5–7 s, reviews about 8 s, stage
  view about 23 s, benchmarks about 23 s; repeats are cached per commit. Still slow on a first load.
- The owner's running dashboard on port 8090 was not touched; it shows the old page until this branch is merged and
  the server restarted.
- Overlap with the open fix rounds of PR #87 (same two files) was not resolved; whoever merges second will have
  conflicts in `server.py` and `index.html`.
- Proposals P-1 (ID for cross-phase tooling), P-2 (ADR-089 §8 amendment) and P-3 (signer identity) wait for the owner.

## 6. Merge of `dev/PH-05` after PR #87 (2026-12-16, pull request #89)

PR #87 (fix rounds 1 and 2 of WT-4-DASHBOARD) was merged into `dev/PH-05` while this task was built and changed the
same three files. `dev/PH-05` was merged into this branch:

- `server.py`, `index.html`: this branch's version kept. PR #87's `WAVE` name table and `_canon` are replaced by the
  ID map, which does the same job from one file. One rule of PR #87 was missing here and was carried over: two
  review files of the same latest round fail closed (`_latest_review`, check "Two reviews of the latest round agree",
  REV-WT-4-DASHBOARD-R2 FND-006).
- Tests: PR #87's 18 tests were written against the removed API (worktree routes, `WAVE`). They were rewritten
  against the ID map and kept as 11 tests (27 cases) under "carried over from PR #87": a review lands on its task
  wherever it is filed, stage review vs task review, merged without accepting review, failing git call is an error,
  stage done only when its tasks are, a done task is not Running Live, records on main in any folder of the task,
  alias-recorded worktree (mode, author, removed worktree), sign-off stored under the one ID, brief in any folder,
  two reviews of one round. Dropped: the tests of `_canon` / `WAVE` themselves (the ID-map tests cover the names)
  and the page test of the worktree card (the card is gone).
- One difference found and left: a task that is not in the ID map (a legacy S-task) and is merged without an
  accepting review is not flagged on the task list; the gate check still answers `reviewed: false` for it. PR #87
  showed that on the gate panel only, as this page does.

Tests after the merge: ruff passed; `pytest tests/contracts/test_orchestrator.py -n 6`: 113 passed, 4 failed on
slips in the adapted tests (an existing folder, an untracked file, the flag above); corrected and those 4 rerun:
passed. The whole file was not rerun once more after that; CI runs the full suite.
