# Review — PH-05-STAGE-R2-FIX1 — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061, DR-074); 2026-12-18 |
| Reviewed branch / commit | `task/PH-05-STAGE-R2-FIX1` at `dd5fddb` (one commit on `origin/main` `0725bd3`); change set `git diff origin/main...HEAD`: 21 files, 264 insertions, 42 deletions |
| Inputs read | The change set and every changed file (the diffs in full; `tests/db/test_ph05_stage_r1_fix1.py` header, helpers and the changed tests; `ui/src/wt3.ph05.test.tsx` new case; `tasks/PH-05/OWNER-ANSWERS-R1.md` new section; the three `DECISIONS.md` diffs; ADR-092 and ADR-095 diffs and ADR-095 §4; the register rows changed). The brief `tasks/PH-05-STAGE-R2-FIX1/TASK_BRIEF.md`; its source `tasks/PH-05/STAGE-REVIEW-R2.md` §5 (incl. 5.3), §6, §9, §10; `CLAUDE.md`; `tasks/README.md`; `.claude/agents/task-reviewer.md`. Files the changes touch: `migrations/sql/0031_ph05_stage_r1_fix1.sql` and `migrations/versions/0031_…py` (code the new tests pin: `tr_auth_mode_once`, backfill); `src/peep/revision/vmodel.py` (`_untracked_content`, `_needed`, `_Gate`, `_blockers`, `sign_offs_needed` — pinned by the new K2 / PR-007 tests); `src/peep/workflow/review.py` `create_approval` (pinned by the new K1 assertion); `ui/src/components/ph05/shared.tsx` `notIndependentNow`, `StageBoard.tsx`, `ReviewPanel.tsx`, `ui/src/pages/Reviews.tsx` (callers of `notIndependentNow`, rendered by the new vitest case); `tests/db/test_wp05_001_wt1_core.py`, `tests/db/test_api.py` (helpers the new tests import); `docs/architecture/registers/build_registers.py` (register sync check). The author's `RESULT_r1.md` only after the runs below were written down |
| Outcome | **REWORK_REQUIRED** (one MAJOR: the shared test for bug type N30 does not catch N30 as the stage review planted it; three MINOR; two OBSERVATION) |

Method: plants were made one at a time in the working tree of the checked-out branch (`/home/claude/peep-platform`, the
editable install the tests import), each a single exact text replacement that matched once, run, then restored with
`git checkout -- <file>`; `git status` was checked clean after each. Python plants: `nice pytest -q -x -n 2` over
`tests/db/test_ph05_stage_r1_fix1.py` (wider sets where named). UI plants: `npx tsc --noEmit` and
`npx vitest run src/wt3.ph05.test.tsx` (full vitest where named). Probes ran from a temporary test file
`tests/db/test_zz_reviewer_probe_tmp.py` (FIXTURE data, through the HTTP API and the module roles), deleted afterwards.
PostgreSQL 16 at `host=/tmp/pg port=5544`, `PEEP_REQUIRE_DB=1`.

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | full suite once | **Not run here** (coordinator's instruction: 2 CPUs, the full suite runs in CI on the pull request, ADR-091). Instead: `nice pytest -q -n 2 -m "not serial" tests/db/test_ph05_stage_r1_fix1.py` → `26 passed, 2 warnings in 17.35s` (`-m serial`: `26 deselected`); `nice pytest -q -n 2 tests/contracts tests/golden` → `1092 passed, 2 skipped, 2 warnings in 43.01s`; `npx vitest run src/wt3.ph05.test.tsx` → `Tests 70 passed (70)`; `npx tsc --noEmit` → exit 0; `python3 tools/dashboard/status.py /tmp/dash-rev` → exit 0 |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates | `ADR [] OPEN [] RECON []` (Counter over `register_data.ADR`, `OPEN`, `RECON`) |
| 5 | migration chain, one head | `0031` `down_revision = "0030"`; no migration added by this task (next free 0032, as the brief says) |
| 6 | registers in sync | `build_registers.py` run in a `git archive HEAD` copy: `T_governance.md`, `Y_appendix_A.md` byte-identical to the branch; every `csv/*.csv` identical; `PEEP_Registers.xlsx` cell values: `sheets 13 diffs 0` |

## Known bug types (from the brief)

The brief names the seven survivors of stage review R2 §5.3 as the bug types. Each re-planted alone, as worded in §5.3:

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| N04 | `test_k3_an_account_stored_with_another_sign_in_mode_cannot_be_set_to_local` | pass | 0031 `tr_auth_mode_once`: `IF NEW.auth_mode IS DISTINCT FROM OLD.auth_mode AND NEW.auth_mode <> 'LOCAL_SINGLE_USER' THEN` | **KILLED** — `1 failed, 15 passed`, that test |
| N05 | `test_p5_an_upgrade_from_0030_…` (IN_REVIEW design added) | pass | 0031 backfill `WHERE d.state NOT IN ('REJECTED', 'IN_REVIEW')` | **KILLED** — `1 failed, 25 passed`, `test_p5_…` |
| N07 | `test_k2_every_untracked_kind_blocks_also_in_a_design_without_tags_or_requirements` | pass | `_untracked_content`: `AND e.kind <> 'NET_INSTANCE' AND NOT (e.kind = ANY (%s))` | **KILLED** — `1 failed, 24 passed`, that test |
| N08 | same | pass | `_blockers`: `for kind, n in (g.untracked if g.tags else ()):` | **KILLED** — `1 failed, 24 passed`, that test |
| N30 | `test_k1_the_writer_of_an_asil_change_…` (new `details` assertion) | pass | §5.3 wording: "the service checks the round's stored authors only, not the subject's authors now" — `create_approval`: `authors = set(trace.authors(c, revision, subject_id))` → `authors = set()` (the round's `author_ids` are still added) | **SURVIVED** — `26 passed`; also over `test_ph05_stage_r1_fix1.py test_wp05_001_wt1_core.py test_wp05_001_core_fix1.py test_ph05_api.py`: `92 passed`. **MAJOR, PR-…-001** |
| N30 (author's form) | same | pass | the whole service check off: `if approver in authors:` → `if False:` | KILLED — `1 failed`, `test_k1_the_writer_of_an_asil_change_…` |
| N33 | `test_pr007_the_sign_off_of_an_untagged_requirement_is_needed_for_release` | pass | `sign_offs_needed`: `_requirements(c, revision)` → `[]` | **KILLED** — `1 failed, 12 passed`, that test |
| UG | vitest "FND-021: a round that never was independent gets no 'not independent now' mark …" | pass | `shared.tsx notIndependentNow`: `.filter((r) => !r.independent_now)` | **KILLED** — `tsc=0`; `1 failed | 69 passed (70)`, that case |

Why N30 survives: in `test_k1_…` the approver `x` wrote the ASIL **before** the round, so `x` is already in the round's
stored `author_ids` (`assert set(rv["author_ids"]) == {stack.id, x.id}`); the service refuses with the same `details`
whether or not it reads the subject's authors now. Only an approver who becomes an author **after** the round tells the
two apart (probe Q1 below shows such a test kills the plant).

## Probes (P1…P8, `tasks/README.md`)

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P3 / P8 (Q1) | Mode B, QM design; requirement by A; round by reviewer R (`author_ids` = A only); approver AP then changes the requirement and back (nothing STALE), then signs as APPROVER | `round author_ids ['6f0b8f9a-…']` (AP not among them); `Q1 REVIEW_INDEPENDENCE_VIOLATION {'user': '<AP>', 'subject': '<req>'}`. With plant N30 (§5.3 form): `1 failed` | No (built code right); shows the missing test of PR-…-001 |
| P1 / P6 (Q2) | `peep_identity` UPDATE of the install account keeping `auth_mode` (`SET auth_mode = auth_mode, display_name = …`); then LOCAL → OIDC | `Q2 keep -> ('LOCAL_SINGLE_USER', 'fixture-renamed')`; `Q2 LOCAL->OIDC RECORD_IMMUTABLE` | No: same-value writes pass, both directions refused |
| P8 (Q3) | Mode A design with a structure and an untagged requirement; self-approval | `Q3 untracked kinds ['DESIGN_OBJECT', 'NET_INSTANCE', 'PORT_BINDING', 'PORT_INSTANCE', 'STAGE_CONFIGURATION']`; `Q3 blockers []`; `Q3 approval False False` (`counts_now`, `needed_for_release`) | No: no Mode B lines and nothing "needed" in Mode A |
| P8 (Q4) — A-60 against the code | Mode B; tag ASIL_B by A; X rewrites the tag (`V-SYS`, `SWE`, same ASIL_B), then reviews | `Q4 review by tag rewriter True ['<A>']` (independent, X not an author) | No: as A-60 and the new ADR-092 note say |
| P7 (Q5) | Registry classes of a Mode B design with a structure | `[('CONTENT','DESIGN_OBJECT',13), ('CONTENT','NET_INSTANCE',19), ('CONTENT','PORT_BINDING',1), ('CONTENT','PORT_INSTANCE',16), ('CONTENT','REQUIREMENT_REVISION',1), ('CONTENT','STAGE_CONFIGURATION',3)]` — the K2 test's expected set (5 kinds, `>= 2`) matches an independent count | No |

P2, P4, P5 (beyond the upgrade test re-run) and P6 refusal codes other than above: not applicable to a tests-and-records
change (no product code changed).

## Planted defects (reviewer's own, at least 10)

| # | Defect planted (one line, alone) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| R01 | 0031 `tr_auth_mode_once` fires only when `OLD.auth_mode = 'LOCAL_SINGLE_USER'` | stage file | KILLED | `test_k3_an_account_stored_with_another_sign_in_mode_cannot_be_set_to_local` |
| R02 | 0031 backfill `WHERE d.state NOT IN ('REJECTED', 'SUPERSEDED')` | stage file | **SURVIVED** (`26 passed`) | — (PR-…-004) |
| R04 | `_untracked_content` `… ORDER BY e.kind LIMIT 1` | stage file | KILLED | `test_k2_every_untracked_kind_…` |
| R05 | `_blockers` `for kind, n in g.untracked[:-1]:` | stage file | KILLED | `test_k2_every_untracked_kind_…` |
| R06 | `_needed`: `asil.get(item, 'ASIL_D')` (untagged requirement needs a SAFETY_MANAGER) | stage file | KILLED | `test_pr007_the_sign_off_of_an_untagged_requirement_…` (with an unhandled-error log line) |
| R07 | `sign_offs_needed`: `_needed(True, …)` (Mode A counted as Mode B) | stage file | KILLED | `test_pr007_no_sign_off_is_needed_where_the_release_check_does_not_apply` |
| R08 | `create_approval`: the round's stored `author_ids` no longer added (`authors |= …` → `pass`) | stage file; then with `test_wp05_001_wt1_core.py test_wp05_001_core_fix1.py test_ph05_api.py test_ph05_contract.py` | SURVIVED (`120 passed`) | — (pre-existing code; OBSERVATION PR-…-005) |
| R09 | `_blockers` `for kind, n in (g.untracked if g.requirements else ()):` | stage file | KILLED | `test_k2_every_untracked_kind_…` |
| U01 | `StageBoard.tsx`: `notIndependentNow((rounds ?? []).map((r) => ({ ...r, independent: true })))` (UG on the V-model board only) | `tsc` 0; `wt3.ph05` vitest; then the full vitest | **SURVIVED** (`70 passed`; full `217 passed (217)`) | — (PR-…-002) |
| U02 | the same in `Reviews.tsx` (UG on the Reviews page only) | `tsc` 0; vitest | KILLED | "FND-021: a round that never was independent …" |
| U03 | `ReviewPanel.tsx`: `{!r.independent` → `{false` (a never-independent round shown "Independent when recorded") | `tsc` 0; vitest | KILLED | "a round without a recorded author reads UNKNOWN", "FND-021: …" |

Not counted: R03 (`mutability_class IN ('CONTENT','RECORD','STRUCTURE')`) survived but is equivalent on every design the
tests build — probe Q5 shows the registry holds no non-CONTENT entities there, and the column's CHECK allows only
`CONTENT`/`RECORD`; first forms of U01/U02 failed the type check (unused import) and were re-planted in type-valid form.

**11 valid own plants: 8 KILLED, 3 SURVIVED (R02, R08, U01).** Known bug types: 7 of 8 plant forms KILLED; N30 in the
stage review's own wording SURVIVED.

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| N04 KILLED (`test_k3_an_account_stored_…`) | `1 failed, 15 passed`, same test | Yes |
| N07 KILLED (`test_k2_every_untracked_kind_…`) | `1 failed, 24 passed`, same test | Yes |
| N30 KILLED — "service-side … check of `create_approval` removed" | the author's form (check off) KILLED; the stage review §5.3 form ("checks the round's stored authors only") SURVIVED | The entry reproduces for the defect the author planted; it is not the defect §5.3 planted (PR-…-001) |
| Also: "26 passed", "1092 passed, 2 skipped", "70 passed", tsc 0 | as quoted in runs 1–2 | Yes |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-PH-05-STAGE-R2-FIX1-001 | MAJOR | `tests/db/test_ph05_stage_r1_fix1.py` `test_k1_the_writer_of_an_asil_change_…` (new `details` assertion) | The shared test for known bug type N30 does not catch N30 as stage review R2 §5.3 planted it ("the service checks the round's stored authors only, not the subject's authors now"). The approver in this test is already in the round's stored `author_ids`, so the service refuses with the same `details` either way. The test catches only the coarser defect "whole service check removed". FND-021 (N30) stays open. | Plant N30 (§5.3 form) `26 passed`; over four PH-05 test files `92 passed`. Probe Q1: an approver who becomes an author **after** the round gets the service's `details`, and that case fails under the plant (`1 failed`) | Add a case: round recorded while the approver is not an author; approver then edits the subject (and back, nothing STALE); approval refused with `details == {"user": <approver>, "subject": <id>}`. Re-plant both N30 forms | FND-021 (N30) | NEW |
| PR-PH-05-STAGE-R2-FIX1-002 | MINOR | `ui/src/wt3.ph05.test.tsx` new case "FND-021: a round that never was independent …" | FND-021 names the mark on "the board **and** Reviews page"; the new case renders the Reviews page only. UG planted in the shared helper is killed, but the same defect local to the V-model board (`StageBoard.tsx`) is not caught by any vitest case | U01 `70 passed`; full vitest `217 passed (217)`; U02 (same on the Reviews page) KILLED | Add the same `independent: false, independent_now: false` round to a V-model board case and assert no "Not independent now" | FND-021 (UG) | NEW |
| PR-PH-05-STAGE-R2-FIX1-003 | MINOR | `docs/adr/ADR-095-INSTALL-ROLES-SINGLE-USER.md` §4 (heading "Builder choices (PROPOSED …)" and note "N-06 stays PROPOSED"); `register_data.py` ADR-095 decision text ("Builder choices N-01...N-06 of WP-05-001-CORE-FIX1 PROPOSED", also in `ADR.csv`, `T_governance.md`, xlsx); RC-206 status ("field name and wording PROPOSED (N-13)"); `OWNER-ANSWERS-R1.md` pointer line ("A-61 in … RC-205, RC-208 …") | The FND-022 b / A-61 sweep is incomplete. After A-61 approves WP-05-001-CORE-FIX1 N-06 and fix-round N-13 as built, these places still say PROPOSED (the ADR-095 status line, now APPROVED, contradicts §4 of the same file). RC-208 was updated from N-16 (approved before this card), not from A-61, so the pointer line names it under the wrong answer. None says APPROVED without an owner answer; they understate. | `grep` of the named files at `dd5fddb` (quoted in this review's working notes: `ADR.csv:…Builder choices N-01...N-06 of WP-05-001-CORE-FIX1 PROPOSED`; RC-206 last column `… APPROVED; field name and wording PROPOSED (N-13)`) | Update ADR-095 §4 heading and note, the ADR-095 register decision text and RC-206 to A-61; move RC-208 in the pointer line to N-16. Rebuild the registers | FND-022 b, FND-023 | NEW |
| PR-PH-05-STAGE-R2-FIX1-004 | MINOR | `tests/db/test_ph05_stage_r1_fix1.py` `test_p5_an_upgrade_from_0030_…` | Same class as N05, not swept (tasks/README rule "sweep every instance of the same class"): decision N-12, now APPROVED by A-61, says "DRAFT, IN_REVIEW, FROZEN and SUPERSEDED designs get their rows"; the upgrade test holds DRAFT, IN_REVIEW, FROZEN and REJECTED, no SUPERSEDED, so a backfill that skips SUPERSEDED passes | R02 `26 passed` | Add a SUPERSEDED design with a tag change to the upgrade test | FND-019 (N05 class) | NEW |
| PR-PH-05-STAGE-R2-FIX1-005 | OBSERVATION | `src/peep/workflow/review.py` `create_approval` (`authors |= set(rv.author_ids)`) | Removing the union with the round's stored authors survives every PH-05 database test. Author rows are only ever added, so for DERIVED rounds the subject's authors now include the round's; the line matters only for DECLARED (pre-0029) rounds, where the database check still refuses. Pre-existing code, not in this task's scope | R08 `120 passed` over five PH-05 test files | None required; a later test could approve a DECLARED round by its declared author | — | NEW |
| PR-PH-05-STAGE-R2-FIX1-006 | OBSERVATION | records | Checked and correct: every new APPROVED word rests on an owner answer on record (A-60 … A-62 in `OWNER-ANSWERS-R1.md`; N-01, N-03, N-04, N-16 in the fix round's own answer sections); RC-207 rightly keeps "field name and wording PROPOSED" (N-15's answer chose the mark, not the name); OI-224 carries N-09; ADR-092 has the A-60 and 0031-head-comment notes (the cited test `test_n04_a_child_draft_keeps_the_parents_asil_writer_as_an_author` exists); `ci.yml` and the compose file no longer say PROPOSED; registers rebuild identically; no product code or migration changed (diff stat: tests, one vitest case, records, two comments) | runs 4–6; `git diff --stat` | — | FND-018, FND-022, FND-023 | NEW |

## Acceptance-criteria check

| AC (brief scope) | Status | Note |
|---|---|---|
| 1 FND-019 (N04, N05) | MET | both plants KILLED; SUPERSEDED not swept (PR-…-004) |
| 2 FND-020 (N07, N08) | MET | both KILLED; the expected set is read independently of the gate's query (probe Q5 agrees) |
| 3 FND-021 (N33, N30, UG) | PARTIAL | N33 KILLED; UG KILLED in the shared helper, board-local form survives (PR-…-002); N30 in the stage review's form SURVIVED (PR-…-001) |
| 4 FND-018 (ADR-092 note, A-53 row, A-60) | MET | note and row match A-60; probe Q4 confirms the code |
| 5 FND-022 a | MET by this reviewer's separate review of PH-05-TESTGAP (`tasks/PH-05-TESTGAP/REVIEW_claude_PH-05-TESTGAP_r1.md`) | — |
| 5 FND-022 b | PARTIAL | the listed words fixed; ADR-095 §4 and register text, RC-206 left (PR-…-003) |
| 5 FND-022 c, d, e, f | MET | OI-224; ADR-092 note; A-60 … A-62 and pointer line; STATUS DONE |
| 6 FND-023 statuses | MET | the three `DECISIONS.md` files match A-61; WP-05-003-UI N-05 CLOSED |
| 7 FND-024 | MET (nothing to do) | — |
| No product-code / migration change; registers in sync | MET | runs 5–6 |

## Validation-claims check

The result report and commit message claim 26 / 1092+2 / 70 passed, tsc 0, ruff pass and "7 plants all KILLED". The
counts reproduce. "N30 KILLED" holds for the plant the author made, not for N30 as the stage review defined it. No
simulation or physical validation is claimed. Full suite: rests on CI.

## Items the reviewer could not verify

- The full suite and the CI jobs (`stack` with the browser test) — not run here by instruction.
- The owner's chat answers themselves; A-60 … A-62 as written in `OWNER-ANSWERS-R1.md` and the brief were taken as given.

## Decisions the reviewer believes need the owner

None. The corrections are tests and record words within the owner's answers already given.
