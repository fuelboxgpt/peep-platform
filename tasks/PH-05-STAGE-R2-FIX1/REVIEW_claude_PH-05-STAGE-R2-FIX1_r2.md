# Review — PH-05-STAGE-R2-FIX1 — DELIVERABLES — round 2 (focused)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061, DR-074); 2026-12-18 |
| Reviewed branch / commit | `task/PH-05-STAGE-R2-FIX1` at `e98ea88` (fix round on `dd5fddb`; base `origin/main` `0725bd3`). Fix round `git diff dd5fddb e98ea88`: 14 files, 319 insertions, 19 deletions (of these, 239 lines are the r1 review files; the rest is one new pytest, one upgrade-test extension, one vitest case, records) |
| Inputs read | The fix-round diff in full; round 1 `REVIEW_claude_PH-05-STAGE-R2-FIX1_r1.md` (the findings to close); changed files: `tests/db/test_ph05_stage_r1_fix1.py` (new `test_k1_an_approver_who_writes_the_asil_after_the_round_…`, `test_p5_…` in full), `ui/src/wt3.ph05.test.tsx` (new board case; `round()` fixture), `docs/adr/ADR-095-…md` §4, `register_data.py` RC-206 / ADR-095 rows and the rebuilt csv / md / xlsx, `tasks/PH-05/OWNER-ANSWERS-R1.md` A-61 and pointer line, `STATUS.md`. Files the changes touch: `src/peep/workflow/review.py` `create_approval`, `_independence` (code the new K1 test pins); `migrations/sql/0031_ph05_stage_r1_fix1.sql` backfill (pinned by `test_p5_…`); `ui/src/components/ph05/StageBoard.tsx`, `shared.tsx` `notIndependentNow`, `ui/src/pages/Reviews.tsx` (rendered by the new vitest case); `tests/db/test_wp05_001_wt1_core.py` (helpers the new test and the probes import); `tasks/WP-05-001-CORE-FIX1/DECISIONS.md` N-06 and `tasks/PH-05-STAGE-R1-FIX1/DECISIONS.md` N-13 (the decisions finding 003 is about); `docs/architecture/registers/build_registers.py` (sync check); `tasks/templates/REVIEW_TEMPLATE.md`. `RESPONSE_r1.md` read only after the runs below were written down |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** — round-1 findings 001…004 VERIFIED_CLOSED by re-planting; one new MINOR (a test gap in pre-existing backfill code, not a regression); no CRITICAL or MAJOR open |

Method: as round 1. Plants made one at a time in the working tree of the checked-out branch (the editable install the
tests import) by an exact-text replace that had to match once; run; restored with `git checkout -- <file>`; `git status`
clean after each. Python plants: `nice pytest -q -n 2 tests/db/test_ph05_stage_r1_fix1.py`. UI plants: `npx tsc --noEmit`
then `npx vitest run src/wt3.ph05.test.tsx`. Probes from a temporary `tests/db/test_zz_reviewer_probe_tmp.py` (FIXTURE
data, through the HTTP API), deleted afterwards. PostgreSQL 16 at `host=/tmp/pg port=5544`, `PEEP_REQUIRE_DB=1`.

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | full suite once | **Not run here** (coordinator's instruction: 2 CPUs, CI runs it, ADR-091). Instead: `nice pytest -q -n 2 tests/db/test_ph05_stage_r1_fix1.py` → `27 passed, 2 warnings in 16.86s` (`-m serial`: none selected); `nice pytest -q -n 2 tests/contracts tests/golden` → `1092 passed, 2 skipped, 2 warnings in 44.12s`; `npx tsc --noEmit` → `tsc=0`; `npx vitest run src/wt3.ph05.test.tsx` → `Tests 71 passed (71)`; full `npx vitest run` → `Test Files 8 passed (8)`, `Tests 218 passed (218)`; `python3 tools/dashboard/status.py /tmp/dash-rev2` → exit 0 |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates | `ADR [] OPEN [] RECON []` |
| 5 | migration chain, one head | `0031_…py` `down_revision = "0030"`; no migration added (last file `0031_ph05_stage_r1_fix1.py`) |
| 6 | registers in sync | `build_registers.py` in a `git archive HEAD` copy: `build=0`; `T_governance.md`, `Y_appendix_A.md`, every `csv/*.csv` byte-identical to the branch; `PEEP_Registers.xlsx` cell values `sheets 13 diffs 0` |

## Known bug types (from the brief) and round-1 plants re-planted

| KB / r1 finding | Shared test | Result on the branch | Planted defect | Caught? |
|---|---|---|---|---|
| N30 as worded in stage review §5.3 (r1 001) | new `test_k1_an_approver_who_writes_the_asil_after_the_round_is_refused_by_the_service` | pass | `create_approval`: `authors = set(trace.authors(c, revision, subject_id))` → `authors = set()` (only the round's stored authors checked) | **KILLED** — `1 failed, 26 passed`, the new test; failure reason `KeyError: 'details'` (the database refused, the service did not: the test fails for the right reason) |
| N30 author's form | both K1 tests | pass | `if approver in authors:` → `if False:` | KILLED — `2 failed, 25 passed` (both K1 tests) |
| UG on the board alone, U01 (r1 002) | new vitest "FND-021: the board gives no 'not independent now' mark to a latest round that never was independent" | pass | `StageBoard.tsx`: `notIndependentNow((rounds ?? []).map((r) => ({ ...r, independent: true })))` | **KILLED** — `tsc=0`; `1 failed | 70 passed (71)`, the new case |
| UG in the shared helper | both FND-021 vitest cases | pass | `shared.tsx`: `.filter((r) => !r.independent_now)` | KILLED — `2 failed | 69 passed (71)` (Reviews page case and the new board case) |
| UG on the Reviews page alone, U02 | Reviews-page FND-021 case | pass | `Reviews.tsx`: same forced `independent: true` | KILLED — `1 failed | 70 passed (71)` |
| N05 / R02 SUPERSEDED (r1 004) | `test_p5_an_upgrade_from_0030_…` (SUPERSEDED design added) | pass | 0031 backfill `WHERE d.state NOT IN ('REJECTED', 'SUPERSEDED')` | **KILLED** — `1 failed, 26 passed`, `test_p5_…` |
| N05 as in §5.3 | same | pass | `WHERE d.state NOT IN ('REJECTED', 'IN_REVIEW')` | KILLED — `1 failed, 26 passed` |

N04, N07, N08, N33 were killed in round 1 and their tests and code are unchanged by the fix round (diff stat); not
re-planted.

## Probes (P1…P8, `tasks/README.md`)

| Probe type | What was tried (inputs differ from the author's and round 1) | Real output | Defect? |
|---|---|---|---|
| P3 / P8 (Q1) | Mode B; ASIL_B requirement by the stack user; round by a REVIEWER; a new user with AUTHOR + SAFETY_MANAGER then **raises** the ASIL to ASIL_C and signs off as **SAFETY_MANAGER** (the new test uses APPROVER and a lowering) | `Q1 ['687b974f-…'] False REVIEW_INDEPENDENCE_VIOLATION {'user': '0a4acf42-…', 'subject': 'caed4fc9-…'}` (not among the round's authors; refused by the service). Under the N30 §5.3 plant: `… REVIEW_INDEPENDENCE_VIOLATION None` (the database refuses, no service `details`) | No: the service check covers the SAFETY_MANAGER role too |
| P1 (Q2) | Positive control: Mode B, QM requirement, independent round, a plain APPROVER (never an author) signs | `Q2 APPROVED True True` (`decision`, `counts_now`, `needed_for_release`) | No: the check does not refuse a non-author |
| P7 (records) | `grep` for PROPOSED around ADR-095 N-06 and RC-206 / N-13 in `docs/` and the registers | ADR.csv and T_governance.md: `N-01...N-06 of WP-05-001-CORE-FIX1 APPROVED`; Reconciliation.csv: RC-206 `field name and wording APPROVED (owner …, A-61: N-13)`, RC-207 `field name and wording PROPOSED` (correct, as r1 006), RC-208 APPROVED (N-16). ADR-095 §4 line 43–44 keeps the old sentence "These stay PROPOSED … N-06 stays PROPOSED" followed by the dated A-61 note, under the new heading "all APPROVED" | No (see observation 007) |

P2, P4, P5, P6: not applicable beyond the above (no product code or migration changed in this round).

## Planted defects (reviewer's own, at least 10)

| # | Defect planted (one line, alone) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| P01 | `create_approval` `authors = set()` (N30 §5.3 form) | stage file | KILLED | `test_k1_an_approver_who_writes_the_asil_after_the_round_…` |
| P02 | `create_approval` `if approver in authors:` → `if False:` | stage file | KILLED | `test_k1_the_writer_of_an_asil_change_…` |
| P03 | `raise _independence(approver, subject_id, …)` → `(approver, review_id, …)` (wrong `details.subject`) | stage file | KILLED | both K1 tests |
| P04 | `authors = set(trace.authors(…)) - {approver}` (service drops the approver from the authors now) | stage file | KILLED | `test_k1_an_approver_who_writes_the_asil_after_the_round_…` |
| P05 | 0031 backfill skips SUPERSEDED (r1 R02) | stage file | KILLED | `test_p5_…` |
| P06 | 0031 backfill skips IN_REVIEW (N05) | stage file | KILLED | `test_p5_…` |
| P07 | 0031 backfill `WHERE d.state IN ('DRAFT', 'FROZEN')` | stage file | KILLED | `test_p5_…` |
| P08 | 0031 backfill `WHERE true` (REJECTED included: the upgrade aborts) | stage file | KILLED | `test_p5_…` |
| P09 | 0031 backfill `SELECT DISTINCT ON (x.entity_id) …` (one ASIL writer per item; a second writer of the same item's ASIL gets no author row) | stage file | **SURVIVED** (`27 passed`) | — (PR-…-008) |
| P10 | `StageBoard.tsx` forced `independent: true` (U01) | wt3.ph05 vitest | KILLED | "FND-021: the board gives no …" |
| P11 | `shared.tsx` `.filter((r) => !r.independent_now)` (UG) | wt3.ph05 vitest | KILLED | both FND-021 cases |
| P12 | `Reviews.tsx` forced `independent: true` (U02) | wt3.ph05 vitest | KILLED | Reviews-page FND-021 case |
| P13 | `StageBoard.tsx` `{false && notNow && <NotIndependentNowBadge …/>}` (board never marks) | wt3.ph05 vitest | KILLED | "PR-002: the board marks an Approved work product whose latest round is not independent now" (3 failed) |
| P14 | `shared.tsx` latest round `r.round < seen.round` (earliest round taken) | wt3.ph05 vitest | KILLED | "PR-002: the board marks …" (3 failed) |

Not counted: R14 (backfill `NOT EXISTS` without `a.basis = 'ASIL_CHANGED'`, i.e. no ASIL_CHANGED row for a writer who
already has another author row) survived (`27 passed`) but is equivalent for independence (the user is an author either
way); only the basis label of the record differs. U06 (board filter on `independent_now` alone, without the helper)
failed the type check (`tsc=2`, unused import) and was not re-planted.

**14 valid own plants: 13 KILLED, 1 SURVIVED (P09).** All round-1 surviving plants (N30 §5.3, U01, R02) now KILLED.

## Author's pre-hand-over check re-run

| Author entry (`RESPONSE_r1.md`) | Re-run result | Reproduces? |
|---|---|---|
| 001: plant "`authors = set()` before the round union": KILLED; the coarser form still KILLED | P01 `1 failed, 26 passed`; P02 `2 failed, 25 passed` | Yes |
| 002: U01 KILLED; full vitest 218 passed; tsc 0 | P10 `1 failed | 70 passed (71)`; full vitest `218 passed (218)`; `tsc=0` | Yes |
| 004: R02 KILLED | P05 `1 failed, 26 passed` | Yes |
| Also: ruff pass; stage file 27 passed; contracts + golden 1092 passed, 2 skipped; dashboard generator ran | runs 1–2 | Yes |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-PH-05-STAGE-R2-FIX1-001 | MAJOR | `tests/db/test_ph05_stage_r1_fix1.py` | N30 as worded in §5.3 now caught: the new test has an approver who writes the ASIL after the round (not in `author_ids`) and asserts the service's `details` | P01 KILLED for the right reason (`KeyError: 'details'`); probe Q1 (SAFETY_MANAGER, raise) agrees | — | FND-021 (N30) | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R2-FIX1-002 | MINOR | `ui/src/wt3.ph05.test.tsx` | The board-local UG plant is now caught by the new V-model case | P10 KILLED; the case also asserts "Review accepted" is shown, so the absent mark is not vacuous | — | FND-021 (UG) | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R2-FIX1-003 | MINOR | ADR-095 §4, ADR-095 register row, RC-206, `OWNER-ANSWERS-R1.md` pointer line | Sweep completed: ADR-095 decision text and RC-206 say APPROVED with A-61; pointer line names RC-206, moves RC-208 to N-16 and OI-222 to N-01; registers rebuild identically | probe P7 grep; run 6 | — (residual wording: 007) | FND-022 b, FND-023 | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R2-FIX1-004 | MINOR | `test_p5_an_upgrade_from_0030_…` | A SUPERSEDED design with a tag change is in the upgrade test and must get its ASIL_CHANGED row (N-12) | P05 KILLED | — | FND-019 (N05 class) | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R2-FIX1-005 | OBSERVATION | `review.py` `create_approval` union with the round's stored authors | Unchanged; the author kept it as an observation | — | None | — | NEW in r1, no change required |
| PR-PH-05-STAGE-R2-FIX1-006 | OBSERVATION | records | Still correct after the fix round (RC-207 keeps PROPOSED for the field name; nothing new said APPROVED without an owner answer) | probe P7 | — | — | NEW in r1, no change required |
| PR-PH-05-STAGE-R2-FIX1-007 | OBSERVATION | `docs/adr/ADR-095-INSTALL-ROLES-SINGLE-USER.md` §4 lines 43–44 | The lead sentence "These stay PROPOSED until the owner decides them (… N-06 stays PROPOSED …)" is kept and followed by the dated A-61 note; the heading now says "all APPROVED". Read as dated history this is consistent (the author chose to keep the old sentence, as RESPONSE_r1 says); a reader skimming the sentence alone may take it as current | grep line 43–44 | Optional: start the sentence "These stayed PROPOSED until …" | FND-022 b | NEW |
| PR-PH-05-STAGE-R2-FIX1-008 | MINOR | `tests/db/test_ph05_stage_r1_fix1.py` `test_p5_an_upgrade_from_0030_…` (code pinned: `migrations/sql/0031_ph05_stage_r1_fix1.sql` backfill, built in PH-05-STAGE-R1-FIX1) | Every item in the upgrade test has exactly one tag-change writer, so a backfill that names only one ASIL writer per item (e.g. `DISTINCT ON (x.entity_id)`) passes. The built SQL is right (`NOT EXISTS` per user), so this is a test gap, not a product defect, and not a regression of this round; it is the same "backfill misses some tag-change writers" class as N05 / r1 004 | P09 SURVIVED (`27 passed`) | Add a second tag change on one item (another user, e.g. the approver, ASIL_B → ASIL_C) before `command.upgrade(cfg, "head")` and expect both ASIL_CHANGED rows. May be done here or in a later test task; the owner decides (below) | FND-019 (N05 class) | NEW |

## Acceptance-criteria check

| AC (brief scope) | Status | Note |
|---|---|---|
| 1 FND-019 (N04, N05) | MET | N05 and its SUPERSEDED sweep KILLED; multi-writer form open as MINOR 008 |
| 2 FND-020 (N07, N08) | MET | unchanged since r1 (KILLED there) |
| 3 FND-021 (N33, N30, UG) | MET | N30 in the §5.3 form and the board-local UG now KILLED |
| 4 FND-018 | MET | unchanged since r1 |
| 5 FND-022 a…f | MET | b completed (003 closed); a by the PH-05-TESTGAP review |
| 6 FND-023 | MET | |
| 7 FND-024 | MET (nothing to do) | |
| No product-code / migration change; registers in sync | MET | runs 5–6; fix-round diff stat |

## Validation-claims check

`RESPONSE_r1.md` and `STATUS.md` claim: ruff pass; stage file 27 passed; contracts + golden 1092 passed, 2 skipped;
vitest 218 passed; tsc 0; dashboard generator ran; plants N30 (as worded), R02, U01 KILLED. All reproduce (runs 1–2,
P01, P05, P10). No simulation or physical validation is claimed. Full pytest suite rests on CI.

## Items the reviewer could not verify

- The full pytest suite and the CI jobs (`stack` with the browser test): not run here, by instruction.
- The owner's chat answers themselves (A-60 … A-62) were taken as written in `OWNER-ANSWERS-R1.md`.

## Decisions the reviewer believes need the owner

1. **PR-…-008 (upgrade test does not hold two ASIL writers of one item).** Options:
   (a, recommended) add the second tag change to `test_p5_…` in this task before the PR — a few lines in one test, no
   product change, closes the gap while the context is fresh;
   (b) defer it to the next test task (e.g. with PH-05-TESTGAP review 001, already an open owner question) — the built
   backfill is correct today, so the risk is only that a later edit of 0031-style backfills goes uncaught.
