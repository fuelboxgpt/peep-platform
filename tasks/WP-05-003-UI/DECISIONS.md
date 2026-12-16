# WP-05-003-UI — decisions

## Owner answers (copied word for word from `tasks/PH-05/OWNER-ANSWERS-R1.md`, 2026-12-16)

| ID | Finding | Question | Owner's answer |
|---|---|---|---|
| A-08 | WT-1 FND-013, WT-2 FND-008, WT-3 D-2 | Work-package IDs | **`WP-05-001-CORE`** (WT-1), **`WP-05-002-STANDARDS`** (WT-2), **`WP-05-003-UI`** (WT-3). Records and review files move to `tasks/<WP_ID>/`. |
| A-11 | WT-3 D-4 | Required work products per stage or per standard | **Per standard, as built.** No contract change. |
| A-12 | WT-3 D-1 | Where do the UI unit tests run? | **In CI only**: the `ui` job on the pull request. No Node update on the owner's computer. |

Closed by earlier owner answers or by agreement (same file):

| Finding | Closed by |
|---|---|
| WT-3 FND-002, WT-3 D-5 (no local full suite) | The owner's answer of 2026-12-16 that the full suite in CI on the pull request is enough (`tasks/HANDOFF.md` 0-now C, being registered as ADR-091). CI must be green before each merge into `dev/PH-05`. |
| WT-3 D-3 (files outside the plan's list) | Accepted. They are needed and overlap with no other worktree. |

Related, not built on in this round: A-06 (entity id on `RequirementOut`) and A-02 (author derived by the system) are
contract amendments drafted in another task; not merged when this round was written (see `RESPONSE_r1.md`).

## Author's choices (PROPOSED unless the owner answered them)

| ID | Choice | Status |
|---|---|---|
| N-01 | `ui/src/route.ts` and `ui/src/App.tsx` edited for the two new pages | Accepted by the owner (D-3) |
| N-02 | "V-model" column in the designs table of `ui/src/pages/Variant.tsx` | Accepted by the owner (D-3) |
| N-03 | Trace "matrix" is a link table (one row per link), not a source × target grid | PROPOSED |
| N-04 | The review form blocks an accepting verdict with a Blocker / Major finding before posting (server stays the authority) | PROPOSED |
| N-05 | No `ui/e2e/ph05*` until WP-05-001-CORE (WT-1) merges | PROPOSED |
| N-06 | Compliance mode of the work package stated in `TASK_BRIEF.md` §1 (shows both modes; keeps the Mode B record rules) | PROPOSED — the owner gave no mode for this work package |
| N-07 | The review file keeps the reviewer's name `REV-WT-3-R1.md` after the move (content unchanged; the orchestrator reads any `REV-*-R*.md` in the folder) | PROPOSED |
| N-08 | Fix round 1 changes files of the plan's list only (`ui/src/components/ph05/*`, `ui/src/*.ph05.test.tsx`) and records under `tasks/WP-05-003-UI/` | — |
