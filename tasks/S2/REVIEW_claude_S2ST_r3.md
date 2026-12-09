# Review — S2 (whole stage) — DELIVERABLES — round 3 (last round)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (stage reviewer, DR-061; no part in the authoring, in the round-1 or round-2 fixes, or in the round-2 review), 2026-12-09 |
| Reviewed branch / commit | `task/S2-ST` at `3e094c1` (worktree `/tmp/wt-s2st`); round-2 fix diff `git diff 493f91e..3e094c1` |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S2/REVIEW_claude_S2ST_r2.md`; `tasks/S2/RESULT_r2.md`; `tasks/S2/DECISIONS.md` (D-1…D-7, S2ST-N-01…12); `docs/adr/DR-062.md`, `DR-064.md`; the full fix diff of `src/peep/analysis/allocations.py`, `runs.py`, `src/peep/parameters/service.py`, `revision_port.py`, `src/peep/revision/service.py`, `requirements.py`, `lockfile.py`, `milestones.py`, `evidence.py`; `register_data.py`, `T_governance.md`, `tasks/HANDOFF.md` diffs; the new tests in `tests/db/test_s2st_api.py` (PR-013…016 sections); helpers in `tests/db/api_support.py`, `test_s2runb_api.py`, `test_s2rel_api.py`, `test_parameters.py`, `test_s2meth_api.py`; on `main` (`bc378dc`): `src/peep/analysis/runs.py` (`plan_document`, `output_document`, `assess`) |
| Outcome | **ACCEPT** — no open CRITICAL or MAJOR finding. The round-2 MAJOR (PR-S2ST-013) is closed, and so are -014, -015, -016, -017, -018 and -008. New: 3 MINOR (PR-S2ST-019, -020, -021) and 2 OBSERVATION (-022, -023). The owner still has to answer every decision in `tasks/S2/DECISIONS.md` (list at the end) |

What holds: I probed every round-2 fix through HTTP and PostgreSQL, not through the report, and each works. A negative
headroom or a negative required voltage no longer ends as FEASIBLE or as a PASS freeze on any path I could find. I
froze designs with the real `main` software, migrated the database and replayed them with `3e094c1`: they are re-run,
as DR-062 item 2 requires. A frozen design replays unchanged even after newer parameter packages appear. Every fix
except one is caught by a repository test when I take it out (PR-S2ST-021 is the exception).

What is left: three small gaps. (1) A thorough forgery of a run (all records deleted, status set to FAILED) is still
not caught when the freeze recorded UNKNOWN or does not name that run, and D-3 says this escape is closed
(PR-S2ST-019). (2) A run in a draft can add a lockfile pin while the revision's ETag stays the same (PR-S2ST-020).
(3) The net-merge part of the sweep has no test (PR-S2ST-021).

Words used, as in round 2: a *rule* is a design check such as TC-05; a *run* is one calculation; the *assessment* is
the run's verdict; a *freeze* makes a design read-only; a *replay* repeats the calculation of a frozen design; a *pin*
is a package version in the design's lockfile; *validity range* is the permitted range of a parameter definition (new
in `params.core` 1.2.0); *adoption* is the round-2 step where a draft starts using the newest range and pins its package.

## Validation runs

Environment for every command: `PYTHONPATH=<tree>/src PEEP_REQUIRE_DB=1 PEEP_TEST_DSN="host=/tmp/pg5551 port=5551 user=postgres dbname=postgres"`.
The full suite was not re-run (the author's run on `3e094c1`: 2,340 passed, 267 skipped). Scratch:
`/tmp/s2st-r3-review/` (probe scripts in `probes/`, logs `probes/*.log`, planted copy `plant/`, `plant.py`, `plant.log`).

| # | Command | Real output |
|---|---|---|
| 1 | `python3 -m pytest -q -p no:cacheprovider tests/db/test_s2st_api.py tests/db/test_s2rel_api.py tests/db/test_s2runb_api.py tests/db/test_s2runa_api.py tests/db/test_s2meth_api.py tests/db/test_s2rel_switching.py` | `185 passed in 270.21s (0:04:30)` |
| 2 | `ruff check src tests migrations` | `All checks passed!` |
| 3 | `python3 -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | Legacy database (item 2): scratch worktree from `origin/main` (`bc378dc`); database `r3_old` migrated to 0013 and filled **with the `main` code** through HTTP (`probes/phase1_main.py`); then `alembic upgrade head` and every later call **with `3e094c1`** (`probes/phase2_fix.py`) | `alembic: [('0013',)]` → `[('0014',)]`; results under PR-S2ST-014 below |
| 5 | Fresh databases `r3_probe` (`probes/p013.py`, `p_derived.py`) and `r3_probe2` (`probes/p015_016.py`, `p_conc.py`), each created empty and migrated to head; test helpers `Stack`, `setup`, `run`, `freeze`, `tamper`, `old_install`, `publish`; tampering as superuser with `ALTER TABLE … DISABLE TRIGGER USER` | quoted below |
| 6 | 13 planted defects in a copy of the tree (`plant.py`, source restored after each; final `diff -rq` against the worktree: `none`) | table below |
| 7 | Order coupling (item 6): `pytest tests/db/test_s2meth_api.py::test_a_tenant_and_a_system_method_with_different_content_are_both_withheld tests/db/test_parameters.py`, then the reverse order, then the same on `main` | `2 failed, 49 passed` / `51 passed` / on `main`: `2 failed, 49 passed` (PR-S2ST-022) |

Scratch databases and the scratch worktree were removed afterwards. `git status --short` in the worktree showed
nothing before this file was written.

### Planted defects (item 7): does a repository test notice when a fix is taken out?

Each line takes one fix out at a place of my choosing (most differ from the author's own plants), runs the test file(s)
named, and restores the file.

| Fix taken out (file) | Tests run | Result |
|---|---|---|
| A. 013 a: `adopt_definitions` returns at once — no adoption, no pin (`allocations.py:378`) | `test_s2st_api.py` | 4 failed: the three upgrade tests and the child-draft test |
| B. 013 a: a frozen design reads the newest definition (`_reader`: `live = True`, `runs.py:270`) | same | 2 failed: `test_a_new_draft_from_a_design_frozen_before…`, `test_a_negative_headroom_frozen_as_feasible_by_planner_1_0…`. `test_t2_01_…` does not notice (its frozen design already pins 1.2.0) |
| C. 013 b: method status PARAM_RANGE_VIOLATION ignored (`out_of_range_outputs`) | same | 3 failed |
| D. 013: the range check on a requirement edit reads the pinned range (`check_requirement_ranges` → `_definition`) | same | 1 failed: `test_a_negative_requirement_allocated_before_the_range_was_published…` |
| E. 013: no P1 block for an IN_REVIEW design without the new range (`blocking += []`) | same | 1 failed: `test_a_rule_without_a_method_checks_a_range…` |
| F. 014: the 1.0.0 plan fingerprint keeps `validity` (`plan_document_1_0`) | same | 1 failed: `test_a_design_frozen_by_planner_1_0_is_re_run_on_replay_and_reproduces` |
| G. 015: no lock check on a requirement value change (`requirements.py`) | same | 1 failed: `test_after_a_milestone_a_requirement_that_stands_in…` |
| H. 015: no lock check on an allocation delete | same | 1 failed (same test) |
| I. 016: a FAILED run that holds records is not reported (first half of `failed_run_findings`) | same | 1 failed: `test_a_completed_run_relabelled_failed_with_changed_outputs…` |
| J. 016: a FAILED run without a "FAILED: …" finding is not reported (second half) | same | 1 failed (same test) |
| K. 016: freeze/run cross-check off (`_freeze_run_findings` always `[]`) | same | 1 failed: `test_a_run_emptied_and_relabelled_failed…` |
| L. Sweep: net-merge clash compares definition version ids again (`move_net_parameters`) | `test_parameters.py`, `test_s1_rework.py`, plus my probe test `test_r3_review_extra.py` (scratch only) | **only my probe test failed**; no repository test noticed (PR-S2ST-021) |
| M. Sweep: `get_parameter` by definition version id | `test_s2st_api.py`, `test_parameters.py`, `test_s1_rework.py`, `test_r3_review_extra.py` | 2 failed: `test_values_that_name_the_older_package…` and my probe test |

## Prior findings — closure

| ID | Earlier severity | Closure | Evidence |
|---|---|---|---|
| PR-S2ST-013 | MAJOR | **CLOSED** | **The three round-2 probes, re-run through HTTP.** (1) Fresh install, all six values written naming `@1.1.0`, design pins only 1.1.0; requirement −415 V → DIRECT and DERIVED allocation `422 PARAM_RANGE_VIOLATION`; also −415000 mV `422`. (2) Install up to 1.1.0, headroom −0.1, then 1.2.0 published, run: with the method `INCOMPLETE`, TC-05 `ERROR`, method `PARAM_RANGE_VIOLATION`; without a method `INCOMPLETE`, TC-05 `ERROR`; both pin 1.1.0 and 1.2.0; P8 failed; WORKING freeze `UNKNOWN`. (3) Design frozen before 1.2.0, child draft: `INCOMPLETE`, TC-05 `ERROR`. **New variants.** *Design under review* when 1.2.0 appears: P1, P7, P8 fail; WORKING freeze `409 FREEZE_POLICY_UNMET` (P1) before and after a run in review; the run in review is `INCOMPLETE` and pins nothing. *Requirement edit after the upgrade*: `422` (author's test, plant D). A RANGE requirement cannot be allocated at all (`422 ALLOCATION_TARGET_INVALID`). A negative requirement fed through a DERIVED allocation: `INCOMPLETE`, rule `ERROR` before and after 1.2.0. *Pinned only to 1.1.0, never re-entered, no run after the upgrade*: submit pins 1.2.0; P7 and P8 fail ("assessment … is stale"); freeze `UNKNOWN` ("latest run … is stale"). *Concurrency*: 1.2.0 published (in another committed transaction) between the run's adoption step and its rule check (READ COMMITTED). The run reads the new range: `INCOMPLETE`, TC-05 `ERROR`. It pins nothing and writes no adoption note, so the run is safe and only the record is incomplete (PR-S2ST-023). The next run pins 1.2.0 with the same plan hash; freeze and replay `REPRODUCED`. The race cannot go the unsafe way: a publication only adds ranges, so a later statement of the run can only see more checks, never fewer. **Frozen designs read their own pins only.** Parent frozen with 1.1.0, then 1.2.0 published, then a FIXTURE 1.3.0 that tightens headroom to [0, 0.01] and sets v_dc_lo ≥ 800 V: the replay stays `REPRODUCED`, the lockfile is byte-for-byte the same, the pins stay `['1.1.0']`. Plant B shows that a frozen design reading the newest version is caught. **PARAM_RANGE_VIOLATION makes the verdict INCOMPLETE**: install with no 1.2.0, headroom −0.1: `INCOMPLETE` with the rule `PASS` (margin 86.12) and two "METHOD INPUT OUT OF RANGE" reasons. With a HARD FAIL as well: `INFEASIBLE`, so the precedence holds. **ETag**: a draft run that pins 1.2.0 leaves the ETag at `"rev-20"` while `packages` in `GET /revisions/{id}` changes from `['1.1.0']` to `['1.1.0','1.2.0']`, and a write with the old ETag is accepted (`200`, `"rev-21"`). The client is not told; no false engineering result follows: PR-S2ST-020 (MINOR). Plants A–E each caught |
| PR-S2ST-014 | MINOR | **CLOSED** | Real `main` data, replayed with `3e094c1` (item 2). Built on `main`: A = reference design with the six thermal terminals declared NOT_CONNECTED; B = reference design as `main` builds it; D = headroom −0.1; E = requirement −415 V. All four were frozen with assessment PASS and replayed `REPRODUCED` on `main`. After migration, before and after 1.2.0 is published: **A `201 REPRODUCED`**, `planned_by: "peep-planner 1.0.0"`, `inputs_from: "frozen content"`, runtime difference `planner: pinned peep-planner 1.0.0, now peep-planner 1.1.0`. **B, D, E `201 NOT_REPRODUCED`** with `assessment: stored FEASIBLE, replay INCOMPLETE` and the reason line: the six CV-02 findings for B, two "METHOD INPUT OUT OF RANGE" lines for D and E. No quarantine row, no security event. A run row of A changed afterwards → `409 LOCKFILE_INTEGRITY_FAILURE`, so the integrity check still covers legacy runs. Legacy draft F, first run with the new code: `INCOMPLETE` with the adoption notes. Legacy IN_REVIEW G: freeze `409` on P1. Legacy draft H, submitted and frozen without a new run: freeze `UNKNOWN` (stale run); replay `NOT_REPRODUCED` (one observation in PR-S2ST-023). This matches DR-062 item 2 ("still runs, lists every version difference, and passes only when the outputs match"). Plant F caught |
| PR-S2ST-015 | MINOR | **CLOSED** (option (a) of S2ST-N-10 as built; the reach of the lock remains an owner decision) | V_REQ entered 415 V and locked at REQUIREMENTS_BASELINE; milestone recorded. Each of the following is refused with `409 LOCK_STAGE_PASSED`: rewriting it naming `@1.2.0` or `@1.1.0`; a bulk `PUT` of one valid value plus a new value at OP2 (atomic: the valid value is not stored either); a new value at a point of a newly created envelope; a DIRECT or DERIVED allocation of a new 300 V requirement; adopting an AI proposal (service path, no HTTP route) at the locked place or at another context. v_dc_lo locked at OP1: a new DESIGN_WIDE value is refused. With an allocation made before the milestone, the requirement change to 0.415 kV (same physical value), to MAX, or to UNKNOWN is refused; so are deleting the allocation and deleting the requirement. Changing only the wording is allowed. There is no HTTP route that deletes a value, a context or a stage, so "delete and recreate" exists only for requirements and allocations, and both are refused. Still allowed, as S2ST-N-10 says: editing a value that existed at an operating point before the milestone with lock NONE. Concurrency: a value write that has already read "no milestone" and a milestone request arriving during it are serialised by the revision row lock (milestone answered 3 s later, after the write); the write wins, which is the same as write-then-milestone. Plants G, H caught |
| PR-S2ST-016 | MINOR | **CLOSED** as recommended; a remaining gap is PR-S2ST-019 | The round-2 probe t9 (outputs changed, status FAILED, hash and artefact link removed) → `409 LOCKFILE_INTEGRITY_FAILURE`, both reasons, 1 quarantine row, 1 security event. Freeze record forged UNKNOWN → PASS → `409` ("the freeze recorded assessment PASS … the run now stores assessment INCOMPLETE"). **A run that really failed is not quarantined**: the kernel check was made to fail at run time, and the run was stored FAILED and frozen (`UNKNOWN`). Replayed with the same failure: `REPRODUCED`. Replayed with the real kernel: `PARTLY_REPLAYED` / `NO_STORED_OUTPUT`. Quarantine 0, events 0 in both. Relabelling a legitimate FAILED run as COMPLETED is refused by the table's CHECK. Plants I, J, K each caught |
| PR-S2ST-017 | OBSERVATION | **CLOSED** | D-3 now lists what a replay does not check; register OI-074 (gate: security stage or S3) |
| PR-S2ST-018 | OBSERVATION | **CLOSED** | (1) Not re-planted by me; the author's plant ("018: structural finding ignored → 3 failed, including `test_structure_undetermined_…`") was read, and the test now builds a FEASIBLE design plus an undetermined stage. (2) Heading reads "S2ST-N-01…12". (3) Corrected in `RESULT_r2.md` §1 |
| PR-S2ST-008 | MINOR | **CLOSED** | `tasks/HANDOFF.md` §5 items 3 and 4 struck through with "Done" |
| PR-S2ST-001 | MAJOR (round 1) | **CLOSED for what was built**; the parts not built (T2-20, T2-18 b, T2-06, T2-08 Tj half, T2-09) wait for owner decision **D-1** (OI-068…072, "PROPOSED deferral") | Unchanged since round 2; lock-stage reach re-probed above |
| PR-S2ST-011 | MINOR (round 1) | **NOT CLOSED — deferred**; waits for owner decision **D-6** (no UI code) | Nothing to verify |

## New findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S2ST-019 | MINOR | `src/peep/revision/service.py:791-805` (`_freeze_run_findings`, only the run the freeze names, compares only the assessment column); `src/peep/analysis/runs.py:924` (`failed_run_findings`); `tasks/S2/DECISIONS.md` D-3 ("Before, somebody could change the stored values and relabel the run 'failed' to escape the check"); DR-064 item 10 | A run can still be erased and relabelled FAILED without the replay noticing, in two common cases. (a) The freeze recorded **UNKNOWN**. This is what the S2 reference design as built gets, because its run is INCOMPLETE. "No assessment" also maps to UNKNOWN, so the cross-check agrees. (b) The run is **not the one the freeze names** (an earlier run of the frozen design). In both cases every record of the run is deleted and a "FAILED: …" finding is written; `failed_run_findings` then sees an empty FAILED run, and the replay answers `PARTLY_REPLAYED`. Nothing false is claimed (never REPRODUCED). But D-3 tells the owner this escape is closed, and the frozen design's records now say the run failed | (a) Reference design frozen with the run INCOMPLETE (freeze `UNKNOWN`), replay `REPRODUCED`. Then evidence links, evidence, assessment, rule results and outputs deleted, and the run set to FAILED with no hash, no artefact, findings `["FAILED: FIXTURE forged failure"]` → `201 PARTLY_REPLAYED`, `NO_STORED_OUTPUT` "the stored run FAILED (FIXTURE forged failure); the replay produced outputs"; quarantine 0, security events 0; `GET /runs/{id}` → `FAILED`. (b) Two runs, the earlier one forged the same way → `201 PARTLY_REPLAYED` (earlier run `NO_STORED_OUTPUT`, named run `REPRODUCED`); quarantine 0. The basis text of the freeze still reads "run … assessment INCOMPLETE (current)"; the content-addressed artefact (`wp2.artifact`) of the run and the earlier replay report, which holds the run's output hash, were left in place by the forgery | Either (1) check more on replay: the freeze basis names the run's stored assessment ("run X assessment INCOMPLETE"), so a named run that is now FAILED or has no assessment while the basis names one is INTEGRITY_FAILURE. For any FAILED run, an earlier replay report that stored an output hash for it, or a `wp2.artifact` that names it, is INTEGRITY_FAILURE. Add both probes as tests. Or (2) leave the code and correct D-3 and DR-064 item 10 in plain words ("a run whose records are all deleted and that is relabelled failed is still not detected when the freeze recorded UNKNOWN or does not name it"), and add the case to OI-074. Owner question Q-B | PR-S2ST-016 | NEW |
| PR-S2ST-020 | MINOR | `src/peep/analysis/runs.py:575` (a DRAFT run calls `adopt_definitions`, which pins packages, `allocations.py:378`); `src/peep/api/routes/revisions.py:68-73` (ETag from `version` only); `tasks/S2/DECISIONS.md` S2ST-N-11 ("can now add a line to the lockfile without raising the design's edit counter"); `RESULT_r2.md` §2 | The lead asked whether a draft run that adds a pin without raising the ETag version can hide a change from a client holding an old ETag. It can. `GET /revisions/{id}` returns the same ETag with a different `packages` list, and a write sent with the ETag read before the run is accepted. The ETag is presented as the revision's edit-check version (N.2, N-115). Today's UI reloads after every write and does not cache by ETag, and every value and requirement write re-checks the newest range on the server, so no wrong verdict follows. The limit is disclosed, but the owner has not decided it | Draft, install up to 1.1.0, then 1.2.0 published. `GET` → ETag `"rev-20"`, params.core `['1.1.0']`. Run. `GET` → ETag `"rev-20"`, params.core `['1.1.0', '1.2.0']`. `PUT parameters` with `If-Match: "rev-20"` → `200`, ETag `"rev-21"`. `If-None-Match` is not supported (always 200), so no HTTP cache can serve the old body today | Pick one (owner question Q-C): (a) a run that pins a package raises the revision version, so the ETag changes and a client holding the old one gets `409 REVISION_CONFLICT` on its next write; (b) a DRAFT run does not pin. It reads the target definitions, as an IN_REVIEW run does, and allocation and submit pin as now (P1 already refuses a freeze without the pin), so a run no longer writes to the lockfile; (c) keep it and state in S2ST-N-11 that the ETag does not cover the lockfile of a draft. Recommended: (b) | — | NEW |
| PR-S2ST-021 | MINOR | `src/peep/parameters/service.py:532-541` (`move_net_parameters`, clash by definition key); `RESULT_r2.md` §2 last line, §4 row 1, §6 point 3 ("Every fix is caught when taken out (§3)") | The net-merge half of the sweep has no test. With the old query restored, every repository test still passes. Only my scratch probe test fails. That probe has two nets carrying `net.dc_rail.v_dc` in one context, written with definition versions 1.0.0 and 1.0.1. With the fix the merge is refused (`DUPLICATE_QUANTITY_BINDING`); without it, the merge goes through and leaves two values of one quantity on one net. The fix itself is correct; the claim in the report that every fix is caught is not | Plant L: `test_parameters.py`, `test_s1_rework.py` all pass; `test_r3_review_extra.py::test_r3_net_merge_clash_with_two_definition_versions` fails. On the fixed tree the probe passes | Add that test to `tests/db/test_parameters.py` (it uses the existing `P` fixture and a FIXTURE copy of `params.core@1.0.0` with version 1.0.1; text in `/tmp/s2st-r3-review/plant/tests/db/test_r3_review_extra.py`), and correct §6 point 3 in the next result report | — | NEW |
| PR-S2ST-022 | OBSERVATION | `tests/db/test_parameters.py:67-71` (`test_r01_params_core_projects_definitions_and_variables`), `:353-357` (`test_r08_other_tenant_sees_nothing`); `tests/db/test_s2meth_api.py::test_a_tenant_and_a_system_method_with_different_content_are_both_withheld` (publishes `params.core@1.1.0` as SYSTEM into the shared session database) | Item 6, the "15 vs 11" failures: **this is test-order coupling, not a product defect, and it is already on `main`.** The two tests count every definition a tenant can see. SYSTEM definitions (tenant NULL) are visible to every tenant by design. When the S2-METH test runs earlier in the same pytest session, the 15 keys of SYSTEM `params.core` 1.1.0 appear: r01 gets 15 instead of 11 (and two tenant ids), and r08 gets 15 instead of 0 for the second tenant. In the default (alphabetical) order `test_parameters.py` runs first, so the full suite passes | The S2-METH test followed by `test_parameters.py`: `2 failed, 49 passed` (`assert (15 == 11)`, `assert 15 == 0`); reverse order: `51 passed`; same order on `main` (`bc378dc`): `2 failed, 49 passed` | Count only the tenant's own rows in the two tests (`WHERE tenant_id = %s` / `tenant_id IS NOT NULL`), as `tests/db/test_shipped.py` already does ("the session database may also hold SYSTEM packages published by other tests") | — | NEW |
| PR-S2ST-023 | OBSERVATION | `tasks/S2/DECISIONS.md` S2ST-N-11 point (2); `src/peep/analysis/allocations.py:401` (P1 message); `src/peep/analysis/runs.py:575`, `:1069-1074` | Small points of text and record. (1) S2ST-N-11 and the P1 message say an IN_REVIEW design "cannot be frozen until it has been returned to draft and run once more". In fact return and submit without a run is enough, because submit pins the package. Probe: return, submit, freeze → `200`, `UNKNOWN`. (2) A run that overlaps the publication of 1.2.0 uses the new range but neither pins it nor writes the adoption note (see PR-S2ST-013 evidence). The next run or submit pins it, and the outcome is safe. (3) A design that was a draft on `main` and is frozen with the new code without a new run (legacy H): its stale 1.0.0 run is matched by the 1.0.0 fingerprint, although the definitions it reads have since gained ranges. The replay says `NOT_REPRODUCED` (correct) but explains it as "this software also counts …", while part of the cause is the adopted range. The runtime difference list is empty because section E was written by the new code | Probes `in_review`, `concurrency` (p013.log); legacy H (phase 2) | (1) Change the text to "return it to draft and submit it again (a run or the submit records the package)". (2), (3) none needed; mention in S2ST-N-11 / N-07 if wanted | — | NEW |

## Acceptance-criteria check — the round-3 brief

| Item | Status | Note |
|---|---|---|
| 1. PR-S2ST-013: round-2 probes, new variants, frozen replay, INCOMPLETE on PARAM_RANGE_VIOLATION, ETag | MET | Closure row 013. ETag gap: PR-S2ST-020 |
| 2. PR-S2ST-014 against DR-062 item 2, with real `main` data | MET | Closure row 014 |
| 3. PR-S2ST-015: ways round a lock stage | MET | Closure row 015. Allowed by design: a pre-existing unlocked value at an operating point (S2ST-N-10) |
| 4. PR-S2ST-016: tamper probes; a real FAILED run not quarantined | MET, with one gap | PR-S2ST-019 |
| 5. Sweep fixes (`get_parameter`, net clash by key) | MET for behaviour; PARTIAL for tests | No regression found (test_parameters 51 passed alone; mixed-version probes pass). PR-S2ST-021 |
| 6. Flaky count | MET | PR-S2ST-022: test-order coupling, pre-existing on `main` |
| 7. A planted defect for each fix | MET | 13 plants; 12 caught by repository tests, 1 only by my probe (PR-S2ST-021) |
| 8. D-x / N-x texts against what was built | MET, with exceptions | D-3: PR-S2ST-019. S2ST-N-11: PR-S2ST-020 (disclosed), PR-S2ST-023 (1). D-4, S2ST-N-05, -N-07, -N-10 match the probes |

## Validation-claims check

The author's claims hold, with one exception. "Every fix is caught when taken out" (RESULT_r2 §6 point 3) is not
true for the net-merge part of the sweep (PR-S2ST-021). The test counts, ruff and OpenAPI results reproduce
(validation rows 1–3). The author's description of the "15 vs 11" failures as an order dependence was right; its cause
is named in PR-S2ST-022.

## Items the reviewer could not verify

- The full suite on `3e094c1` (the author's run is relied on), the UI unit tests, Playwright, Docker, CI.
- The source PDFs quoted in the code and decisions (S1 Rev 0.2 T2-19, AIB Rev 1.1 §6.2, §7.2, §8.2) are not in the
  repository; the quotes were taken as given, as in rounds 1 and 2.
- Real concurrency under load. The overlap of a run with a package publication, and of a value write with a
  milestone, was forced at one point each by patching a function in-process (`p013.py`, `p_conc.py`), not raced.
- An HTTP route to merge nets: the net-merge probe goes through the structure service (as the existing tests do).
- Planted defect PR-S2ST-018 (structural finding ignored) was not repeated by me; the author's result was read.

## Decisions the reviewer believes need the owner

This is the last review round. Nothing below blocks acceptance of the code, but **none of these is decided, and the
S2 stage cannot be called finished in the records until the owner answers them** (`tasks/S2/DECISIONS.md`, empty
"Owner answer" column):

- **D-1** (what of the S2 test list moves to S3), **D-2** (when a run may say FEASIBLE; RC-087), **D-3** (replay
  integrity; see Q-B), **D-4** (validity ranges; corrected text), **D-5** (ETag vs body token; RC-088), **D-6** (UI-02
  before or after the S2 exit; PR-S2ST-011 waits for it), **D-7** (DR-061 wording).
- **S2ST-N-01…N-12**, in particular: **N-10** (what a milestone locks; the probes show option (a) holds on every path
  tried, and that an operating-point value without its own lock stays editable); **N-11** (older designs adopt a new
  range; a tightened range in a newer package is not adopted); **N-12** (other "no valid answer" method statuses, not
  built); **N-07** (designs frozen on `main` are re-run and some now read NOT_REPRODUCED — verified with real data).
- **Q-4 of round 2** (unbound ports do not make the verdict INCOMPLETE): still unanswered.
- **Q-B (PR-S2ST-019).** A run whose records are all deleted and that is relabelled "failed" is still not caught when
  the freeze recorded UNKNOWN or does not name it. Options: (a) add the two cheap checks now (freeze basis text;
  earlier replay report / stored artefact); (b) correct the D-3 text and leave the case to OI-074 (security stage).
  Recommended: (b) now, (a) with OI-074.
- **Q-C (PR-S2ST-020).** A calculation in a draft may add a package to the lockfile without changing the revision's
  ETag. Options: (a) raise the version; (b) a run no longer pins (allocation and submit do); (c) keep and document.
  Recommended: (b).
