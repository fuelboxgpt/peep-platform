# WP-05-003-UI — author's response to REV-WT-3-R1 (fix round 1)

Author: Claude (Opus 5.5 session, started by the coordinating session; not the reviewer). Date: 2026-12-16.
Branch `task/WT-3-UI`. Review: `tasks/WP-05-003-UI/REV-WT-3-R1.md` (commit `dd8c448`, moved here unchanged).
Owner answers cited as "OWNER-ANSWERS-R1 A-nn" (`tasks/PH-05/OWNER-ANSWERS-R1.md`, 2026-12-16).

## 1. Finding by finding

| Finding | Sev. | What was done | Status after this round |
|---|---|---|---|
| FND-001 | Major | UI unit tests run in CI only, job `ui` on the pull request (OWNER-ANSWERS-R1 A-12); Node on this computer was not installed or upgraded. The pull request into `dev/PH-05` changes `ui/`, so `tools/ci/change_scope.sh` gives scope `full` and the `ui` job runs `npm run lint`, `typecheck`, `npm test`, `build` on Node 22. Planted defects: left to the round-2 reviewer (§3). | Closes only when CI's `ui` job has run the tests green on the pull request (A-12). The CI result is reported by the author's session in the hand-over message, not here (a records commit would re-run CI) |
| FND-002 | Major | Closed by the owner's rule that CI on the pull request is the full run (OWNER-ANSWERS-R1, "Closed by earlier owner answers"; registered as ADR-091). Recorded in `DECISIONS.md`. The fix commit names the checks run here. | Answered by the owner; CI must be green before the merge into `dev/PH-05` |
| FND-003 | Major | Work package `WP-05-003-UI` (A-08). Records and the review moved to `tasks/WP-05-003-UI/` with `git mv` (`RESULT_r1.md` was `tasks/PH-05/WT-3-RESULT.md`; the review keeps its file name and content). `TASK_BRIEF.md` states the compliance mode (§1, author's statement N-06, the owner may correct it) and traces each requirement, cited by source location, to its vitest cases (§3); no `REQ-*` / `TC-*` ID was invented. `DECISIONS.md` added. | Fixed, except: the orchestrator's worktree record (`meta`: author, `wp_id`) is set only when a worktree is created (`POST /api/worktrees`); there is no route to set it on the existing `wt-3`. Left to the lead/owner |
| FND-004 | Minor | Accepted by the owner (D-3). No change. | Closed by the owner |
| FND-005 | Minor | `ui/src/components/ph05/StageBoard.tsx`: `V-SYS` reads "System validation" (ADR-089 §2a). Test "names V-SYS 'System validation' as ADR-089 §2a does (FND-005)". | Fixed; test unrun until CI |
| FND-006 | Minor | Answered by the owner: required work products stay listed per standard, as built (A-11). No change. | Closed by the owner |
| FND-007 | Minor | `ui/src/components/ph05/TraceMatrix.tsx`: the last refusal is held by the table (state above the rows), not by the row's confirm form, so it stays visible after the links are read again; a "Dismiss" button clears it, a new attempt replaces it. Test "keeps a refused confirmation visible after the list is read again (FND-007)" (the reload returns the link as no longer suspect, as in the reviewer's scenario). | Fixed; test unrun until CI |
| FND-008 | Minor | The contracts allow it: `ReviewRoundIn.author_id` is any UUID, and migration 0028 (`wp2.tr_review_check`) checks the AUTHOR role only in Mode B. `ReviewPanel.tsx`: Mode A offers every member; Mode B offers AUTHOR holders; with none to offer, the user-id field is shown as before. Tests for both modes. | Fixed; tests unrun until CI |
| FND-009 | Minor | Added Mode A cases: self-review note (RK-17), self-approval offered and posted, picker, "information only" text on the board; plus `boardProblem` (stages out of order), a suspect link without `suspect_change_id`, and `COMPLIANCE_PROFILE_CHANGE_REFUSED` on the mode switcher. 10 new cases; 20 in the file. | Fixed; tests unrun until CI |
| FND-010 | Minor | Checked with `tasklist` and `Win32_Process`: PID 1576 (`node …\wt-3\ui\node_modules\…\vitest.mjs run`, started 03:34:25, six fork workers) and PID 25572 (`… vitest.mjs run src/wt3.ph05.test.tsx`, started 04:10:08, one worker) were vitest runs from this worktree. Stopped with `taskkill /PID <pid> /T /F`: 1576 and its children 996, 27480, 24184, 22776, 26516, 7372, 16348; 25572 and its children 11156, 30704. Afterwards no process with `wt-3` and `vitest` in its command line remained. | Fixed |

## 2. Commands run in this round (real output)

| Command | Result |
|---|---|
| `npx eslint .` in `ui/` (before the commit and again after the merge of `origin/dev/PH-05`) | exit 0, no findings |
| `npx tsc --noEmit` in `ui/` (both times) | exit 0 |
| `python -m ruff check src tests migrations tools` (both times) | `All checks passed!` |
| `PYTHONPATH=src python -m peep.api.openapi --check` (both times) | `openapi: up to date` |
| `npm test` (vitest) | **not run here**: Node 20.11 cannot start jsdom (FND-001); CI only (A-12) |
| CI `ui` job, PR #83, first run (run 49796704339) | vitest ran: `Tests 2 failed \| 149 passed (151)`, `Test Files 1 failed \| 6 passed (7)`. Both failures `expected 9 to be 7` at `wt3.ph05.test.tsx:145` (the author's round-0 board case) and `:198` (the new board-breach case): counting `listitem` inside the board also counted the two work-product `<li>` rows. Test fault, not a UI fault: the cases now count only the stage `<section>` items. Fixed in the next commit; the second CI run decides FND-001 |
| `pytest -q` / `tests/contracts tests/golden` | **not run here**: the change touches no Python; CI on the pull request is the full run (ADR-091) |

Merge: `origin/dev/PH-05` (`bbc9ace`) merged into `task/WT-3-UI` without conflict before the push.

## 3. Planted defects — left to the round-2 reviewer

The tests cannot run on this computer, so the author cannot show which plants they kill. CI runs only on pull requests
(`.github/workflows/ci.yml`: `pull_request`, and `push` to `main`), so the round-2 reviewer can plant on a scratch
branch off `task/WT-3-UI`, open a **draft** pull request into `dev/PH-05`, read the `ui` job, and close it unmerged.
Suggested plants, one per commit or one run each (the case that should fail is named):

| Plant | Change | Case expected to fail |
|---|---|---|
| P-1 | `StageBoard.tsx`: `"V-SYS": "System verification"` | "names V-SYS 'System validation' …" |
| P-2 | `TraceMatrix.tsx` `Confirm`: delete `onRefused(err as Error);` in `catch` | "keeps a refused confirmation visible …" |
| P-3 | `ReviewPanel.tsx`: `const authors = (members ?? []).filter((m) => m.roles.includes("AUTHOR"));` (Mode A narrowed again) | "Mode A: the author picker offers every member …" |
| P-4 | `ReviewPanel.tsx` `SignOffForm`: `disabled={d === "SELF_APPROVED"}` (drop `modeB &&`) | "Mode A: self-approval is offered and posted" |
| P-5 | `shared.tsx` `ModeBadge`: `const m = MODE[profile ?? "GENERAL_PE"]` | "a variant without a stated profile reads UNKNOWN, not Mode A" |

## 4. Pending for the next round

- **OWNER-ANSWERS-R1 A-06**: a contract amendment adds the entity id to `RequirementOut`. Drafted in another session,
  not merged; not built on here. Next round: use it where the UI joins requirements to board items.
- **OWNER-ANSWERS-R1 A-02** (same amendment set): the system derives the author of a reviewed work product. When it
  lands, the review form's author picker (FND-008) may go away or become read-only; not changed here.
- e2e `ui/e2e/ph05*` after WP-05-001-CORE merges (N-05). Merge order into `dev/PH-05`: WT-2, WT-1, then this branch.
- Control Tower: the merged orchestrator lists the wave task `WT-3-UI` from `tasks/PH-05/WT-3-*` and the worktree; the
  records now live in `tasks/WP-05-003-UI/`, which it shows as a separate task row. Not changed here (`tools/` is
  outside this work package); for the lead.
