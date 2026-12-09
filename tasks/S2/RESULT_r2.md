# S2 stage review — result, round 2 (response to `REVIEW_claude_S2ST_r2.md`)

| Field | Value |
|---|---|
| Task ID | S2-ST (fix branch of the S2 stage review, DR-061) |
| Round | 2 |
| Branch | `task/S2-ST`; code, tests, registers and this report in the commit after `493f91e` |
| Review answered | `tasks/S2/REVIEW_claude_S2ST_r2.md` — REWORK_REQUIRED: PR-S2ST-013 (MAJOR), -014, -015, -016 (MINOR), -017, -018 (OBSERVATION); PR-S2ST-008 still PARTLY |
| status | COMPLETED for what the brief asked. **Every owner decision is still open**: D-1…D-7 and S2ST-N-01…12 in `tasks/S2/DECISIONS.md`; everything below marked PROPOSED was built to the reviewer's recommended option and is not approved |
| Tests on the final tree | `2340 passed, 267 skipped in 323.87s (0:05:23)` (round 1: 2323 passed, 267 skipped); `ruff check src tests migrations`: `All checks passed!`; `python3 -m peep.api.openapi --check`: `openapi: up to date`; registers rebuilt (`recon 82 adr 64 decisions 33 issues 37`) |

## 0. What the owner should read first

1. **The round-1 safety fix did not cover older designs; now it does.** A negative headroom or negative required
   voltage was still judged FEASIBLE in any design that still used parameter package 1.1.0 (drafts made before the
   upgrade, new drafts from older frozen designs, values that name the old version). Both safeguards the reviewer
   offered are built: drafts take over the newest permitted range and record its package, and a method that says
   "input out of range" makes the verdict INCOMPLETE. Frozen designs are not touched (S2ST-N-11, D-4 corrected).
2. **Designs frozen before this change are re-run on replay**, as your decision DR-062 item 2 says. Where today's
   verdict rules give another answer (the reference design frozen FEASIBLE with unconnected terminals) the replay
   says "not reproduced" with the reason — that is not tampering (S2ST-N-07 corrected).
3. **A milestone now also locks the requirement that stands in for a locked value**, and a second value of a locked
   quantity at an operating point (S2ST-N-10, new question).
4. One new question that was **not** built: S2ST-N-12 (other "no valid answer" method results).

## 1. Findings and fixes

Test names without a path are in `tests/db/test_s2st_api.py`. Line numbers are of the final tree.

| ID | Sev. | Response | What changed (file:line) | Proving test(s) |
|---|---|---|---|---|
| PR-S2ST-013 | MAJOR | ACCEPTED — PROPOSED (D-4 corrected, S2ST-N-11; both options a and b) | **(a)** `src/peep/analysis/allocations.py`: `_definitions`/`_target` (:326) pick, for a DRAFT, the newest visible definition when the pinned one declares no range; `adopt_definitions` (:378) pins that package in lockfile section A (called by a run of a DRAFT `runs.py:575`, by allocation create, and at submit through `lockfile.referenced_packages` `revision/lockfile.py:109` → `allocations.referenced_packages` :371, which P1 also checks); `unadopted_ranges` (:396) blocks the freeze (P1, via `allocation_findings` :660) of an IN_REVIEW revision that could not record the package; `_ranged` (:317) makes the allocation and requirement-edit range checks use the newest range. `runs.py:270` `_reader`: DRAFT/IN_REVIEW runs read `_target`, a FROZEN revision (replay) reads the pinned definition only, so frozen designs replay unchanged. **(b)** `runs.py:445` `out_of_range_outputs` and `assess` (:453): a method output with status PARAM_RANGE_VIOLATION makes the assessment INCOMPLETE with a reason line "METHOD INPUT OUT OF RANGE: …"; the method's validity domain is pinned in section C, so this is replay-stable. Text: `DECISIONS.md` D-4, S2ST-N-05, S2ST-N-11; register OI-073 | Reviewer probe 1: `test_values_that_name_the_older_package_do_not_get_a_negative_requirement_past_the_range`; probe 2 (upgrade by publishing 1.2.0 after the values, not by editing a row): `test_a_draft_made_before_the_range_was_published_is_not_feasible_with_a_negative_headroom`, `test_a_negative_requirement_allocated_before_the_range_was_published_is_an_error_and_blocks_the_freeze`, `test_a_rule_without_a_method_checks_a_range_published_after_the_values_were_entered` (also the IN_REVIEW case); probe 3: `test_a_new_draft_from_a_design_frozen_before_the_range_was_published_is_not_feasible`; frozen designs: `test_t2_01_publishing_newer_packages_leaves_a_frozen_revision_unchanged` (unchanged, green) and the frozen parent in probe 3 |
| PR-S2ST-014 | MINOR | ACCEPTED — follows DR-062 item 2 (APPROVED); no departure | `runs.py:522` `plan_document_1_0` rebuilds the plan document as peep-planner 1.0.0 fingerprinted it; `replay_run` (:1012): when the frozen plan gives that fingerprint the run is re-run, its output hashed without coverage as 1.0.0 did, compared, and the report carries `planned_by: "peep-planner 1.0.0"`; a differing verdict adds a plain reason line. Section E difference "planner: pinned peep-planner 1.0.0, now peep-planner 1.1.0" is listed as before. `DECISIONS.md` S2ST-N-07 rewritten | `test_a_design_frozen_by_planner_1_0_is_re_run_on_replay_and_reproduces` (frozen design built through HTTP with the 1.0.0 plan shape, evidence links and definition-version links removed as before 0014); `test_a_design_frozen_by_planner_1_0_whose_verdict_today_differs_is_not_reproduced_with_the_reason` ("assessment: stored FEASIBLE, replay INCOMPLETE", no quarantine); `test_a_negative_headroom_frozen_as_feasible_by_planner_1_0_is_not_reproduced_today` (reviewer's design D); negative `test_a_run_of_another_plan_is_still_not_in_the_frozen_content` |
| PR-S2ST-015 | MINOR | ACCEPTED — PROPOSED owner question S2ST-N-10 (options a/b/c, built to a) | `allocations.py:100` `locked_input`, :114 `_refuse_locked_input`: allocation create and delete onto an input whose entered value is locked by a recorded milestone → 409 LOCK_STAGE_PASSED; :626 `check_requirement_lock`, called from `revision/requirements.py:193` (value, unit, relation, unknown state change) and :214 (delete); WP3 port `parameters/revision_port.py::lock_stages`; `parameters/service.py:413`: a new value of the same definition and element in another context is refused while a locked value exists | `test_after_a_milestone_no_requirement_can_be_allocated_onto_a_locked_input` (DIRECT and DERIVED), `test_after_a_milestone_a_requirement_that_stands_in_for_a_locked_value_cannot_be_changed`, `test_after_a_milestone_a_locked_value_gets_no_second_value_at_an_operating_point`; control `test_a_lock_stage_that_is_not_passed_does_not_stop_an_allocation` |
| PR-S2ST-016 | MINOR | ACCEPTED — PROPOSED (D-3 extended) | `runs.py:924` `failed_run_findings`: a FAILED run with outputs, rule results, an assessment, evidence, an output hash or artefact, or no "FAILED: …" finding is INTEGRITY_FAILURE (:982 — every status is now checked); `revision/service.py:791` `_freeze_run_findings`: the passed freeze's recorded assessment must still follow from the run it names, else the named run is INTEGRITY_FAILURE (:771); both go through the existing quarantine + `SECURITY:LOCKFILE_INTEGRITY_FAILURE` path | Reviewer probe t9: `test_a_completed_run_relabelled_failed_with_changed_outputs_is_an_integrity_failure`; thorough forgery: `test_a_run_emptied_and_relabelled_failed_is_an_integrity_failure_through_the_freeze`; control `test_a_run_that_really_failed_is_not_an_integrity_failure` |
| PR-S2ST-017 | OBS | ACCEPTED | `DECISIONS.md` D-3: plain sentence listing what a replay does not check; register OI-074 (gate: security stage or S3) | registers-in-sync tests |
| PR-S2ST-018 | OBS | ACCEPTED | (1) `test_structure_undetermined_makes_the_assessment_incomplete` now builds the FEASIBLE reference design plus an undetermined second stage (an undetermined stage has no objects, so no rule can be allocated at it): the structural finding is the only reason; verified to fail with the finding removed from `assess` (planted-defect table §3). (2) DECISIONS heading now "S2ST-N-01…12". (3) The round-1 note ("three tests … names four") is in `RESULT_r1.md`, which is not edited; correction here: four tests were added after that run, not three | the test itself |
| PR-S2ST-008 | MINOR | ACCEPTED | `tasks/HANDOFF.md` §5 items 3 and 4 struck through with "Done" (DR-015 APPROVED 2026-12-08, S2-METH merged #28; S2-REL merged #32). Minimal edit only | — |

## 2. Behaviour changes that branches stacked on this one must know

- **Assessment:** new INCOMPLETE reason "METHOD INPUT OUT OF RANGE: <binding> <output> in <context>: the method reports
  PARAM_RANGE_VIOLATION …" whenever a method output has that status. Tests that assert an exact reason list on a
  design with an out-of-range method input get extra lines.
- **Lockfile section A:** a run of a DRAFT, an allocation and submit may now pin parameter packages (the definitions
  the rules read, newest range adopted). A run adds a NOTE finding when a range is adopted. A run of a DRAFT can add a
  pin without raising the revision version (ETag).
- **P1 freeze check:** an IN_REVIEW revision whose rules read a definition whose newest version declares a range the
  revision has not pinned is refused (return to draft, run, submit). Also "knowledge reference … not pinned" can now
  name a parameter package the rules read.
- **Replay report:** a run may carry `planned_by: "peep-planner 1.0.0"`; runs of the 1.0.0 plan shape are re-run
  (outcome REPRODUCED / NOT_REPRODUCED instead of PARTLY_REPLAYED with PLAN_NOT_IN_FROZEN_CONTENT); new
  INTEGRITY_FAILURE causes (FAILED run with records; freeze/run assessment mismatch). `_replay_outcome` returns
  NOT_REPRODUCED for any run result it does not know.
- **Errors:** LOCK_STAGE_PASSED (409) from `POST/DELETE allocations`, `PUT/DELETE requirements/{key}` and from a new
  parameter value in another context. No new error code, no OpenAPI change (`openapi: up to date`).
- **Planner version** unchanged at 1.1.0; **no new package version; no new migration** (0014 stays the last).
- `get_parameter` (service) finds a value by definition key (S2ST-N-09 consistency); net merge clash compares by key.

## 3. Planted defects (scratch copy `/tmp/s2st-r3/plant`, each fix taken out alone, `tests/db/test_s2st_api.py` run)

| Fix taken out | Tests that fail |
|---|---|
| 013 a: DRAFT adoption and the live reader | 4: the three upgrade tests and the child-draft test |
| 013 b: method status ignored in `assess` | 3 (incl. the 1.0.0 design D test) |
| 013: allocation/edit check reads the pinned range only | 1 (`…allocated_before_the_range_was_published…`, the edit after the upgrade) — this test line was added after a first planted run showed no test noticed |
| 013: IN_REVIEW freeze not blocked + submit pins | 1 (`…range_published_after_the_values_were_entered`) |
| 014: 1.0.0 fingerprint not recognised | 4 |
| 015: allocation/requirement lock | 2 |
| 015: second value in another context | 1 |
| 016: FAILED run not checked | 1 |
| 016: freeze/run cross-check | 1 |
| 018: structural finding ignored in `assess` | 3, including `test_structure_undetermined_makes_the_assessment_incomplete` |
| Sweep: `get_parameter` by definition version id | 1 (probe-1 test) |

## 4. Sweeps (defect classes across the codebase)

| Class | What was checked | Result |
|---|---|---|
| A pinned definition read where the newest should decide, or the reverse (013) | Every lookup of `wp3.parameter_definition_version` in `src/` (`grep`): WP3 `_definition`/`_ranged` (entry — already newest), `get_parameter`, `propose`, `adopt`, `move_net_parameters`; WP5 `_definition` users: `_signature`, `_validity`, `_range_errors`, `compile_allocation`, `check_requirement_ranges`, `coverage` | Run/plan reads now follow `_reader` (DRAFT/IN_REVIEW newest-range, FROZEN pinned). Allocation and edit checks use `_ranged`. `get_parameter` looked a value up by the definition version id `_definition` picks — after adoption it would miss a value written with 1.1.0; now by key. `move_net_parameters` compared definition version ids — two values of one key written with different versions escaped the clash; now by key. `compile_allocation` unit/bind checks still read the definition in use (after adoption that is the newest), on purpose |
| A status value that skips a check (016) | `replay_run` (every branch on `status`), `_replay_outcome`, `_freeze_assessment`, P8, `stale_list` | `replay_run` skipped the integrity check for FAILED: fixed. `_replay_outcome` defaulted an unknown result to REPRODUCED: fixed (test `test_a_run_result_the_replay_does_not_know_never_counts_as_reproduced`). `_freeze_assessment` maps an unknown assessment through a dict (KeyError, not a pass); P8 requires FEASIBLE explicitly; `stale_list` handles FAILED by name. The CHECK of migration 0012 allows only three run statuses |
| Method statuses that do not decide the verdict (related to 013 b) | All D.11.3 statuses | Only PARAM_RANGE_VIOLATION was made decisive (the reviewer's option b). The others decide only through a rule; tried out, one existing test expectation changed. Put to the owner as S2ST-N-12 / OI-075, not built |
| Paths round a lock (015) | All writers of what a run reads: values, requirements, allocations, analysis plan | Values, requirements and allocations covered. Analysis plan: a method output with the definition of a locked value would replace it; no shipped method does; recorded in S2ST-N-10 and OI-075 |

## 5. New and changed PROPOSED items

S2ST-N-10 (what a milestone locks), S2ST-N-11 (older designs take over a new range), S2ST-N-12 (question, not
built); corrected D-3, D-4, S2ST-N-01, -N-05, -N-07; register OI-074, OI-075 (new), OI-073 and DR-064 (extended, still
PROPOSED); `docs/adr/DR-064.md` round-2 section. The re-run of 1.0.0 runs on replay is not a proposal: it applies
DR-062 item 2 (APPROVED).

## 6. Author self-check (tasks/README.md, mandatory five points)

1. **Requirements against sources.** PR-S2ST-013: CLAUDE.md "out-of-validity results are reported, never
   extrapolated silently"; AIB §6.2 quoted in `runs.py::assess`; S1 T2-01 kept (frozen revision unchanged).
   PR-S2ST-014: DR-062 item 2 quoted in `replay_run`. PR-S2ST-015: AIB §8.2 quoted in `milestones.py`; the reach of
   the lock beyond the value is not in the source, so it is an owner question (S2ST-N-10), not a silent choice.
   PR-S2ST-016: D-3 "any mismatch quarantines". Nothing the brief asked was left out.
2. **Claims against code, line by line.** File:line references in §1 were taken from the final tree (`grep -n`). The
   planted-defect table is the output of `/tmp/s2st-r3/plant.py` runs. §2 was checked against the diff.
3. **Real public path; fails without the fix.** All new tests go through HTTP as `peep_app` against PostgreSQL;
   upgrades by publishing the package through the knowledge loader; tampering with the repo's `tamper` helper; the
   1.0.0 frozen design is written by the real service with two functions patched for the length of the build
   (stated in the test). Exceptions: `test_a_run_result_the_replay_does_not_know_never_counts_as_reproduced` is a
   unit check of a pure function; the sweep line in probe-1 test reads `get_parameter` through the service. Every
   fix is caught when taken out (§3).
4. **Owner decisions word for word.** DR-062 item 2 ("still runs, lists every version difference, and passes only
   when the outputs match … or lie within … tolerance") — built, no departure. DR-058 item 3 and DR-063 item 3
   (replay writes only its report) — unchanged; the 1.0.0 re-runs happen in the rolled-back savepoint. No D-/N- item
   is treated as approved.
5. **Defect classes swept codebase-wide.** §4.

## 7. Not done, and why

- Observation: in one combined run of the S2 test files with `tests/db/test_parameters.py`, two tests of that file
  (`test_r01_…`, `test_r08_…`) failed on counts of definitions (15 vs 11); alone and in the full suite they pass.
  Looks like an order dependence on packages published into the shared test database by earlier tests; not
  investigated further.

- Read-time verification of stored results (D-3 option b) and the items in OI-074: not asked; recorded.
- UI: no change (D-6 still open). The UI unit tests, Playwright and Docker were not run in this round (no UI change).
- `RESULT_r1.md` and earlier reviews were not edited (rule: earlier reports are not edited); corrections are here.
