# S3-THERM — result report, round 1

| Field | Value |
|---|---|
| Task | S3-THERM: solver groups (MM-06.04, DR-014), G-08 `thermal.foster_network`, SG-ET, T_j limit (N-09 second half, OI-071), SOLVER_NOT_CONVERGED / SOLVER_DIVERGED, TV-G08-001/-N1/-N2 |
| Packet | `tasks/S3-THERM/TASK_PACKET.md` revision 0.1, **PROPOSED** (not approved) |
| Branch / base | `task/S3-THERM` on `task/S3-LOSS` (5bdede3) |
| Author | Claude, 2026-12-09 |
| Status of this report | Claims of the author. Every decision is PROPOSED (`DECISIONS.md` T-01…T-10, DR-069) |
| Test result | Full `PEEP_REQUIRE_DB=1 python3 -m pytest -q` (PostgreSQL 16) on a1eef47: **2726 passed, 267 skipped, 0 failed** (1221 s). Added after that run: one API test (`test_when_one_member_withholds_…`, passed alone) and the register renumbering (documents only). `ruff check src tests migrations tools spikes`: All checks passed. OpenAPI: up to date (no route or response model changed) |

## 1. What was built

| Area | Files |
|---|---|
| Runner (MM-06.04) | `src/peep/analysis/solver_groups.py` (Policy, ContextResult, `solve`: relaxed fixed point, D.6 criterion, residual history, Broyden fallback, NOT_CONVERGED / DIVERGED, per-context status) |
| Planner | `src/peep/analysis/planner.py`: `couplings`, `group_owner`, `declared_group` (all members one coupling + one policy owner, else DEPENDENCY_CYCLE) |
| Run | `src/peep/analysis/runs.py`: `run_plan` refactored into `_evaluate` / `_replace_entered` / `_bind` / `_write`; `run_group` (members in dependency order, owner last, withheld outputs for unconverged contexts, record); `output_document(..., groups)` → `solver_groups`; `stored_output_document` takes the record from the verified evidence; `assess`: `unsolved_outputs` → INCOMPLETE |
| Catalogue / contract | `SOLVER_DIVERGED` in `contracts/errors/error_codes.json` and `evaluator/values.STATUS_CODES`; method schema `coupling` (io) and `solver_group` (method); load checks `catalogue._check_solver_group` |
| Kernel | `src/peep/analysis/methods/kernels/thermal_foster_network_v1_0_0.py` (frozen, standard library) |
| Packages | `params.core@1.6.0` (7 new definitions), `methods.losses@1.1.0` (coupled conduction, switching, totals; 1.0.0 kernels), `methods.thermal@1.0.0`, `topo.inverters@2.11.0` (`inv.vsi2l/3w@1.11.0`: JUNCTION_TEMPERATURE, `thermal.tj_limit_t`, `thermal.tj_limit_d`); generator `tools/packages/build_s3therm_packages.py` |
| Tests | `tests/analysis/test_solver_groups.py` (18), `tests/db/test_s3therm_api.py` (9, HTTP + PostgreSQL); constants in `api_support.py`, `test_s2st_api.py`, `test_s3comp_api.py`, `test_shipped_packages.py` |
| Records | `TASK_PACKET.md`, `DECISIONS.md`, this file; `docs/adr/DR-069.md`; register DR-069, DR-014 note, RC-101, RC-120, OI-071 → BUILT (PROPOSED), OI-088, OI-089, OI-110 |

No migration.

## 2. Acceptance criteria → proving tests

| # | Criterion | Status | Proving test |
|---|---|---|---|
| 1 | Declared cycle → one SOLVER_GROUP step; undeclared → DEPENDENCY_CYCLE, nothing written | MET | `test_solver_groups.py::test_a_cycle_of_members_that_all_declare_sg_et_is_one_solver_group_step`, `::test_any_other_cycle_stays_undeclared` (4 cases); API `test_s3therm_api.py::test_a_cycle_whose_members_do_not_all_declare_the_group_is_still_a_dependency_cycle` (409), plan rows in the TV-G08-001 test |
| 2 | Runner per D.6 | MET | `::test_fixed_point_with_relaxation_converges…` (ρ = 0.65 decrease), `::test_the_relative_tolerance_term…`, `::test_an_oscillating_divergent_fixed_point_switches_to_broyden_and_converges`, `::test_without_a_fallback_the_same_map_spends_the_budget`, `::test_budget_non_finite_and_growing_broyden_residual_are_the_failure_states`, `::test_status_is_per_context…` |
| 3 | TV-G08-001 through the API: 11 iterations, 118.3 / 101.4 / 76.75 °C, P_T 325.4 W, residuals 30.9, 13.4, 5.8 | MET | `test_s3therm_api.py::test_tv_g08_001_sg_et_converges_on_the_reference_inverter_and_t_j_is_derived_by_the_group`; runner on the worksheet map `::test_the_d142_trace_from_the_worksheet_map` (30.92, 13.40, 5.83) |
| 4 | TV-G08-N1: no temperature; never FEASIBLE | MET | `::test_tv_g08_n1_runaway_gives_no_temperature_and_is_never_feasible` (OUT_OF_MODEL_RANGE at iteration 2; reason names the T_j axis; T_j rules ERROR) |
| 5 | TV-G08-N2: budget 3 → SOLVER_NOT_CONVERGED, withheld, INCOMPLETE | MET | `::test_tv_g08_n2_an_iteration_budget_of_three_is_solver_not_converged_and_never_feasible` |
| 6 | T_j DERIVED by the group; entered T_j without group | MET | TV-G08-001 test (replacement finding); `::test_without_the_thermal_analysis_the_entered_t_j_drives_the_coupled_loss_methods` |
| 7 | Record in evidence and hash; replay reproduces; changed group output → integrity failure | MET | `::test_replay_reproduces_the_convergence_record_and_a_changed_group_output_is_an_integrity_failure`; identical hashes on re-run in the TV-G08-001 test |
| 8 | Older runs replay; no package file changed | MET | full suite incl. `test_s3plan_api.py::test_a_run_stored_in_the_s2_plan_format_still_replays_with_identical_hashes`, S3-LOSS replay tests; `test_shipped_packages.py` (no existing definition changed) |
| 9 | T_j limit PASS / FAIL / UNKNOWN (N-09) / ERROR | MET | TV-G08-001 (PASS, margin 46.7 K), `::test_a_derating_margin_above_the_headroom_fails_the_t_j_limit` (FAIL −3.3 K, INFEASIBLE), `::test_unknown_power_factor_leaves_t_j_and_its_limit_unknown_never_pass_or_fail`, N1/N2 (ERROR) |
| 10 | Thermal vectors; coupling and policy load checks | MET | `::test_the_thermal_and_coupled_loss_packages_load_with_their_vectors`, `::test_solver_policy_and_couplings_are_checked_at_load` (4), `::test_the_policy_is_g08_item_8` |
| 11 | pytest, ruff, OpenAPI | MET (§6) | full suite |
| 12 | RESULT; independent review | Report: this file. Review: **not done** (not the author's step) | — |

## 3. Requirement checklist (source rule → code → test)

| Source rule (quoted) | Code | Test | Status |
|---|---|---|---|
| D.11.2 "if not all(n.coupling_declared(c.group_id) …): raise DEPENDENCY_CYCLE(c); replace c by SolverGroup(c, …)" | `planner.declared_group` | planner tests, API cycle test | MET |
| D.11.3 "x = x + w*(phi − x) … status = where(r <= tol(x), CONVERGED …) … if diverging(r_history): switch_to_broyden … status = where(status == RUNNING, NOT_CONVERGED …) write(node.outputs, x, status, residual=r, iterations=k)" | `solver_groups.solve`, `runs.run_group` | runner tests; record in API tests | MET (outputs withheld when not converged — T-03) |
| D.11.3 "It is ERROR if any input is ERROR or NOT_CONVERGED" | `_combine` (status input → ERROR class); rules ERROR | N2 test (T_j rules ERROR) | MET |
| D.6 convergence "‖Φ(x_k) − x_k‖∞ ≤ τ_abs + τ_rel‖x_k‖∞" | `solve` | relative-tolerance test | MET |
| D.6 fallback "after k_fp fixed-point iterations without monotone residual decrease … switches to Broyden … and records the switch" | `solve` (`switched_at`) | Broyden test | MET with RC-101 (k_fp value) |
| D.6 failure states "NOT_CONVERGED, DIVERGED" | `NOT_CONVERGED`, `DIVERGED`; catalogue `SOLVER_DIVERGED` | budget / divergence tests | MET with RC-101 |
| D.6 "The runner reports the residual history so that an engineer can tell runaway … from slow convergence" | record `residuals` | TV-G08-001, N1, N2 | MET |
| D.4 "Non-convergence at one context never hides convergence at another" | per-context results | per-context test; TV-G08-001 (OP1, OP2) | MET |
| D.3.1 input "coupling: SG-ET # declares participation in a solver group" | schema, `planner.couplings` | load checks | MET |
| D.3.2 "Solver requirements: unknowns, residual definition, initial guess policy, tolerance, iteration budget, relaxation" | `solver_group` | load checks | MET |
| G-08 item 5 "P_T(T_j), P_D(T_j), R_th,jc, R_th,ch, R_th,ha, n_positions, T_amb → T_j,T, T_j,D, T_c, T_h" | thermal kernel and manifest | vectors, TV-G08-001 | MET (n_positions = the six positions of the stage) |
| G-08 equations "T_h = T_amb + R_th,ha Σ_k P_k, T_j,T = T_h + R_th,ch(P_T+P_D) + R_th,jc,T P_T" | kernel | vectors S3T-01…03 | MET |
| G-08 item 8 "fixed point with relaxation ω = 0.7, tolerance 0.01 K, budget 100 iterations; Broyden fallback" | `solver_group` of `thermal.foster_network` | `::test_the_policy_is_g08_item_8`, TV-G08-001 | MET |
| G-08 item 9 "T_j ≤ T_j,max − derating margin (rule package rules.derating); T_h ≤ heatsink limit" | `thermal.tj_limit_t/_d` | T_j-limit tests | T_j MET with RC-120 / OI-110; T_h limit not built (OI-089) |
| G-08 item 10 "SOLVER_NOT_CONVERGED (budget; TV-G08-N2), OUT_OF_MODEL_RANGE / SOLVER_DIVERGED (runaway; TV-G08-N1)" | runner and members | N1, N2 tests | MET |
| G-08 item 11 "TV-G08-001, -N1, -N2" | API tests | as above | MET |
| OI-071 / N-09 "the junction-temperature limit is UNKNOWN wherever it depends on PF or Tj" | rules read group outputs; UNKNOWN propagates | PF-unknown test | MET |
| Lead: "A non-converged group must not produce a FEASIBLE verdict" | `assess` `unsolved_outputs` | N2 test (INCOMPLETE, reason) | MET |
| Lead: "Store the convergence record … in the evidence; replay must reproduce it" | `solver_groups` in output document | replay test | MET |
| Lead: "plan format 2 runs must replay unchanged" | plan format unchanged; record only when a group ran | full suite | MET |
| CLAUDE.md "UNKNOWN is never defaulted" | initial guess from T_amb; unknown → UNKNOWN_INPUT | runner per-context test; PF-unknown test | MET |

## 4. Author self-check (tasks/README.md, mandatory)

1. **Requirements vs sources.** §3 quotes each clause. Differences are register rows and owner cards: RC-101 (k_fp and
   divergence values not in D.6, T-04), RC-120 (rule key, T-06); open items OI-088 (ambient as context variable),
   OI-089 (heatsink limit), OI-110 (margin source and unit kind). The FIXTURE Foster time constants are not used
   (steady state); the label stays.
2. **Claims vs code.** Each file and test name in §1/§2 checked against the tree; counts (18 + 9 tests, 7 definitions,
   12 unknowns) checked.
3. **Tests through the real public path.** The acceptance tests at DB level go through HTTP and PostgreSQL; the runner
   and planner tests call the pure functions (as S3-PLAN's planner tests); tamper writes SQL with triggers off (S2-ST
   pattern). Mutation check §7.
4. **Owner decisions word for word.** S3-Q4 (DR-014) unanswered: built to its recommendation, PROPOSED. Approved rules
   applied: DR-055 item 2 (methods DRAFT), DR-062 item 2 (replay), DR-061 (review not by the author).
5. **Defect classes swept.**
   - *A value bound while a group is unconverged reaching a rule*: every group output is rebound as a status in a
     non-converged context (`run_group` final `_write`); `assess` covers outputs no rule reads.
   - *Shared per-method code paths changed by the refactor* (`run_plan` split into helpers): the S3-PLAN, S3-COMP,
     S3-LOSS and S2-ST suites re-run (targeted run, §6) and the full suite.
   - *Integrity rebuild missing a new output key*: `stored_output_document` rebuilds `solver_groups`; the mismatch
     message lists it.
   - *A FIXTURE package without the word FIXTURE in its label* (CL-S3THERM-001, found by `test_shipped.py`): fixed;
     the three other new package labels checked.

## 5. What S3-SEL needs

- A run on a candidate design gives, per switch position and operating point, `pos.switch.t_j`, `pos.switch.t_j_diode`,
  `pos.switch.t_case`, `inv.vsi2l.stage.t_heatsink`, the losses of S3-LOSS, and the T_j-limit results with margins
  (`thermal.tj_limit_t/_d`) — the hard screen and a ranking quantity.
- A candidate whose SG-ET does not converge (or leaves the curves) has no temperatures, ERROR on the T_j rules and an
  INCOMPLETE assessment — it must be rejected with that reason, never ranked.
- The convergence record (`evidence.outputs.solver_groups`) gives iterations and residuals per context for the
  selection report.
- Candidate evaluation needs component assignment per candidate (S3-COMP) and the heatsink resistance `r_th_ha` as a
  design variable (no heatsink model yet, OI-089).

## 6. Test runs

- Targeted (S3-THERM, S3-LOSS, S3-PLAN, S3-COMP, S2-ST, shipped, contracts, API, analysis suites): 1533 passed,
  1 failed — `test_shipped.py::test_api_lists_the_packages_with_their_fixture_flag`: the label of `methods.losses@1.1.0`
  did not say FIXTURE (CL-S3THERM-001); fixed in the generator, re-run green.
- Full suite on a1eef47: 2726 passed, 267 skipped, 0 failed.
- After the full run: `test_when_one_member_withholds_no_output_of_the_group_survives_in_that_context` added (mutation
  M5 survived without it) — passed; register numbers changed to the ranges the lead assigned (RC-102 → RC-120,
  OI-090 → OI-110).

## 7. Mutation check of key tests

Each mutation applied alone in a copy of the tree (`/tmp/s3therm_mut.py`), the named tests run, the source restored.

| Mutation | Result |
|---|---|
| M1 `declared_group` declares cycles whose members do not all declare one coupling | KILLED (planner tests, API cycle test) |
| M2 no relaxation (x ← Φ(x)) | KILLED (ρ test; TV-G08-001 iteration count) |
| M3 no Broyden switch | KILLED (Broyden test) |
| M4 budget spent reported as converged | KILLED (budget test; TV-G08-N2) |
| M5 outputs of an unsuccessful context not withheld | SURVIVED at first (N1/N2 had no member with values); **KILLED** after adding `test_when_one_member_withholds_no_output_of_the_group_survives_in_that_context` |
| M6 unsolved outputs do not affect the assessment | KILLED (TV-G08-N2: INCOMPLETE) |
| M7 convergence record left out of the output document | KILLED (TV-G08-001) |
| M8 integrity rebuild ignores the record | KILLED (replay test) |
| M9 a member status does not end the context | KILLED (TV-G08-N1) |
| M10 one context's failure ends all contexts | KILLED (per-context test) |

## 8. Not done, and why

- Independent review: not the author's step.
- Heatsink limit (OI-089), ambient from operating-context variables (OI-088), derating margin from `rules.derating`
  (OI-110), transient thermal (G-13): outside the packet or missing data.
- No migration was needed.

## 9. Merge of the reworked S3-LOSS (59a1f7a, with S3-IMP)

Normal merge of `task/S3-LOSS` at 59a1f7a (stack PLAN → COMP → IMP → LOSS → THERM), no rebase.

| What | Change |
|---|---|
| Registers | Conflicts in `register_data.py` resolved keeping both sides: RC-101, RC-120, OI-088, OI-089, OI-110, DR-069 (this task) and RC-102…105, OI-090, DR-067, DR-068 as reworked (theirs); OI-071 from this branch (BUILT), OI-072 from theirs. CSV, xlsx, T_governance and Y_appendix_A regenerated by `build_registers.py`, not hand-merged |
| `runs.py`, `impact.py` | Auto-merged; `rule_read_contexts` now in `runs` |
| Coupled losses | `methods.losses@1.1.0` regenerated from the reworked 1.0.0 manifests: `modulation` (ENUM, required) is the first input of conduction and switching; new MODEL_NOT_APPLICABLE vectors; re-pinned kernel hashes; idle-device T_j check — all inherited; only the SG-ET coupling is added |
| Topology | Renumbered `topo.inverters` 2.8.0 → **2.11.0** (topology `inv.vsi2l/3w` 1.11.0): test fixtures publish 2.8.x / 2.9.x in a tenant (S3-PLAN `fixture_packages`, S2-METH, S2-ST) and S3-MAG uses 2.10.0. Rebuilt from the current 2.7.0 file. The S3-THERM test fixtures moved from 2.9.N to 2.12.N |
| Tests | Designs enter `inv.vsi2l.stage.modulation` = SPWM through `loss_values` (it now does) |
| **Defect found by the merge (CL-S3THERM-002)** | The impact engine's transitive staleness (`impact._propagate`, `_reach`) walked depth-first with a cycle guard that answered "not stale" for a member still being visited; inside SG-ET a changed T_amb staled only thermal and conduction, not switching and totals (order-dependent). Replaced by an order-independent closure (`impact._closure`). Proved by `test_a_changed_input_of_the_thermal_loop_stales_t_j_every_group_member_and_the_t_j_rules`, which fails with the 59a1f7a `impact.py` (2 of 4 members stale) and passes now (all 4 members, 12 T_j rule results; back to the run's value: nothing stale). Swept: `_reach` (impact preview) had the same pattern — fixed with the same closure |

TV-G08 values are **unchanged** after the merge: TV-G08-001 converges in 11 iterations with residuals 30.9, 13.4, 5.8 K,
T_j,T 118.3 °C, T_j,D 101.4 °C, T_h 76.75 °C, P_T 325.4 W; N1 OUT_OF_MODEL_RANGE at iteration 2; N2
SOLVER_NOT_CONVERGED after 3 (`tests/db/test_s3therm_api.py`, 10 tests, and `tests/analysis/test_solver_groups.py`,
18 tests: 28 passed after the merge).

Full suite after the merge (`nice`): **2799 passed, 267 skipped, 3 failed** — the three `test_registers_in_sync.py` checks: the generated register files had not been rebuilt after the conflict resolution. Rebuilt with `build_registers.py`; `tests/contracts/test_registers_in_sync.py` re-run: 95 passed. No code changed after the full run. ruff (CI scope): clean. OpenAPI: up to date.

## 10. Review round 1

Fixes and responses to `REVIEW_claude_S3THERM_r1.md` (PR-S3THERM-001…008) and the S3-LOSS round-2 records
(PR-S3LOSS-007, -008): `tasks/S3-THERM/RESPONSE_r1.md`. Full suite after the fixes: 2814 passed, 267 skipped, 0 failed.
TV-G08-001/-N1/-N2 unchanged (fixed-point solutions are not affected by the new Broyden stability check).
