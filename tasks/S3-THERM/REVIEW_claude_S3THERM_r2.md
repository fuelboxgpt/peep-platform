# Review — S3-THERM (solver groups, G-08 thermal, SG-ET, T_j limit) — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Opus 5.5), no part in the authoring; task review round 2, 2026-12-09 |
| Reviewed branch / commit | `task/S3-THERM`, head a80d71b; fix diff `a9cabc8..a80d71b` (includes the merge of S3-LOSS ede04b5 at ba496a2) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-THERM/REVIEW_claude_S3THERM_r1.md`, `RESPONSE_r1.md`, `DECISIONS.md` (T-02, T-04, T-10, T-11); `docs/adr/DR-069.md`, DR-068 item 11, DR-067 item 7 (diffs); register rows RC-101, RC-120, RC-121, OI-071, OI-111 (`register_data.py`, `Y_appendix_A.md`, `T_governance.md`); Rev 3.0 `D_methods_framework.md` D.4 status table, D.6 (all), D.11.2 pseudocode, D.11.3 status propagation; `G_methods.md` G-08 item 10; `contracts/schemas/domain/constraint_definition.schema.json`; `src/peep/analysis/solver_groups.py` (whole file), `runs.py` (`run_group`, `_replace_entered`, `_bind`, `check_rules` diff, `unsolved_groups`, `assess`, `group_record_differences`, `replay_run` diff), `planner.py` (`group_owner`, `declared_group`), `knowledge/loader.py` (function list; `derived_inputs` is read nowhere but `runs.py`); the four kernel-file diffs; package diffs of `methods.losses@1.0.0`, `@1.1.0`, `methods.dclink@1.0.0`, `topo.inverters@2.11.0`; `tools/packages/build_s3therm_packages.py` diff; `tests/analysis/test_solver_groups.py`, `tests/db/test_s3therm_api.py` (helpers and the new tests); kernel and manifest files of `task/S3-LOSS`, `S3-IMP`, `S3-PLAN`, `S3-COMP`, `S3-MAG`, `S3-ENV`, `UI-02`, `main` (hashes only) |
| Outcome | **ACCEPT** — all eight round-1 findings are closed; the MAJOR (PR-S3THERM-001) does not reproduce in any of the eight ways a group can end without a solution, also with two points where only one fails. Four new MINOR findings (009–012) and two observations (013, 014); none is a wrong verdict: 009 is an integrity gap that needs database superuser access, 010 gives the wrong refusal status (UNKNOWN_INPUT instead of DEPENDENCY_CYCLE) but never a value, 011 is test coverage, 012 is a missing load check |

## Validation runs (by the reviewer)

PostgreSQL 16 at `/tmp/pg5557`, `PEEP_REQUIRE_DB=1`, scratch copies of a80d71b under `/tmp/rev-therm2/` (`copy` for
probes, `mut` for planted defects); a fresh database per test. Probe files: `copy/tests/db/test_zz_rev_therm.py`
(the round-1 probes, unchanged), `copy/tests/db/test_zz_rev_therm2.py` (new, HTTP + PostgreSQL),
`calc/stab_probes.py` and `calc/planner_probes2.py` (pure runner and planner), `calc/derived_typo.py`,
`probes/xv_a.py` / `xv_b.py` (cross-version); logs in `/tmp/rev-therm2/logs/`.

1. **Targeted suites** (not the full suite, as instructed): `pytest -q tests/db/test_s3therm_api.py
   tests/db/test_s3loss_api.py tests/db/test_s3imp_api.py tests/db/test_s3plan_api.py tests/contracts tests/analysis
   tests/golden` → **"1376 passed in 602.90s"**, 0 skipped, 0 failed. This includes the kernel vectors at load, the
   register-sync tests, the shipped-package tests (older constraint packages without `derived_inputs` load), the S2
   golden and the S3-PLAN / S3-LOSS replay tests.
2. **Round-1 probes re-run on a80d71b** (`logs/r1probes.log`; "1 failed, 14 passed" — the one failure is my
   no-fallback policy package, which the schema refuses, as in round 1):

   | Round-1 case | Round 1 (079f8ed) | Now (a80d71b) |
   |---|---|---|
   | TV-G08-001 / my OP2 | 11 / 12 iterations, residuals 30.919, 13.402, 5.833 / 33.515, 14.796, 6.558 | identical; T_j 118.27906 / 112.09320 °C, bit-identical to round 1 |
   | Oscillating (losses falling 3 %/K) | CONVERGED 15, Broyden at 8 | same; stability recorded: largest real eigenvalue −0.175, spectral radius 1.92; still CONVERGED ✔ |
   | **Unstable equilibrium** (5 %/K, 20 kW, R_th,ha 0.068) | CONVERGED, T_j rules PASS, **FEASIBLE** | **SOLVER_DIVERGED** "unstable equilibrium … real eigenvalue 2.966 ≥ 1" (my finite difference in round 1: 2.97); T_j rules ERROR SOLVER_DIVERGED; INCOMPLETE ✔ |
   | **N1 runaway, TC-03 only, TH_CASE NC** | **FEASIBLE** | INCOMPLETE "SOLVER GROUP DID NOT CONVERGE: SG-ET in ENV-S3/OP1: OUT_OF_MODEL_RANGE (… T_j = 393.418 degC outside [25, 150] …)" ✔ |
   | **E_sw curve missing, TC-03 only** | **FEASIBLE** | INCOMPLETE "… MISSING_COMPONENT_DATA (… e_sw_a_hi …)" ✔ |
   | N2 budget 3, TC-03 only | INCOMPLETE | INCOMPLETE "… SOLVER_NOT_CONVERGED (iteration budget 3 spent)" ✔ |
   | Control: converged, TC-03 only / T_j rules, TH_CASE NC | FEASIBLE | FEASIBLE, reasons [] ✔ (no false INCOMPLETE) |
   | **Entered ASSUMED T_j, no thermal analysis, TH_CASE NC** | T_j rules PASS, **FEASIBLE** | T_j rules all UNKNOWN, trace "… is not computed by a method of this run (an entered value) … UNKNOWN (N-09)", INCOMPLETE ✔ |
   | N2 with an entered T_j | T_j rules ERROR | ERROR (the entered value is replaced, with the finding) ✔ |
   | Three points: normal / T_amb 120 °C / PF unknown | CONVERGED / OUT_OF_MODEL_RANGE / UNKNOWN_INPUT | same; OP1 T_j bit-identical to a one-point run ✔ |
   | Record tamper "iterations + sha + run" | **201 REPRODUCED_WITHIN_TOLERANCE** | **409** "convergence record differs: SG-ET ENV-S3/OP1 iterations: stored 7, replay 11" ✔ |
   | The five other record / row tampers | 409 | 409 ✔ |

3. **PR-S3THERM-001, new cases** (`test_zz_rev_therm2.py`, HTTP, TC-03 only, TH_CASE NOT_CONNECTED, so that no T_j rule
   can carry the verdict):

   | Case | Group record | Assessment and reason |
   |---|---|---|
   | Two points: OP1 normal, OP2 T_amb 120 °C | OP1 CONVERGED 11; OP2 OUT_OF_MODEL_RANGE at 1 | INCOMPLETE, **one** reason, naming OP2 only; OP1 T_j 118.27906 °C kept, OP2 withheld ✔ |
   | T_amb not entered | UNKNOWN_INPUT, 0 iterations | INCOMPLETE "… UNKNOWN_INPUT (initial guess input t_amb … is UNKNOWN_INPUT)" ✔ |
   | PF not entered | UNKNOWN_INPUT at 1 | INCOMPLETE "… UNKNOWN_INPUT (… i_l_rms is UNKNOWN …)" ✔ |
   | Unstable equilibrium | SOLVER_DIVERGED at 16 | INCOMPLETE "… SOLVER_DIVERGED (unstable equilibrium …)" ✔ |
   | Budget 3 | SOLVER_NOT_CONVERGED | INCOMPLETE ✔ |

   Together with item 2 this covers every ending: runaway (OUT_OF_MODEL_RANGE), missing data, UNKNOWN input (initial
   guess and member), budget, DIVERGED (unstable equilibrium; the non-finite and 1000× endings are pinned by the unit
   tests), and a one-of-two failure.
4. **PR-S3THERM-002, stability check** (`calc/stab_probes.py`, pure runner):

   | Case | Result | Note |
   |---|---|---|
   | Φ = 40 + 42e^(0.05(T−80)) from 78.5 °C | SOLVER_DIVERGED, estimate 1.9036 | analytic J_Φ at that x: 1.89985 (forward-difference error 0.2 %) ✔ |
   | 2-D: oscillating + convex stable root | CONVERGED, estimate 0.44378 | analytic 0.44267 ✔ |
   | Complex pair −3 ± 1i (stable oscillation) | CONVERGED, no real eigenvalue | ✔ |
   | Real {−2.52, 0.62} | CONVERGED, 0.6192 | ✔ |
   | Complex pair 1.5 ± 1i (Re > 1) | **CONVERGED** | unstable for dT/dt = Φ − T; see PR-S3THERM-013 (not reachable in SG-ET) |
   | Eigenvalues {−2.5, exactly 1.0} (linear) | CONVERGED, estimate **0.9999999999999417** | the finite difference rounds below 1; PR-S3THERM-013 |
   | Fixed point started 0.002 K above the unstable root 77.996 °C (slope 1.90) | **CONVERGED in 1 iteration, FIXED_POINT, no check** | PR-S3THERM-013 |
   | No equilibrium at all (K = 20e^1.00025; min(Φ − T) = 0.005 K < τ_abs) | **CONVERGED in 96, FIXED_POINT**, x = 59.55 °C | a "ghost" at a saddle-node; inherent to the D.6 residual test; PR-S3THERM-013 |

   Can relaxation converge to an unstable point? Not by iterating: with ω ∈ (0, 1] and a real eigenvalue λ ≥ 1 the
   relaxed eigenvalue (1 − ω) + ωλ is ≥ 1, so the point repels. It can be *accepted* when the start already lies
   within τ/(λ − 1) of it (iteration 1), and the residual test can be met where no equilibrium exists. Status:
   SOLVER_DIVERGED fits G-08 item 10 ("SOLVER_DIVERGED (runaway)"); the D.6 table lists only NOT_CONVERGED for the
   Broyden row (PR-S3THERM-014).
5. **PR-S3THERM-003, record tampers** (frozen TV-G08-001 revision; each tamper alone; the artefact sha256 and the
   run's output_hash re-computed so that the integrity check passes and only the replay can find it):

   | Tamper | Replay |
   |---|---|
   | status → SOLVER_NOT_CONVERGED | 409 "status: stored 'SOLVER_NOT_CONVERGED', replay 'CONVERGED'" ✔ |
   | iterations + 1 | 409 "iterations: stored 12, replay 11" ✔ |
   | method → BROYDEN | 409 "method: stored 'BROYDEN', replay 'FIXED_POINT'" ✔ |
   | switched_at → 3 | 409 "switched_at: stored 3, replay None" ✔ |
   | residual + 0.5 K (beyond τ_abs) | 409 "residuals: stored [31.419…], replay [30.919…]" ✔ |
   | residual dropped (shorter history) | 409 ✔ (message shows equal first four values; length not named) |
   | residual + 0.005 K (within τ_abs) | 201 REPRODUCED_WITHIN_TOLERANCE — by design (DR-069 item 5); the message does not name the record |
   | record removed | 409 (integrity check) ✔ |
   | **stored policy tol_abs → 10⁶ and residual + 5 K** | **201 REPRODUCED_WITHIN_TOLERANCE** ✘ (PR-S3THERM-009) |
   | **policy relaxation 0.7 → 0.5** | **201** ✘ |
   | **runner version / members reversed / an unknown dropped** | **201** ✘ |
   | **reason added / stability added** | **201** ✘ |

   Legitimate replays are not quarantined: the fixed-point revision and a frozen **Broyden** revision (oscillating
   device, CONVERGED 15, switch at 8, stability recorded) both replay **REPRODUCED**. On the Broyden revision, a
   tampered stability estimate (0.5) also gives 201 ✘.
6. **PR-S3THERM-005, crafted cycles** (`calc/planner_probes2.py`, `planner.plan`):

   | Case | Result |
   |---|---|
   | 01 control (A, B; B owner) | SOLVER_GROUP ✔ |
   | 02 coupling only on an input from outside the cycle | CYCLE ✔ |
   | 03 sub-cycle among non-owners | CYCLE ✔ |
   | 04 two owners | CYCLE ✔ |
   | 05 owner outside the cycle | CYCLE ✔ |
   | 06 nested cycles, all through the owner's unknown | SOLVER_GROUP ✔ (correct: the unknown cuts both) |
   | 07 nested cycles, one not through the owner | CYCLE ✔ |
   | 10 three-member ring | SOLVER_GROUP ✔ |
   | 11 member couples only on an output nobody reads | CYCLE ✔ |
   | **08 a second loop through an owner output that is not an unknown** | **SOLVER_GROUP** ✘ (PR-S3THERM-010) |
   | **09 the only loop runs through a non-unknown owner output** | **SOLVER_GROUP** ✘ |

   RC-121 states the departure from D.11.2 fairly (D.11.2 merges policies and gives no merge rule; one owner is
   narrower; the merge rule is an owner question). Its parenthetical "(the other members form no cycle)" is not the
   same as "the owner's unknowns cut every cycle" (cases 08, 09).
7. **PR-S3THERM-006, `derived_inputs`.** Backward compatible: the field is optional; every older constraint and
   topology package loads (shipped-package tests in item 1). The schema has `additionalProperties: false`, so software
   older than a80d71b refuses a package that carries the field; only the unpublished `topo.inverters` 2.11.0 does.
   HTTP: entered ASSUMED T_j without the thermal analysis → UNKNOWN (item 2); a SPECIFIED T_j cannot be entered at all
   ("422 CONFIGURABILITY_VIOLATION": T_j is DERIVED), so "entered" means ASSUMED here; group planned and T_j also
   entered → the group value replaces it (finding) and the rules PASS; the author's margin test gives FAIL on a
   group-derived T_j (suite). Narrowest reading: yes — N-09 says the limit is UNKNOWN where it depends on an unknown
   T_j, an ASSUMED T_j is a guess, and the rule never turns that guess into PASS or FAIL; T-10 asks the owner the
   reverse question in plain words. Gap: nothing checks the entries at load (PR-S3THERM-012): with
   `derived_inputs: ["pos.switch.tj_typo"]` the package has no schema error, and no semantic check reads the field.
8. **Kernel-header edit.** `git diff a9cabc8..a80d71b`: the four kernel files change only in the first docstring
   line (now "edited once before the first owner publication (DR-068 item 11) …"); in `methods.losses@1.0.0` (3),
   `methods.dclink@1.0.0` (1) and `methods.losses@1.1.0` (2) the only changed lines are `source_sha256` (0 other
   changed lines). `sha256sum` of each kernel file equals its pin (f57c19cc…, a61cc99c…, 2668e9c6…, cb125e37…); no old
   hash remains anywhere in a80d71b. Vectors pass (item 1). Earlier replays on this branch: S2 golden, S3-PLAN chain,
   S3-LOSS replay tests pass (item 1). Cross-version (real old software, S3-LOSS code built, ran, froze; a80d71b
   replayed): S2 reference design **REPRODUCED d3ee97649aba**; S3-LOSS design **NOT_REPRODUCED** "kernel file of …
   loss_conduction_generic_v1_0_0:compute changed (sha256 a61cc99c…, pinned 5f55ba8a…)", before and after publishing
   (re-publishing is refused as PACKAGE_IMMUTABLE). In round 1 the same case was REPRODUCED ee9e4d58afca. This is the
   consequence DR-068 item 11 now states; no owner install exists. See the integration notes.
9. **Planted defects** (`/tmp/rev-therm2/mut2.py`, log `logs/mut2.log`; against `test_solver_groups.py` +
   `test_s3therm_api.py`): **21 planted, 12 caught, 9 missed.**

   | # | Defect | Result |
   |---|---|---|
   | T04 | no divergence test after the switch | caught |
   | T06 | best residual not reset at the switch | caught |
   | T08 | a SOLVER_DIVERGED group context not counted in the assessment (`unsolved_groups` skips it) | **missed** — the only DIVERGED HTTP test also has T_j rules that give ERROR |
   | T12 | impact closure one pass | caught (now by the THERM test) |
   | T16 | flagged member values end the group | caught |
   | T17 | SOLVER_DIVERGED not an evaluator status code | caught |
   | N01 | stability threshold > 1 instead of ≥ 1 | **missed** (low value: a finite difference never lands on 1 exactly) |
   | N02 | stability threshold 2.0 | caught |
   | N03 | spectral radius instead of the largest real eigenvalue | caught |
   | N04 | no re-evaluation of Φ at the solution after the sweep (Broyden outputs from a perturbed point, ≈ 0.1 K off on one unknown) | **missed** |
   | N05 | Jacobian of the first unknown only | caught |
   | N06 | "stability could not be checked" accepted as CONVERGED | **missed** |
   | N07 | stability check only for the first Broyden context | **missed** |
   | N08 | record comparison on iterations only (status, method, switch dropped) | **missed** |
   | N09 | record comparison ignores residuals | **missed** |
   | N10 | record difference NOT_REPRODUCED instead of integrity failure | caught |
   | N11 | an UNKNOWN_INPUT group context not counted | **missed** |
   | N12 | only the first group context counted | **missed** |
   | N13 | planner: a coupling on an output not on-edge | caught |
   | N14 | `derived_inputs`: every parameter treated as derived | caught |
   | N15 | assessment reason text omitted | caught |

## Closure of round-1 findings

| ID | Severity | Closure | Evidence |
|---|---|---|---|
| PR-S3THERM-001 | MAJOR | **VERIFIED_CLOSED** | Items 2 and 3: every non-CONVERGED ending gives INCOMPLETE with the group, context, status and reason, without any T_j rule; one-of-two failure names only the failing point; converged controls stay FEASIBLE. Status comes from the record, no hand-kept list. Test gaps (T08, N11, N12) in PR-S3THERM-011 |
| PR-S3THERM-002 | MINOR | **VERIFIED_CLOSED** | Item 4 and item 2: my round-1 case is now SOLVER_DIVERGED with eigenvalue 2.966; estimate within 0.2 % of the analytic value; oscillating and complex stable maps still converge; TV-G08-001 record and hash unchanged. Edge cases outside the Broyden branch: PR-S3THERM-013; status label: PR-S3THERM-014 |
| PR-S3THERM-003 | MINOR | **VERIFIED_CLOSED** (as asked in round 1) | Item 5: status, iterations, method, switch and residuals beyond tolerance are all detected and quarantined; legitimate fixed-point and Broyden replays REPRODUCED. The fields round 1 did not name (policy, members, unknowns, runner, reason, stability) and the tolerance source are PR-S3THERM-009 |
| PR-S3THERM-004 | MINOR | **VERIFIED_CLOSED** for T04, T06, T12, T16, T17 | Item 9. T08, planted against the new code, survives: carried into PR-S3THERM-011 |
| PR-S3THERM-005 | MINOR | **VERIFIED_CLOSED** for cases (a) and (b) | Item 6, cases 02, 03, 05, 07, 11. A loop through a non-unknown owner output: PR-S3THERM-010. RC-121 added and fair |
| PR-S3THERM-006 | MINOR | **VERIFIED_CLOSED** | Item 7. Load check of the new field: PR-S3THERM-012 |
| PR-S3THERM-007 | OBSERVATION | **VERIFIED_CLOSED** | Comment fixed; OI-111 records the topology rebuild and the `^1.0` → 1.1.0 draft staleness |
| PR-S3THERM-008 | OBSERVATION | **VERIFIED_CLOSED** (deferred to the owner as T-11) | T-11 states both options in plain words; no code change, as recommended |
| PR-S3LOSS-007 / -008 (S3-LOSS r2, recorded here) | MINOR / OBS | **VERIFIED_CLOSED** | DR-067 item 7 and DR-068 item 11 text match the behaviour (item 8 confirms the stated cross-version consequence) |

## New findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3THERM-009 | MINOR | `src/peep/analysis/runs.py::group_record_differences` | **The replay compares only part of the convergence record, and takes its tolerance from the stored (tamperable) record.** Group-level fields (`policy`, `members`, `unknowns`, `runner`) and the per-context `reason` and `stability` are not compared, and `tol = a["policy"]["tol_abs"]` reads the *stored* policy. Raising the stored tol_abs therefore hides a residual change of any size. Needs database superuser access (same threat model as round-1 003) | Item 5: tol_abs 10⁶ + residual +5 K, relaxation 0.5, runner version, members reversed, an unknown dropped, reason added, stability added (fixed-point and Broyden revisions) → all 201 REPRODUCED_WITHIN_TOLERANCE, "method outputs within tolerance, rule results and assessment identical" | Compare `group`, `owner`, `members`, `unknowns`, `policy` and `runner` exactly; per context also `reason` exactly and `stability` within a small relative tolerance (e.g. 1e-6); take the residual tolerance from the replay's record (the pinned manifest), not from the stored one. When the only difference is residuals within tolerance, add a line saying so ("convergence record: residuals differ within tol_abs"). Name the length when the histories differ in length. Test: one consistent-hash tamper per field, parametrised (also kills N08, N09) | PR-S3THERM-003 | NEW |
| PR-S3THERM-010 | MINOR | `src/peep/analysis/planner.py::declared_group` (check (a)); DR-069 item 1; RC-121 | **"Without the owner the members form no cycle" is not "the owner's unknowns cut every cycle".** A loop that runs through an owner output which is *not* an unknown is accepted as a solver group. By code reading (`_replace_entered` removes any entered value of the owner's outputs; `phi` evaluates the other members before the owner), such a group ends UNKNOWN_INPUT in iteration 1 in every context: no value is ever produced, so the verdict is safe, but the user is told "SOLVER GROUP DID NOT CONVERGE … UNKNOWN_INPUT" instead of DEPENDENCY_CYCLE, and DR-069 item 1 / RC-121 claim a property the code does not check. No shipped package has such a loop | Item 6, cases 08 and 09 → SOLVER_GROUP | Build the member graph without the edges that carry the owner's unknown bindings (instead of without the owner node) and require it to be acyclic; equivalently, also require that every owner output read by another member is an unknown. Add cases 08 and 09 to `test_a_policy_must_cover_the_whole_cycle_or_it_is_a_dependency_cycle`. Correct the wording of DR-069 item 1 and RC-121 | PR-S3THERM-005 | NEW |
| PR-S3THERM-011 | MINOR | `tests/analysis/test_solver_groups.py`, `tests/db/test_s3therm_api.py` | **Nine planted defects pass every test**, among them parts of the fixes: T08 and N11/N12 (a DIVERGED, an UNKNOWN_INPUT or a second-context ending not counted by `unsolved_groups`), N04 (Broyden outputs left at the last perturbed point), N06 and N07 (two branches of `_check_stability`), N08 and N09 (record comparison beyond `iterations`) | Item 9 | Add: unstable FIXTURE curves with TC-03 only → INCOMPLETE naming SOLVER_DIVERGED (T08); T_amb unknown with TC-03 only → INCOMPLETE naming UNKNOWN_INPUT (N11); two points, only OP2 failing, TC-03 only → exactly one reason, naming OP2 (N12); assert the oscillating Broyden T_j values to 1e-3 K (my independent model: 111.711 / 105.907 °C; platform 111.71114 / 105.90692) (N04); pure runner: a Φ that gives a member status only at the perturbed point → SOLVER_DIVERGED "could not be checked" (N06); two Broyden contexts, the second unstable (N07); the parametrised tamper of PR-S3THERM-009 (N08, N09). My probe file `test_zz_rev_therm2.py` has working versions of the HTTP cases | PR-S3THERM-004 | NEW |
| PR-S3THERM-012 | MINOR | `src/peep/knowledge/loader.py` (semantic checks); `constraint_definition.schema.json` `derived_inputs` | **A misspelt `derived_inputs` entry silently disables the guard.** The schema accepts any key-shaped string, and no load check compares the entries with the parameters the rule reads, so `["pos.switch.tj"]` would let the T_j limit PASS on an ASSUMED T_j again (fail-open) | `calc/derived_typo.py`: `derived_inputs: ["pos.switch.tj_typo"]` → schema errors []; `grep derived_inputs src` → read only in `runs.check_rules` | Semantic check at load: every `derived_inputs` entry must be a parameter that the rule's `lhs`/`rhs`/`predicate` reads (the `_leaves` set); otherwise refuse the package. One loader test | PR-S3THERM-006 | NEW |
| PR-S3THERM-013 | OBSERVATION | `solver_groups._check_stability` and its docstring; DR-069 item 3; RC-101 | **Limits of the stability check.** (i) Fixed-point solutions are not checked. The docstring's "a relaxed fixed point cannot settle on an equilibrium whose J_Φ has a real eigenvalue ≥ 1" holds for iterating, but a start already within τ/(λ − 1) of an unstable root is accepted at iteration 1, and where no equilibrium exists at all (saddle-node "ghost", min(Φ − x) < τ) the residual test is met. (ii) Only real eigenvalues are tested; a complex pair with Re ≥ 1 is accepted. In SG-ET J_Φ = R_th·diag(∂P/∂T_j) with R_th symmetric, which has a real spectrum, so (ii) cannot occur there. (iii) An eigenvalue of exactly 1 is estimated as 0.9999999999999417 and accepted. All three need a design within about 0.01 K of a fold or a contrived start; none was reachable through HTTP with the FIXTURE devices | Item 4 | No change required this round. Cheap step if wanted: also run the check when a fixed-point context converges at iteration 1, and test `max(Re λ)` rather than real eigenvalues only. Correct the docstring sentence ("… except when the start already lies within tolerance of it"). Owner question 2 | — | NEW |
| PR-S3THERM-014 | OBSERVATION | RC-101; D.6 solver table | **SOLVER_DIVERGED on the Broyden branch.** The D.6 table lists only NOT_CONVERGED as the failure state of Broyden; the build gives SOLVER_DIVERGED after the switch (the 1000× rule) and for an unstable equilibrium. This fits G-08 item 10 ("OUT_OF_MODEL_RANGE / SOLVER_DIVERGED (runaway)"), and since 001 every non-CONVERGED status is INCOMPLETE, so the label changes nothing in the verdict. It is a discrepancy between D.6 and G-08 that is not recorded | D_methods_framework.md D.6 table row "Broyden / Newton … NOT_CONVERGED"; G_methods.md G-08 item 10 | Add one sentence to RC-101: "D.6 lists only NOT_CONVERGED for Broyden; SOLVER_DIVERGED is used on the Broyden branch per G-08 item 10 (runaway)" | — | NEW |

## Acceptance-criteria check (changes since round 1 only)

| AC | Status | Note |
|---|---|---|
| 2 | MET | Divergence rule pinned (T04, T06 caught); stability check added and correct on the Broyden branch (PR-S3THERM-013 for edges) |
| 4 | MET | Runaway is INCOMPLETE without any T_j rule (items 2, 3) |
| 6 | MET | Entered T_j drives the loss methods only; the limit rule gives UNKNOWN on it (item 7) |
| 7 | MET, with a gap | Record compared on replay and quarantined on difference; incomplete field set (PR-S3THERM-009) |
| 11 | MET for the files run | 1376 passed (item 1); the author reports the full suite 2,814 passed, 267 skipped (not rerun, as instructed) |

## Validation-claims check

No physical validation is claimed. Of the author's mutation claims I re-planted T04, T06, T12, T16 and T17 and they
are caught; I did not re-plant F001–F006 in the author's form. My own form of T08 survives (PR-S3THERM-011). The
statement that only `source_sha256` lines changed in the re-pinned manifests is true (item 8).

## Integration notes (kernel-header edit, DR-068 item 11)

1. **Pins on other branches are stale.** `task/S3-LOSS` (ede04b5) still pins the previous hashes 2c0b90f0… (wave),
   5f55ba8a… (conduction), d07a35e4… (switching), 00ecaf81… (ripple). `task/S3-IMP`, `S3-PLAN`, `S3-COMP`,
   `S3-ENV` (23a7d62) and `S3-MAG` (origin 7d8ae24) carry `methods.dclink@1.0.0` with the even older ripple hash
   781a85eb…. At integration, take this branch's four kernel files **and** its `methods.losses@1.0.0`,
   `methods.losses@1.1.0` and `methods.dclink@1.0.0` (f57c19cc…, a61cc99c…, 2668e9c6…, cb125e37…); a merge that keeps
   another branch's manifest fails every run of these methods at the kernel check. Re-run any test constant or golden
   hash on those branches that covers a lockfile with these manifests (none on this branch changed). A local
   `task/S3-INT` (d7f6ec6, not pushed) already carries the new hashes.
2. **Existing databases must be rebuilt.** A frozen S3-LOSS revision built by S3-LOSS code replays NOT_REPRODUCED on
   a80d71b (kernel check), and the packages cannot be re-published (PACKAGE_IMMUTABLE). The S2 reference design is
   unaffected (REPRODUCED d3ee97649aba). This is the stated DR-068 item 11 consequence; it is acceptable only because no
   owner install exists. After the first owner publication the header must not change again.
3. **Topology lineage** (OI-111): `topo.inverters` 2.11.0 (losses + thermal, on 2.7.0) and S3-MAG's 2.10.0
   (magnetics, on 2.6.0) must be rebuilt on each other at integration. `derived_inputs` in 2.11.0 means software older
   than a80d71b refuses that package (`additionalProperties: false`).

## Items the reviewer could not verify

- The full suite (not rerun, as instructed); ruff and the OpenAPI check (not rerun).
- PR-S3THERM-010's runtime behaviour (UNKNOWN_INPUT at iteration 1) is from code reading; I built no package with
  such a loop.
- The fixed-point edge cases of PR-S3THERM-013 were shown on the pure runner only; I did not tune FIXTURE curves to hit
  them through HTTP.
- The author's own mutation script (`/tmp/s3therm_mut3.py`) was not available to me; I re-planted from my own script.

## Decisions the reviewer believes need the owner

1. **Integrity on a record difference** (PR-S3THERM-003, as the lead instructed): a later runner or numpy that takes
   one more iteration on the same design would be quarantined with a security audit event, not reported as a
   numerical difference. Is that wanted, or should a record difference with equal outputs be NOT_REPRODUCED?
2. **Runaway margin** (PR-S3THERM-013): should a converged point whose estimated eigenvalue is close to 1 (say
   ≥ 0.95, a design at the edge of thermal runaway) be reported with a finding, and should fixed-point solutions be
   checked too (about 14 extra evaluations of the loop per run)?
3. Still open from round 1: T-02 / RC-121 merge rule, T-04 thresholds, T-10 entered T_j, T-11 slow oscillation.
