# Review — S3-THERM (solver groups, G-08 thermal, SG-ET, T_j limit) — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Opus 5.5), no part in the authoring; task review, 2026-12-09 |
| Reviewed branch / commit | `task/S3-THERM`, head 079f8ed; task diff against the losses tip `59a1f7a..079f8ed` (stack PLAN → COMP → IMP → LOSS → THERM) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-THERM/TASK_PACKET.md` (12 criteria), `RESULT_r1.md` (incl. §9 merge), `DECISIONS.md` (T-01…T-10); `docs/adr/DR-069.md`; register rows DR-014, DR-069, RC-101, RC-120, OI-071, OI-088, OI-089, OI-110; `tasks/S3-entry/S3_PLAN_AND_PACKET.md` row 5; Rev 3.0 `G_methods.md` G-08 (all), `D_methods_framework.md` D.3.1 (coupling), D.6 (solvers, criterion, spectral radius, fallback), D.11.2 (SCC → SolverGroup), D.11.3 (execution and status propagation), D.14.2 (SG-ET map and trace); `worksheets/peep_methods.py` (`electrothermal_solve`, `SwitchModel`), `worksheets/run_worksheets.py` (G-08 block); `src/peep/analysis/solver_groups.py`, the `thermal_foster_network_v1_0_0.py` kernel, `planner.py`, `runs.py`, `impact.py`, `methods/catalogue.py`, `evaluator/values.py` (all diffs); `revision/evidence.py` (artefact checks); `contracts/schemas/domain/method_package.schema.json` and `contracts/errors/error_codes.json` (diffs); `packages/fixtures/methods.thermal@1.0.0.json`, `methods.losses@1.1.0.json` against the reworked `@1.0.0`, `params.core@1.6.0.json` against 1.5.0, `topo.inverters@2.11.0.json` against 2.7.0; `packages/components/fixture_devices.json`; `tools/packages/build_s3therm_packages.py`; `tests/analysis/test_solver_groups.py`, `tests/db/test_s3therm_api.py`, and the changed constants in `api_support.py`, `test_s2st_api.py`, `test_s3comp_api.py`, `test_shipped_packages.py`; topology package lists of `task/S3-MAG`, `task/S3-ENV`, `task/UI-02` |
| Outcome | **REWORK_REQUIRED** — one MAJOR finding (PR-S3THERM-001). When SG-ET ends because a member gives no value (the TV-G08-N1 runaway, which ends as OUT_OF_MODEL_RANGE, or missing component data), the assessment can still be **FEASIBLE**. DR-069 item 4 promises INCOMPLETE "even when no rule reads them". The mathematics is right: TV-G08-001 and a second operating point of my own agree with my own fixed point iteration exactly (iterations, residual history, T_j, T_h, losses). Five MINOR findings and two observations |

## Validation runs (by the reviewer)

PostgreSQL 16 at `/tmp/pg5557`, `PEEP_REQUIRE_DB=1`, on scratch copies of 079f8ed under `/tmp/rev-therm/`
(`therm_copy` for probes, `therm_mut` for planted defects). Probe file: `therm_copy/tests/db/test_zz_rev_therm.py`
(HTTP + PostgreSQL); my own calculations in `/tmp/rev-therm/calc/` (`g08_indep.py`, `osc.py`, `runner_probes.py`,
`planner_probes.py`); logs in `/tmp/rev-therm/logs/`.

1. **Full suite once, at low priority** (`nice -n 10 python3 -m pytest -q -p no:cacheprovider`, on 079f8ed as
   checked out): **2,802 passed, 267 skipped, 0 failed** in 1,905 s. (Author: 2,799 passed + 3 register-sync failures,
   then registers rebuilt. My run includes the rebuilt registers, so the three sync tests pass now.)
2. **TV-G08-001 re-derived independently** (`calc/g08_indep.py`). I imported no project code. I wrote the G-07 closed
   forms from the text (Î = √2·P/(√3·V_LL·PF), m = 2√2·V_LL/(√3·V_dc), the conduction averages, switching
   f_sw·E_ref·Î/(π·I_ref)·(V_dc/V_ref)·(1 + α(T_j − 125))), used the FIXTURE facts from `fixture_devices.json` and the
   D.14.2 map (T_h = T_amb + R_th,ha·6·(P_T + P_D), T_c = T_h + R_th,ch(P_T + P_D), Φ = T_c + R_th,jc·P), and iterated
   it myself (ω 0.7, start T_amb + 40 K, ‖Φ − x‖∞ ≤ 0.01 K):

   | Quantity | Mine | Platform (HTTP run) | D.14.2 / task |
   |---|---|---|---|
   | Iterations | 11 | 11, FIXED_POINT, no switch | 11 |
   | Residuals k = 1…3 [K] | 30.919, 13.402, 5.833 | 30.919, 13.402, 5.833 | 30.92, 13.40, 5.83 |
   | Residual ratio | 0.433…0.439 | — | ≈ 0.44 |
   | T_j,T [°C] | Φ(x₁₁) 118.2795 (x₁₁ 118.2715) | 118.2791 | 118.3 |
   | T_j,D [°C] | Φ 101.4386 | 101.4382 | 101.4 |
   | T_h [°C] | 76.748 | 76.747 | 76.75 (76.8) |
   | P_T / P_D [W] | 325.36 / 82.94 | 325.361 / 82.944 | 325.4 / 82.9 |

   The platform reports Φ(x_k) as T_j and the losses at x_k (DR-069 item 4). The 0.0005 K gap is the 720-sample
   waveform average against my closed form. **Own second point** (OP2: PF 0.85, 700 V, T_amb 30 °C, same run): mine
   12 iterations, residuals 33.515 / 14.796 / 6.558, T_j,T 112.0937, T_h 68.526, P_T 341.390 W; platform 12
   iterations, the same residuals, 112.0932, 68.526, 341.388 W.
3. **Runner probes through HTTP** (FIXTURE curve variants entered through the API; my own model of each in `calc/osc.py`):

   | Case | Platform record | My model | Note |
   |---|---|---|---|
   | Slow: ω 0.1, budget 300 (FIXTURE policy package) | CONVERGED in 97, residuals 30.92, 28.42, 26.12 … | 97 | T_j 118.2786 °C, same solution |
   | Oscillating: losses falling with T_j (h = e^(−0.03(T−80)) on every FIXTURE curve), R_th,ha 0.05 | CONVERGED in 15, **BROYDEN, switched at 8**; residuals 128.7, 115.3, 86.2, 87.4, 89.9, 90.0 … | CONVERGED 15, Broyden at 8, T_j 111.711 / 105.907 | Platform 111.7111 / 105.9069 °C. Without the fallback my model is NOT_CONVERGED at 100 (the schema requires a fallback, so I checked this case on the pure runner only) |
   | Slowly decaying oscillation (h with 0.02, R_th,ha 0.05) | SOLVER_NOT_CONVERGED at 100, never switched; last residuals ≈ 0.0100…  | same | Each residual is a new best, so the D.6 rule never fires (observation PR-S3THERM-008) |
   | Thermally unstable equilibrium (losses rising 5 %/K, h = e^(+0.05(T−80)), 20 kW, R_th,ha 0.068) | **CONVERGED in 16, BROYDEN at 9**, T_j 80.21 °C | same | The spectral radius of J_Φ at the reported point (my finite difference) is **2.97**. T_j rules PASS; with the TH_CASE terminals declared NOT_CONNECTED the run is **FEASIBLE** (PR-S3THERM-002) |
   | TV-G08-N1 device with LINEAR extrapolation on all four curves | PARAM_RANGE_VIOLATION at iteration 3 (negative loss from the totals method); residuals 447.7, 1796.5 | the only fixed point is −25 °C with P_T −86 W | Never a temperature; T_j rules ERROR; INCOMPLETE |
   | Three points: OP1 normal, OP2 T_amb 120 °C, OP3 PF unknown | OP1 CONVERGED 11; OP2 OUT_OF_MODEL_RANGE (T_j 160 °C outside the curve); OP3 UNKNOWN_INPUT | — | T_j rules PASS / ERROR / UNKNOWN per point; OP1 T_j bit-identical to a one-point run; INCOMPLETE |

   **Pure runner** (`calc/runner_probes.py`, synthetic maps through `solver_groups.solve`): slow contraction (0.993)
   → NOT_CONVERGED at 100, CONVERGED at 866 with a budget of 3,000; oscillation Φ = c − 2.5(x − c) → Broyden at 6,
   CONVERGED at 8 (no fallback: NOT_CONVERGED, |x| ~ 10¹⁷); **NaN from Φ at evaluation 3 → SOLVER_DIVERGED "Φ(x)
   is not finite"**; a member that reports INVALID_INPUT at evaluation 3 (what a kernel does when it receives a NaN)
   → that status, not DIVERGED; Φ = x + 1 + x²/100 → SOLVER_DIVERGED by the 1000× rule; a linear runaway (gain 5) →
   Broyden "converges" to 37.5 °C, below ambient. In the platform that last case is caught by the negative-loss
   checks (row N1-LINEAR above).
4. **Verdict safety** (HTTP; TC-03 instantiated instead of the T_j rules where noted; TH_CASE terminals declared
   NOT_CONNECTED through `StructureServiceImpl`, because there is no HTTP route for it, as the earlier reviewers did):

   | Case | Group status | Assessment |
   |---|---|---|
   | TV-G08-001, T_j rules | CONVERGED | FEASIBLE (control) |
   | TV-G08-N2 (budget 3), TC-03 only | SOLVER_NOT_CONVERGED | INCOMPLETE "SOLVER GROUP DID NOT CONVERGE" ✔ |
   | **TV-G08-N1 runaway (FORBIDDEN curves), TC-03 only** | OUT_OF_MODEL_RANGE (iteration 2) | **FEASIBLE** ✘ |
   | **E_sw curve missing, TC-03 only** | MISSING_COMPONENT_DATA | **FEASIBLE** ✘ |
   | N1 / N2 / one member withholds, with the T_j rules | as above | INCOMPLETE (T_j rules ERROR) |
   | T_j,max fact missing | CONVERGED | T_j rules ERROR MISSING_COMPONENT_DATA |
   | Margin not entered | CONVERGED | T_j rules UNKNOWN |
   | T_amb not entered / R_th,ha not entered | UNKNOWN_INPUT (0 / 1 iteration) | T_j rules UNKNOWN |
   | PF unknown | UNKNOWN_INPUT | T_j rules UNKNOWN (never PASS/FAIL) ✔ N-09 |
   | Group not converged, T_j also entered as ASSUMED | SOLVER_NOT_CONVERGED | T_j rules ERROR: the entered value is replaced (finding) and never reaches the rule ✔ |
   | **No thermal analysis, T_j rules, entered ASSUMED T_j 125 °C** | — | T_j rules **PASS**, **FEASIBLE**, no reason mentions the assumed T_j (PR-S3THERM-006) |
   | Margin entered as 10 degC (not K) | CONVERGED | FAIL, margin −226 K (converted as an absolute temperature; already OI-110) |

   Undeclared cycles (`calc/planner_probes.py`, `planner.plan` on synthetic manifests): different groups, no owner,
   two owners, a member with two groups, a three-member cycle with one undeclared member, an owner of another group →
   all CYCLE (DEPENDENCY_CYCLE). A declared group next to an undeclared self-loop → group plus the cycle reported.
   Two cases are accepted as SOLVER_GROUP although part of the cycle is not covered by the policy (PR-S3THERM-005).
5. **Convergence record** (frozen TV-G08-001 revision; each tamper alone, as superuser with replication role replica):

   | Tamper | Replay |
   |---|---|
   | residual 30.92 → 3.0 in the evidence artefact | 409 LOCKFILE_INTEGRITY_FAILURE (ARTIFACT_HASH_MISMATCH; "stored … solver_groups do not give the run's output_hash") |
   | iteration count 11 → 7 in the artefact | 409 (same) |
   | residual changed, artefact sha256 re-computed | 409 ("the outputs in the evidence artefact do not give the run's output_hash"; "stored solver_groups …") |
   | **iteration count changed, artefact sha256 and run output_hash re-computed** | **201 REPRODUCED_WITHIN_TOLERANCE**, "method outputs within tolerance, rule results and assessment identical" (PR-S3THERM-003) |
   | T_h row value + 1 | 409 ("stored method_outputs …") |
   | t_c row set to SOLVER_NOT_CONVERGED / null | 409 |

   Before each tamper the replay is REPRODUCED; a second run of the same revision gives identical plan and output
   hashes (author test, reproduced).
6. **Staleness (CL-S3THERM-002)**, two points, oracle "every output that changes in a new run must be stale in the
   old run":

   | Change | Stale outputs / T_j rule results | Outputs that change in a new run | False current | Preview |
   |---|---|---|---|---|
   | T_amb at OP2 25 → 30 °C | 62 (the four group analyses, OP2 only) / 12 | 62 | none | 62 / 12 |
   | f_sw DESIGN_WIDE (read by switching only) | 124 (all four members, both points) / 24 | 124 | none | consistent (the count includes a second, partly stale run) |
   | R_th,ha DESIGN_WIDE | 124 / 24 | 124 | none | consistent; on a fresh run 124 / 24 exactly |

   Back to the run's value → nothing stale. The waveform and line current stay current. `_closure` is a plain
   fixed-point closure (it repeats until nothing changes, each pass over all rows, at most depth + 1 passes): correct
   for cycles, no blow-up. The preview uses the same closure. Without a group, the preview equals the actual stale set
   (62 / 62).
7. **Packaging** (scripts over the files):
   - `methods.losses@1.1.0` equals the reworked `@1.0.0` method by method, except for the version, the `coupling`
     fields, one more `sources` entry and assumption text. Vectors are identical. `modulation` is the first input of
     conduction and switching. The three kernel hashes equal the current kernel files.
     `wave.2l_carrier_based` is not in 1.1.0 (it is not in the loop), which is correct.
   - `params.core` 1.6.0 = 1.5.0 + 7 definitions; none removed or changed.
   - `topo.inverters` 2.11.0 differs from 2.7.0 only in the revision (1.11.0), the bindings (loss methods `^1.1`,
     JUNCTION_TEMPERATURE) and two added rules. No collision: the test fixtures publish 2.8.x / 2.9.x (S3-PLAN,
     S2-ST) and 2.12.x (this task); S3-MAG ships 2.10.0 (revision 1.10.0); S3-ENV and UI-02 ship no newer version. See
     observation PR-S3THERM-007 on lineage.
   - FIXTURE labels: all four new package labels say FIXTURE / author-chosen where the sources do not state a value;
     the fallback thresholds carry "author-chosen (PROPOSED, S3-THERM T-04)" in the policy itself. The Foster pairs in
     `fixture_devices.json` say "time constants illustrative, no source", and the steady-state method does not use
     them. No manufacturer data invented.
8. **Older runs** (real old software, `probes/xv_a.py` / `xv_b.py`): built, run, frozen and replayed by **S3-LOSS
   59a1f7a**, replayed by 079f8ed before and after publishing every package:
   - S2 reference design → **REPRODUCED** d3ee97649aba (the S2 golden output hash), all integrity flags true.
   - S3-LOSS design (FIXTURE IGBT at six positions, plan format 2) → **REPRODUCED** ee9e4d58afca.
   - The plan-format-1 replay, the S3-PLAN, S3-COMP, S3-IMP and S3-LOSS replay tests pass in the full suite (item 1).
9. **Planted defects** (`/tmp/rev-therm/mut_therm.py`, log `logs/mut_therm.log`; kernel hashes re-pinned for kernel
   mutations), against `test_solver_groups.py` + `test_s3therm_api.py` (+ `test_s3imp_api.py` for the impact
   mutations): **19 planted, 14 caught, 5 missed**.

   | # | Defect | Result |
   |---|---|---|
   | T01 | convergence ignores τ_rel | caught |
   | T02 | Broyden switch counts every iteration | caught |
   | T03 | Broyden switch one iteration late (> k_fp) | caught |
   | T04 | no divergence test after the switch (the 1000× rule) | **missed** |
   | T05 | non-finite Φ reported as NOT_CONVERGED | caught |
   | T06 | best residual not reset at the switch | **missed** |
   | T07 | switch iteration not recorded | caught |
   | T08 | SOLVER_DIVERGED not counted as unsolved in the assessment | **missed** |
   | T09 | a member without a coupling accepted | caught |
   | T10 | two policy owners: the first is taken | caught |
   | T11 | load check: unknowns need not be outputs | caught |
   | T12 | impact closure: one pass only | caught, by an S3-IMP chain test only; the THERM staleness test passes with it |
   | T13 | impact preview not transitive | caught, by an S3-IMP test only |
   | T14 | thermal kernel: T_h ignores n | caught (vector S3T-03) |
   | T15 | thermal kernel: T_c uses P_T only | caught (vector) |
   | T16 | a flagged (kept) member value ends the group | **missed** |
   | T17 | SOLVER_DIVERGED not an evaluator status code | **missed** |
   | T18 | initial-guess offset ignored | caught (TV-G08-001) |
   | T19 | relaxation ignored | caught |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 | MET | plan rows `step_kind` SOLVER_GROUP, `group_id` SG-ET; other-group cycle → 409 DEPENDENCY_CYCLE (author); my planner cases 3–8. PR-S3THERM-005 for two accepted edge cases |
| 2 | MET, with gaps | relaxation, criterion, residual history, Broyden switch (recorded), budget, non-finite → DIVERGED, per-context status: all verified (items 2–3). The 1000× divergence rule is not pinned by any test (PR-S3THERM-004). Broyden can return an unstable equilibrium (PR-S3THERM-002) |
| 3 | MET | re-derived independently (item 2) |
| 4 | PARTIAL | no temperature and ERROR on the T_j rules ✔. "Assessment not FEASIBLE" holds only while the T_j rules are instantiated: with another rule only, N1 gives FEASIBLE (PR-S3THERM-001) |
| 5 | MET | N2: SOLVER_NOT_CONVERGED, withheld, INCOMPLETE, also with TC-03 only |
| 6 | MET | replacement finding; entered T_j drives the coupled loss methods without the group. See PR-S3THERM-006 on the T_j rule |
| 7 | PARTIAL | record in the evidence and the hash ✔, replay REPRODUCED ✔, five tamper cases detected ✔. A record difference with consistent hashes is reported as REPRODUCED_WITHIN_TOLERANCE (PR-S3THERM-003) |
| 8 | MET | cross-version replays (item 8); no existing package file changed (git diff) |
| 9 | MET | PASS 46.7 K, FAIL −3.3 K, UNKNOWN for PF, ERROR for N1/N2 (author, reproduced); missing T_j,max → ERROR; missing margin → UNKNOWN |
| 10 | MET | three thermal vectors (SRC D.14.2 and DERIVED) run at load; load checks for coupling and policy (T09–T11 caught) |
| 11 | MET | my full run: 2,802 passed, 267 skipped, 0 failed. ruff and OpenAPI not rerun (author: clean) |
| 12 | MET for the report | RESULT_r1 with checklist, self-check and mutation table; the review is this file |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3THERM-001 | **MAJOR** | `src/peep/analysis/runs.py` (`UNSOLVED`, `unsolved_outputs`, `assess`); `docs/adr/DR-069.md` item 4; `tasks/S3-THERM/DECISIONS.md` T-03 | **A runaway can be called FEASIBLE.** The assessment counts only SOLVER_NOT_CONVERGED and SOLVER_DIVERGED outputs as "did not converge". When SG-ET ends because a member gives no value, the group outputs are withheld with that member's status, and the assessment ignores them unless a rule reads them. Two examples: G-08 item 10 names OUT_OF_MODEL_RANGE as the runaway status of TV-G08-N1, and a missing curve gives MISSING_COMPONENT_DATA. The T_j-limit rules are instances that a user adds; they are not automatic. A design with another rule (TC-03) and no T_j rule therefore gets FEASIBLE for a thermal runaway. DR-069 item 4 says the opposite: "Any other context: every group output withheld …; the assessment is INCOMPLETE with 'SOLVER GROUP DID NOT CONVERGE' even when no rule reads them". So does the lead's rule that a non-converged group never gives FEASIBLE. Acceptance 4 passes only because its test instantiates the T_j rules | HTTP (validation item 4), TH_CASE declared NOT_CONNECTED, TC-03 only: TV-G08-N1 (group OUT_OF_MODEL_RANGE at iteration 2) → **FEASIBLE**, reasons []; E_sw curve missing (group MISSING_COMPONENT_DATA) → **FEASIBLE**; TV-G08-N2 → INCOMPLETE (correct) | Take the group status from the convergence record, not from the output statuses: in `assess` (or `evaluate_rules`), add one reason per group context whose record status is not CONVERGED: `SOLVER GROUP DID NOT CONVERGE: SG-ET in <ctx>: <status> (<reason>)`. Make the assessment INCOMPLETE in that case, for runs that carry `solver_groups` only, so older runs hash as before. Decide with the owner whether a group context that is UNKNOWN_INPUT (unknown PF or T_amb) counts too; DR-069 item 4 says "any other context", which includes it. Tests through HTTP: N1 with TC-03 only → INCOMPLETE naming OUT_OF_MODEL_RANGE; the missing-curve case → INCOMPLETE; N2 unchanged; TV-G08-001 hashes unchanged. Sweep: any other place that tells "converged" from output statuses (`unsolved_outputs`, the release check P8) | — | NEW |
| PR-S3THERM-002 | MINOR | `src/peep/analysis/solver_groups.py::solve` (Broyden branch); DR-069 item 3; RC-101 | **Broyden can return a thermally unstable equilibrium as CONVERGED.** D.6: local convergence needs ρ((1−ω)I + ωJ_Φ) < 1, and for SG-ET this means R_th·∂P/∂T_j < 1 "or the device is in thermal runaway … Non-convergence is then a real engineering finding". After the switch, the runner accepts any root of Φ(x) − x. When the fixed point runs away *monotonically* (the residual grows without oscillating, a positive eigenvalue above 1) and Broyden then finds a root, that root is an unstable equilibrium: the device runs away from it. The run reports CONVERGED, the T_j rules PASS, and the assessment can be FEASIBLE. (When the fixed point *oscillates*, the root is physically stable — the oscillating probe — and Broyden is right.) It needs strongly convex loss curves, so it is unlikely with real devices; the FIXTURE N1 device is linear in T_j and is caught by the negative-loss checks | HTTP, FIXTURE curves rising 5 %/K, 20 kW, R_th,ha 0.068 K/W: CONVERGED in 16, Broyden at 9, T_j 80.21 °C, spectral radius of J_Φ at that point **2.97**, T_j rules PASS, **FEASIBLE** with TH_CASE NC. My model has the stable root at ≈ 48.5 °C. Pure runner: Φ = 40 + 42·e^(0.05(T−80)) from 78.5 °C → CONVERGED at the unstable root 78.0 °C | After a context converges on the Broyden branch, check stability before accepting it: estimate the dominant eigenvalue of J_Φ at x* (J_Φ = I + J_F, from the Broyden J⁻¹ or one finite-difference sweep of Φ over the unknowns — one Φ call per unknown, vectorised over contexts). If a real eigenvalue is ≥ 1, report SOLVER_DIVERGED with the reason "unstable equilibrium (thermal runaway, ρ = …)". Record the estimate in the record. Add an HTTP test with these FIXTURE curves, and record the rule in RC-101 / T-04 | — | NEW |
| PR-S3THERM-003 | MINOR | `src/peep/analysis/runs.py::replay_run` (comparison after the output hashes differ) | **The replay does not compare the convergence record.** If the stored record differs from the recomputed one while the outputs, rule results and assessment are equal, the replay says REPRODUCED_WITHIN_TOLERANCE, "method outputs within tolerance, rule results and assessment identical", and does not mention the record. That happens with a tamper that re-computes the artefact sha256 and the run's output_hash, or with a later runner that takes a different path to the same point. Acceptance 7 asks for the record to be reproduced | Tamper "iterations+sha+run" (validation item 5) → 201 REPRODUCED_WITHIN_TOLERANCE; simpler tampers → 409 | When the hashes differ, compare `inputs.groups` with the stored record per group and context: status, iterations, method and switch iteration exactly, residuals within the policy tolerance. On a difference, add "convergence record differs: <group> <ctx> <field> stored … replay …" and make the result NOT_REPRODUCED. Add a test with the consistent-hash tamper | — | NEW |
| PR-S3THERM-004 | MINOR | `tests/analysis/test_solver_groups.py`, `tests/db/test_s3therm_api.py` | **Five planted defects pass every test**: T04 (the D.6 DIVERGED rule after the switch), T06 (best residual not reset at the switch), T08 (SOLVER_DIVERGED not counted in the assessment), T16 (a member value kept with an OUT_OF_MODEL_RANGE flag ends the group), T17 (SOLVER_DIVERGED not an evaluator status code). The divergence test accepts "SOLVER_DIVERGED or SOLVER_NOT_CONVERGED", so the author-chosen 1000× rule (RC-101) is unpinned, and no test drives SOLVER_DIVERGED through HTTP to a rule and the assessment. The THERM staleness test also passes with a one-pass closure (T12; an S3-IMP test catches it) | Planted-defect table | Add: a pure-runner case whose Broyden residual grows ≥ 1000× and must give SOLVER_DIVERGED (T04, T06); an HTTP or run-level case where a group context is SOLVER_DIVERGED and the T_j rules give ERROR and the assessment INCOMPLETE (T08, T17); a group run with LINEAR-extrapolated (flagged) member values that converges and keeps the flag (T16); and a group staleness case whose closure needs more than one pass in key order (T12) | — | NEW |
| PR-S3THERM-005 | MINOR | `src/peep/analysis/planner.py::declared_group`; `runs.run_group` (`others` order); DR-069 item 1 | **Two kinds of cycle are accepted as a solver group although the policy does not cover the whole cycle.** (a) Three members all declare SG-ET, and the two non-owners also read each other (a sub-cycle not through the owner's unknowns). The runner then runs that sub-cycle once per iteration in key order with last round's values, and the convergence test looks only at the owner's unknowns. (b) A member whose only coupling is on an input outside the cycle still counts as declaring the group. Neither case occurs with the shipped packages. Also, D.11.2 says `SolverGroup(c, policy=merge_policies(c))`; the build requires exactly one policy owner and refuses two. That is a narrower reading (T-02), but there is no RC row for it | `calc/planner_probes.py` cases 10 and 2 → SOLVER_GROUP; case 10 sub-plan of the non-owners: a CYCLE step | In `declared_group`, also require that the members without the owner form no cycle (the unknowns cut every cycle), and that each member's coupling is on an input or output that is an edge of the component; otherwise DEPENDENCY_CYCLE. Add an RC row: "one policy owner instead of D.11.2 merge_policies" | — | NEW |
| PR-S3THERM-006 | MINOR | `tasks/S3-THERM/DECISIONS.md` T-10; register OI-071 (BUILT note); `thermal.tj_limit_t/_d` | **The T_j limit can PASS on a guessed temperature.** Without the thermal analysis planned, an entered ASSUMED T_j (125 °C) feeds the T_j-limit rules. They PASS and the assessment is FEASIBLE, and nothing in the reasons says that T_j was assumed. N-09 / OI-071 say "the junction-temperature limit is UNKNOWN wherever it depends on PF or Tj". T-10 asks the owner only about the loss methods, not about the limit rule, and the OI-071 "BUILT" note cites only the PF case | HTTP: no JUNCTION_TEMPERATURE, T_j rules, TH_CASE NC → all PASS, FEASIBLE, reasons []; the rule's input record shows `pos.switch.t_j_diode … {"parameter": true}` | Narrowest reading of N-09: the T_j rules give UNKNOWN when T_j is not DERIVED by a group in that context (or at least add an assessment reason "T_j limit checked against an entered T_j"). Otherwise put the question in T-10 explicitly (plain words: "may the limit check pass on a temperature you typed in?") and correct the OI-071 note | — | NEW |
| PR-S3THERM-007 | OBSERVATION | `packages/fixtures/topo.inverters@2.11.0.json`; `task/S3-MAG` `topo.inverters@2.10.0.json`; `tests/contracts/test_shipped_packages.py` comment | **Topology lineage at merge time.** 2.11.0 is rebuilt from 2.7.0 (losses); S3-MAG's 2.10.0 is rebuilt from 2.6.0 (magnetics). The numbers do not collide, but neither file has the other's bindings. Whichever branch merges second must rebuild its topology version on the other's, or the newest topology has no magnetics (or no losses and thermal). Also: once 1.1.0 is published, designs on 2.7.0 (`^1.0`) resolve the loss methods to 1.1.0, so their draft runs go stale (same kernels, new plan hash; frozen revisions keep 1.0.0). The comment in `test_shipped_packages.py` still says "topo.inverters 2.8.0" | Package lists of the branches; binding ranges | Note the rebuild in the merge instructions for the owner; fix the comment | — | NEW |
| PR-S3THERM-008 | OBSERVATION | `solver_groups.solve` (switch rule), RC-101, T-04 | **The D.6 fallback rule never fires on a slowly decaying oscillation.** "k_fp iterations without monotone residual decrease" is read as five consecutive iterations without a new best residual. A slowly decaying oscillation gives a new best almost every iteration, so it never switches and ends SOLVER_NOT_CONVERGED, although a solution exists. In my model a near-period-2 case switched only at iteration 49. The reading is faithful to the D.6 sentence; the D.6 table also lists Broyden for "slow fixed-point convergence". The numbers are recorded as author choices (RC-101, T-04, and the policy's own `source` text) | HTTP: losses falling 2 %/K, R_th,ha 0.05 → NOT_CONVERGED at 100, no switch | Owner question (below); no change needed for this round | — | NEW |

### Faithfulness of T-01…T-10, RC-101, RC-120

| Item | Reading | Recorded? |
|---|---|---|
| T-01 DR-014 built (fixed point, Broyden, per context) | Faithful to D.6 / D.11.3; per-context independence verified | Yes (DR-014 note, DR-069) |
| T-02 cycle allowed only when all members declare one group and one owner | Faithful to D.11.2's `coupling_declared` test. "Exactly one owner" is narrower than `merge_policies(c)`, and two edge cases slip through | Partly — PR-S3THERM-005 |
| T-03 no values when not converged; never FEASIBLE | Values: withheld in every non-converged context ✔ (also one member withholding). "Never FEASIBLE": not for member-status endings | **No** — PR-S3THERM-001 |
| T-04 / RC-101 k_fp = 5, divergence 1000× | Labelled author-chosen in RC-101, T-04 and the policy `source`. Behaviour verified; the 1000× rule untested (PR-S3THERM-004); no stability check (PR-S3THERM-002) | Yes |
| T-05 record in the evidence, no table | Faithful; content-addressed, rebuilt by the integrity check; replay comparison incomplete (PR-S3THERM-003) | Yes |
| T-06 / RC-120 lower-case keys `thermal.tj_limit_t/_d` instead of TC-13 | Narrowest: Part F stops at TC-12, and the schema allows the key form; no number invented. Diode limit uses the module's single T_j,max fact (said in RC-120) | Yes |
| T-07 / OI-088 T_amb per point on the stage | Narrow; G-08 needs T_amb, S3-ENV not built | Yes |
| T-08 / OI-089 no heatsink limit | Faithful (no data) | Yes |
| T-09 start T_amb + 40 K | Worksheet value; reproduces the D.14.2 table exactly | Yes (policy `source`) |
| T-10 entered T_j used without a group; group output wins with a finding | Faithful for the loss methods. The T_j-limit rule also PASSes on the entered guess | Partly — PR-S3THERM-006 |

### Other checks (no finding)

- Module ownership: group outputs are written through the run's own binding path; the convergence record lives in WP2
  evidence through `wp2_evidence`; no new table, no migration.
- Kernels import only the standard library; the runner is platform code (numpy) with its version (`peep-solver-groups
  1.0.0`) in every record.
- `SOLVER_DIVERGED` added to the error catalogue as a RESULT_STATUS (http_status null) and to the evaluator status
  codes; schema `coupling` and `solver_group` fields marked NEW / PROPOSED.
- Existing tests changed only in package-version constants (newest `params.core` 1.6.0; package count 27); no
  assertion was weakened.

## Validation-claims check

No physical validation is claimed. The D.14.2 agreement is now confirmed by an independent fixed point iteration (mine)
and by a second operating point, not only by the worksheet. The author's mutation table (M1–M10) agrees with mine where
the two overlap (M2 ↔ T19, M3 ↔ T02/T03, M4 ↔ budget, M5 ↔ withholding). The claim in RESULT_r1 §3 that "a
non-converged group must not produce a FEASIBLE verdict" is MET does not hold for member-status endings
(PR-S3THERM-001).

## Items the reviewer could not verify

- ruff and the OpenAPI check (not rerun; no route changed); CI on GitHub.
- Real datasheet curves or measurements (FIXTURE only; S3-Q1/Q2).
- Whether convex real-device curves reach the PR-S3THERM-002 case in practice; my example uses FIXTURE curves rising
  5 %/K.

## Decisions the reviewer believes need the owner

Plain language:

1. **When the temperature calculation does not settle (PR-S3THERM-001, T-03).** Today a run is "incomplete" when the
   repeated temperature calculation runs out of rounds. It is not "incomplete" when the calculation stops because
   the temperatures left the device data (the runaway case) or because data are missing — unless a junction-temperature
   check happens to be added to the design. Recommended: any operating point where the temperature calculation did not
   finish makes the result "incomplete", and the reason is shown.
2. **Temperature points that are not stable (PR-S3THERM-002).** The fallback method can land on a temperature where
   the device is balanced but unstable (a small rise makes it run away). Recommended: test stability and report
   "runaway" instead of a temperature.
3. **Limit check on a typed-in temperature (PR-S3THERM-006, T-10).** If no temperature calculation is planned, should
   the junction-temperature limit check pass or fail on a temperature the user typed in, or say "unknown"?
   Recommended: "unknown", as the earlier rule N-09 says.
4. **When to switch to the faster method (PR-S3THERM-008, T-04).** The switch happens only when the calculation stops
   improving for 5 rounds. A calculation that improves very slowly never switches and can run out of rounds. Options:
   keep it (it follows the text), or also switch when the improvement per round is very small.
5. **Topology versions at merge (PR-S3THERM-007).** The thermal and magnetics branches each made a new inverter
   topology version from different starting points. The second one to be merged has to be rebuilt to include the
   first one's content.
6. The author's T-01…T-10 remain open as listed in `tasks/S3-THERM/DECISIONS.md`.
