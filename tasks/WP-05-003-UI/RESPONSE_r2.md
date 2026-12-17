# WP-05-003-UI — author's response, fix round 2 (contract amendment A1)

Author: Claude (Opus 5.5 session, started by the coordinating session; not a reviewer). Date: 2026-12-17.
Branch `task/WT-3-UI`, worktree `C:\PEEP\worktrees\wt-3`; start `e0865e0` (PR #83). Not pushed.
Sources: lead's instruction for fix round 2; `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md` (APPROVED);
`tasks/PH-05/OWNER-ANSWERS-R1.md` A-01 … A-24; `contracts/openapi/peep-api.v1.json`; `contracts/errors/error_codes.json`.
Built against the contract, not against WP-05-001-CORE's code (PR #90, not merged).

## 1. Commits

| Commit | What |
|---|---|
| `c89a5d9` | Merge of `origin/dev/PH-05` (`060b43f`: amendment A1, the standards routes, the dashboard fix). No conflict |
| `50898e4` | The UI to amendment A1 (items of §2) and the tests |
| `90c3072` | One more test case: a planted defect (P-08) had survived (§4) |
| this commit | Records: this file, `DECISIONS.md` (N-09 … N-15, Q-3, Q-4), `TASK_BRIEF.md` §4 (trace of the new requirements to the test cases) |

## 2. Item by item

| Item (source) | What was done (files under `ui/src/`) | Tests |
|---|---|---|
| A-02 derived review authors; the reviewer names no author (ADR-092 §2.2) | `api.ts`: `ReviewRoundIn` without `author_id`; `ReviewRound` with `author_ids`, `author_basis`. `components/ph05/ReviewPanel.tsx`: the author picker and the typed user-id field are gone; the form says PEEP takes the authors from its records and, in Mode B (and UNKNOWN), that it refuses with `REVIEW_INDEPENDENCE_VIOLATION` / `REVIEW_AUTHOR_UNKNOWN`; in Mode A, that a self-review never satisfies an independent-review gate. Each round lists the derived authors by name (UNKNOWN when none); "Not independent" says why. The sign-off form warns a Mode B approver who is among the derived authors | 5 DOM cases + 1 contract case (TASK_BRIEF §4) |
| A-18 rounds stored before 0029 | A `DECLARED` round reads "Author (declared by the reviewer)" with "never independent; does not count for the Mode B release gate; needs a new review round"; the Mode B sign-off form says an approval resting on a non-independent round does not count | 1 DOM case |
| A-06 `RequirementOut.id` as the entity id (ADR-092 §2.6) | `design/s2.tsx`: `Requirement.id`. `api.ts`: `RequirementRef`, `ph05.requirements`. `TraceMatrix.tsx` `names()`: link ends are named from the board, then from the requirements by `id` (case-insensitive), so an untagged requirement shows its key. `Assumptions.tsx`: the requirement picker posts `requirement_id` = `RequirementOut.id`, and the list shows the key by the same join | 2 DOM cases + 2 contract cases |
| Profile / ASIL pin per design, UNKNOWN, APPROVER set action (A-01, A-17, A-21, A-23; ADR-092 §2.1) | New `components/ph05/RevisionProfile.tsx` on the V-model page: the design's own profile and ASIL level from `VModelBoardOut` (the heading badge no longer falls back to the variant's); when they differ from the variant's current values, both are shown. UNKNOWN (`compliance_profile` null): "UNKNOWN … PEEP does not take it from the variant … RELEASE blocked (PROFILE_UNKNOWN) until a member holding APPROVER sets it". Set form (`PUT /revisions/{id}/compliance-profile`, `RevisionComplianceIn`): nothing pre-chosen; Mode B needs an ASIL level; rationale required; owner decision record required for Mode A when the variant is Mode B, has a stored decision record, or could not be read (N-10). Hidden for a caller known not to hold APPROVER (N-11). After setting: basis, time, decision record, rationale from `RevisionComplianceOut`. An UNKNOWN design gets the Mode B forms and no "Mode A" text on any page (N-09). `ModeSwitcher.tsx` says a variant change applies to designs created afterwards | 6 DOM cases + 2 contract cases |
| Release blockers from the gate (A-04; ADR-092 §2.4) | `api.ts`: `RELEASE_BLOCKER_CODES`, `parseBlocker` (a line without a contract code is shown as sent, with a note; no code is guessed). New `components/ph05/Gate.tsx`: each blocker with its code badge, PEEP's line, and plain words per code; PROFILE_UNKNOWN points to the set form. Trace gaps (`trace_gaps`) listed per gate in Mode B and UNKNOWN ("reported; they do not block") | 2 DOM cases + 3 contract cases |
| SEooC assumptions of use (A-05; ADR-092 §2.5) | New `components/ph05/Assumptions.tsx`, shown when the design's own ASIL level is SEooC: list (key, requirement, statement, who and when), record, edit, delete; writes only in DRAFT, with If-Match = the design's ETag (`design/writer.ts`, as every design edit); key checked against `^AOU-[A-Z0-9][A-Z0-9_.-]{0,62}$` before sending | 3 DOM cases |
| New error codes with the catalogue's user messages | The server fills the catalogue's `user_message`; `ErrorBox` shows it (`headline`) with the code. `shared.tsx` `EXPLAIN` adds plain words for `REVIEW_INDEPENDENCE_VIOLATION`, `REVIEW_AUTHOR_UNKNOWN`, `ROLE_CHANGE_REFUSED`, `SEOOC_ASSUMPTION_REFUSED`, `MODE_B_NEEDS_TWO_MEMBERS`, and the amended meanings of `COMPLIANCE_PROFILE_CHANGE_REFUSED` and `APPROVAL_POLICY_VIOLATION` (AUTHOR for Mode B content writes, A-24; APPROVER for a design's profile) | each code has a DOM case showing code, PEEP's message and the plain words; 2 contract cases keep `EXPLAIN` inside the catalogue |
| Role administration (A-03, A-19; ADR-092 §2.3) | `api.ts`: `Role` + `ADMINISTRATOR`, `ROLES`, `ph05.setRoles`. New page `pages/Members.tsx` at `#/members` ("Members and roles" in the main navigation; `route.ts`, `App.tsx`; N-12): every member with role check boxes; a caller holding APPROVER or ADMINISTRATOR may edit other members (complete role set, in the contract's order), never their own row; others see the roles read-only; the meaning of each role (ADMINISTRATOR: role administration only). `ROLE_CHANGE_REFUSED` shown with PEEP's message and the rule | 3 DOM cases + 2 contract cases |
| Mode B needs two people (A-19, A-22) | The variant's mode switcher shows `MODE_B_NEEDS_TWO_MEMBERS` with PEEP's message and "service and AI accounts do not count" | 1 DOM case |

Rules kept: UNKNOWN is never defaulted (profile, ASIL level, authors, roles not known, variant not read); nothing is
pre-chosen in any form; no standard value, clause or work-product name is written; every test value is FIXTURE.

Not in this round: A-25 … A-36 (announced, not on `dev/PH-05`). The announced rule "reviewer, approver and safety
manager must be person accounts" cannot be shown: `MembershipOut` has no account kind (owner question Q-4). A Mode B
content write by a user without AUTHOR (A-24) is refused by PEEP and shown as `APPROVAL_POLICY_VIOLATION` with the
AUTHOR rule in its plain words; the requirement editor of S2 was not changed.

## 3. Status of the round-1 findings

| Finding | Status after this round |
|---|---|
| FND-001 (UI tests never executed) | Open until CI's `ui` job runs on the pull request (A-12). The round-1 run (49796704339) ran vitest; its two failures were fixed in `e0865e0`. This round adds a DOM-free file whose 13 cases ran here (§4) |
| FND-002, FND-004, FND-006 | Closed by the owner (round 1) |
| FND-003 | As round 1: the orchestrator's worktree record (author, `wp_id`) is for the lead |
| FND-005, FND-007, FND-008, FND-009, FND-010 | Fixed in round 1. FND-008's author picker no longer exists (A-02 replaced it); its two cases were replaced by the A-02 cases |

## 4. Pre-hand-over checks

Author self-check (`tasks/README.md` items 1–5): scope = the lead's items only (§2); no invented data (FIXTURE only);
UNKNOWN never defaulted (§2, last paragraph); no register row and no migration (none needed for a UI change); new
choices recorded as N-09 … N-15 and owner questions Q-3, Q-4 in `DECISIONS.md`.

Commands run on this machine (Node `v20.11.0`; Python from `C:\PEEP\peep-platform\.venv`):

| Command | Real result |
|---|---|
| `npx eslint .` (in `ui/`) | exit 0, no findings |
| `npx tsc --noEmit` | exit 0 |
| `npm run build` | `✓ built in 3.80s` |
| `npx vitest run src/wt3.a1.contract.test.ts` | `Tests 13 passed (13)` (file sets `@vitest-environment node`) |
| `npx vitest run --environment node src/route.test.ts` | `Tests 2 passed (2)` |
| `python -m ruff check src tests migrations tools` | `All checks passed!` |
| `PYTHONPATH=src python -m peep.api.openapi --check` | `openapi: up to date` |
| `pytest -q tests/api/test_ph05_a1_contract.py tests/api/test_api_contract.py` | `316 passed, 1 warning in 128.02s` |
| jsdom vitest files (`wt3.ph05.test.tsx`, `s2.test.tsx`, …) | **not run here**: jsdom does not start on Node 20.11 (`ERR_REQUIRE_ESM`, round 1). CI `ui` job only (A-12). `wt3.ph05.test.tsx` now has 40 cases (was 20) |
| `pytest -q tests/contracts tests/golden` (records commit, DR-087) | `2 failed, 1085 passed, 1 skipped, 1 warning in 1694.34s`; the 2 are `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]`, the Windows-only failures the owner accepted (`tasks/HANDOFF.md`), as in round 1 |
| `python tools/dashboard/status.py <scratch dir>` | exit 0; wrote `blockers.json`, `decisions.json`, `gates.json`, `graph.json`, `phases.json`, `reviews.json`, `tasks.json` |
| Full `pytest -q` | not run here (no Python change; CI on the pull request is the full run, ADR-091) |

Probes (`tasks/README.md`): the A1 server routes answer 501 on `dev/PH-05` until WP-05-001-CORE merges, so no probe
could go through a running server. P1 (missing / UNKNOWN input) and P6 (refusals, If-Match) are covered by the cases
of TASK_BRIEF §4 against the contract's bodies: profile null, ASIL null, author list empty, `DECLARED` basis, variant
not read, member list not read, blocker line without a code; refusals 403 / 409 of every new code; If-Match on
assumption writes. The DOM cases among them run in CI only. e2e (`ui/e2e/ph05*`) still waits for WP-05-001-CORE (N-05).

### Planted defects

Each plant alone in a fresh copy (`git archive HEAD ui contracts` into the session scratchpad, `node_modules` linked),
then `vitest run src/wt3.a1.contract.test.ts`. P-01 … P-15 at `90c3072`; P-08 first at `50898e4`.

| Plant | File | Single-line change | Result | First failing case |
|---|---|---|---|---|
| P-01 | `api.ts` | drop `CHANGE_TRACKING_MISSING` from `RELEASE_BLOCKER_CODES` | KILLED (2 failed) | release blocker codes equal the pattern of VModelBoardOut.release_blockers |
| P-02 | `api.ts` | drop `ADMINISTRATOR` from `ROLES` | KILLED | roles equal MembershipRolesIn and MembershipOut |
| P-03 | `api.ts` | `parseBlocker` accepts several lines (`[\s\S]+`) | KILLED | parseBlocker keeps the code of a contract line and never guesses one |
| P-04 | `api.ts` | `parseBlocker` takes any upper-case word as a code | KILLED | parseBlocker … never guesses one |
| P-05 | `shared.tsx` | `rulesOf`: a missing profile becomes Mode A | KILLED | rulesOf: a missing profile is UNKNOWN, never Mode A |
| P-06 | `RevisionProfile.tsx` | `wasModeB` ignores the stored decision record (A-23) | KILLED | wasModeB: Mode B now, or Mode A with a decision record … |
| P-07 | `RevisionProfile.tsx` | `wasModeB` reads a variant without a profile as "never Mode B" | KILLED | wasModeB … |
| P-08 | `TraceMatrix.tsx` | requirement ids not lower-cased in `names()` | at `50898e4`: **SURVIVED**; case added in `90c3072`; re-planted: KILLED | names joins requirements by RequirementOut.id, whatever the case; a board label wins |
| P-09 | `TraceMatrix.tsx` | a requirement key overrides the board's label | KILLED | names joins requirements … a board label wins |
| P-10 | `shared.tsx` | `EXPLAIN` key `MODE_B_NEEDS_TWO_MEMBERX` | KILLED (2 failed) | every explained code is a catalogue code |
| P-11 | `shared.tsx` | `EXPLAIN` key `ROLE_CHANGE_REFUSE` | KILLED (2 failed) | every explained code is a catalogue code |
| P-12 | `Gate.tsx` | `BLOCKER_TEXT` key misspelt | KILLED | every blocker code and every trace-gap kind has plain words |
| P-13 | `Gate.tsx` | `GAP_TEXT` loses `EVIDENCE` | KILLED | every blocker code and every trace-gap kind has plain words |
| P-14 | `route.ts` | `#/members` not parsed | KILLED | the members page has its own address |
| P-15 | `shared.tsx` | `COMPLIANCE_PROFILE_CHANGE_REFUSED` loses the A1 revision rule | KILLED | explains the five A1 codes and the amended COMPLIANCE_PROFILE_CHANGE_REFUSED |

15 planted, 15 killed (one after a new case). The DOM cases cannot be planted here (jsdom). Plants for the reviewer
(draft pull request on a scratch branch, `ui` job), each with the case expected to fail:

| Plant | Change | Case expected to fail |
|---|---|---|
| D-1 | `ReviewPanel.tsx` `on()`: add `author_id: me` to the body | "A-02: posts ReviewRoundIn without an author …" |
| D-2 | `ReviewPanel.tsx` `Round`: `r.author_ids.slice(0, 1)` | "a round shows the authors PEEP derived, by name" |
| D-3 | `ReviewPanel.tsx` `SignOffForm`: `const strict = rules === "B";` | "UNKNOWN profile: the page never says Mode A and does not offer self-approval" |
| D-4 | `RevisionProfile.tsx` `SetForm`: `const needsRef = false;` | "A-23: Mode A on a design whose variant has been Mode B needs an owner decision record" |
| D-5 | `RevisionProfile.tsx`: `useState<ComplianceProfile \| null>("GENERAL_PE")` | "A-17: an UNKNOWN profile is said, never defaulted …" |
| D-6 | `Assumptions.tsx`: `addAssumption(rev.revision_id, body, "")` | "SEooC: lists the assumptions of use … with If-Match" |
| D-7 | `Members.tsx` `MemberRow`: `const editable = canAdmin;` | "an APPROVER changes another member's roles …; never their own" |
| D-8 | `VModel.tsx`: the trace-gaps guard `{rules !== "A" && (` → `{true && (` | "reports trace gaps per gate in Mode B, and none in Mode A" |

## 5. Open points (for the lead and the owner; not decided here)

1. FND-001: CI's `ui` job on PR #83 must run green after the push (the lead pushes; this session did not).
2. Q-3 (owner): no read route for a design's compliance record (basis, who set it, rationale, decision record).
3. Q-4 (owner): person accounts (announced A-25 … A-36) need an account kind on `MembershipOut` before the UI can
   show it.
4. N-09 … N-15 are PROPOSED.
5. When WP-05-001-CORE (PR #90) merges: e2e for the PH-05 pages (N-05), and a check that its routes return the bodies
   these pages were built to (contract tests on both sides already compare with `contracts/`).
6. Commit attribution: the lead's instruction named "Claude Sonnet 5.5"; the commits carry "Claude Opus 5.5", the model
   that wrote them.
