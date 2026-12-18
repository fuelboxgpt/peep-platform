# WT-4-DASHBOARD-R4 — owner answers and open proposals

Date: 2026-12-16. Asked in one batch after `DESIGN_NOTE.md`, before building. The answers are quoted as given.
Nothing below is APPROVED beyond the four answers themselves; the proposals wait for the owner.

## Owner answers

| No. | Question | Owner answer (verbatim) |
|---|---|---|
| D-1 | Which ID is the primary name of a task on every view? | "WP ID first (Recommended)" — the work-package ID where one is assigned (WP-05-002-STANDARDS), otherwise the existing task ID; node, branch and worktree are aliases. |
| D-2 | What should the ID map record for the dashboard task (WT-4), which has no work-package ID? | "Shall have ID but not under PH-05 as it is applicable for full PEEP, May be a separate branch, task, id, merging directly to main. Suggest a better approach." |
| D-3 | Default source ref for records? | "origin/dev/PH-05 (Recommended)" — found by rule, not hard-coded. |
| D-4 | How far to remove the Worktrees tab? | "Tab and functions (Recommended)" — the tab and the server's create, remove and launch functions. |

## What was built from the answers

- D-1: `tools/orchestrator/id_map.json`; every view names a task by its map ID.
- D-2: **no ID was invented.** The map lists the dashboard as `WT-4-DASHBOARD`, node `WT-4`, phase `CROSS-PHASE`,
  work-package ID empty, with a note pointing here. The suggestion asked for is P-1 below.
- D-3: the default is the highest `dev/PH-NN`, the copy GitHub has (`origin/…`) when it is there, `main` when there
  is no integration branch. The page never fetches.
- D-4: removed. The tool no longer creates or removes worktrees and builds no terminal command. See P-2.

## Proposals waiting for the owner (PROPOSED, not decided)

**P-1 — an ID for cross-phase tooling (answer to D-2 "suggest a better approach").**
ADR-089 (2) ties a work-package ID to a roadmap phase (`WP-<phase>-<nnn>-<TOPIC>`); the dashboard belongs to no
phase. Suggested:

1. A standing stream for tooling that serves every phase, with its own ID prefix: `OPS-<nnn>-<TOPIC>`; the dashboard
   becomes `OPS-001-DASHBOARD`. (Alternative: a pseudo-phase, `WP-99-001-DASHBOARD`. Not recommended: PH-NN names
   roadmap phases only, ADR-089 §2a, and 99 would read as a phase.)
2. Branches `task/OPS-001-DASHBOARD-<round>` cut from `main`, pull request into `main`, merged by the owner; the
   integration branch takes it from `main` at its next sync. Tooling then never waits for a phase to end.
3. The same review rule as any task (independent review before the merge), Mode A.
4. Records in `tasks/OPS-001-DASHBOARD/`; the existing `tasks/WT-4-DASHBOARD*` folders stay where they are and are
   aliases in the ID map (nothing is renamed).

This changes ADR-089 (2) and the branch rule of ADR-091, so it needs a new ADR and a register row. Until the owner
decides, this task stays on `task/WT-4-DASHBOARD-R4` from `origin/dev/PH-05`, as the task brief says.

**P-2 — ADR-089 §8 no longer matches the tool (a discrepancy, recorded, not resolved).**
ADR-089 §8 (APPROVED) says the tool "creates and removes local task worktrees". After D-4 it does neither. The ADR
was not edited. `tests/contracts/test_orchestrator.py::test_skills_and_adr…` still asserts the ADR sentence, so it
passes against a text that is no longer true of the tool. Needed: an ADR amendment (next free ADR number) saying the
tool is read-only except for the sign-off log, the register row, and that test updated with it.

**P-3 — the signer rule.** Built now: a sign-off (APPROVE or REJECT) needs a name of 2–80 characters with at least
one letter. The tool cannot prove who typed the name. If a real identity is wanted (for Mode B in particular), that is
a separate decision.

## Owner answers of 2026-12-17 (after the hand-over; how the dashboard is run and merged in the long term)

| No. | Question | Owner answer (verbatim) |
|---|---|---|
| D-5 | How should dashboard (tooling) work be identified and merged from now on? | "OPS stream to main (Recommended)" |
| D-6 | PR #89 is already open against dev/PH-05. Where should it land? | "I am not sure about question and its outcome, PH-05 is not done yet" — not a decision; #89 was merged into `dev/PH-05` (`e02beec`) meanwhile. |
| D-7 | Where should the dashboard run from on this computer in the long term? | "Dedicated worktree (Recommended)" |
| D-8 | How should the dashboard be started? | "Start script only (Recommended)" |

What followed (branch `task/WT-4-DASHBOARD-RUN`, from `origin/dev/PH-05`):

- P-1 is now `docs/adr/ADR-093-OPS-TOOLING-STREAM.md` and register row `ADR-093`, status **PROPOSED**: the card said
  the record waits for the owner's approval. The ID map still assigns no work-package ID to the dashboard; its note
  points to ADR-093.
- D-7, D-8: `tools/orchestrator/start.ps1`. It keeps a detached worktree `worktrees\control-tower` on the ref with the
  newest dashboard code and starts the server from it. It writes nothing to git history and leaves the main checkout
  alone.
- P-2 (ADR-089 §8) and P-3 (signer identity) are unchanged and still open.
- D-9, owner, 2026-12-17, in chat: "Approve ADR-093". ADR-093 and its register row are APPROVED; the ID map names
  the dashboard `OPS-001-DASHBOARD` (`WT-4-DASHBOARD` and its folders and branches are aliases); `server.py` accepts
  `OPS-<nnn>-<TOPIC>` as a work-package ID for cross-phase entries.
