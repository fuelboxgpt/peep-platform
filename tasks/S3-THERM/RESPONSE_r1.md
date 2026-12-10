# S3-THERM — response to review round 1 (`REVIEW_claude_S3THERM_r1.md`, outcome REWORK_REQUIRED)

| Field | Value |
|---|---|
| Author | Claude, 2026-12-09 |
| Reviewed commit | a9cabc8 (review); base of the fixes ba496a2 (merge of `task/S3-LOSS` round 2, ede04b5) |
| Status | Claims of the author; every decision stays PROPOSED |
| Tests | See §2. "Fails without the fix" = the fix was removed alone in a copy of the tree (`/tmp/s3therm_mut3.py`), the named tests run and failed, the source restored |

## 1. Findings

| Finding | Severity | Response | Change | Proving test (fails without the fix) |
|---|---|---|---|---|
| PR-S3THERM-001 | MAJOR | ACCEPTED | `runs.unsolved_groups` takes every group context whose **convergence record** status is not CONVERGED (OUT_OF_MODEL_RANGE runaway, MISSING_COMPONENT_DATA, UNKNOWN_INPUT, budget, divergence, unstable equilibrium); `assess(…, groups)` makes the assessment INCOMPLETE with "SOLVER GROUP DID NOT CONVERGE: SG-ET in <ctx>: <status> (<reason>)"; `evaluate_rules` passes `inputs.groups` (run and replay alike). Runs without a group carry no record and assess as before. UNKNOWN_INPUT counts (DR-069 item 4 "any other context") | `test_s3therm_api.py::test_a_group_that_ends_without_a_solution_is_never_feasible_even_without_a_t_j_rule[N1 runaway, missing E_sw curve]` — the reviewer's TC-03-only design with TH_CASE NOT_CONNECTED: control FEASIBLE; N1 and missing curve INCOMPLETE naming the status (F001, T08 killed) |
| PR-S3THERM-002 | MINOR | ACCEPTED | `solver_groups._check_stability`: after the loop, every context that converged on the Broyden branch gets J_Φ by one forward-difference sweep of Φ at the solution (all contexts at once); a real eigenvalue ≥ 1 is runaway → **SOLVER_DIVERGED**, reason "unstable equilibrium (thermal runaway, D.6)". Choice per D.6/G-08 item 10: DIVERGED, because an equilibrium exists but the device diverges from it (OUT_OF_MODEL_RANGE stays the status of leaving a curve). The estimate (`spectral_radius`, `max_real_eigenvalue`) is recorded; Φ is re-evaluated at the final x so member outputs are those of the solution. Fixed-point solutions are not checked (a relaxed fixed point cannot settle where a real eigenvalue ≥ 1), so TV-G08-001's record and hash are unchanged. RC-101, T-04 updated | `test_solver_groups.py::test_a_broyden_root_with_a_real_eigenvalue_at_or_above_one_is_runaway_never_converged` (Φ = 40 + 42e^(0.05(T−80)) from 78.5 °C); `test_s3therm_api.py::test_an_unstable_equilibrium_found_by_broyden_is_solver_diverged_and_its_rules_are_error` (the reviewer's 5 %/K FIXTURE curves, 20 kW, R_th,ha 0.068); control: `::test_an_oscillating_map_solved_by_broyden_is_a_stable_equilibrium_and_converges` (F002 killed) |
| PR-S3THERM-003 | MINOR | ACCEPTED (as the lead instructed: integrity failure) | `runs.group_record_differences`; `replay_run` keeps the verified stored record and, when the output hashes differ, compares status, iterations, method, switch iteration exactly and residuals within the policy's tol_abs; a difference sets the run's result INTEGRITY_FAILURE, which WP2's replay quarantines with the security audit event | `test_s3therm_api.py::test_a_tampered_convergence_record_with_consistent_hashes_is_an_integrity_failure` (the reviewer's "iterations+sha+run" tamper → 409, "iterations: stored 7, replay 11", quarantined) (F003 killed) |
| PR-S3THERM-004 | MINOR | ACCEPTED | Tests added, each killing its planted defect: T04, T06 — `test_solver_groups.py::test_the_1000_fold_broyden_residual_rule_is_solver_diverged_at_its_iteration` (only DIVERGED, at iteration 7, smallest residual since the switch 7.06468e+07); the loose assertion of the old divergence test now accepts only SOLVER_DIVERGED; T08, T17 — the unstable-equilibrium HTTP test (SOLVER_DIVERGED → T_j rules ERROR SOLVER_DIVERGED → INCOMPLETE); T16 — `test_s3therm_api.py::test_a_group_with_flagged_extrapolated_member_values_converges_and_keeps_the_flag` (LINEAR-extrapolated curves on a 25…100 °C grid: CONVERGED in 11, flags kept); T12 + preview — `::test_a_change_entering_the_loop_at_a_later_member_stales_the_whole_group_and_the_preview_says_so` (f_sw enters at the switching loss; all four members and 12 T_j results stale; the preview names the same outputs) | T04, T06, T08, T12, T16, T17 all killed (§2) |
| PR-S3THERM-005 | MINOR | ACCEPTED | `planner.declared_group` also requires (b) every member's coupling on an edge of the cycle (an input another member produces or an output another member reads) and (a) no cycle among the members without the owner; otherwise DEPENDENCY_CYCLE. RC-121: one policy owner instead of D.11.2 `merge_policies` (T-02 extended with option c) | `test_solver_groups.py::test_a_policy_must_cover_the_whole_cycle_or_it_is_a_dependency_cycle` (the reviewer's cases 10 and 2; the plain group still declared) (F005a, F005b killed) |
| PR-S3THERM-006 | MINOR | ACCEPTED (narrowest reading of N-09) | NEW constraint field `derived_inputs` (`contracts/schemas/domain/constraint_definition.schema.json`): parameters a rule needs computed by a method of the run; `runs.check_rules` gives UNKNOWN with a trace line when one is an entered value. `thermal.tj_limit_t/_d` in `topo.inverters` 2.11.0 declare T_j (the file is unpublished; regenerated). T-10 now asks the question in plain words; OI-071 note corrected | `test_s3therm_api.py::test_with_no_thermal_analysis_the_t_j_limit_on_an_entered_t_j_is_unknown` (TH_CASE NC: 12 × UNKNOWN, INCOMPLETE) (F006 killed); with the group the rules still PASS (TV-G08-001 test) |
| PR-S3THERM-007 | OBSERVATION | ACCEPTED (record) | Comment in `tests/contracts/test_shipped_packages.py` fixed (2.11.0). OI-111: topology lineage (2.11.0 on 2.7.0, S3-MAG 2.10.0 on 2.6.0) to be rebuilt at integration, and designs on 2.7.0 `^1.0` resolving to the coupled 1.1.0 (draft runs go stale; frozen keep 1.0.0). Nothing rebuilt now | — |
| PR-S3THERM-008 | OBSERVATION | DEFERRED (owner) | Owner question T-11 in `DECISIONS.md` (switch on slow convergence: a rate threshold or as D.6 reads) | — |
| PR-S3LOSS-007 (S3-LOSS r2) | MINOR | ACCEPTED (record, on this branch as instructed) | DR-067 item 7 and a note in `tasks/S3-LOSS/RESPONSE_r1.md` §2: an already-ERROR frozen run replays REPRODUCED_WITHIN_TOLERANCE (one more trace line); a run that evaluated the value into PASS/FAIL is NOT_REPRODUCED | — |
| PR-S3LOSS-008 (S3-LOSS r2) | OBSERVATION | ACCEPTED (record + headers) | DR-068 item 11 states the full consequence (every run of the four changed kernels fails its kernel check on an old install). The four kernel headers now say "edited once before the first owner publication (DR-068 item 11); from that publication on, never edit". This header edit changes their file hashes: `methods.losses@1.0.0` and `methods.dclink@1.0.0` were re-pinned by `tools/packages/build_s3loss_packages.py` (only the three/one `source_sha256` lines change, checked by diff) and `methods.losses@1.1.0` regenerated — the same pre-publication in-place rule, stated in DR-068 item 11 | full suite (kernel checks at load and before every run) |

## 2. Mutation check (each fix removed alone; planted defects re-planted)

| Mutation | Result |
|---|---|
| F001 assessment ignores group records | KILLED (2 tests) |
| T08 only SOLVER_NOT_CONVERGED counted | KILLED |
| F002 no stability check | KILLED (unit + HTTP) |
| F003 replay ignores the record | KILLED |
| T04 no divergence test after the switch | KILLED |
| T06 best residual not reset at the switch | KILLED |
| T12 impact closure one pass | KILLED |
| T16 flagged member values end the group | KILLED |
| T17 SOLVER_DIVERGED not an evaluator status | KILLED |
| F005a sub-cycle check removed | KILLED |
| F005b on-edge check removed | KILLED |
| F006 derived inputs not checked | KILLED |

Test runs: `tests/db/test_s3therm_api.py` 17 passed; `tests/analysis/test_solver_groups.py` 23 passed. Full suite,
ruff and OpenAPI: `PEEP_REQUIRE_DB=1 nice pytest -q` **2814 passed, 267 skipped, 0 failed** (1319 s); ruff (CI scope) clean; OpenAPI up to date.

## 3. Author self-check (tasks/README.md, mandatory)

1. **Requirements vs sources.** 001 follows DR-069 item 4 and the lead's rule word for word ("any other context",
   never FEASIBLE); 002 follows D.6's runaway criterion and records the status choice (DIVERGED); 006 takes the
   narrowest reading of N-09 ("UNKNOWN wherever it depends on … Tj"); 005's narrower reading of D.11.2 is RC-121;
   008 is an owner question, not a silent change.
2. **Claims vs code.** Every function and test named in §1 exists under that name; the numbers (iteration 7,
   7.06468e+07, 12 T_j results, "stored 7, replay 11") are the tests' assertions.
3. **Tests through the real public path.** The verdict, unstable-equilibrium, flag, entered-T_j, tamper and staleness
   cases go through HTTP and PostgreSQL; the runner and planner cases call the pure functions; tamper and the
   TH_CASE NOT_CONNECTED declaration use the database / structure service as earlier reviews did (no HTTP route). Each
   fix and planted defect is shown to fail without it (§2).
4. **Owner decisions word for word.** The lead's instructions applied as given: integrity failure with quarantine for
   a record mismatch (003); no topology rebuild now (007); register numbers RC-121 and OI-111 in the assigned ranges;
   S3-LOSS record edits on this branch. No owner answer exists for T-01…T-11.
5. **Defect classes swept.** *Status lists kept by hand*: `grep -rn "SOLVER_NOT_CONVERGED\|SOLVER_DIVERGED" src`
   (outside kernels): the runner's constants, the evaluator status codes and docstrings remain; `UNSOLVED` /
   `unsolved_outputs` removed; no release-check (P8) code reads group statuses. *Accepting a root without checking
   it*: only the Broyden branch can (fixed point cannot settle on an unstable point). *Rule PASS on an entered derived
   quantity*: only the T_j rules depend on a group output; other rules reading DERIVED-but-entered values (e.g. V_dc
   in S3-PLAN designs) are unchanged — a rule opts in with `derived_inputs`.
