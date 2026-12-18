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
| N-03 | Trace "matrix" is a link table (one row per link), not a source × target grid | **APPROVED** (owner, 2026-12-17, as built; OWNER-ANSWERS-R1 A-57) — was PROPOSED |
| N-04 | The review form blocks an accepting verdict with a Blocker / Major finding before posting (server stays the authority) | **APPROVED** (owner, 2026-12-17, as built; OWNER-ANSWERS-R1 A-57) — was PROPOSED |
| N-05 | No `ui/e2e/ph05*` until WP-05-001-CORE (WT-1) merges | **CLOSED** — overtaken by A-52 (`ui/e2e/ph05.spec.ts` built in PH-05-STAGE-R1-FIX1); closing approved with PH-05-STAGE-R1-FIX1 N-08 (owner, 2026-12-18, OWNER-ANSWERS-R1 A-61) — was PROPOSED |
| N-06 | Compliance mode of the work package stated in `TASK_BRIEF.md` §1 (shows both modes; keeps the Mode B record rules) | **APPROVED** (owner, 2026-12-17, as built; OWNER-ANSWERS-R1 A-57) — was PROPOSED, the owner gave no mode for this work package |
| N-07 | The review file keeps the reviewer's name `REV-WT-3-R1.md` after the move (content unchanged; the orchestrator reads any `REV-*-R*.md` in the folder) | **APPROVED** (owner, 2026-12-17, as built; OWNER-ANSWERS-R1 A-57) — was PROPOSED |
| N-08 | Fix round 1 changes files of the plan's list only (`ui/src/components/ph05/*`, `ui/src/*.ph05.test.tsx`) and records under `tasks/WP-05-003-UI/` | — |

## Fix round 2 (amendment A1, ADR-092) — author's choices (N-10 … N-15 approved as built by the owner 2026-12-17, A-44)

Owner answers this round builds on (word for word in `tasks/PH-05/OWNER-ANSWERS-R1.md`): A-02, A-06 (named by the
lead's instruction), and the A1 answers the UI shows: A-03, A-04, A-05, A-17, A-18, A-19, A-22, A-23, A-24.

| ID | Choice (plain words) | Options (chosen first) | Impact | Status |
|---|---|---|---|---|
| N-09 | A design whose compliance profile is UNKNOWN gets the Mode B forms: self-approval is not offered, the Mode B warnings show, and no page says "Mode A" | (a) Mode B forms; PEEP decides (ADR-092 §2.1: UNKNOWN never relaxes a Mode B rule). (b) Copy ADR-092's proposed rule "variant is or has been Mode B" into the review page. (c) Offer everything and let PEEP refuse | (a): an old design of a variant that was never Mode B cannot be self-approved from the page until an APPROVER sets its profile. (b) duplicates a server rule that is still a proposal | **Owner-confirmed** (chat 2026-12-17, review question D-6 of `REV-WP-05-003-UI-R2`: "keep as built"); see below |
| N-10 | The set-profile form asks for an owner decision record when Mode A is chosen and the variant is Mode B, has a stored decision record, or could not be read | (a) as said (A-23; ADR-092 §2.1 defines "has been Mode B" by the stored decision record). (b) Ask only when the variant is Mode B now. (c) Never ask; PEEP refuses | (a) can ask for a record PEEP would not need when the variant could not be read | **APPROVED (owner, 2026-12-17, as built; OWNER-ANSWERS-R1 A-44)** |
| N-11 | The set-profile form is hidden when the member list and the session show that the caller does not hold APPROVER; shown with a note when either cannot be read | (a) as said. (b) Always show it. (c) Hide it whenever the roles are not known | (a): a LOCAL_SINGLE_USER install (no membership row) sees "You do not hold APPROVER" | **APPROVED (owner, 2026-12-17, as built; OWNER-ANSWERS-R1 A-44)** |
| N-12 | Role administration is a new page `#/members` ("Members and roles" in the main navigation): `ui/src/pages/Members.tsx`, `route.ts`, `App.tsx` | (a) separate page. (b) A card on the variant page | Touches `route.ts` and `App.tsx` again (D-3 accepted them for the first two pages) | **APPROVED (owner, 2026-12-17, as built; OWNER-ANSWERS-R1 A-44)** |
| N-13 | The design's stored profile basis, `set_by`, rationale and decision record are shown only right after setting: the contract has `PUT /revisions/{id}/compliance-profile` but no read route for `RevisionComplianceOut`, and `VModelBoardOut` carries only profile and ASIL level | (a) show what the contract gives; ask (Q-3). (b) Invent a read | A later visitor cannot see who set an UNKNOWN design's profile, or why | **APPROVED (owner, 2026-12-17, as built; OWNER-ANSWERS-R1 A-44)** — was PROPOSED; owner question Q-3 answered 2026-12-17 (A-46: the read route is wanted, next-phase package OI-213) |
| N-14 | Trace gaps are listed in Mode B and UNKNOWN only (the contract: empty in Mode A); the assumptions-of-use section appears only when the design's own ASIL level is SEooC; their writes only in DRAFT, with If-Match = the design's ETag like every design edit | — | — | **APPROVED (owner, 2026-12-17, as built; OWNER-ANSWERS-R1 A-44)** |
| N-15 | A DOM-free test file `ui/src/wt3.a1.contract.test.ts` (`@vitest-environment node`) compares the UI's value sets, blocker codes and refusal texts with `contracts/` and tests the pure helpers. It runs on Node 20 too, so its planted defects were run here | — | Reads `../contracts/` from `ui/` (CI checks out the whole repository) | **APPROVED (owner, 2026-12-17, as built; OWNER-ANSWERS-R1 A-44)** |

## Owner questions from fix round 2 (not decided by the author)

| ID | Question | Options (recommended first) | Impact |
|---|---|---|---|
| Q-3 | Should PEEP offer a read of a design's compliance record (basis, who set it, when, rationale, decision record)? | (a) Contract amendment: `GET /revisions/{id}/compliance-profile` → `RevisionComplianceOut`. (b) Add the fields to `VModelBoardOut`. (c) No: shown only right after setting (as built) | Without (a) or (b) the APPROVER's rationale and decision record are stored but not visible in the UI later |
| Q-4 | A-25 … A-36 (announced: reviewers, approvers and safety managers must be person accounts) — should the members page show which members are people and refuse those roles for non-people? | (a) Yes, after a contract amendment adds the account kind to `MembershipOut`. (b) No: PEEP refuses, the page shows the refusal | `MembershipOut` has no account kind today; the page cannot tell people from service or AI accounts |

**Answered by the owner, 2026-12-17** (`tasks/PH-05/OWNER-ANSWERS-R1.md` A-46): both wanted, option (a) each — the read
route for `RevisionComplianceOut` (Q-3) and `account_kind` on `MembershipOut` (Q-4) — built in the next-phase work
package for the change producers (register `OI-213`), the contract change reviewed first. Not built in PH-05.

## Owner answers from review round 2 (chat 2026-12-17, given through the lead)

Not copied into `tasks/PH-05/OWNER-ANSWERS-R1.md` by this work package: another session edits that file. Listed in
`RESPONSE_r3.md` §5 for the coordinator to copy.

| ID | Finding | Question (review `REV-WP-05-003-UI-R2` §12) | Owner's answer (as passed on by the lead) | What it settles here |
|---|---|---|---|---|
| D-6 | FND-013 | Should old designs (profile UNKNOWN after migration 0029) of a variant that was never Mode B be usable in Mode A from the page? | **Keep as built (N-09):** an UNKNOWN design gets the Mode B forms until an APPROVER sets its profile. | N-09 owner-confirmed. The page stays as built: no self-approval while the profile is UNKNOWN, the set-profile form for an APPROVER (N-11 unchanged, still PROPOSED as written). Accepted impact, stated by the review: on a single-user install without a membership row the page offers neither self-approval nor the set form for such a design; what that install may do is for the e2e round after WP-05-001-CORE merges |
| D-7 | FND-011 | Is a gap in the tests, on screens that are right, a reason to hold the merge? | **Add the missing cases now** (option a). | Fix round 3 adds the seven cases and re-plants the seven defects (`RESPONSE_r3.md` §2) |
