# WT-4-DASHBOARD-R4 — design note (Control Tower redesign)

Branch `task/WT-4-DASHBOARD-R4` off `origin/dev/PH-05` `73fd74b`, worktree `C:\PEEP\worktrees\wt4-r4`. Owner request of
2026-12-16 (ten problems). Scope: `tools/orchestrator/`, its test file, and records. No product code under `src/`.

This note is a proposal. Nothing here is APPROVED. Part 3 lists what needs an owner decision before building.

## 1. The ten problems, checked in the code and against the real repository (2026-12-16)

Probe: the unchanged `server.py` of `73fd74b`, run through its own API against `C:\PEEP\peep-platform` and its 13
worktrees, with the sign-off log pointed at a scratch folder.

| # | Problem | Confirmed? | What the code does |
|---|---|---|---|
| 1 | Worktrees tab and terminal launches | Yes | Tab 2 lists only folders `wt-*` under the worktree root and offers launch commands, checks, create and remove. Seven of the 13 worktrees (those under `.claude/worktrees/`, `rev-*`, `wt4-*`) never appear there. Branch and uncommitted count are already in the radar's checkout table. |
| 2 | Radar cards too big | Yes | `drawRadar` draws one 340 px card per session plus a second table of checkouts; the block is drawn twice (tabs 1 and 2). |
| 3 | Names and IDs do not match the work | Yes | The task list shows **both** `WT-2-STANDARDS` (wave row, Planned, 0 %) and `WP-05-002-STANDARDS` (folder row, Integrated, 100 %) for the same work; also stray rows `WP-05-002`, `WT-1`, `WT-3` (folder names inside worktrees) and one row per fix branch (`WT-4-DASHBOARD-FIX1`, `-FIX2`, `-R4`). IDs come from four places: folder name, branch name, the `WAVE` table, worktree metadata. |
| 4 | "Work packages by stage" uses other names | Yes | `/api/overview` names packages by branch (`WT-1-CORE`, `WT-2-STANDARDS`, `WT-3-UI`), so none of them finds its review (`review_file` empty for all three) and WT-2 reads V-IMPL although it is merged with a round-3 review. |
| 5 | V-model tracker is not a V and not interactive | Yes | Seven buttons in one row with a top margin; clicking shows fixed guidance text, not the work packages of the stage. |
| 6 | Which branch do the numbers come from? | Yes, mixed and not shown | Statistics and the recorded plan: the working tree of the main checkout, whatever branch it is on. Reviews and task folders: the working trees of the main checkout and of `wt-*` worktrees. "Done": `git ls-tree main`. "Integrated": `git ls-tree dev/PH-05` (constant `INTEGRATION_REF`). The page names none of this per view. |
| 7 | Review verdicts and sign-offs lack task / WP / round IDs and a link | Yes | The verdict table shows the folder name and the file name only; no round column, no link. |
| 8 | Signer blank, yet the gate opens | Partly; two defects found | See part 2. |
| 9 | Per-task benchmark IDs | Yes | `/api/benchmarks` rows are named `1`, `2`, `3`, `4` (folder `wt-<n>` minus the prefix) with an empty `wp_id`; worktrees outside `wt-*` are not measured at all. |
| 10 | WT-2 shows 0 % | Yes | `_own_commits("task/WT-2-STANDARDS")` = 0 (its commits are also on `rev/WP-05-002-R3` and `dev/PH-05`), and the wave row looks for `tasks/WT-2-STANDARDS/` while the records are in `tasks/WP-05-002-STANDARDS/`. Roadmap box WT-2: 0 %. |

Found in passing (not in the list):

- **F-A The round-3 review of WP-05-002 reads "no explicit verdict".** The file has a heading `## 6. Gate status` two
  lines above `Gate status: PASS`. `_verdict` takes the first line that contains "Gate status" — the heading — finds
  no verdict word there and stops. So a PASS review is shown as having no verdict, and its gate would stay closed.
- **F-B An unmerged fix round overlaps this task.** PR #87 (`task/WT-4-DASHBOARD-FIX1` / `-FIX2`, review R2 =
  REWORK_REQUIRED, 1 Major + 5 Minor) adds a wave-name mapping (`_canon`, `_wave_entry`) inside `server.py`. This task
  replaces that mapping with the ID map file. See question 4 in part 3.

## 2. Problem 8 — the signer rule (finding, not hidden)

Reproduced against the unchanged server:

| Request | Result |
|---|---|
| APPROVE, signer `""` or one space | refused (422, field shorter than 2 characters) |
| APPROVE, signer two or more spaces / tabs | refused (409, "A person signs: type your name") |
| **REJECT, signer two or more spaces / tabs** | **recorded (201), signer stored as `""`** |
| `GET /api/gates/check` with no signer | `ready: false` in every case tried |

- **R4-FND-001 (defect against the sign-off rule, ADR-089 §8 "A person signs").** A REJECT is written to the sign-off
  log with an empty signer when the name consists of white space only: the length check runs before the name is
  trimmed, and only APPROVE goes through the server's signer check. An APPROVE with a blank signer was **not**
  reproducible; the server refuses it.
- **R4-FND-002 (the page shows a green "gate" with a blank signer).** For work whose records are on `main` the page
  draws the green box "✔ Closed — already merged", whatever the signer field holds and whatever the review says. Example
  today: `PH-05-GOV` — latest review REWORK_REQUIRED with 3 open Blocker/Major, signer empty, box green. No sign-off is
  recorded by this, but the box reads as an open gate. This is most likely what was seen.
- The real sign-off log (`C:\PEEP\worktrees\.orchestrator\gates.jsonl`) does not exist: no sign-off, blank or
  otherwise, has been recorded on this computer.

Fix proposed: the signer is trimmed first and must name a person (2 to 80 characters after trimming) for APPROVE and
REJECT alike; the green box is replaced by a neutral one that says what is on record ("merged; no sign-off recorded in
this tool", plus the latest verdict), and "Gate ready" is drawn only when the server says `ready`.

## 3. Owner decisions needed before building

| # | Question | Options (recommended first) | Impact |
|---|---|---|---|
| Q1 | Which ID is the primary name of a task on every view? | (a) the work-package ID where one is assigned (`WP-05-002-STANDARDS`), else the existing task ID (`S4-NPCW`, `PH-05-GOV`); roadmap node (`WT-2`), branch and worktree shown as aliases beside it and all searchable. (b) the roadmap node / branch name (`WT-2-STANDARDS`) with the WP ID as alias | (a) follows owner answer A-08 and ADR-089 §3 (nothing renamed); (b) keeps the worktree-era names on screen |
| Q2 | The dashboard itself (WT-4) has no work-package ID (A-08 covers WT-1 to WT-3). | (a) assign `WP-05-004-DASHBOARD`; (b) leave it without one: shown as `WT-4-DASHBOARD`, WP ID "not assigned" | Only the owner assigns IDs; the map invents none |
| Q3 | Default source ref for records. | (a) the integration branch as GitHub has it, `origin/dev/PH-05` (found by rule: the highest `dev/PH-NN`; `main` when none), with a warning when the local branch differs; (b) the local `dev/PH-05`; (c) `main` | Merges happen on GitHub, so the local branch lags until someone pulls. The page never fetches (read-only); it shows the commit and its date |
| Q4 | How far to remove the Worktrees tab. | (a) remove the tab **and** the server's create / remove-worktree and launch-command functions: the tool becomes read-only except the sign-off log; (b) remove the tab only, keep the functions; (c) keep a small "create worktree" form | ADR-089 §8 (APPROVED, owner answer Q2 a) says the tool "creates and removes local task worktrees". (a) is a change to that sentence and needs your yes; it would be recorded as an amendment proposal, not edited silently |

Proposed without a question (say so if you disagree):

- **P1 Fix-round overlap (F-B).** Build on `origin/dev/PH-05` as instructed. The ID map makes the mapping of PR #87
  unnecessary; its accepted behaviour (a review is filed under the task its file name states; "merged without an
  accepting review" is said plainly) is rebuilt on the map, and the open R2 findings of #87 are answered in this
  task's result report. PR #87 is then closed as superseded — by the coordinator or you, not by this task.
- **P2 Subtasks.** Fix rounds (`…-FIX<n>`, `RESPONSE_r<n>.md`) and review rounds (`REV-…-R<n>.md`, `rev/…` branches)
  are rows under their parent task, written `<task ID> · FIX1`, `<task ID> · R2`. They never count as tasks.
- **P3 What the map holds and what it never holds.** `tools/orchestrator/id_map.json`, kept by hand: task ID,
  work-package ID, roadmap node, phase, branches, worktrees, records folders, title, parent, and the source of each
  entry. No status, no percentage, no verdict: those stay computed. A folder or branch the map does not know is shown
  under its own name with "not in the ID map" — never guessed into a task. Tasks of S0–S4 are not listed one by one:
  their folder name is their ID (ADR-089 §3), their phase comes from the recorded plan (`tools/dashboard/status.py`)
  and is UNKNOWN when that does not say. A contract test checks every ID against the ADR-089 patterns and that
  aliases are unique. When `LEGACY_MAP` (ADR-089 §3) is built, the test should check the two against each other.
- **P4 Completion.** "In Progress" = commits ahead of the source ref (`git rev-list --count <ref>..<branch>`), or
  uncommitted changes. `_own_commits` is removed.
- **P5 Verdict parser (F-A).** A heading is not a verdict line; `Gate status:` with a colon is. Recorded as a finding
  with a test on the real round-3 file.

## 4. Views after the redesign (for orientation; built after the answers)

1. **Overview**: source-ref bar (selector, commit, date, "records from … · live state from the worktrees at …"); live
   AI sessions as a compact table (sort, filter, state chip, row click for details, branch and uncommitted count from
   the old Worktrees tab, refresh every 10 s as now); statistics; roadmap; a real V (left arm down V-REQ → V-DESIGN,
   V-IMPL at the point, right arm up V-UNIT → V-SYS, dashed lines between the verified pairs); clicking a stage lists
   its work packages with status; all tasks with subtasks under their parent.
2. **Benchmarks**: one row per task ID from the map, every checkout of the task counted.
3. **Reviews and sign-offs**: task ID, work-package ID, round, verdict, link to the review file (served read-only by
   the tool, from the ref or checkout it was read from).
