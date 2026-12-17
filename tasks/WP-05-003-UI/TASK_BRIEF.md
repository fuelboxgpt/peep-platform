# Task brief — WP-05-003-UI — PH-05 UI: dual-mode switcher, V-model board, trace links, I3 review and sign-off

| Field | Value |
|---|---|
| Work package | `WP-05-003-UI` (OWNER-ANSWERS-R1 A-08, 2026-12-16). Legacy name in the stage plan and branch: WT-3, `task/WT-3-UI` (kept, ADR-089: legacy IDs are never renamed) |
| Phase | PH-05 (S5); integration branch `dev/PH-05` |
| Branch / worktree | `task/WT-3-UI`, `C:\PEEP\worktrees\wt-3` |
| Model tier | fable (stage plan §2, owner assignment) |
| Scope source | `tasks/PH-05/STAGE_PLAN.md` §2, WT-3 column; ADR-089 §2a, §4, §8; ADR-090 (contract lock); locked bodies in `src/peep/api/models_ph05.py` |
| Written by | the author, fix round 1, 2026-12-16 — written after the build because FND-003 of `REV-WT-3-R1` asked for it. It restates the stage plan; it adds no requirement |
| Brief status | Owner decisions answered: stage plan (2026-12-16), OWNER-ANSWERS-R1 A-08, A-11, A-12 (2026-12-16); review questions D-6, D-7 of `REV-WP-05-003-UI-R2` (chat 2026-12-17, `DECISIONS.md`) |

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

Corrected in fix round 3 (FND-012 of `REV-WP-05-003-UI-R2`): round 2 replaced the author picker by derived authors
(A-02, A-24), so the rows on migration 0028's AUTHOR rule and on the picker are gone, and every title below is a case
that exists. The rows of §4 trace the amendment A1 requirements.

| Requirement (source) | Test cases (`ui/src/wt3.ph05.test.tsx`) |
|---|---|
| Stage plan §2 WT-3 done-when: "Mode selector shows and sets profile + ASIL (built endpoint)" | "shows Mode A and sets Mode B only with a chosen ASIL level"; "leaving Mode B asks for a decision record and sends it with a null ASIL level"; "shows a refused mode change with its meaning (COMPLIANCE_PROFILE_CHANGE_REFUSED; FND-009)" |
| CLAUDE.md "UNKNOWN is never defaulted" (mode and ASIL) | "a variant without a stated profile reads UNKNOWN, not Mode A"; "a Mode B variant without an ASIL level reads ASIL UNKNOWN, never an ASIL value (FND-011, R-13)"; "a Mode B design without an ASIL level reads ASIL UNKNOWN, never an ASIL value (FND-011, R-13)"; "renders seven stages, suspect badges, release blockers, and confirms a suspect link" (ASIL not set, Mode B); "an UNKNOWN board says 'ASIL not set' for a work product without an ASIL (FND-011, R-14)"; for the design's profile see §4 (A-17) |
| Stage plan §2: "board renders seven stages from `VModelBoardOut` with suspect badges"; ADR-089 §2a stage pairing | "lays the seven stages out as a V from the board's own pairing"; "renders seven stages, suspect badges, release blockers, and confirms a suspect link"; "says so when the board's stages break the contract, and still shows them (FND-009)" |
| ADR-089 §2a stage names | "names V-SYS 'System validation' as ADR-089 §2a does (FND-005)" |
| ADR-090 trace confirmation (`TraceConfirmationIn`, `TRACE_LINK_NOT_SUSPECT`) | "renders seven stages, suspect badges, release blockers, and confirms a suspect link"; "keeps a refused confirmation visible after the list is read again (FND-007)"; "a suspect link without the change that made it suspect cannot be confirmed (FND-009)" |
| Stage plan §2: "review and sign-off forms post `ReviewRoundIn` / `ApprovalIn` and show 403 `APPROVAL_POLICY_VIOLATION` messages" | "A-02: posts ReviewRoundIn without an author and shows REVIEW_INDEPENDENCE_VIOLATION with its meaning"; "the next review round follows the highest recorded round, whatever order PEEP lists them in (FND-011, R-05)"; "posts ApprovalIn on the latest round; Mode B does not offer self-approval" (403 `APPROVAL_POLICY_VIOLATION` shown with its meaning); "an accepting verdict with a Major finding cannot be sent" |
| ADR-089 §4 Mode A, OD-TEN-4 / RK-17 | "Mode A: the review form says a self-review never satisfies an independent-review gate (RK-17)"; "Mode A: self-approval is offered and posted (FND-009)"; "Mode A: the board says suspect links and reviews are information only (FND-009)" |
| Routes `#/revisions/{id}/vmodel`, `…/reviews[/{id}]` | "parses the board and review addresses" |
| PH-05 routes answer 501 until built (ADR-090) | "says 'not built yet' while the server answers 501" |
| Stage plan §2: "e2e once WT-1 merges" | none yet — `ui/e2e/ph05*` follows WP-05-001-CORE's merge (N-05) |

## 4. Fix round 2: scope added by contract amendment A1 (ADR-092, APPROVED) and the lead's instruction

Lead's instruction for fix round 2 (2026-12-17): apply OWNER-ANSWERS-R1 A-02 (derived review authors; the reviewer
declares no author) and A-06 (`RequirementOut.id` used as the entity id), and the A1 contract changes that concern the
UI: the design's compliance profile / ASIL pin with UNKNOWN and the APPROVER's set action, SEooC assumptions of use,
release blockers from the gate, the new error codes with their catalogue messages, role administration. Built against
`contracts/openapi/peep-api.v1.json` and `contracts/errors/error_codes.json`, not against WP-05-001-CORE's code.

| Requirement (source) | Test cases (`ui/src/wt3.ph05.test.tsx` unless named) |
|---|---|
| A-02, ADR-092 §2.2: no author in `ReviewRoundIn`; derived `author_ids` / `author_basis` shown | "A-02: posts ReviewRoundIn without an author and shows REVIEW_INDEPENDENCE_VIOLATION with its meaning"; "shows REVIEW_AUTHOR_UNKNOWN with its meaning (A-02)"; "a round shows the authors PEEP derived, by name"; "a round without a recorded author reads UNKNOWN"; "Mode B: an approver among the derived authors is warned before posting"; `wt3.a1.contract.test.ts` "ReviewRoundIn names no author …" |
| A-18: a DECLARED round is never independent; ADR-092 §2.2: a round that is not independent does not count in Mode B | "A-18: a round with a declared author is never independent and Mode B sign-off says it does not count"; "Mode B: a latest round PEEP derived as not independent is said not to count (FND-011, R-04)" |
| A-06, ADR-092 §2.6: `RequirementOut.id` | "names a link end that is an untagged requirement by its key, through RequirementOut.id (A-06)"; "SEooC: lists the assumptions of use by requirement key …"; `wt3.a1.contract.test.ts` "names joins requirements by RequirementOut.id …", "RequirementOut carries its entity id …" |
| A-01, A-17, A-23, ADR-092 §2.1: the design's own profile; UNKNOWN never defaulted; APPROVER sets it | "shows the design's own profile, not the variant's …"; "A-17: an UNKNOWN profile is said, never defaulted, and an APPROVER sets profile, ASIL and rationale"; "A-23: Mode A on a design whose variant has been Mode B needs an owner decision record"; "a malformed owner decision record keeps 'Set profile' disabled (FND-011, R-07)"; "A-23: Mode A on a design of a variant that was never Mode B needs no decision record"; "an UNKNOWN profile cannot be set from the page by a member without APPROVER"; "UNKNOWN profile: the page never says Mode A and does not offer self-approval"; `wt3.a1.contract.test.ts` "rulesOf …", "wasModeB …", "ASIL levels equal RevisionComplianceIn …" |
| A-04, ADR-092 §2.4: release blockers by code, trace gaps reported | "lists release blockers by code with their meaning, and a line without a contract code as sent"; "reports trace gaps per gate in Mode B, and none in Mode A"; `wt3.a1.contract.test.ts` "release blocker codes equal the pattern …", "parseBlocker …", "every blocker code and every trace-gap kind has plain words" |
| A-05, ADR-092 §2.5: SEooC assumptions of use | "SEooC: lists the assumptions of use by requirement key and records one with If-Match (A-05, A-06)"; "SEooC: a refused assumption shows SEOOC_ASSUMPTION_REFUSED with its meaning"; "no assumptions of use on a design that is not SEooC"; "SEooC: a design that is not in draft offers no assumption write (FND-011, R-09)"; "SEooC: editing and deleting an assumption of use send If-Match (FND-011, R-16)" |
| A-03, A-19, ADR-092 §2.3: role administration | "an APPROVER changes another member's roles with the complete set; never their own"; "an ADMINISTRATOR may change roles too, and ROLE_CHANGE_REFUSED is shown with its meaning"; "a member without APPROVER or ADMINISTRATOR sees the roles read-only"; "parses the members address"; `wt3.a1.contract.test.ts` "roles equal MembershipRolesIn …", "the members page has its own address" |
| A-19, A-22: Mode B needs two people | "shows MODE_B_NEEDS_TWO_MEMBERS with PEEP's message and its meaning (A-19, A-22)" |
| Error catalogue: the five A1 codes | `wt3.a1.contract.test.ts` "every explained code is a catalogue code", "explains the five A1 codes and the amended COMPLIANCE_PROFILE_CHANGE_REFUSED"; the refusal cases above |
