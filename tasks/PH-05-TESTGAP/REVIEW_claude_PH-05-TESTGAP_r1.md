# Review — PH-05-TESTGAP — DELIVERABLES — round 1

**Written after the merge.** `PH-05-TESTGAP` was merged into `dev/PH-05` by PR #96 (merge `596442c`, 2026-12-17)
without a review file (stage review R1 FND-013 a, R2 FND-022 a). This review was run on 2026-12-18 on the code of
`main` at `0725bd3` (checked out as `task/PH-05-STAGE-R2-FIX1` `dd5fddb`, which changes no file under `src/` or
`migrations/` and not `tests/db/test_wp05_001_wt1_core.py`: `git diff origin/main HEAD -- src migrations
tests/db/test_wp05_001_wt1_core.py` is empty). It is written into the task folder by `PH-05-STAGE-R2-FIX1`.

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061, DR-074); 2026-12-18 |
| Reviewed branch / commit | Change set of PR #96: commit `d9a6454` ("PH-05-TESTGAP: tests for planted defects S12 and S18"), merged as `596442c` into `dev/PH-05` (`git diff 596442c^1 596442c`: `tasks/PH-05-TESTGAP/RESULT_r1.md` +50, `tests/db/test_wp05_001_wt1_core.py` +88). Run on `main` `0725bd3` |
| Inputs read | The change set in full (the two tests `test_tc_plt_577_…`, `test_tc_plt_578_…`). Source of the task: `tasks/WP-05-001-CORE/RESPONSE_r3.md` §4 rows S12, S18 and §5 item 2 (the task has no `TASK_BRIEF.md`; `RESULT_r1.md` names this source). Files the tests touch: `migrations/sql/0029_ph05_a1_core.sql` `wp2.tr_trace_link_writer_check` (S12's code; no later migration replaces it), `src/peep/components/selection.py` `_apply` (S18's code), `src/peep/revision/state_port.py` `require_author` (called there), `tests/db/test_wp05_001_wt1_core.py` helpers and `test_tc_plt_571_…` (the older test of the same trigger). `CLAUDE.md`, `tasks/README.md`, `.claude/agents/task-reviewer.md`. The author's `RESULT_r1.md` only after the runs below were written down |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** for the task's scope (S12 and S18 are both killed); one MINOR on the trigger the S12 test exercises (other conditions of the same check stay unpinned, one of them a Mode B AUTHOR bypass) — the task is merged, so it needs a follow-up, see "Decisions" |

Method: each plant one exact single-occurrence text replacement in the working tree (the editable install the tests
import), run, restored with `git checkout -- <file>`, `git status` checked after each. PostgreSQL 16 at
`host=/tmp/pg port=5544`, `PEEP_REQUIRE_DB=1`. Probes from a temporary test file, deleted afterwards.

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | full suite once | Not run here (coordinator's instruction; CI ran on PR #96 and on PR #104 into `main`, cited only). The touched file: `nice pytest -q -n 2 tests/db/test_wp05_001_wt1_core.py` → `47 passed, 2 warnings in 32.41s`; `-k "571 or 577 or 578"` → `3 passed` |
| 2 | `ruff check tests/db/test_wp05_001_wt1_core.py` (and `src tests migrations tools`) | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` (no contract change in this task) |
| 4 | register IDs: duplicates | none (this task adds no register row) |
| 5 | migration chain, one head | unchanged by this task (head `0031` on `main`) |

## Known bug types (from the source)

| KB | Shared test | Result on `main` | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| S12 (R3: "copied link need not come from the parent revision") | `test_tc_plt_577_a_copied_link_repeats_a_link_of_the_parent_revision_only` | pass | 0029 `tr_trace_link_writer_check`: `src.design_revision_id IS DISTINCT FROM parent OR` removed | **KILLED** — `1 failed, 1 passed`: `_577` fails, `_571` passes (as R3 recorded) |
| S18 (R3: "selection apply check removed") | `test_tc_plt_578_mode_b_applying_a_selection_needs_the_author_role` | pass | `selection._apply`: `wp2.require_author(c, revision, ctx.actor.id, "applying a selection")` → `pass` | **KILLED** — `1 failed`, `_578` |

## Probes (P1…P8, `tasks/README.md`)

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P6 / P8 | Mode B child draft; a member holding REVIEWER only inserts (as `peep_wp2`, around the service) a link whose `copied_from_link` is a random id that names no link, with the parent link's type and time | `P-dangling TRACE_LINK_IMMUTABLE` | No |
| P6 / P8 | the same member inserts a "copy" naming the parent's link, with its type and time but the member as writer | `P-own-writer TRACE_LINK_IMMUTABLE` on `main`; with plant T4 (writer comparison removed) the insert **is accepted** (the refusal helper fails, "DID NOT RAISE") | No on the built code; shows the gap of PR-…-001 (a non-AUTHOR writes Mode B content through a forged copy) |
| P3 | S18 as built: the member without AUTHOR applies, then gets AUTHOR and applies again | as the test asserts (`403 APPROVAL_POLICY_VIOLATION {"required_roles": ["AUTHOR"]}`, then 200, six positions assigned) — re-run under plants T5/T6 below | No |

## Planted defects (reviewer's own)

A tests-only task with two tests; seven own plants in the code the two tests guard (fewer than the template's ten:
the two guarded code sites have no more distinct single-line defects that are not equivalent).

| # | Defect planted (one line, alone) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| T1 | 0029 copy check: `OR src.link_type <> NEW.link_type` removed | `_571`, `_577` | **SURVIVED** (`2 passed`) | — (PR-…-001) |
| T2 | 0029 copy check: `OR src.created_at <> NEW.created_at` removed | `_571`, `_577` | **SURVIVED** (`2 passed`) | — (PR-…-001) |
| T4 | 0029 copy check: `OR src.created_by <> NEW.created_by` removed | `_571`, `_577`; then `test_wp05_001_wt1_core.py test_ph05_contract.py test_ph05_stage_r1_fix1.py test_wp05_001_core_fix1.py` | **SURVIVED** (`2 passed`; wide `117 passed`) | — (PR-…-001; probe P-own-writer shows the bypass) |
| T7 | 0029 copy check: the parent lookup `… WHERE id = NEW.design_revision_id AND false` (no parent: every copy refused) | `_571`, `_577` | KILLED | `_577`, `_571` |
| T8 | 0029 copy check raises `RECORD_IMMUTABLE` instead of `TRACE_LINK_IMMUTABLE` | `_571`, `_577` | KILLED | `_577`, `_571` |
| T5 | `_apply`: `require_author(c, revision, UUID(int=0), …)` (the check asks about another user) | `_578` | KILLED | `_578` |
| T6 | `state_port.require_author`: no refusal when `what == "applying a selection"` | `_578` | KILLED | `_578` |

Not counted: T3 (`src.id IS NULL OR` removed) — equivalent: for a missing source `src.design_revision_id IS DISTINCT
FROM parent` is already true (probe P-dangling still refused under T3; wide run `117 passed`).

**7 valid own plants: 4 KILLED, 3 SURVIVED (T1, T2, T4).** Known bug types S12, S18: both KILLED.

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| S12 KILLED, first failing `_577`, `_571` still passes | `FAILED …test_tc_plt_577…`; `1 failed, 1 passed` | Yes |
| S18 KILLED, `_578` (`assert 200 == 403`) | `FAILED …test_tc_plt_578…` | Yes |
| "the whole touched file … 47 passed" | `47 passed, 2 warnings in 32.41s` | Yes |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-PH-05-TESTGAP-001 | MINOR | `tests/db/test_wp05_001_wt1_core.py` `_571`, `_577`; code `migrations/sql/0029_ph05_a1_core.sql` `wp2.tr_trace_link_writer_check` | `_577` pins the parent-revision condition of the copy check by holding type, writer and time equal; no test pins the other three conditions one at a time (`_571`'s forgery differs in writer, type and time at once). Removing any one of them survives every PH-05 database test. The writer condition matters for A-38: without it a member without AUTHOR writes a Mode B link by naming a parent link as its source with their own name (probe P-own-writer accepted under T4). The built code is right. Outside the narrow S12/S18 scope, but the same check the task tested, not swept (tasks/README: sweep the class) | T1, T2, T4 SURVIVED (T4 wide `117 passed`); probe P-own-writer | Extend `_577` (or a sibling): from the parent's own link, forge one row per field — other type, other writer (a REVIEWER-only member), other time — each refused `TRACE_LINK_IMMUTABLE` | WP-05-001-CORE R3 S12 class | NEW |
| PR-PH-05-TESTGAP-002 | OBSERVATION | `src/peep/components/selection.py` `_apply`; `RESULT_r1.md` §2 observation | Confirmed: with S18 planted the apply goes through completely, so the service check is the only guard of A-30/A-38 on `:apply` and `_578` the only test of it. This agrees with A-38 as recorded (the database checks the writer of a new trace link and assumption of use; other content writes go through the service port `require_author`). The author left the question to the owner/lead; not raised as a defect here | S18 KILLED only by `_578` | None now; if the owner wants database enforcement for assignments, that is a new decision | — | NEW |
| PR-PH-05-TESTGAP-003 | OBSERVATION | `tasks/PH-05-TESTGAP/` | Process: merged without a task review (FND-013 a / FND-022 a); `RESULT_r1.md` claims reproduce; FIXTURE data only (existing `packages/components/` files); `monkeypatch` of `test_s3plan_api.draft` is local to `_578`. This review closes the missing record after the fact | this file | — | FND-013 a, FND-022 a | NEW |

## Acceptance-criteria check

| AC (from `RESPONSE_r3.md` §4/§5 item 2 and `RESULT_r1.md`) | Status | Note |
|---|---|---|
| A test that kills S12 (forged copy from a non-parent revision with valid type, writer, time) | MET | `_577`; also the child's own link as source |
| A Mode B test of `POST /selections/{id}:apply` that kills S18 | MET | `_578`; refusal, nothing applied, then success with AUTHOR |
| Tests only, no change under `src/` or `migrations/` | MET | change set: one test file, one result file |
| Through the real paths, FIXTURE data | MET | HTTP API and the module role `peep_wp2`; existing FIXTURE files |

## Validation-claims check

No claim without evidence: the counts and plant results in `RESULT_r1.md` reproduce here (run on Linux, own database,
not the author's Windows container). Full suite: CI, cited only.

## Items the reviewer could not verify

- The CI runs of PR #96 (cited, not re-run); the full suite here (by instruction).
- The owner's chat approval of the task ("Small task now, before review"), as quoted in `RESULT_r1.md`.

## Decisions the reviewer believes need the owner

1. **Where does the PR-…-001 test go?** The task is merged. Options: (a, recommended) add it to the open follow-up
   `PH-05-STAGE-R2-FIX1` (one test, no product change; same file family); (b) a new small task later; (c) record it as
   accepted (the built trigger is right; only a future change of it would go unnoticed). Impact: (a) about one test
   and three plants re-run, no product change; (b) the same, later; (c) nothing now, a Mode B AUTHOR bypass could come
   back unnoticed.
