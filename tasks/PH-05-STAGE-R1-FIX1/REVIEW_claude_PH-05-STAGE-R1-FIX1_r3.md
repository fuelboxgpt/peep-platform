# Review — PH-05-STAGE-R1-FIX1 — focused check of fix round r2 (PR-006, PR-007, PR-008, N-16, N-17) — round 3

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (task reviewer, Opus), no part in the authoring (DR-061), 2026-12-18 |
| Reviewed branch / commit | `task/PH-05-STAGE-R1-FIX1` at `f0acdbd`; change set `git diff 2d9ac9d..f0acdbd` (r2 reviewed `2d9ac9d`); detached worktree `/tmp/rev3-fix1` |
| Inputs read | The change set (24 files) and every changed file's changed parts in full: `src/peep/revision/vmodel.py`, `src/peep/workflow/review.py`, `src/peep/api/models_ph05.py`, `contracts/openapi/peep-api.v1.json`, `ui/src/api.ts`, `ui/src/components/ph05/{shared,ReviewPanel,StageBoard}.tsx`, `ui/src/pages/Reviews.tsx`, `ui/src/wt3.ph05.test.tsx`, `ui/src/wt3.a1.contract.test.ts`, `tests/db/test_ph05_stage_r1_fix1.py`, `tests/api/test_ph05_stage_r1_fix1_contract.py`, `register_data.py` (RC-208, OI-223), `T_governance.md`, `Y_appendix_A.md`, ADR-092 note. Touched files: `src/peep/revision/trace.py` `revision_mode_b` (called by `sign_offs_needed` and the gate); migrations `0029` `platform.revision_mode_b` / `revision_variant_ever_mode_b` and `0026` `revision_profile` (what "the check applies" means); `src/peep/api/routes/compliance.py` `_approval` / `create_approval` (sole users of `ApprovalOut`); `review.py` `subject_states`, `_approvals`, `create_approval` (callers of `reads`/`counts`/`_counted`); `ui/src/api.ts` `ph05.approvals` (`getAll`, so `releaseCheckKnown` sees every sign-off); `tests/db/test_wp05_001_wt1_core.py` helpers (used by my route probes); `ui/e2e/ph05.spec.ts` helpers (copied into my browser probe); `.github/workflows/ci.yml` (ruff scope, openapi check, e2e set-up). `TASK_BRIEF.md` (known bug types), `DECISIONS.md` owner-answer sections only, review r2 rows PR-006/007/008 only, `RESULT_r3.md` (read after my runs and probes, to check its claims) and `RESULT_r2.md` §3.2 header (how the local two-process e2e stack was started, as the coordinator directed) |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** |

Test policy (ADR-091): targeted tests only, as listed below; the full suite was **not** run (CI on the pull request).

## Validation runs (quoted)

Own PostgreSQL 16 cluster (`/usr/lib/postgresql/16/bin`, port 55633, socket `/tmp/rev3pg`), `PYTHONPATH=/tmp/rev3-fix1/src`.

| # | Command | Real output |
|---|---|---|
| 1 | Full suite | Not run (ADR-091 targeted policy; CI on the PR) |
| 1a | `pytest -n 6 -m "not serial"` over `tests/db/test_ph05_stage_r1_fix1.py`, `tests/api/test_ph05_stage_r1_fix1_contract.py`, `tests/db/test_ph05_api.py`, `test_ph05_contract.py`, `test_wp05_001_core_fix1.py`, `test_wp05_001_wt1_core.py`, `test_wp05_002_standards_api.py`, `tests/api/test_ph05_a1_contract.py`, `tests/contracts`, `tests/golden` | `1249 passed, 9 skipped, 6 warnings in 107.07s` |
| 1b | same DB files `-m serial` | `121 deselected` (none of them is serial) |
| 1c | `pytest -rs tests/contracts tests/golden` | `1085 passed, 9 skipped`; the 9 skips: `shallow checkout without the complete S4-… history` |
| 1d | `ui`: `npx tsc --noEmit`; `npx eslint .`; `npx vitest run` | tsc exit 0; eslint no output; `Test Files 8 passed (8)`, `Tests 215 passed (215)` |
| 1e | e2e, all specs, fresh two-process local stack (my scripts `/tmp/rev3e2e/*.sh`, ports 18080/18081, CI set-up commands, Chrome channel) | `8 passed (59.1s)` (design 4, ph05 3, workspace 1) |
| 2 | `ruff check src tests migrations tools` (CI scope); `ruff check spikes` | `All checks passed!`; `All checks passed!` (`ruff check .` reports 49 errors, all in `docs/architecture/build`, `worksheets`, `tasks/S3-entry` — outside the CI scope and outside this change set) |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | Register IDs: duplicates over every row table of `register_data.py` | `ADR 94 dups: []`, `OPEN 158 dups: []`, `RECON 122 dups: []`, … all `[]` |
| 5 | `alembic heads` | `0031 (head)`; no migration in this change set |

## Known bug types (from the brief)

The change set touches only the gate's sign-off rule (K1's NO_INDEPENDENT_APPROVAL line goes through the new `_needed`).
All shared tests K1–K4, K6 pass (run 1a); K5 passes in vitest and e2e (runs 1d, 1e).

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| K1 | `test_k1_the_writer_of_an_asil_change_is_an_author_and_never_its_reviewer_or_approver` (+ `test_p5_…`) | pass | `_blockers`: `if "APPROVER" in needed[item] and False and not st.approved_by("APPROVER"):` (the changed line; no NO_INDEPENDENT_APPROVAL ever) | Yes — `3 failed, 27 passed` (first: `test_k1_the_writer_of_an_asil_change…`) |
| K2–K6 | as in the brief | pass | not re-planted: no code of these types changed since r2 | — |

## Probes (P1…P8, `tasks/README.md`)

Route probes: throwaway `tests/db/test_zz_rev3_probes.py` in my worktree (not in the change set), one FastAPI app per user
over the real routes on my cluster. A helper `agree()` checks, for every sign-off: a **marked** sign-off
(`needed_for_release && APPROVED && !stale && !counts_now`, the page's `signOffNotCounting`) has its gate line
(NO_INDEPENDENT_APPROVAL for APPROVER, NO_SAFETY_APPROVAL for SAFETY_MANAGER) naming that item, and a needed sign-off
that counts has none. Browser probes: throwaway `ui/e2e/zz_rev3.spec.ts` against my two API processes. Tuples are
`(key, role, decision, stale, counts_now, needed_for_release)`.

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P3 / P8 ASIL matrix | One Mode B design, six requirements tagged QM, ASIL_A, ASIL_B, ASIL_C, ASIL_D, no ASIL, plus one **untagged** requirement; reviewer R, approver AP (AUTHOR+APPROVER), safety manager SM (AUTHOR+SAFETY_MANAGER) sign every item; then SM edits every item and back; AP edits ASIL_C and the untagged one and back | before: SM `needed` False on QM, on no-ASIL, on untagged; True on A–D; `blockers=['UNTAGGED', 'ASIL_MISSING']`, `bad=[]`. After: `('REQ-R3-00','SA','APP',False,False,False)` (QM), `('REQ-R3-05','SA','APP',False,False,False)` (no ASIL), `('REQ-R3-UT','AP','APP',False,False,True)`, `('REQ-R3-03','AP','APP',False,False,True)`; blockers `NO_SAFETY_APPROVAL` for REQ-R3-01/02/03/04 (ASIL_A…D) only, `NO_INDEPENDENT_APPROVAL` for REQ-R3-03 and `REQ-R3-UT`; `bad=[]` | No |
| P6 superseded / rejected / round 2 | ASIL_B item: AP signs, then edits and back (AP mark); a second approver records a newer APPROVER **REJECTED**, then a newer APPROVED; round 2 recorded; a round-2 sign-off then the author changes the item | edited: `[('AP','APP',False,False,True),('SA','APP',False,True,True)]`, `['NO_INDEPENDENT_APPROVAL']`; newer REJECTED: old AP `needed` False, REJ `(…False,False,True)`, `['NO_INDEPENDENT_APPROVAL', 'APPROVAL_REJECTED']`; newer APPROVED: `blockers=[]`; round 2: every round-1 record `needed` False, `['NO_INDEPENDENT_APPROVAL', 'NO_SAFETY_APPROVAL']`; stale: `('AP','APP',True,False,True)`, `['REVIEW_STALE']` — no mark, `bad=[]` at every step | No |
| P1 UNKNOWN, variant history | Pre-0029 UNKNOWN design (FIXTURE, superuser) on a Mode A variant; author's own review, other person signs. Then the **variant** is switched to Mode B through `PUT /variants/{id}/compliance-profile`, then back to Mode A with `decision_ref` (so "has been Mode B"); then the **revision** is set to GENERAL_PE through `PUT /revisions/{id}/compliance-profile` | variant A: `(…False,False,False)`, `[]`; variant now B: `(…False,False,True)`, `['PROFILE_UNKNOWN', 'UNTAGGED', 'NO_INDEPENDENT_APPROVAL']`; variant back to A (ever B): still `True`, same blockers; revision set GENERAL_PE: `200`, `(…False,False,False)`, `[]`; `bad=[]` throughout | No — UNKNOWN is gated exactly where `platform.revision_mode_b` is; never defaulted, never null |
| P8 page vs gate, browser | Mode B ASIL_B variant, real two-process stack: QM item and ASIL_B item, second person reviews and signs APPROVER + SAFETY_MANAGER on both, then edits both and back | `BLOCKERS ["NO_INDEPENDENT_APPROVAL: V-REQ REQ-R3-B …","NO_SAFETY_APPROVAL: V-REQ REQ-R3-B (ASIL_B) …","NO_INDEPENDENT_APPROVAL: V-REQ REQ-R3-QM …"]`; Reviews page QM: `"Approved Sign-off does not count now APPROVER …"`, `"Approved SAFETY_MANAGER …"` (no mark); ASIL_B: both rows marked; round note "…no longer counts as independent for the Mode B release gate"; board `REQ-R3-QM … QM Approved Not independent now Sign-off does not count now` | No — screen and blocker list agree per row |
| P1 / N-17 browser | UNKNOWN design of a never-Mode-B variant (FIXTURE profile NULL), tagged QM, author reviews own item, the second person signs | `UAPPROVAL false false`, `UBLOCKERS []`, `UMARKS 0`; form: "The latest round is not independent. An approval resting on it would not count for a Mode B release check; …"; `UGATEWORDS 0` ("Mode B release gate" nowhere) | No |
| P2 invalid | No new input (derived response field only) | — | n/a |
| P4 freeze / replay | `ApprovalOut` is used only by `routes/compliance.py` `_approval` (list and create response); no lockfile, hash or snapshot holds it | `grep -rn "ApprovalOut\|needed_for_release" src` → models, compliance routes, review, vmodel only | n/a |
| P5 old data | No migration; the field is derived on read | — | n/a |
| P7 contract additivity | `git diff 2d9ac9d..HEAD -- contracts/openapi/peep-api.v1.json` | only: `counts_now` description extended; new property `needed_for_release` (`type: boolean`); `"needed_for_release"` added to `ApprovalOut.required`. `ApprovalOut` is response-only | No — additive (a new required **response** field; no request schema, enum or existing field changed) |

## Planted defects (reviewer's own; each alone in a fresh `git archive f0acdbd` copy)

Python: `pytest -q -x -n 4` over `test_ph05_stage_r1_fix1.py`, `test_ph05_stage_r1_fix1_contract.py`, `test_ph05_api.py`,
`test_wp05_001_wt1_core.py`, `test_wp05_001_core_fix1.py`, `test_ph05_a1_contract.py` (Y10 also `tests/contracts`).
UI: `npx vitest run src/wt3.ph05.test.tsx src/wt3.a1.contract.test.ts`. Driver `/tmp/rev3plantdrv/plant.py`.

| # | Defect planted (one line, alone in a copy) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| Y1 | `_needed`: `if not mode_b: return {}` removed (needed in Mode A / never-B UNKNOWN) | Python | KILLED | `test_pr007_the_sign_off_roles_the_release_gate_needs` |
| Y2 | `sign_off_roles`: SAFETY_MANAGER also for `QM` | Python | KILLED | `test_pr007_the_sign_off_roles…`, `test_pr007_no_sign_off_is_needed…` |
| Y3 | `reads`: without `newest.id == a.id` | Python | KILLED | `test_n15_a_safety_manager_who_changes_the_content_and_back_alone_stops_counting` |
| Y4 | `_counted`: `needed_for_release` without `st.reads(a)` | Python | KILLED | `test_pr007_a_safety_manager_sign_off_the_release_check_does_not_need…` |
| Y5 | `_counted`: `a.subject_id in needed` instead of the role check | Python | KILLED | `test_pr007_a_safety_manager_sign_off…` |
| Y6 | `sign_offs_needed`: `_needed(True, …)` (UNKNOWN taken as Mode B) | Python | KILLED | `test_pr007_no_sign_off_is_needed_where_the_release_check_does_not_apply` |
| Y7 | `_needed`: `asil.get(item, "ASIL_D")` (untagged requirement needs SM) | Python | KILLED | `test_pr007_the_sign_off_roles…` |
| Y8 | `_counted`: `needed.get(a.subject_id, ("APPROVER",))` | Python | KILLED | `test_pr007_no_sign_off_is_needed…` |
| Y9 | `sign_offs_needed`: tags replaced by `[]` | Python | KILLED | `test_pr007_a_safety_manager_sign_off…` |
| Y10 | `ApprovalOut.needed_for_release`: `Field(default=False, …)` (not required) | Python + contracts | KILLED | `test_pr007_approval_out_requires_needed_for_release` |
| Y11 | `_blockers`: SM line skipped for ASIL_B (`and tags[item].asil != "ASIL_B"`) | Python | KILLED | `test_pr002_a_reviewer_who_writes_the_asil_after_reviewing…` |
| U1 | `signOffNotCounting` without `a.needed_for_release` | vitest | KILLED | "N-15: Mode A shows no 'does not count' mark" (5 failed) |
| U2 | `signOffNotCounting` without `!a.stale` | vitest | KILLED | "PR-008 (i): a stale sign-off gets the stale mark…" (2 failed) |
| U3 | `signOffNotCounting` without `decision === "APPROVED"` | vitest | KILLED | "N-15: a REJECTED sign-off gets no 'does not count' mark" |
| U4 | `releaseCheckKnown`: `rules !== "A"` | vitest | KILLED | "N-17: an UNKNOWN design says 'would not count'…" |
| U5 | `releaseCheckKnown`: `rules === "B"` only | vitest | KILLED | same |
| U6 | `notIndependentNow`: `if (!seen)` (first round in list order) | vitest | KILLED | "PR-008 (ii): the board takes the latest round, with rounds in PEEP's order" |
| U7 | `StageBoard`: `known = true \|\| …` | vitest | KILLED | "N-17: on a Mode A board the 'Not independent now' mark says…" |
| U8 | `ReviewPanel`: `releaseCheckKnown(p.rules, approvals)` (this work product's sign-offs instead of the design's) | vitest | **SURVIVED** | — (`Tests 84 passed (84)`) → PR-010 |
| U9 | `gateWords`: condition inverted | vitest | KILLED | "A-18: a round with a declared author is never independent…" (3 failed) |
| U10 | `Round` note: `{!known ?` | vitest | KILLED | "N-17: Mode A says what would hold…" (2 failed) |
| U11 | `StageBoard`: `notCounting = new Set()` | vitest | KILLED | "N-15: the board marks an Approved work product…" |
| U12 | `Reviews.tsx`: `notCounting = new Set()` | vitest | KILLED | "N-15: Mode B, a sign-off the gate no longer counts is marked…" (2 failed) |

23 plants: 22 KILLED, 1 SURVIVED (U8, text-only path).

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| RESULT_r3 §3.3 R1 (`sign_off_roles`: SM for any ASIL, `asil is not None`) | `KILLED`, `test_pr007_the_sign_off_roles_the_release_gate_needs` first (`4 failed, 19 passed`) | Yes |
| RESULT_r3 §7 N4 (sign-off form warning `gateWords(true)`) | `KILLED`, "N-17: an UNKNOWN design says 'would not count'…" (`1 failed \| 83 passed`) | Yes |
| RESULT_r3 §3.2 P6 (after round 2 the round-1 SM sign-off is not needed; NO_INDEPENDENT_APPROVAL + NO_SAFETY_APPROVAL) | my P6 probe: round 2 → every round-1 record `needed` False, `['NO_INDEPENDENT_APPROVAL', 'NO_SAFETY_APPROVAL']` | Yes |

Other claims checked: §4 `Tests 215 passed (215)` and e2e `8 passed` reproduce (runs 1d, 1e); register rows RC-208 and
OI-223 present once each (run 4).

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-PH-05-STAGE-R1-FIX1-005 | OBSERVATION | CI `stack` job | Container path of the browser test still not runnable here (Docker Hub blocked); local two-process run passes | run 1e `8 passed` | Check the `stack` job on the pull request before merge | r1 PR-005 | STILL_OPEN (CI only) |
| PR-PH-05-STAGE-R1-FIX1-006 | — | `register_data.py` OI-223; `T_governance.md`; `Open_issues.csv`; DECISIONS N-12 note | Owner answer (a) built as a register row, KNOWN LIMIT, no code change. The row states reach (PH-05 test databases), cause, and options (b)/(c) | `git diff` shows OI-223 in register, CSV, T_governance; no change under `migrations/` or `src/peep/revision/trace.py` | — | r2 PR-006 | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R1-FIX1-007 | — | `vmodel._needed` / `sign_offs_needed`; `review._counted` / `SubjectState.reads`; `ApprovalOut.needed_for_release`; `shared.tsx` `signOffNotCounting` | Owner answer (a) built: the gate's NO_INDEPENDENT_APPROVAL / NO_SAFETY_APPROVAL lines and the field use one rule (`_needed`, `reads`). I found no disagreement across QM / ASIL A–D / no ASIL / untagged, UNKNOWN on never-B, now-B and formerly-B variants, a revision set to Mode A, superseded, REJECTED, round-2 and stale records, through the routes and in the browser | probes P3/P8, P6, P1, browser P8 (`bad=[]` at every step); 11 Python and 4 UI plants on this logic KILLED | — | r2 PR-007 | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R1-FIX1-008 | — | `ui/src/wt3.ph05.test.tsx` | The three r2 survivors now have tests: stale sign-off (U2), first round in list order with rounds oldest first (U6), Mode A / not-needed mark (U1) — all KILLED in my copies | plants U1, U2, U6 | — | r2 PR-008 | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R1-FIX1-010 | MINOR | `ui/src/components/ph05/ReviewPanel.tsx` line `const known = releaseCheckKnown(p.rules, p.approvals);` | No test pins that the review panel decides the N-17 wording from the **design's** sign-offs (its comment: "the design-wide answer, all sign-offs"). A plant that uses only the open work product's sign-offs passes every test. Effect if it happened: on an UNKNOWN design of a Mode B variant, a work product with no sign-off yet would get "would not count for a Mode B release check" instead of "does not count for the Mode B release gate" — still true, text only | U8 `SURVIVED`, `Tests 84 passed (84)` | Add one vitest case: an UNKNOWN design whose **other** work product has a needed sign-off; the open work product (no sign-off, latest round not independent now) shows the "Mode B release gate" wording. Can go into the PR commit without another review round | — | NEW |
| PR-PH-05-STAGE-R1-FIX1-011 | OBSERVATION | `shared.tsx` `releaseCheckKnown` | The page can tell more often than it now does. On an UNKNOWN design the release-blocker list has `PROFILE_UNKNOWN` exactly when the release check applies (`_blockers` adds it whenever `mode_b` and the profile is None). So an UNKNOWN design of a Mode B variant with no needed sign-off yet says "would not count for a Mode B release check" although the check applies. The wording stays true and matches N-17 (a) ("where the page cannot tell"); no change needed | P1: `unknown, variant now B` → `['PROFILE_UNKNOWN', …]`; P1 never-B → `[]` | None required. If more exact wording is wanted later: `known = rules === "B" \|\| board.release_blockers.length > 0 \|\| approvals.some(needed)`; no contract change | — | NEW |
| PR-PH-05-STAGE-R1-FIX1-012 | OBSERVATION | commit `e01eaeb` | The N-17 code is in a commit whose whole message is `wip N-17`: no increment prefix and no statement of the tests run (CLAUDE.md commit rules). The next commit `f0acdbd` (records only) names the tests and refers back to it, so the information exists, but `e01eaeb` alone does not meet the rule | `git log -1 --format=%B e01eaeb` → `wip N-17`; `git show --stat f0acdbd` → three files under `tasks/` | When the pull request is opened, squash `e01eaeb` into `f0acdbd` or reword it (owner's merge choice); no code change | — | NEW |

No CRITICAL or MAJOR finding. Counts in this round: MINOR 1 (new), OBSERVATION 3 (two new, one carried over), 3 verified closed.

## Acceptance-criteria check (focused scope)

| AC | Status | Note |
|---|---|---|
| PR-007 (a): mark only for sign-offs the check needs, only where it applies; screen and check agree | MET | probes P3/P6/P1, browser P8; plants Y1–Y11, U1–U3, U11–U12 |
| PR-006 (a): register row, no code change | MET | OI-223; no code in the diff for it |
| PR-008: tests kill the three page plants | MET | U1, U2, U6 KILLED |
| N-16: field `needed_for_release` (APPROVED name) | MET | contract, model, `api.ts`, tests |
| N-17 (a): "would not count for a Mode B release check" where the page cannot tell; text only | MET | browser P1 (`UGATEWORDS 0`); U4, U5, U7, U9, U10 KILLED; no contract change for N-17 (its code commit `e01eaeb` touches `ui/src` only) |
| Contract change additive only | MET | P7 |
| UNKNOWN never treated as Mode B, never defaulted | MET | P1 variant-history probe; values always boolean, decided by `platform.revision_mode_b` |
| Tests, ruff, OpenAPI, registers, migration head | MET | runs 1a–5 |

## Validation-claims check

RESULT_r3's runs and plant tables reproduce where I re-ran them (R1, N4, P6, vitest 215, e2e 8). It correctly says the
full suite and the CI `stack` job did not run here. No claim without evidence found.

## Items the reviewer could not verify

- The CI `stack` job (Docker compose, `app2` container): Docker Hub blocked; only the local two-process stand-in ran.
- The full suite (ADR-091: CI on the pull request).

## Decisions the reviewer believes need the owner

None blocking. One optional point, ready for a card if wanted:

- **The small test gap PR-010.** One page-wording path has no test (which sign-offs the review panel uses to choose
  "does not count" or "would not count"). The screen is right today; only a future change could break it unnoticed.
  Options: (a) add the one test case in the pull-request commit, no further review (recommended: a few lines);
  (b) leave it and record it as an observation.
