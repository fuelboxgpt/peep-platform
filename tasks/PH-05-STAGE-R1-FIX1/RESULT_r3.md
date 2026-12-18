# PH-05-STAGE-R1-FIX1 — result, round 3 (fix round r2 after task review r2)

| Field | Value |
|---|---|
| Task | Fix round r2 of PH-05-STAGE-R1-FIX1 after `REVIEW_claude_PH-05-STAGE-R1-FIX1_r2.md` (ACCEPT_WITH_OBSERVATIONS; PR-006, PR-007, PR-008) and the owner's answers after review r2 (`DECISIONS.md`, section "Owner answers after review r2, 2026-12-18") |
| Author | Claude (builder), cloud session, 2026-12-18 |
| Branch / commits | `task/PH-05-STAGE-R1-FIX1`: `cfb4f8c` review r2 and owner answers (records), `6c2f763` tests first (fail before the build), `f69cf01` the build (code, tests, records), then this report and the status (records) |
| Pull request | Not opened (the coordinator opens it after the focused independent check) |
| Status | Claims, not approval. N-16 is new and PROPOSED (field name and wording; the behaviour is the owner's answer). **N-17 is an owner question, not built** (section 6) |

## 1. Response to review r2 (each finding)

| Finding | Owner answer | What was done | Test |
|---|---|---|---|
| PR-006 (MINOR) child drafts copied before 0031 do not carry the parent's ASIL-change authorship | (a) record as a known limit | Register **OI-223** (KNOWN LIMIT, APPROVED (a) by the owner 2026-12-18): what is affected (only databases that ran the PH-05 test builds), why no repair (no parent-item → child-item map), options (b) and (c) as the reviewer gave them. N-12 row: dated note that "child drafts read them" holds for children made after 0031 only. **No code change** | — (records only; the behaviour for children made after 0031 stays tested by `test_n04_a_child_draft_keeps_the_parents_asil_writer_as_an_author`) |
| PR-007 (MINOR) "Sign-off does not count now" shown where the release check does not need the sign-off or does not apply | (a) show the mark only for sign-offs the release check actually needs, and only where the check applies | **Server tells the page** (the lead's preference): new response field **`ApprovalOut.needed_for_release`** from the gate's own rule. `vmodel.sign_off_roles` (APPROVER always; SAFETY_MANAGER as well for ASIL_A … ASIL_D), `vmodel._needed` (every requirement and every tagged item, nothing when `platform.revision_mode_b` is false — Mode A, or UNKNOWN on a variant that never was Mode B; UNKNOWN is **not** taken as Mode B), port `vmodel.sign_offs_needed`; `_blockers` now asks `_needed` for both NO_INDEPENDENT_APPROVAL and NO_SAFETY_APPROVAL, so gate and field share one rule. `SubjectState.reads` (newest record of its role on the latest round) is shared by `counts` and the field. `review._counted` sets both fields on the list and the create response. `counts_now` text now says it is computed in every mode and matters only where `needed_for_release` is true. OpenAPI regenerated; register **RC-208**; ADR-092 dated note; **N-16**. **Page:** `signOffNotCounting(a)` = `needed_for_release && APPROVED && !stale && !counts_now`, used by the sign-off list, the Reviews work-product list and the V-model board; the page no longer works out the latest round or the newest record per role for this mark, and has no mode check of its own for it | Route tests `test_pr007_a_safety_manager_sign_off_the_release_check_does_not_need_is_not_needed_for_release` (reviewer's case 1, plus the ASIL B twin where the same sign-off is needed and is the only blocker, plus a replaced record) and `test_pr007_no_sign_off_is_needed_where_the_release_check_does_not_apply` (reviewer's case 2: UNKNOWN on a never-Mode-B variant, author's own review, another person signs → `(APPROVER, APPROVED, False, False)`, blockers `[]`; Mode A the same; UNKNOWN on a Mode B variant → needed, `PROFILE_UNKNOWN` only). No-DB tests `test_pr007_the_sign_off_roles_the_release_gate_needs`, `test_pr007_approval_out_requires_needed_for_release`. vitest: two PR-007 page cases (QM safety-manager sign-off; UNKNOWN with and without "needed"), PR-008 (iii) board case covers Mode A, Mode B not needed, UNKNOWN not needed; contract case |
| PR-008 (MINOR) three page plants survived | One short fix round | Tests for each plant: (i) stale sign-off — vitest "PR-008 (i): a stale sign-off gets the stale mark, not 'does not count now', in either list" and the board twin; (ii) the board takes the first round in list order — vitest "PR-008 (ii): the board takes the latest round, with rounds in PEEP's order (oldest first)" (both directions: only round 1 not independent now → no mark; round 2 not independent now → mark); the existing N-15 board fixtures now list sign-offs in PEEP's order (oldest first) and carry `needed_for_release` as PEEP sends it; (iii) the board shows the mark in Mode A — vitest "PR-008 (iii) / PR-007: no 'does not count now' mark on a Mode A board, nor for a sign-off the check does not need". Each plant re-planted: KILLED (section 3.3, U2, U3, U4) | as listed |

## 2. Tests written before the build (fail first)

| Test | Before the build (commit `6c2f763`, code of `cfb4f8c`) |
|---|---|
| `tests/db/test_ph05_stage_r1_fix1.py -k pr007` (2) | `2 failed` — `KeyError: 'needed_for_release'` (lines 246, 270) |
| vitest `wt3.ph05.test.tsx` + `wt3.a1.contract.test.ts` | `Tests 4 failed \| 77 passed (81)`: the two PR-007 page cases, the PR-008 (iii) / PR-007 board case, the contract case. PR-008 (i) and (ii) pass on the old code (it was right; they guard the reviewer's plants U02 and U03, which they kill — section 3.3) |

## 3. Pre-hand-over checks

### 3.1 Author self-check (`tasks/README.md` items 1–5)

1. **Every requirement against its source.** The coordinator's three items and the owner's three answers after review r2
   (`DECISIONS.md`) were read against the change: PR-007 (a) — mark only for needed sign-offs (role rule APPROVER /
   SAFETY_MANAGER on ASIL A–D, newest record on the latest round) and only where the check applies (the server's
   `platform.revision_mode_b`, UNKNOWN not treated as Mode B), additive field from the shared rule, N-16, OpenAPI,
   RC-208 (next free of RC-205…209), ADR-092 dated note, route tests for both reviewer cases; PR-008 — the three plants
   have tests and are KILLED, rounds in the server's order; PR-006 (a) — OI-223 (next free of OI-219…225), no code.
2. **Claims checked against code and tests.** Each row of sections 1–4 re-read against `git diff cfb4f8c..f69cf01` and
   the quoted output.
3. **Real public path.** Route tests through the HTTP API (one FastAPI app per user, real PostgreSQL 16); probes
   through the routes (section 3.2); the page through vitest page tests and the e2e against two real API processes;
   one server plant also through the e2e (section 3.3, `Re`). The only non-route tests are the two no-DB tests of the
   shared rule and the contract, added on top.
4. **Owner decisions word for word.** PR-007 (a): "only for sign-offs the release check actually needs, and only where
   the check applies, so screen and release check always agree" — the mark now needs `needed_for_release`, which is
   false exactly where `_blockers` has no APPROVER / SAFETY_MANAGER requirement for that record; probe P8 checks every
   mark has its blocker line. PR-006 (a): register row, no repair. PR-008: tests only. No owner answer changed.
5. **Sweep of the defect class** "the page says something about the release check where the check does not apply or
   does not need it":
   - The three sign-off mark places (sign-off list, Reviews work-product list, board): fixed. The old sign-off list
     also marked a **replaced** APPROVED record (a newer record of the same role exists) — a third disagreement the
     review did not name; `needed_for_release` is false for it (route test, last assertion of case 1).
   - "Not independent now" (round mark, board and Reviews page) and the sign-off form's warning "The latest round is not
     independent … does not count for the Mode B release gate": both also show in Mode A / on an UNKNOWN design of a
     never-Mode-B variant (warning: UNKNOWN only), where their hover text or wording names a check that does not apply.
     The statements are true facts about the round; only the wording names the check. Not covered by the PR-007 answer,
     so **not built: owner question N-17** (section 6).
   - "ASIL not set" on an UNKNOWN board (no ASIL_MISSING line when the variant never was Mode B): a plain fact ("No ASIL
     is recorded"), names no check; approved earlier (WP-05-003-UI FND-011 R-14). No change.
   - Server: `_blockers` and the field use one function (`_needed`); `counts` and the field use `reads`. `grep -rn
     "SAFETY_ASIL" src/peep` — only its definition, `SAFETY_RANK` (used by `lowers`, A-25) and `sign_off_roles`.

### 3.2 Probes (real output; temporary route probe `/tmp/pg-r3/probe_r3_tmp.py`, not committed; own PostgreSQL 16 on port 55501)

`needs` tuples are `(role, decision, stale, counts_now, needed_for_release)`; "mark" is what the page shows
(`needed_for_release && APPROVED && !stale && !counts_now`).

| Probe | What | Real output | Defect? |
|---|---|---|---|
| P3 change after the fact | Mode B QM item; reviewer R (REVIEWER, APPROVER) reviews and signs; SM (AUTHOR, SAFETY_MANAGER) signs; SM edits and back; the author raises the ASIL to ASIL_B; R (given AUTHOR) lowers it back to QM | signed `[["APPROVER","APPROVED",false,true,true],["SAFETY_MANAGER","APPROVED",false,true,false]], []`; SM edited and back `[…["SAFETY_MANAGER","APPROVED",false,false,false]], [], {"marked": [], "blocker_subjects": [], "every_mark_has_a_blocker": true}`; raised `[["APPROVER","APPROVED",true,false,true],["SAFETY_MANAGER","APPROVED",true,false,true]], ["REVIEW_STALE"], {"marked": []…}`; lowered back by R `[["APPROVER","APPROVED",false,false,true],["SAFETY_MANAGER","APPROVED",false,false,false]], ["NO_INDEPENDENT_APPROVAL: V-REQ REQ-P3-001: the reviewer of round 1 is now among the authors (A-53)"], {"marked": ["REQ-P3-001"], "blocker_subjects": ["REQ-P3-001"], …true}` | No — at each step the marks and the blocker list agree; a stale sign-off is needed but not marked (the screen says Stale) |
| P1 UNKNOWN | Profile NULL (FIXTURE, superuser) on (i) a never-Mode-B variant, the author reviews own item, another person signs; (ii) a Mode B variant, ASIL_C item reviewed and APPROVER-signed by another person | (i) `[["APPROVER","APPROVED",false,false,false]], [], {"marked": [] …}`; (ii) `[["APPROVER","APPROVED",false,true,true]], ["PROFILE_UNKNOWN: …", "NO_SAFETY_APPROVAL: V-REQ REQ-P1-B (ASIL_C) needs a current APPROVED sign-off by a SAFETY_MANAGER who is not an author"], {"marked": [], "blocker_subjects": ["REQ-P1-B"], "every_mark_has_a_blocker": true}` | No — UNKNOWN is Mode B only where the server says so; (ii)'s NO_SAFETY_APPROVAL is a missing sign-off, which no mark claims |
| P6 boundaries | ASIL_B item: SM signs round 1, the create response; a second reviewer records round 2; unknown subject filter | create `[true, true]`; after round 2 `[["SAFETY_MANAGER","APPROVED",false,false,false]], ["NO_INDEPENDENT_APPROVAL", "NO_SAFETY_APPROVAL"]`; filter `[]` | No — an earlier round's sign-off is not needed (the gate reads the latest round) |
| P5 old data | A DECLARED round (stored before 0029, FIXTURE row) with an APPROVER's sign-off | `[["APPROVER","APPROVED",false,false,true]], ["NO_INDEPENDENT_APPROVAL: V-REQ REQ-P5-001: review round 1 names a declared author (stored before migration 0029); …"], {"marked": ["REQ-P5-001"], "blocker_subjects": ["REQ-P5-001"], …true}` | No (no migration in this round; the field is derived on read) |
| P7 hand re-derivation | `needed_for_release` of every sign-off of the four probe designs against an independent SQL derivation (`platform.revision_mode_b`, requirements ∪ tags, role rule, newest per role on the latest round by `round DESC`) | `{"sign_offs": 2, "api_equals_sql": true, "needed": 1}`, `{"sign_offs": 1, "api_equals_sql": true, "needed": 0}`, `{"sign_offs": 1, …true, "needed": 1}`, rev6 `{… true, "needed": 0}`, rev5 `{… true, "needed": 1}` | No |
| P8 cross-feature seam | Marks vs release-blocker list (every probe above: `every_mark_has_a_blocker` true); the page and the real servers: all e2e specs; server plant `Re` (`needed_for_release` always false) through the browser | e2e `8 passed (1.2m)`; `Re`: Mode B test `✘` `Expected substring: "Sign-off does not count now"`, received `"REQ-E2E-B1 REQUIREMENT_REVISIONASIL DApprovedNot independent nowround 1Review and sign-off"` | No |
| P2 invalid, P4 freeze and replay | Not applicable: the change adds a derived response field, takes no input, writes no row, lockfile or hashed content | — | — |

### 3.3 Planted defects (each alone in `git archive HEAD | tar -x -C /tmp/plant-<id>`, HEAD = `f69cf01`)

Python plants: `nice python -m pytest -q -x -n 2` with `PYTHONPATH=/tmp/plant-<id>/src` over
`tests/api/test_ph05_stage_r1_fix1_contract.py`, `tests/db/test_ph05_stage_r1_fix1.py`, `test_wp05_001_wt1_core.py`,
`test_wp05_001_core_fix1.py`, `test_ph05_api.py` (driver `/tmp/plantdrv3/plant.py`). UI plants: `npx vitest run
src/wt3.ph05.test.tsx`. `Re`: both API processes started from the planted copy, `npx playwright test e2e/ph05.spec.ts`.
U2, U3 and U4 are the reviewer's survivors U02, U03, U05 (U4 is U05's form in the new code: the board marks without
asking whether the check needs the sign-off, i.e. also in Mode A).

| # | Item | Planted defect (one line) | Result | First failing test |
|---|---|---|---|---|
| R1 | PR-007 rule | `sign_off_roles`: SAFETY_MANAGER for any ASIL (`asil is not None`) | KILLED | `test_pr007_the_sign_off_roles_the_release_gate_needs` |
| R2 | PR-007 rule | `_needed`: `if False:` (needed in Mode A too) | KILLED | `test_pr007_the_sign_off_roles_…`; `test_pr007_no_sign_off_is_needed_where_the_release_check_does_not_apply` |
| R3 | PR-007 port | `sign_offs_needed`: `_needed(True, …)` (UNKNOWN taken as Mode B) | KILLED | `test_pr007_no_sign_off_is_needed_…` |
| R4 | PR-007 field | `_counted`: without `st.reads(a)` (a replaced record needed) | KILLED | `test_pr007_a_safety_manager_sign_off_…` |
| R5 | PR-007 field | `_counted`: subject covered instead of role needed | KILLED | `test_pr007_a_safety_manager_sign_off_…` |
| R6 | shared `reads` | without `newest.id == a.id` | KILLED | `test_n15_a_safety_manager_who_changes_the_content_and_back_alone_stops_counting` |
| R7 | gate | `_blockers`: SAFETY_MANAGER asked for any tagged item | KILLED | `test_pr007_a_safety_manager_sign_off_…`, `test_p5_…` |
| R8 | PR-007 rule | `_needed`: untagged requirements left out | KILLED | `test_pr007_the_sign_off_roles_…` |
| R9 | PR-007 field | `needed_for_release` from `counts` instead of `reads` | KILLED | `test_pr007_a_safety_manager_sign_off_…` |
| Re | PR-007 field, e2e | `_counted`: `… and False))` (never needed), running servers | KILLED | e2e Mode B: `Expected substring: "Sign-off does not count now"` |
| U1 | PR-007 page | `signOffNotCounting` without `a.needed_for_release` | KILLED | vitest "N-15: Mode A shows no 'does not count' mark"; "PR-007: a sign-off the release check does not need …" (5 failed) |
| U2 | PR-008 (i) | `signOffNotCounting` without `!a.stale` | KILLED | vitest "PR-008 (i): a stale sign-off …" (2 failed) |
| U3 | PR-008 (ii) | `notIndependentNow`: `if (!seen)` (first round in list order) | KILLED | vitest "PR-008 (ii): the board takes the latest round, with rounds in PEEP's order (oldest first)" |
| U4 | PR-008 (iii) | `StageBoard`: mark from APPROVED, not stale, `!counts_now` only (no "needed": Mode A too) | KILLED | vitest "N-15: no board mark when …"; "PR-008 (iii) / PR-007: no 'does not count now' mark on a Mode A board …" |
| U5 | PR-007 page | `ReviewPanel` sign-off row: mark without "needed" | KILLED | vitest "N-15: Mode A shows no …"; "PR-007: … QM item …" (3 failed) |
| U6 | PR-007 page | Reviews work-product list: mark without "needed" | KILLED | same two cases (3 failed) |
| U7 | page | `signOffNotCounting` without `decision === "APPROVED"` | KILLED | vitest "N-15: a REJECTED sign-off gets no 'does not count' mark" |
| U8 | page | `!a.counts_now` → `a.counts_now` | KILLED | vitest "N-15: Mode B, a sign-off the gate no longer counts is marked …" (4 failed) |
| U9 | page | `StageBoard`: `notCounting={false}` | KILLED | vitest "N-15: the board marks an Approved work product …" |

19 plants, all KILLED; none survived.

## 4. Test runs on the final code (`f69cf01`; this report's commit is records only)

| Run | Result |
|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| PH-05 DB/API files (`test_ph05_api`, `test_ph05_contract`, `test_ph05_stage_r1_fix1`, `test_wp05_001_core_fix1`, `test_wp05_001_wt1_core`, `test_wp05_002_standards_api`, `tests/api/test_api_contract`, `test_ph05_a1_contract`, `test_ph05_stage_r1_fix1_contract`, `test_wp05_001_core_fix1_cli`) + `tests/contracts` + `tests/golden` + `test_hardening` + `test_s1_rework`, `-n 2 -m "not serial"` | `1641 passed, 9 skipped, 2 warnings in 153.54s (0:02:33)` (r2: 1637; +2 route, +2 no-DB tests; the 9 skips: shallow clone, as before) |
| Migration chain | ScriptDirectory `heads ['0031']` (no migration in this round) |
| Register | `python3 registers/build_registers.py`: `recon 122 adr 94 decisions 33 issues 125`; duplicate check over every row table of `register_data.py`: `rows 513 duplicates {}` (RC-208 and OI-223 once each) |
| `ui`: `tsc --noEmit`, `eslint .`, `vitest run`, build | tsc exit 0; eslint exit 0, no output; `Test Files 8 passed (8)`, `Tests 212 passed (212)`; `✓ built in 2.37s` |
| e2e, all specs, fresh local stack (two API processes set up with the CI step's install commands; Chrome channel) | `8 passed (1.2m)` (design 4, ph05 3, workspace 1) |
| Full suite / CI `stack` job | Not run here (ADR-091: CI on the pull request; Docker Hub blocked) |

## 5. What could not run here

- Docker Hub is blocked: the CI `stack` job (compose override, `app2`) runs only in CI (review r1 PR-005, still open as
  an observation).
- The full suite (CI).

## 6. Decisions for the owner (plain words; `DECISIONS.md`)

- **N-17 (owner question, not built).** The "Not independent now" mark on a review, and the sign-off form's warning that a
  sign-off on a non-independent round "does not count for the Mode B release gate", also appear on Mode A designs (the
  mark) and on designs of unknown mode whose product never was Mode B (both), where there is no release check. What
  they say about the review is true; only their wording speaks of a release check that does not exist there. Options:
  (a) keep them and reword to "would not count for a Mode B release check" where the page cannot tell that the check
  applies (recommended: small text change, no contract change); (b) hide them where the check does not apply (needs one
  more field on the board, a contract change, and hides a true fact in Mode A); (c) leave as is.
- **N-16 (PROPOSED, build choice).** The new field's name `needed_for_release` and its wording; the behaviour is the
  owner's PR-007 answer. It also stops the sign-off list marking a replaced record.
- PR-006: recorded as the known limit OI-223, as answered.

## 7. N-17 (a) and N-16 (owner answers after fix round r2, 2026-12-18)

N-16 APPROVED (name `needed_for_release`, as built); N-17 answered (a). Both set APPROVED in their rows and in a new
owner-answers table of `DECISIONS.md`. UI text only; no Python, contract or register change.

| Part | Built in | Test |
|---|---|---|
| When the page knows the check applies | `releaseCheckKnown(rules, approvals)` (`shared.tsx`): the design is Mode B, or PEEP said of one of its sign-offs `needed_for_release` (only true where `platform.revision_mode_b` is). Mode A, and UNKNOWN without such a sign-off: not known | the N-17 vitest cases below |
| Wording | `gateWords(known)`: "does not count for the Mode B release gate" where known, else "would not count for a Mode B release check". Applied to: the "Not independent now" hover text (board, Reviews work-product list, review round), the round's notes ("this round would not count as independent for a Mode B release check"; the DECLARED-round note — the same wording class, found in the sweep), and the sign-off form warning (shown in Mode B and UNKNOWN only, as before) | vitest "N-17: Mode A says what would hold under a Mode B release check …", "N-17: an UNKNOWN design says 'would not count' until PEEP says a sign-off is needed for release" (both directions), "N-17: on a Mode A board the 'Not independent now' mark says …"; the PR-002 Mode B board case now also checks the "Mode B release gate" hover text |

Sweep: `grep -rn "release gate" ui/src --include=*.tsx` (not tests) — the remaining uses are the `gateWords` /
badge texts above, the Mode switcher's description of what Mode B turns on, and `Gate.tsx` (the Mode B gate panel);
no other text speaks of the check on a design where it may not apply. e2e specs hold no assertion on these texts.

Planted defects (each alone, fresh `git archive HEAD` copy, `npx vitest run src/wt3.ph05.test.tsx`):

| # | Planted defect (one line) | Result | First failing test |
|---|---|---|---|
| N1 | `releaseCheckKnown`: `rules !== "A"` (UNKNOWN taken as known) | KILLED | "N-17: an UNKNOWN design says 'would not count' …" |
| N2 | `releaseCheckKnown`: without the `needed_for_release` clause | KILLED | same |
| N3 | badge hover text: `(true ? …` (always "release gate") | KILLED | "N-17: Mode A says …" (3 failed) |
| N4 | sign-off form warning: `gateWords(true)` | KILLED | "N-17: an UNKNOWN design …" |
| N5 | round note: `{true` instead of `{known` | KILLED | "N-17: Mode A says …" (2 failed) |
| N6 | board: `NotIndependentNowBadge known={true}` | KILLED | "N-17: on a Mode A board …" |

Runs on this code: ruff `All checks passed!`; ui `tsc` 0, `eslint` 0, `Test Files 8 passed (8)`, `Tests 215 passed
(215)`, `✓ built`; e2e all specs on a fresh two-process stack `8 passed (1.0m)`; records check below (commit message).
Python tests not re-run: no Python changed.
