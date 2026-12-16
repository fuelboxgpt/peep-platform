# Task brief — WP-05-003-UI — PH-05 UI: dual-mode switcher, V-model board, trace links, I3 review and sign-off

| Field | Value |
|---|---|
| Work package | `WP-05-003-UI` (OWNER-ANSWERS-R1 A-08, 2026-12-16). Legacy name in the stage plan and branch: WT-3, `task/WT-3-UI` (kept, ADR-089: legacy IDs are never renamed) |
| Phase | PH-05 (S5); integration branch `dev/PH-05` |
| Branch / worktree | `task/WT-3-UI`, `C:\PEEP\worktrees\wt-3` |
| Model tier | fable (stage plan §2, owner assignment) |
| Scope source | `tasks/PH-05/STAGE_PLAN.md` §2, WT-3 column; ADR-089 §2a, §4, §8; ADR-090 (contract lock); locked bodies in `src/peep/api/models_ph05.py` |
| Written by | the author, fix round 1, 2026-12-16 — written after the build because FND-003 of `REV-WT-3-R1` asked for it. It restates the stage plan; it adds no requirement |
| Brief status | Owner decisions answered: stage plan (2026-12-16), OWNER-ANSWERS-R1 A-08, A-11, A-12 (2026-12-16) |

## 1. Compliance mode

**Stated by the author, not an owner decision** (no owner answer names the mode of this work package; the owner may
correct it):

- The UI is shared platform code. It changes no product variant's data and no golden vector. It shows the mode PEEP
  reports for each variant or design: Mode A `GENERAL_PE` (UPS and every existing variant) and Mode B
  `AUTOMOTIVE_ISO26262_ASPICE` (Modular BMS, Smart Fast Charger), and UNKNOWN where PEEP gives none.
- Because it builds the Mode B screens, the work package keeps the **Mode B record rules** for itself: a trace from each
  requirement to the test cases that verify it (§3), and every Mode B rule of skill `peep-vmodel-author` §5 that applies
  to a UI. The independence rules are enforced by the server and migration 0028, not by the UI; the UI warns early and
  shows every refusal as PEEP gives it.
- Mode A behaviour (ADR-089 §4, RK-17): self-approval is offered; a self-review is recorded with the note that it never
  satisfies an independent-review gate; suspect links and reviews are information only.

## 2. Scope (from the stage plan; nothing added)

Mode selector that shows and sets profile + ASIL through the built `PUT /variants/{id}/compliance-profile`; V-model
board of the seven stages from `VModelBoardOut` with suspect badges; trace-link list with confirm and clear; review and
sign-off forms that post `ReviewRoundIn` / `ApprovalIn` and show the 403 `APPROVAL_POLICY_VIOLATION` messages; vitest
against mocked locked bodies; e2e once WP-05-001-CORE (WT-1) merges. Required work products stay listed per standard,
as built (OWNER-ANSWERS-R1 A-11). Writes only `ui/` and the records under `tasks/WP-05-003-UI/`; the router, app shell
and designs-table edits outside the plan's list are accepted (D-3, OWNER-ANSWERS-R1).

## 3. Trace: requirement → test cases

No `REQ-*` row exists for PH-05 UI work in the registers, and none was assigned to this work package. No `REQ-*` or
`TC-*` ID is invented here (CLAUDE.md, FND-003). The requirements are therefore cited **by their source location**;
the test cases are the vitest cases of `ui/src/wt3.ph05.test.tsx`, cited by their exact title. They run in CI only,
job `ui` on the pull request (OWNER-ANSWERS-R1 A-12).

| Requirement (source) | Test cases (`ui/src/wt3.ph05.test.tsx`) |
|---|---|
| Stage plan §2 WT-3 done-when: "Mode selector shows and sets profile + ASIL (built endpoint)" | "shows Mode A and sets Mode B only with a chosen ASIL level"; "leaving Mode B asks for a decision record and sends it with a null ASIL level"; "shows a refused mode change with its meaning (COMPLIANCE_PROFILE_CHANGE_REFUSED; FND-009)" |
| CLAUDE.md "UNKNOWN is never defaulted" (mode and ASIL) | "a variant without a stated profile reads UNKNOWN, not Mode A"; "renders seven stages, suspect badges, release blockers, and confirms a suspect link" (ASIL not set) |
| Stage plan §2: "board renders seven stages from `VModelBoardOut` with suspect badges"; ADR-089 §2a stage pairing | "lays the seven stages out as a V from the board's own pairing"; "renders seven stages, suspect badges, release blockers, and confirms a suspect link"; "says so when the board's stages break the contract, and still shows them (FND-009)" |
| ADR-089 §2a stage names | "names V-SYS 'System validation' as ADR-089 §2a does (FND-005)" |
| ADR-090 trace confirmation (`TraceConfirmationIn`, `TRACE_LINK_NOT_SUSPECT`) | "renders seven stages, suspect badges, release blockers, and confirms a suspect link"; "keeps a refused confirmation visible after the list is read again (FND-007)"; "a suspect link without the change that made it suspect cannot be confirmed (FND-009)" |
| Stage plan §2: "review and sign-off forms post `ReviewRoundIn` / `ApprovalIn` and show 403 `APPROVAL_POLICY_VIOLATION` messages" | "posts ReviewRoundIn and shows the 403 refusal with its meaning"; "posts ApprovalIn on the latest round; Mode B does not offer self-approval"; "an accepting verdict with a Major finding cannot be sent" |
| Migration 0028 `wp2.tr_review_check`: the AUTHOR role is required in Mode B only | "Mode B: the author picker offers only members who hold AUTHOR (FND-008)"; "Mode A: the author picker offers every member, also one without AUTHOR (FND-008)" |
| ADR-089 §4 Mode A, OD-TEN-4 / RK-17 | "Mode A: a self-review is allowed with the note that it never satisfies an independent-review gate (FND-009, RK-17)"; "Mode A: self-approval is offered and posted (FND-009)"; "Mode A: the board says suspect links and reviews are information only (FND-009)" |
| Routes `#/revisions/{id}/vmodel`, `…/reviews[/{id}]` | "parses the board and review addresses" |
| PH-05 routes answer 501 until built (ADR-090) | "says 'not built yet' while the server answers 501" |
| Stage plan §2: "e2e once WT-1 merges" | none yet — `ui/e2e/ph05*` follows WP-05-001-CORE's merge (N-05) |
