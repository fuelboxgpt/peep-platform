# REV-WT-3-R1 — independent (I3) review, round 1, of the PH-05 UI work package WT-3

| Field | Value |
|---|---|
| Work package | `WT-3` (PH-05 UI). No `WP-05-<NNN>-<TOPIC>` ID is assigned in the stage plan or the result report (FND-003), so this file uses the name both records use; rename it when an ID is assigned |
| Branch / commits reviewed | `task/WT-3-UI` at `440324d`; change set `git diff 01b7597..HEAD` = build commit `d8d8b44` + records commit `440324d` (15 files, +1275 / −3) |
| Mode | Not stated for the work package (FND-003). The change implements the Mode A and Mode B screens; every Mode B rule was reviewed |
| Reviewer | Claude, model `claude-fable-5-2` (tier fable ≥ author tier fable, ADR-089 §5); fresh session `fda62dc5-1b56-40e6-ba88-dcb447da7566`, no authoring context |
| Author | Claude, tier fable (`tasks/PH-05/WT-3-RESULT.md:3-4`); git identity `Fuelbox GPT` (the machine's identity, used by every agent) |
| Author sessions seen | None. `GET http://127.0.0.1:8090/api/sessions?worktree=3` lists only this reviewer session; the worktree's `meta` is `{}` (no author, no `wp_id`) — see FND-003 |
| Date | 2026-12-16 |
| Review type | AI review. It never approves (DR-061); PASS would mean "ready for the owner's Human Gate" only |

Independence check (skill §0): (1) this session did not author, plan or fix WT-3 and holds only the brief and the
repository; (2) reviewer tier is not below the author's; (3) no sign-off or approval in the change set names the
author as reviewer. The check passes; the author's sessions could not be cross-checked in the orchestrator (FND-003).

## 1. Inputs read

| File | Reason |
|---|---|
| `git diff 01b7597..HEAD` and all 15 changed files in full | The change set |
| `CLAUDE.md`, `tasks/PH-05/STAGE_PLAN.md`, `docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md`, `docs/adr/ADR-090-PH05-CONTRACT-LOCK.md` | Brief and cited decisions |
| `src/peep/api/models_ph05.py`, `src/peep/api/routes/compliance.py`, `src/peep/api/routes/standards.py` | Locked request and response bodies, paths and query parameters the UI assumes |
| `src/peep/api/routes/workspace.py:98-102`, `src/peep/api/models.py:54-60` (`VariantOut`), `src/peep/api/deps.py:28-29` (page limit) | The built `PUT /variants/{id}/compliance-profile` and paging used by `getAll` |
| `migrations/sql/0028_ph05_review_i3.sql` (rules at lines 77–175) | What the database refuses, to compare with the UI's Mode A / Mode B wording |
| `ui/src/api.ts` (helpers), `ui/src/common.tsx` (`useLoad`, `ErrorBox`), `ui/package.json`, `ui/vite.config.ts` | Callees of the new code; test setup |
| `tools/orchestrator/server.py:96-98, 650-710` | How the review file and the worktree are read by the Human Gate |
| `tasks/PH-05-CONTRACT/DECISIONS.md`, `tasks/HANDOFF.md:1-45` | Search for a WT-3 work-package ID and the "owner speed rule" |
| `C:\PEEP\worktrees\wt-1\src\peep\revision\vmodel.py:34-35, 170` (read only) | How the server fills `verified_by`, which the board layout depends on |
| `tasks/PH-05/WT-3-RESULT.md` | Read after the runs below, to check its claims |

There is no `TASK_BRIEF.md` and no `DECISIONS.md` for WT-3 (FND-002, FND-003).

## 2. Runs

Machine: Windows 11, Node.js `v20.11.0`, npm `10.2.4`; `ui/node_modules` present (author's `npm ci`). Nothing was
installed or upgraded. No separate review worktree was made: the runs change no tracked file (`git status` clean
after each).

| # | Command (in `ui/` unless said) | Real output | Result |
|---|---|---|---|
| 1 | `npx eslint .` | no output, `exit=0` | **pass** — confirms the author's lint claim |
| 2 | `npx tsc --noEmit` | no output, `exit=0` | **pass** |
| 3 | `npx vitest run src/route.test.ts` (2-minute limit) | `Error: require() of ES Module …\node_modules\@csstools\css-calc\dist\index.mjs not supported.` … `Serialized Error: { code: 'ERR_REQUIRE_ESM' }` … `Test Files no tests / Tests no tests / Errors 1 error`, then no exit; stopped by the limit (`exit=124`) | **did not run** — confirms the author's claim: the jsdom environment does not start on Node 20.11 |
| 4 | `npx vitest run --environment node src/route.test.ts` | `✓ src/route.test.ts (2 tests) 22ms` … `Tests 2 passed (2)`, `exit=0` | **pass** — but these 2 existing cases do not cover the two new addresses |
| 5 | `npx vitest run --environment node src/wt3.ph05.test.tsx -t "parses the board\|lays the seven"` | `Tests 2 failed \| 8 skipped (10)`; both failures `ReferenceError: window is not defined ❯ src/wt3.ph05.test.tsx:67:53` (the file's `afterEach`), `exit=1` | **not a valid run** — the wrong environment, tried only to see whether the two DOM-free cases could run; counted neither as pass nor as a defect |
| 6 | `npm test` (all UI unit tests), `npm run e2e` | not started (same cause as run 3; e2e needs WT-1's routes) | **not run** |
| 7 | `python -m ruff check src tests migrations tools` (repo root) | `All checks passed!`, `exit=0` | **pass** |
| 8 | `PYTHONPATH=src python -m peep.api.openapi --check` | `openapi: up to date`, `exit=0` | **pass** |
| 9 | `pytest -q tests/contracts tests/golden` | `2 failed, 1013 passed, 1 skipped, 1 warning in 1075.15s (0:17:55)`, `exit=1`; failed: `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]` | **2 failures, not caused by this change**: the two Windows-only failures the owner accepted (`tasks/HANDOFF.md:39-41`); the file is outside the change set. All other contract and golden tests pass |
| 10 | Full suite `pytest -q` | not run (the change touches no Python file; the local full suite is left to CI on this machine) | **not run** |
| 11 | `git ls-remote --heads origin task/WT-3-UI` | empty | branch not pushed — as required |

**No UI unit test of the new code has been executed anywhere**: the 10 cases of `ui/src/wt3.ph05.test.tsx` and the
existing page tests that render the changed `VariantPage` are unrun on this machine (FND-001).

Checked by reading, not by a run: every field name, type and value set of the PH-05 block in `ui/src/api.ts:46-92`
equals `models_ph05.py` and `VariantOut`; every path and method in `ui/src/api.ts:94-112` equals the locked routes;
`limit=200` equals `MAX_LIMIT`; the bodies the forms post (`CompliancePolicyIn`, `TraceConfirmationIn`,
`ReviewRoundIn`, `ApprovalIn`) carry only contract fields, with the contract's patterns for `decision_ref`,
`finding_id` and `review_ref`; WT-1's server fills `verified_by` only for V-REQ / V-ARCH / V-DESIGN, as the board
layout assumes. No contract mismatch was found. Skill items 4 (migrations) and 5 (register) do not apply: the change
set has no migration and no register row.

## 3. Planted defects

**Not done.** The only tests of the changed code need jsdom, which does not start on this machine (run 3), so a
planted defect can be neither killed nor shown to survive. This section is owed in the round that follows a real
test run (FND-001).

## 4. Findings

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-001 | Major | `ui/src/wt3.ph05.test.tsx:1-203`; `tasks/PH-05/WT-3-RESULT.md:53-57, 64-68` | The UI unit tests have never been executed: the 10 new cases and the existing tests of the changed `VariantPage`. The stage plan's done-when for WT-3 is "vitest against mocked locked bodies"; written but unrun does not meet it. No planted-defect check was possible either. | Run 3: `ERR_REQUIRE_ESM`, `Test Files no tests`, hang, `exit=124` on Node `v20.11.0` (`jsdom 27.2.0`, `vite 7.2.4`, `vitest 4.0.14` in `ui/package.json`). The author records the same. | Run `npm test` in `ui/` on Node 20.19+ / 22.12+ (CI or an updated machine; owner decision D-1) and record the real counts; fix whatever fails; then the next review round plants defects. | Open |
| FND-002 | Major | commit `d8d8b44` (message); `tasks/PH-05/WT-3-RESULT.md:39, 53-57`; commit `440324d` (message) | DR-087 / CLAUDE.md: a commit outside the records list must pass the full suite. `d8d8b44` changes 14 files under `ui/` with only `npm run build` run, citing an "owner speed rule for this task". That instruction is recorded nowhere: WT-3 has no `DECISIONS.md`. The records commit `440324d` also names no `tests/contracts tests/golden` run. | `tasks/PH-05/` holds only `STAGE_PLAN.md` and `WT-3-RESULT.md`; `grep -rn "speed rule"` finds it only in the result report and the two commit messages. | Record the owner's instruction (date, wording) in a `DECISIONS.md` for WT-3, or run the suite that DR-087 asks for (CI on the branch) before the merge into `dev/PH-05`; state the result in the result report. | Open |
| FND-003 | Major | `tasks/PH-05/STAGE_PLAN.md:27-32`; `tasks/PH-05/WT-3-RESULT.md:1-5, 90-91`; `ui/src/components/ph05/ReviewPanel.tsx:179` | The work package has no identity in the ADR-089 scheme: no `WP-05-<NNN>-<TOPIC>` ID, no `TASK_BRIEF.md` naming mode, model tier and contract files, no `REQ-*` / `TC-*` trace (the author says so, result §6), and the result report is not `tasks/<WP_ID>/RESULT_r1.md`. The worktree records no author and no `wp_id`, so the orchestrator cannot tie this review to the worktree and a Mode B Human Gate sign-off would be refused (ADR-089 §8). The UI's placeholder text uses `REV-WP-05-003-UI-R1`, an ID nobody assigned. | `GET /api/worktrees` → wt-3 `"meta":{}`; `GET /api/sessions?worktree=3` → only the reviewer session; `WP_RE` in `tools/orchestrator/server.py:96`; `tasks/HANDOFF.md:38-39` only proposes `task/WP-05-003-UI`. | Owner or lead assigns the ID and the mode (D-2); add the brief and decisions file under `tasks/<WP_ID>/`, move the result report and this review there, record author and `wp_id` on the worktree. Do not invent `REQ-*` / `TC-*` IDs; state which requirement rows apply or that none exist yet. | Open |
| FND-004 | Minor | `ui/src/route.ts:10-11, 27-29, 39-40`; `ui/src/App.tsx:9-10, 107-108`; `ui/src/pages/Variant.tsx:52, 65-67` | Files and edits outside the stage plan's "owns (writes only these)" list for WT-3: the router, the app shell, and a "V-model" column in the designs table. The author declared them (N-01, N-02) as PROPOSED. They are needed to reach the pages and collide with nothing. | `git diff --stat 01b7597..HEAD -- ui` in `wt-1` and `wt-2` is empty (no other worktree touches `ui/`). | Owner or lead accepts N-01 and N-02 (D-3), or the entry points move. No code change if accepted. | Open |
| FND-005 | Minor | `ui/src/components/ph05/StageBoard.tsx:10` | The stage name of `V-SYS` is shown as "System verification". ADR-089 §2a names the stage "System validation". The other six names match. | ADR-089 §2a table, row `V-SYS`. | Use the ADR's name. | Open |
| FND-006 | Minor | `ui/src/components/ph05/StandardProducts.tsx:1-3`; `tasks/PH-05/WT-3-RESULT.md:84` | "Required work products per stage" is not shown: the standard work products are listed per standard package, not placed on the stages. The author is right that the locked `StandardWorkProductOut` has no V-model stage and that a mapping must not be invented; this is recorded, not resolved (author Q-1). The stage plan's done-when does not list this item. | `models_ph05.py:283-287` (no `v_stage`). | Owner decision D-4; no change in this round. | Open |
| FND-007 | Minor | `ui/src/components/ph05/TraceMatrix.tsx:46, 80-85`; `ui/src/components/ph05/shared.tsx:48` | When a confirmation is refused because the link is no longer suspect, the page reads the links again, the row loses its confirm form, and the refusal with its explanation ("This link is no longer suspect. The list was read again.") disappears with it. The engineer sees the form vanish without a reason. | `Confirm` is rendered only while `l.is_suspect` (line 46); its error state lives inside it (line 70); the `catch` calls `onChanged()` (line 85). By reading; not run. | Hold the last refusal above the table (or in the row) so it survives the reload; add a test. | Open |
| FND-008 | Minor | `ui/src/components/ph05/ReviewPanel.tsx:116, 155-165` | The author picker offers only members who hold the role `AUTHOR` as soon as one such member exists. Mode A does not require that role (`0028_ph05_review_i3.sql:95-106` checks roles only in Mode B), so in Mode A a real author without the role cannot be named. | By reading; not run. | In Mode A list all members (or allow the id field as well). | Open |
| FND-009 | Minor | `ui/src/wt3.ph05.test.tsx:150-203` | Every review and sign-off case uses a Mode B board. No case covers Mode A: `SELF_APPROVED` offered, the "never satisfies an independent-review gate" note (RK-17), the "information only" text. No case covers `boardProblem`, a link without `suspect_change_id`, or `COMPLIANCE_PROFILE_CHANGE_REFUSED`. | `board()` default `AUTOMOTIVE_ISO26262_ASPICE` (line 48) is used by `base()` (line 151). | Add Mode A cases and the three refusal / breach cases. | Open |
| FND-010 | Minor | machine, not a file | Two hung `vitest` runs of the author are still alive in this worktree: `node … vitest.mjs run` (PID 1576, started 03:34:25, six workers) and `node … vitest.mjs run src/wt3.ph05.test.tsx` (PID 25572, started 04:10:08, one worker). The result report says the run "was stopped". The reviewer did not stop them (not its processes). | `Get-CimInstance Win32_Process` filtered on `vitest` and `wt-3`, 2026-12-16 about 17:00. | The lead or owner stops them before the fix round; they hold files in `ui/node_modules` and would block removing the worktree. | Open |

Checked and found in order (no finding):

- **Mode A** (`GENERAL_PE`): the change adds no behaviour to S0–S4 pages beyond the badge, the switcher card and one
  table column on the variant page; a variant without a stated profile reads "Mode UNKNOWN", never Mode A
  (`shared.tsx:21-23`). Self-review is marked "not independent; it never satisfies an independent-review gate"
  (`ReviewPanel.tsx:172-175`); `SELF_APPROVED` is shown as "Self-approved", not as approved (RK-17).
- **Mode B**: `SELF_APPROVED` is disabled in the form and cannot be posted (`ReviewPanel.tsx:225, 273-274`); the
  author-is-reviewer and author-is-approver cases only warn, and the page says the server and database decide — the
  UI does not claim to enforce I3. The texts match what migration 0028 refuses. A Mode B variant or work product
  without ASIL reads "ASIL UNKNOWN" / "ASIL not set"; no level is pre-chosen (`ModeSwitcher.tsx:16, 77`).
- Leaving Mode B requires a decision reference with the contract's pattern (`ModeSwitcher.tsx:9, 22-23`).
- No standard clause, value or work-product name is written in the UI; test data are labelled FIXTURE.
- IDs: stages are written `V-REQ` … `V-SYS`; no `TC-<digits>`; `PH-05` is used only for the phase.
- Nothing outside `ui/` and the result report changed; nothing was pushed.

## 5. Gate status

Gate status: REWORK_REQUIRED

Open: Blocker 0, Major 3, Minor 7. Besides the findings, a required run could not be made (UI unit tests, planted
defects), so this round could not have reached PASS on this machine in any case.

## 6. Decisions the reviewer believes need the owner

| ID | Question (plain words) | Options (recommended first) | Impact |
|---|---|---|---|
| D-1 | The UI tests cannot start on this computer (Node 20.11). Where should they run? | (a) In CI on the branch, after the owner allows a push of `task/WT-3-UI` or after the merge into `dev/PH-05`'s pull request. (b) Update Node on this computer to 20.19+ or 22.12+. (c) Both. | Without one of them FND-001 cannot close and no review round can reach PASS. |
| D-2 | WT-3 has no work-package ID and no stated compliance mode. | (a) Assign `WP-05-003-UI` (the name first proposed in the handoff) and state the mode in a short brief. (b) Keep `WT-3` as a legacy-style task name for PH-05 and record that as an exception to ADR-089 §2. | Decides the folder of the task records and whether the Human Gate can find this review. |
| D-3 | The author edited the router, the app shell and the designs table, which the plan's file list does not name. | (a) Accept (they are needed and overlap with no other worktree). (b) Ask for another entry point. | (a) needs no change. |
| D-4 | "Required work products per stage" needs a stage on each standard work product, which the locked contract lacks. | (a) Keep the list per standard, as built. (b) Contract amendment on `main` (`v_stage` on the standard work product, filled by WT-2 from the licensed text). | (b) changes a locked artefact and WT-2's packages. |
| D-5 | Was the "speed rule" (build only, no test suite before the code commit) given for WT-3? | (a) Yes — record it with date in the task's decisions file. (b) No — the suite runs before the merge. | Closes or keeps FND-002. |
