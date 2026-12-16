# REV-WP-05-003-UI-R2 — independent (I3) review, round 2, of the PH-05 UI work package WP-05-003-UI

| Field | Value |
|---|---|
| Work package | `WP-05-003-UI` (OWNER-ANSWERS-R1 A-08; legacy name WT-3) |
| Pull request / commits reviewed | PR #83, branch `task/WT-3-UI` at `a7fafc9`, base `dev/PH-05` at `060b43f`. Change set `git diff origin/dev/PH-05...a7fafc9`: 27 files, +2744 / −7. This round's commits: `c89a5d9` (merge of `dev/PH-05`), `50898e4` (A1 build), `90c3072` (one test case), `a7fafc9` (records) |
| Mode | Mode B record rules, as the brief states for the work package (`TASK_BRIEF.md` §1, author's statement N-06); the change builds the Mode A and the Mode B screens |
| Reviewer | Claude, model `claude-fable-5-2`; fresh session, no part in the authoring, the fixing or the planning |
| Author | Claude, "Opus 5.5" by `RESPONSE_r2.md` and the commit trailers; same tier as the reviewer (OWNER-ANSWERS-R1 A-15). Git identity `Fuelbox GPT` (the machine's) |
| Date | 2026-12-17 |
| Review type | AI review. It never approves (DR-061). PASS would only mean "ready for the owner's Human Gate" |
| Review worktree | `C:\PEEP\worktrees\rev-wp003-r2`, branch `rev/WP-05-003-UI-R2` (this file only). Scratch branch for the CI runs: `rev/WP-05-003-UI-R2-plants` (draft PR #93, closed unmerged) |

Independence check: (1) this session did not author, plan or fix the work package; (2) reviewer tier is not below the
author's; (3) nothing in the change set names the author as reviewer. The check passes.

The author's `RESPONSE_r2.md` and `DECISIONS.md` were opened only after my own reading of the change set against
ADR-092, the OpenAPI file and the error catalogue was done and its two concerns were noted (they are FND-013).

## 1. Inputs read

| File | Reason |
|---|---|
| `git diff origin/dev/PH-05...a7fafc9`; all 21 changed files under `ui/src/` in full | The change set |
| `tasks/WP-05-003-UI/TASK_BRIEF.md`, `REV-WT-3-R1.md`, `tasks/templates/REVIEW_TEMPLATE.md`, `CLAUDE.md` | Brief, the round-1 findings to re-check, the report form |
| `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md`, `tasks/PH-05/OWNER-ANSWERS-R1.md` | The authority named for this round |
| `contracts/openapi/peep-api.v1.json` (the 20 schemas and the paths the UI uses, read by script), `contracts/errors/error_codes.json` (the 10 codes the UI explains) | The contract the UI is judged against while the routes answer 501 |
| `src/peep/api/routes/compliance.py` (route list and 501 placeholders) | Paths, methods and If-Match of the routes the UI calls |
| `ui/src/api.ts` (helpers `send`, `getAll`, `ApiError`, `headline`), `ui/src/common.tsx` (`ErrorBox`), `ui/src/design/writer.ts` (`useWriter`) | Callees of the new code |
| `.github/workflows/ci.yml` (job `ui`) | What CI runs for the UI |
| `tasks/WP-05-003-UI/RESPONSE_r1.md`, `RESPONSE_r2.md`, `DECISIONS.md` | Read after my own reading, to check the claims and to take the author's plants D-1 … D-8 |

Not read: WP-05-001-CORE's code (PR #90, not merged), other tasks' reviews.

## 2. Runs

Local machine: Windows 11, Node `v20.11.0`, own `npm ci` in the review worktree (exit 0). CI: GitHub Actions, Node 22.

| # | Command | Real output | Result |
|---|---|---|---|
| 1 | `npx eslint .` (in `ui/`) | no output, `eslint exit=0` | pass |
| 2 | `npx tsc --noEmit` | no output, `tsc exit=0` | pass |
| 3 | `npm run build` | `✓ built in 8.14s`, `build exit=0` | pass |
| 4 | `npx vitest run src/wt3.a1.contract.test.ts` | `✓ src/wt3.a1.contract.test.ts (13 tests)`, `Tests 13 passed (13)` | pass |
| 5 | `npx vitest run --environment node src/route.test.ts` | `Tests 2 passed (2)` | pass |
| 6 | `python -m ruff check src tests migrations tools` | `All checks passed!`, exit 0 | pass |
| 7 | `PYTHONPATH=src python -m peep.api.openapi --check` | `openapi: up to date`, exit 0 | pass |
| 8 | CI on PR #83 at `a7fafc9`, run 49924192635 (`gh pr checks 83`) | `scope pass`, `ui pass 36s`, `stack pass 2m11s`, `test (1) pass 10m56s`, `test (2) pass 16m7s`, `test (3) pass 9m36s` | **all green** |
| 9 | The `ui` job log of run 8 | `✓ src/wt3.a1.contract.test.ts (13 tests)`, `✓ src/wt3.ph05.test.tsx (40 tests)`, `Test Files 8 passed (8)`, `Tests 184 passed (184)`, `✓ built in 1.18s` | The 40 screen cases ran on Node 22 and pass |
| 10 | Control job of my scratch PR #93 (run 49925196019, nothing planted) | `Test Files 8 passed (8)`, `Tests 184 passed (184)` | Same result on a second run |
| 11 | Contract by script: every field, type, enum, pattern and `required` list of the 20 schemas against `ui/src/api.ts` and the forms | No mismatch. `ReviewRoundIn` has no `author_id` and `additionalProperties: false`; `RevisionComplianceIn` requires `compliance_profile`, `rationale`; the four assumption routes take `If-Match`; `MembershipRolesIn.roles` has the five roles, `maxItems 5` | pass |
| 12 | Leftover test processes (R1 FND-010): `Get-CimInstance Win32_Process` for `node.exe` with `vitest` in the command line | none | pass |
| 13 | `pytest -q tests/contracts tests/golden` and `python tools/dashboard/status.py <tmp>` for this records commit (this file present) | `2 failed, 1085 passed, 1 skipped, 1 warning in 1894.19s (0:31:34)`; failed: `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]`. `status.py exit=0`, seven JSON files written | The two Windows-only failures the owner accepted (as in round 1 and in the author's run); outside the change set |

Not run: the jsdom cases locally (Node 20.11; CI only, OWNER-ANSWERS-R1 A-12); the full `pytest -q` locally (CI run 8 is
the full run, ADR-091); any call through a running server (the A1 routes answer 501 on `dev/PH-05`); e2e. Migration chain
and register duplicates do not apply: the change set has no migration and no register row.

## 3. Planted defects

Method. A scratch branch off `a7fafc9` with a workflow `rev-plants` and a script that applies **one** plant per job on a
clean checkout (exact text replacement that must match exactly once, so an unapplied plant fails the job), then runs
`npm run typecheck` and `npm test` on Node 22. Draft PR #93 into `dev/PH-05`, run 49925196019, 25 jobs; closed unmerged.
This is one push with one job per plant instead of the one push per plant the author suggested; each plant is still alone.

### 3.1 The author's plants D-1 … D-8 (RESPONSE_r2 §4)

| Plant | Change | Result | Failing case (real output) |
|---|---|---|---|
| D-1 | `ReviewPanel.tsx`: the review body also carries `author_id` | KILLED, `2 failed \| 182 passed` | "A-02: posts ReviewRoundIn without an author …" (`expected { …(5) } to deeply equal { …(4) }`); also "Mode A: the review form says a self-review never satisfies …" |
| D-2 | `Round`: `r.author_ids.slice(0, 1)` | KILLED, `1 failed \| 183 passed` | "a round shows the authors PEEP derived, by name" |
| D-3 | `SignOffForm`: `strict = rules === "B"` | KILLED, 1 failed | "UNKNOWN profile: the page never says Mode A and does not offer self-approval" |
| D-4 | `SetForm`: `needsRef = false` | KILLED, 1 failed | "A-23: Mode A on a design whose variant has been Mode B needs an owner decision record" |
| D-5 | `SetForm`: profile pre-chosen `GENERAL_PE` | KILLED, 1 failed | "A-17: an UNKNOWN profile is said, never defaulted …" (`expected true to be false`) |
| D-6 | `Assumptions.tsx`: `addAssumption(…, "")` | KILLED, 1 failed (type check fails too: `TS6133 'ifMatch'`) | "SEooC: lists the assumptions of use … with If-Match" |
| D-7 | `MemberRow`: `editable = canAdmin` | KILLED, 2 failed | "an APPROVER changes another member's roles …; never their own"; also the ADMINISTRATOR case |
| D-8 | `VModel.tsx`: trace gaps shown in every mode | KILLED, 1 failed | "reports trace gaps per gate in Mode B, and none in Mode A" |

8 planted, 8 killed, each by the case the author named. The claim reproduces.

### 3.2 The reviewer's own plants

| # | Defect planted (one line, alone) | Result | First failing case |
|---|---|---|---|
| R-01 | `SignOffForm`: the sign-off no longer names the latest round (`review_id` dropped) | KILLED (2 failed) | "posts ApprovalIn on the latest round; Mode B does not offer self-approval" |
| R-02 | `Round`: "Independent (I3)" shown for every `DERIVED` round | KILLED | "a round without a recorded author reads UNKNOWN" |
| R-03 | `SignOffForm`: approver warned only when the approver is the **only** author (`some` → `every`) | KILLED | "Mode B: an approver among the derived authors is warned before posting" |
| R-04 | `SignOffForm`: the "latest round is not independent … does not count" warning only for `DECLARED` rounds | **SURVIVED**, `Tests 184 passed (184)` | — |
| R-05 | `ReviewPanel`: the next round is always 1 | **SURVIVED**, 184 passed | — |
| R-06 | `SetForm`: rationale not required | KILLED | "A-17: an UNKNOWN profile is said, never defaulted …" |
| R-07 | `SetForm`: any text accepted as the owner decision record | **SURVIVED the tests** (184 passed); the type check fails only because `DECISION_REF` becomes unused (`TS6133`) | — |
| R-08 | `Gate.tsx`: blocker lines without a contract code are dropped | KILLED | "lists release blockers by code …, and a line without a contract code as sent" |
| R-09 | `Assumptions.tsx`: `editable = true` (writes offered on a frozen design) | **SURVIVED**, 184 passed | — |
| R-10 | `VModel.tsx`: assumptions of use shown on every design | KILLED | "no assumptions of use on a design that is not SEooC" |
| R-11 | `Members.tsx`: only APPROVER may administer (`ADMINISTRATOR` dropped) | KILLED | "an ADMINISTRATOR may change roles too …" |
| R-12 | `Members.tsx`: a role cannot be unticked | KILLED | "an ADMINISTRATOR may change roles too …" |
| R-13 | `shared.tsx` `ModeBadge`: a Mode B variant or design without an ASIL level shows the badge **"QM"** instead of "ASIL UNKNOWN" | **SURVIVED**, 184 passed | — |
| R-14 | `StageBoard.tsx`: on a design whose profile is UNKNOWN the "ASIL not set" badge is no longer shown | **SURVIVED**, 184 passed | — |
| R-15 | `Reviews.tsx`: the "Mode A: self-approval is allowed" line also on an UNKNOWN design | KILLED | "UNKNOWN profile: the page never says Mode A …" |
| R-16 | `api.ts` `deleteAssumption`: no `If-Match` sent | **SURVIVED the tests** (184 passed); the type check fails only because `ifMatch` becomes unused | — |
| N-1 | `api.ts` `parseBlocker`: code matched case-insensitively (local, node file) | survived, 13 passed — equivalent: the code must still be in `RELEASE_BLOCKER_CODES`; not counted | — |
| N-2 | `wasModeB`: `profile_decision_ref !== null` instead of truthiness (local) | survived, 13 passed — differs only for an empty string, which the contract does not send; not counted | — |
| N-3 | `api.ts`: `ASIL_LEVELS` loses `SEooC` (local) | KILLED | "ASIL levels equal RevisionComplianceIn …" |
| N-4 | `shared.tsx`: `EXPLAIN` key of `REVIEW_AUTHOR_UNKNOWN` misspelt (local) | KILLED (2 failed) | "every explained code is a catalogue code" |

Counted: 18 planted (R-01 … R-16, N-3, N-4), 11 killed by a test, **7 not caught by any test** (R-04, R-05, R-07, R-09,
R-13, R-14, R-16). R-07 and R-16 would stop CI at the type check, but only through an unused name; the same defect
written so that the name stays used passes. See FND-011.

## 4. Probes

The A1 routes answer 501, so no probe could go through a running server; the probes go through the rendered pages against
contract bodies, on Node 22 (scratch file `ui/src/rev.r2.probe.test.tsx` on the scratch branch, run 49926518656,
`Tests 7 passed (7)`; it prints what the page shows). Inputs differ from the author's.

| Probe | What was tried | Real output | Defect? |
|---|---|---|---|
| P1 missing / UNKNOWN: Mode B without an ASIL level | Variant and design `AUTOMOTIVE_ISO26262_ASPICE`, `asil_level: null` | Variant card: `Mode B · AUTOMOTIVE_ISO26262_ASPICE ASIL UNKNOWN … ASIL level UNKNOWN`. Design card the same, `set form present: false` | No. UNKNOWN is said, not defaulted (the code is right where R-13 shows the tests are blind) |
| P1 / P8: UNKNOWN design, variant never Mode B, member list empty (a single-user install) | Board `compliance_profile: null`, no blockers; variant `GENERAL_PE`, no decision record; `GET /memberships` → `[]` | Card: `Mode UNKNOWN Profile UNKNOWN ASIL level UNKNOWN … Only a member holding APPROVER can set it. You do not hold APPROVER.`, `set form present: false`; board: 1 "ASIL not set" badge; no "no Mode B release blockers" line. Review page: `{"text":"Self-approved (not offered while the profile is UNKNOWN)","disabled":true}` and the two Mode B warnings | Nothing is defaulted. But the page leaves this user no way forward: **FND-013** |
| P2 boundary: round numbering | Rounds 1 and 2 exist (sent out of order), subject id in the address in capitals | Heading `Record review round 3`; body `{"subject_kind":"REQUIREMENT","subject_id":"4444…","round":3,"verdict":"REJECT","findings":[]}` | No (code right; R-05 shows no test guards it) |
| P6 refusal: `REVIEW_ROUND_INVALID`, 409 | Catalogue `user_message` filled | `REVIEW_ROUND_INVALID: Review round 3 is not the next round of FIXTURE-REQ-7 \| The round number does not follow the rounds already recorded for this work product.` | No |
| P3 inconsistent input: latest round `DERIVED` but not independent (reviewer among two authors), Mode B | `author_ids: [other, me]`, `independent: false` | Badges `Independent (I3)` for round 1, `Not independent [The reviewer is among the authors]` for round 2; sign-off alerts: "You are among the authors PEEP recorded …", "The latest round is not independent. An approval resting on it does not count …" | No (R-04: untested) |
| P4 format: owner decision record on the set-profile form, variant Mode B now | `adr-092`, `ADR-92`, `DR-0611`, `OWNER-ANSWERS-R1 A-23` | save disabled: `true`, `true`, `false`, `true`; body `{"compliance_profile":"GENERAL_PE","asil_level":null,"rationale":"FIXTURE why","decision_ref":"DR-0611"}` (an ASIL level chosen before switching to Mode A is not sent; the rationale is trimmed) | No (R-07: untested) |
| P6 refusal: set profile refused 403 | `APPROVAL_POLICY_VIOLATION` with `user_message` | Code, PEEP's message and the plain words shown; `form still present after the refusal: true` | No |
| P5 / P6: assumptions of use, edit and delete; frozen design | Requirement id sent in capitals by the requirements route; `PUT` and `DELETE`; then state `FROZEN` | Row names `FIXTURE-REQ-7`; `PUT …/assumptions-of-use/cccc…` with `"ifMatch":"\"FIXTURE-ETAG-9\""` and the full body; `DELETE …` with the same `ifMatch`; frozen: `buttons in the card: []`, "The design is not in draft, so the assumptions are read-only." | No (R-09, R-16: untested) |
| P7 authority: members page | List refused 403; session user id in capitals, member list in lower case; caller ADMINISTRATOR; roles ticked out of order | `checkboxes when the list is refused: 0`; `own row editable: false`; `PUT body: {"roles":["REVIEWER","SAFETY_MANAGER"]}` (contract order, complete set) | No |
| P3 / P8: Mode A design that still carries blockers and trace gaps; variant now Mode B | `GENERAL_PE` board with `SUSPECT_LINK: FIXTURE`, a free line and one trace gap; variant `AUTOMOTIVE…`, `QM` | Box `A RELEASE freeze is blocked now. SUSPECT_LINK FIXTURE … not a contract line (PEEP sent this line without a release-blocker code of the contract)`; `trace gaps table present: false`; card `Mode A · GENERAL_PE … The variant is now AUTOMOTIVE_ISO26262_ASPICE · QM; this design keeps its own values.`; heading `V-model board Mode A · GENERAL_PE` | No defect against the contract (it sends neither in Mode A). Observation O-1 |

## 5. Author's pre-hand-over table re-run (three entries, reviewer's choice)

| Author entry | Re-run result (local, `vitest run src/wt3.a1.contract.test.ts`) | Reproduces? |
|---|---|---|
| P-05 `rulesOf`: a missing profile becomes Mode A | `Tests 1 failed \| 12 passed (13)`; `× rulesOf: a missing profile is UNKNOWN, never Mode A` | Yes |
| P-08 `names()`: requirement ids not lower-cased | `1 failed \| 12 passed`; `× names joins requirements by RequirementOut.id, whatever the case; a board label wins` | Yes |
| P-13 `GAP_TEXT` loses `EVIDENCE` | `1 failed \| 12 passed`; `× every blocker code and every trace-gap kind has plain words` | Yes |

The author's command table (eslint, tsc, build, 13 node cases, ruff, openapi) reproduces too (runs 1–7). "40 cases" in
`wt3.ph05.test.tsx` is right (`✓ src/wt3.ph05.test.tsx (40 tests)`).

## 6. Status of the round-1 findings

| R1 finding | Sev. | Status now | Evidence |
|---|---|---|---|
| FND-001 UI tests never executed; no plants | Major | **VERIFIED_CLOSED** | Run 9: 40 screen cases and 184 UI tests pass in CI on `a7fafc9`; plants done in §3 |
| FND-002 full suite before the commit | Major | Closed by the owner (ADR-091) | CI run 8 green on the head; the three round-2 commit messages name the tests run |
| FND-003 no work-package identity | Major | Closed for the records (`tasks/WP-05-003-UI/`, brief, decisions). The orchestrator's worktree record (author, `wp_id`) was **not verified** here and stays with the lead, as the author says. The brief's trace is no longer exact: FND-012 | Folder content; A-08 |
| FND-004 files outside the plan's list | Minor | Closed by the owner (D-3). This round touches `route.ts` and `App.tsx` again for `#/members` (N-12, PROPOSED): for the owner, O-5 | — |
| FND-005 V-SYS name | Minor | VERIFIED_CLOSED | `StageBoard.tsx:10` "System validation"; its case passes in CI |
| FND-006 work products per stage | Minor | Closed by the owner (A-11) | — |
| FND-007 refused confirmation disappears | Minor | VERIFIED_CLOSED | `TraceMatrix.tsx:25, 39-45`; case "keeps a refused confirmation visible …" passes in CI |
| FND-008 author picker narrowed in Mode A | Minor | Closed, overtaken: the picker is gone (A-02) | `ReviewPanel.tsx`; D-1 killed |
| FND-009 no Mode A and no breach cases | Minor | VERIFIED_CLOSED | The Mode A cases, `boardProblem`, missing `suspect_change_id`, `COMPLIANCE_PROFILE_CHANGE_REFUSED` cases pass in CI |
| FND-010 hung test processes | Minor | VERIFIED_CLOSED | Run 12: none |

## 7. Does the new work meet the owner answers?

| Answer | Status | Note |
|---|---|---|
| A-02 derived authors; the reviewer declares none | MET | `ReviewRoundIn` in `api.ts` has no author; the form has no author field; rounds show `author_ids` by name, UNKNOWN when empty; `REVIEW_INDEPENDENCE_VIOLATION` and `REVIEW_AUTHOR_UNKNOWN` shown with PEEP's message. D-1, D-2, R-02, R-03 killed |
| A-06 `RequirementOut.id` as the entity id | MET | Link ends and assumptions of use joined by `id`, case-insensitive; the picker posts it (probe P5) |
| A-17 UNKNOWN profile; the gate blocks; an APPROVER sets it | MET in what the page shows and sends; nothing is defaulted (D-3, D-5, R-06, R-15 killed; probes). Two "never defaulted" behaviours have no test (R-13, R-14: FND-011). What a caller outside the member list can do: FND-013 |
| A-18 `DECLARED` rounds are not independent | MET | Label, the "never independent … needs a new review round" text, the sign-off warning. The warning for a `DERIVED` round that is not independent has no test (R-04) |
| A-21 no pin for an UNKNOWN revision; nothing defaulted | MET as far as a UI can: no value is shown or sent for an UNKNOWN design. Wording: O-2 |
| A-23 Mode A on a design of a variant that is or has been Mode B needs an owner decision record | MET | Required when the variant is Mode B, has a stored decision record, or could not be read; pattern `^(ADR\|DR)-[0-9]{3,}$` (probe P4). The pattern has no test (R-07) |
| A-03, A-19 role administration; A-19, A-22 two people | MET | APPROVER or ADMINISTRATOR edit others, never themselves; complete role set; `ROLE_CHANGE_REFUSED` and `MODE_B_NEEDS_TWO_MEMBERS` shown |
| A-04 blockers by code, gaps reported | MET | The 11 codes equal the contract pattern (contract case); a line without a code is shown as sent |
| A-05 SEooC assumptions of use | MET | Only when the design's own ASIL level is SEooC; `If-Match` on all three writes (probe P5) |
| UNKNOWN never defaulted in the UI | MET in the code; test gaps in FND-011 |
| No invented standard values | MET | No clause, target or work-product name is written; role and blocker words restate ADR-092 |
| Fixtures labelled FIXTURE | MET | Test file headers and values. The tests use the real IDs `ADR-091`, `ADR-092` as sample decision records and copy one catalogue message; both sit under the "FIXTURE data only" header (no finding) |

## 8. Findings

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-011 | Major | `ui/src/wt3.ph05.test.tsx`; `TASK_BRIEF.md` §3 row "UNKNOWN is never defaulted (mode and ASIL)" | The screen tests do not catch seven single-line defects in Mode B safeguards built or changed in this work package. Two are of the bug type "UNKNOWN is defaulted", for which the brief names its cases: a Mode B variant or design without an ASIL level shown as **QM** (R-13), and the "ASIL not set" badge missing on a design whose profile is UNKNOWN (R-14). The others: the Mode B warning that an approval on a not independent `DERIVED` round does not count (R-04); the round number (R-05); the owner-decision-record pattern on the set-profile form (R-07); writes offered on a design that is not a draft (R-09); `If-Match` on deleting an assumption of use, and the edit path has no case at all (R-16). The review rules rate a named test that misses its own bug type as Major. The product code is right in all seven places (probes §4), so this is a gap in the tests, not a wrong screen. | §3.2: `Tests 184 passed (184)` with each of R-04, R-05, R-07, R-09, R-13, R-14, R-16 planted | Add a case for each: (1) Mode B variant and Mode B board with `asil_level: null` read "ASIL UNKNOWN", never an ASIL value; (2) an UNKNOWN board shows "ASIL not set" for an item without ASIL; (3) Mode B sign-off with a `DERIVED`, not independent latest round shows the "does not count" warning; (4) with rounds 1 and 2 recorded the form posts `round: 3`; (5) a malformed decision record keeps "Set profile" disabled; (6) a `FROZEN` SEooC design offers no assumption write; (7) edit and delete of an assumption send `If-Match`. Re-plant R-04 … R-16 in the next round | Open |
| FND-012 | Minor | `tasks/WP-05-003-UI/TASK_BRIEF.md:51-53` | The requirement → test-case trace of §3 ("cited by their exact title") names four cases that no longer exist after round 2: "posts ReviewRoundIn and shows the 403 refusal with its meaning"; "Mode B: the author picker offers only members who hold AUTHOR (FND-008)"; "Mode A: the author picker offers every member, also one without AUTHOR (FND-008)"; "Mode A: a self-review is allowed with the note that it never satisfies an independent-review gate (FND-009, RK-17)". The row on migration 0028's AUTHOR rule describes a requirement that A-02 and A-24 replaced. Two screen cases are traced from nowhere: "shows REVIEW_AUTHOR_UNKNOWN with its meaning (A-02)" and "Mode A: the review form says a self-review never satisfies an independent-review gate (RK-17)". The work package keeps the Mode B record rule "trace from each requirement to the test cases that verify it" (brief §1). | Script over the brief's quoted titles and the 53 `it(...)` titles of the two test files: 4 "NO SUCH CASE", 4 cases not traced (the other two are a route case and a contract case) | Bring §3 in line with the test files: replace the four titles, drop or reword the 0028 row, add the untraced cases | Open |
| FND-013 | Minor | `ui/src/components/ph05/ReviewPanel.tsx:212, 225`; `ui/src/components/ph05/RevisionProfile.tsx:28-31, 64-65`; `DECISIONS.md` N-09, N-11 | On a design whose profile is UNKNOWN the pages apply the Mode B forms whatever the variant's history (N-09), and hide the set-profile form from a caller who is not in the member list (N-11). ADR-092 §2.1 says (as a proposal of the approved amendment) that such designs of a variant that was never Mode B "keep the Mode A rules"; under those rules an author's sign-off must be `SELF_APPROVED`, which the page does not offer. After migration 0029 every existing design is UNKNOWN, and every existing variant is Mode A. On a single-user install (no membership row, ADR-092 §2.3) the two choices together leave no action on the page: no self-approval and no set form. The author states each impact separately in `DECISIONS.md`; the combination is not stated. The page is never laxer than PEEP, so nothing unsafe follows; the cost is that Mode A sign-off of old designs is not reachable from the UI. | Probe §4 row 2: `set form present: false`, "You do not hold APPROVER.", `{"text":"Self-approved (not offered while the profile is UNKNOWN)","disabled":true}` | Owner decision D-6 below. No code change before it | Open (owner) |

Observations (no change required in this round):

- **O-1** A Mode A board that carries release blockers shows "A RELEASE freeze is blocked now." next to "Mode A: … they do
  not gate a release", and trace gaps sent for a Mode A board are not shown. The contract sends neither in Mode A; if
  PEEP ever did, the page would contradict itself or hide what was sent (probe §4, last row).
- **O-2** `RevisionProfile.tsx:42-43` always says the values are "pinned in the lockfile at freeze". For a design frozen
  while UNKNOWN and set by an APPROVER afterwards the lockfile carries no pin (A-21); the value is in the revision's
  columns. The true basis is shown only right after setting (N-13, owner question Q-3).
- **O-3** The plain words for `ROLE_CHANGE_REFUSED` (`shared.tsx:68-69`) leave out one case of the catalogue's meaning: a
  change "by an AI actor".
- **O-4** Names of people are looked up without lower-casing the id (`ReviewPanel.tsx:20, 28`; `Assumptions.tsx:45`),
  unlike every other id join in the change. An id sent in another case would show as its first eight characters.
- **O-5** N-09 … N-15, Q-3 and Q-4 are PROPOSED. None contradicts an owner answer. N-09 and N-11 are in FND-013; the
  others are for the owner as the author wrote them.
- **O-6** `RESPONSE_r2.md` still says "Not pushed" and "FND-001 open until CI's `ui` job runs"; both are overtaken (run 8).
- **O-7** The scratch branch `rev/WP-05-003-UI-R2-plants` is still on `origin` (PR #93 closed unmerged). It carries a
  workflow file and a probe test file that must never be merged; the lead may delete the branch.

## 9. Validation-claims check

The deliverable claims no simulation and no physical validation. Its test claims are backed: the 13 contract cases ran
here, the 40 screen cases ran in CI on the head commit. It says correctly that nothing was probed through a running
server and that e2e waits for WP-05-001-CORE.

## 10. Items the reviewer could not verify

- Behaviour against the real A1 routes (501 until WP-05-001-CORE merges): bodies, refusal texts as the server fills
  them, what a single-user install may do. Needs an e2e round after PR #90.
- The orchestrator's worktree record for `wt-3` (R1 FND-003, last part).
- The look of the pages in a browser (no browser run in this round).

## 11. Gate status

Gate status: REWORK_REQUIRED

Open: Blocker 0, Major 1 (FND-011), Minor 2 (FND-012, FND-013). All ten round-1 findings are closed or with the owner.
The rework is tests and records only: no screen was found wrong against ADR-092, the OpenAPI file or the error
catalogue, CI is green on the head, and all eight author plants are killed. FND-011 is rated Major by the review rule
on a named test that misses its own bug type; if the lead or the owner rates test gaps on correct code lower, the
package would otherwise be ready for the Human Gate with FND-013 as an owner question.

## 12. Decisions the reviewer believes need the owner

| ID | Question (plain words) | Options (recommended first) | Impact |
|---|---|---|---|
| D-6 | After migration 0029 every old design has an UNKNOWN profile. On such a design the pages offer only what Mode B accepts, and only a listed member holding APPROVER sees the form that sets the profile. Should old designs of a variant that was never Mode B be usable in Mode A from the page? (FND-013; author's N-09, N-11) | (a) Yes: when the variant is Mode A now and has no decision record, the review page offers self-approval as in Mode A and says the profile is still UNKNOWN; the set form is always shown and PEEP decides. (b) Keep as built: an APPROVER must first set each old design to Mode A. (c) Keep as built and let WP-05-001-CORE say what a single-user install may do, then decide | (a) copies a rule of ADR-092 that is still a proposal into the UI. (b) is the strictest; on a single-user install it may leave old designs without any sign-off path, depending on WP-05-001-CORE. (c) delays the answer to the e2e round |
| D-7 | Is a gap in the tests, on screens that are right, a reason to hold the merge? (FND-011) | (a) Yes: one short fix round adds the seven cases and corrects the brief, then a re-plant. (b) No: merge now, add the cases with the e2e round after WP-05-001-CORE | (a) costs one round. (b) leaves seven Mode B safeguards unguarded against a later slip until then |
| — | The author's Q-3 (read route for a design's compliance record) and Q-4 (person accounts on the members page) stand as written in `DECISIONS.md` | — | — |
