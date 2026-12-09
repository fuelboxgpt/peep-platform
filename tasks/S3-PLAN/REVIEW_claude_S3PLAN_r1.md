# Review — S3-PLAN + S3-METH-A — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Opus 5.5), no part in the authoring; task review, 2026-12-09 |
| Reviewed branch / commit | `task/S3-PLAN`, head 0c9d556; task diff `7eb14de..0c9d556` (4 commits) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-entry/S3_PLAN_AND_PACKET.md` §3–§5; `tasks/S3-PLAN/TASK_PACKET.md`, `RESULT_r1.md`, `DECISIONS.md`; `docs/adr/DR-065.md`; `docs/architecture/src/D_methods_framework.md` D.3.1, D.3.2, D.5, D.11.1–D.11.3; `G_methods.md` conventions, G-01…G-04, G-12; register CSV rows DR-065, RC-090…092, OI-064, OI-066, OI-074, OI-075; `worksheets/run_worksheets.py`, `worksheets/results.md`; `contracts/schemas/domain/evaluation_result.schema.json` (diff), `method_package.schema.json` (applicability, validity_domain); `contracts/errors/error_codes.json` (two codes); the whole diff of `src/` (planner.py, runs.py, revision_port.py, plan.py, runtime.py, evaluator/engine.py, values.py, constraint.py, parameters/service.py, allocations.py, all eleven kernels); the five method packages, `params.core@1.3.0` (against 1.2.0), `topo.inverters@2.5.0` (against 2.4.0), `topo.dclinks@1.1.0` (against 1.0.0); the new tests and the three edited test files |
| Outcome | **ACCEPT** (four MINOR findings and four observations; no CRITICAL or MAJOR finding). The MINOR findings should be fixed in round 2 or carried as named items; none of them makes a stored result wrong |

## Validation runs (by the reviewer)

All runs on PostgreSQL 16 (`/tmp/pg5553`, port 5553), `PEEP_REQUIRE_DB=1`, each test in its own fresh database. The full
suite was not rerun (instruction); the new and changed test files were.

1. New and changed test files on the branch head, unmodified worktree:
   `pytest tests/analysis/test_planner.py tests/analysis/evaluator/test_deciding_branch.py tests/analysis/methods/test_s3_scalar_methods.py tests/contracts/test_shipped_packages.py tests/db/test_s3plan_api.py tests/db/test_s2st_api.py tests/api/test_api_contract.py`
   → **369 passed in 137.89 s** (includes `test_openapi_file_equals_the_served_schema`).
2. `ruff check --no-cache src tests migrations tools spikes` (CI scope) → **All checks passed!**
3. Registers: `build_registers.py` run in a scratch copy regenerates the six CSV files, `T_governance.md`,
   `Y_appendix_A.md` and every sheet of `PEEP_Registers.xlsx` identical to the committed files.
4. Independent re-derivation from the G formulas only (no kernel, no worksheet code): G-01 139.12 / 146.44 / 154.58 /
   163.67 A, 125 kVA 173.90 A, kV invariance exact; G-04 m(415 V, 750 V) = **0.9036**, V_dc,min 677.69 / 586.90 V;
   G-03 I_C,rms = **82.752 A**, P_ESR(15 mΩ) = **102.7 W**, hold-up 2.857 mF, precharge I₀ 37.5 A, t₉₅ 0.17974 s,
   E_R 841.64 J; G-02 560.45 / 504.40 / 586.90 V, overlap drop 2.25 V; G-12 0.9364. My own numerical oracle for the
   ripple current (sine-triangle carrier, exact switching states per carrier period, 3,600 samples, written from the
   G-03 principle, not copied) gives 82.752 A at the chained point and 55.879 / 57.4125 / 51.8058 / 52.5038 A at the
   four TV-G03-003 points — all within 0.01 % of the closed form. Every shipped vector value agrees.
   (TV-G02-002 in the worksheet reads 504.41 with a 0.01 tolerance; the exact value is 504.402 — inside it.)
5. Planner, adversarial graphs (pure, 600 random graphs plus hand cases): diamond with keys sorted against the
   dependency → `z_a, x_c, y_b, w_d` (correct, ties by key); self-loop → one CYCLE; two cycles plus a dependent and a
   disconnected node → both cycles named; producer on another port or another stage of the same definition → no edge;
   two producers → conflict reported; 300 random DAGs: order identical under input permutation, every edge forward, and
   equal to the lexicographically smallest topological order found by brute force (n ≤ 7); 300 random graphs with
   cycles: the reported cycles equal the SCCs found by brute-force reachability.
6. Through the HTTP API (my probe file in a scratch copy): (a) status per operating point, three levels: PF 1.2 →
   `PARAM_RANGE_VIOLATION` on current, ripple and ESR loss with "upstream … from …" findings; in a point with PF 1.3
   and no V_dc, the ripple method gets an error and an UNKNOWN input and reports the error (D.5: E absorbs U); the
   healthy point in the same run is unaffected. (b) Two revisions with the chain planned in opposite orders give the
   same plan, input and output hashes. (c) Non-finite numbers: see PR-S3PLAN-002. (d) Tampering the stored plan
   version: see PR-S3PLAN-001.
7. **Cross-version replay (packet risks 1 and 2, with the real S2-ST software):** the S2 reference design was built,
   run and frozen by commit 7eb14de in its own database (hashes `a5d79c2f…` / `bb902f40…` / `d3ee9764…`, identical to
   the author's `S2_GOLDEN`); the database was dumped, restored, the eight S3 packages published, and the revision
   replayed by the branch head: outcome **REPRODUCED**, run `plan_version` 1, replay output hash `d3ee9764…`,
   integrity all true, `lockfile:verify` no mismatches, section E differences listed (evaluator 1.0.0 → 1.1.0,
   planner 1.1.0 → 2.0.0).
8. Planted defects, one at a time, in a scratch copy (kernel pins re-hashed so the kernel check does not mask a kernel
   defect), against the five new/changed test files: **26 planted, 22 caught, 4 missed** (table below).

### Planted defects

| # | Defect | Result |
|---|---|---|
| K01 | `ac.three_phase_current`: √3 → 1.732 | caught (vector at load) |
| K02 | ripple: 9m/16 → 9m/15 | caught |
| K03 | ripple: `m > 1` → `m >= 1` | caught (TV-G03-003-4 at m = 1) |
| K04 | overlap drop with f instead of ω | caught |
| K05 | precharge E_R with k²/3 | caught |
| K06 | `eff.chain` accepts η > 1 | caught |
| K07 | `cap.esr_loss` refuses ESR = 0 | **missed** |
| K08 | `mod.index` accepts V_LL < 0 | caught |
| K09 | `ac.three_phase_power` Q with √(1 − PF) | caught |
| K10 | `dc.holdup` without the factor 2 | caught |
| P01 | tie-break by reversed key | caught |
| P02 | UNKNOWN wins over an upstream error | caught |
| P03 | OUT_OF_MODEL_RANGE flag not passed to dependents | caught |
| P04 | `depends_on` dropped from the plan document | caught |
| P05 | kernel hash dropped from the format-2 plan document (plan hash no longer covers the kernels) | **missed** |
| P06 | Tarjan without the on-stack test | caught |
| P07 | format-1 replay evaluated with evaluator 1.1.0 instead of 1.0.0 | **missed** |
| P08 | planner version no longer compared in `run_runtime_differences` | **missed** |
| P09 | self-loop not a cycle | caught |
| P10 | output rows left in execution order | caught |
| P11 | evaluator keeps every branch for `or = T` | caught |
| P12 | entered value replaced without a finding | caught |
| P13 | OUT_OF_MODEL_RANGE warning missing from the assessment reasons | caught |
| P14 | duplicate producer not refused | caught |
| P15 | OUT_OF_MODEL_RANGE value dropped (bound as a status) | caught |
| P16 | cycle no longer a P1 freeze finding | caught |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3PLAN-001 | MINOR | `src/peep/analysis/runs.py::replay_run` (`fmt = manifest.get("plan_version", 1)`) | The replay chooses the plan format from `calculation_run.runtime_manifest`, which no integrity check covers. Changing or deleting `plan_version` there is not detected as tampering: the replay answers PLAN_NOT_IN_FROZEN_CONTENT (outcome PARTLY_REPLAYED) or NOT_REPRODUCED, which reads like a legitimate state, and the revision is not quarantined. Never a false REPRODUCED, so no wrong result is shown | Probe: `jsonb_set(runtime_manifest,'{plan_version}','1')` → 201 PARTLY_REPLAYED, run PLAN_NOT_IN_FROZEN_CONTENT; removing `plan_version` and `planner` → same; value 3 → NOT_REPRODUCED; `integrity.mismatches` empty in all three | Take the format from the stored evidence document (`plan.plan_version`, inside the hashed plan document; absent = 1), and report a disagreement with the run manifest as an integrity mismatch; add the three tamper statements to `test_the_integrity_checks_cover_the_rows_of_the_chain` | — | NEW |
| PR-S3PLAN-002 | MINOR | `src/peep/parameters/service.py::_check_variables` (envelopes, contexts); N-12 / CL-S3PLAN-001 | N-12 says a non-finite number is refused at entry. Parameters and requirements do refuse it (422); envelope variables and named points do not: NaN, Infinity and 1e400 reach PostgreSQL and fail with an unhandled `InvalidTextRepresentation` (an internal error, 500), nothing stored. The result report says the envelope case "was not examined"; the sweep is therefore incomplete for the N-12 class | Probe through the API: `PUT /parameters` num/hi and `POST /requirements` value with NaN/Infinity/1e400 → 422 (REQ_SCHEMA_INVALID / VALUE_FORM_MISMATCH); `POST /envelopes` with the same tokens in `named_points` or `variables` → server exception `invalid input syntax for type json, Token "NaN" is invalid` | Refuse non-finite numbers in `_check_variables` (and wherever a context's variables are written) with REQ_SCHEMA_INVALID; one API test per route and token; extend the sweep statement in the response | — | NEW |
| PR-S3PLAN-003 | MINOR | `tests/db/test_s3plan_api.py`, `tests/analysis/methods`, package vectors | Four planted defects pass every new test: (a) P07 — a format-1 run replayed with evaluator 1.1.0: the legacy-format test uses the S2 design, whose rule has no logic branch with an envelope aggregation, so the claimed "evaluator 1.0.0 governing context for format-1 replay" (DR-065 item 3, N-10) is not proven; (b) P08 — the new planner comparison in `run_runtime_differences` is never exercised for a run that carries a planner key; (c) P05 — removing `kernel_sha256` from the format-2 plan document goes unnoticed, although the run docstring states the plan hash covers the kernel hashes; (d) K07 — no boundary vector ESR = 0 for `cap.esr_loss` (D.3.2 asks for boundary cases) | Planted-defect table above (P05, P07, P08, K07 missed) | (a) replay a format-1 run of a design with the OI-064 `or` rule (`_or_rule`) and assert the 1.0.0 governing context (LOW) and the stored output hash; (b) a run whose manifest names another planner version lists `planner: run …, now …`; (c) assert `kernel_sha256` per row in `plan.methods` and that the plan hash changes with a kernel hash only; (d) vector `{i_c_rms: 82.75, esr: 0} → p_esr 0` (and the analogous zero boundaries: L_c = 0 exists; I_out = 0, P = 0, Δt = 0) | — | NEW |
| PR-S3PLAN-004 | MINOR | `src/peep/analysis/planner.py`, `runs.py`; `src/peep/analysis/plan.py` module docstring; RC-090 | A method manifest may declare `applicability` (allowed by `method_package.schema.json`, and D.11.2 evaluates it), and `plan.py` says it "is evaluated by the run planner (D.11.2, S2-RUN)". The planner ignores it silently: a method whose applicability is F or U would run. RC-090 records "not evaluated (no shipped manifest declares one)", which is true today but leaves a silent path for the first package that does | Code read: no reference to a method's `applicability` in `planner.py` or `runs.py`; schema line 88 | Until applicability is evaluated, a resolved method whose manifest declares `applicability` fails the run with a named finding and is a P1 freeze finding (or refuse it at package load); correct the `plan.py` docstring; one test | — | NEW |
| PR-S3PLAN-005 | OBSERVATION | `runs.py::run_plan` vs `RunServiceImpl.start` | Both an undeclared cycle and two producers of one binding are known before anything runs, but the cycle is refused with 409 and nothing written, while the duplicate producer stores a FAILED run. Neither the packet nor D.11.2 decides this (RC-090 names the duplicate case) | `test_two_methods_that_produce_the_same_binding_fail_the_run` | Consider refusing DUPLICATE_QUANTITY_BINDING the same way (409, nothing written); otherwise state the difference in DR-065 | — | NEW |
| PR-S3PLAN-006 | OBSERVATION | kernels; RC-092 | Some input ranges are the author's, beyond the G text: P < 0 refused in G-01 (G-01 item 9 only names a signed-PF variant), P_out > P_in refused in `eff.stage`, PF = 0 accepted by the ripple method (needed for TV-G03-003-4), V_d ≤ 0 → MODEL_NOT_APPLICABLE in the overlap method. Each is stated in the kernel docstring or a DERIVED vector, but not in RC-092 | Kernel files; vectors TV-G01-S3A-03, TV-G12-S3A-02, TV-G02-S3A-12 | List these choices in RC-092 (or the method manifests' `assumptions`) so the owner sees them | — | NEW |
| PR-S3PLAN-007 | OBSERVATION | five method packages | No manifest declares a `validity_domain`; G-item-4 assumptions such as f_sw ≫ f₁ (G-03), small overlap angle and continuous conduction (G-02) are not checked, and OUT_OF_MODEL_RANGE is exercised only with a FIXTURE domain. Acceptable for this packet (Part G gives these limits as errors or assumptions, not ranges); discontinuous conduction is honestly stated as not detected | Package dump; `test_an_out_of_model_range_value_…` | None now; consider a validity domain on `ripple.dc_current_2l` once f_sw and f₁ are inputs | — | NEW |
| PR-S3PLAN-008 | OBSERVATION | N-01…N-12, RC-090…092 | Checked each against the source text: N-01 (RC-090), N-02 (RC-091; precedence error > UNKNOWN matches D.5 "ERROR absorbs everything"), N-03 (D.11.3 says only "as a warning"; AIB §6.2's INCOMPLETE list does not name OUT_OF_MODEL_RANGE, so keeping the verdict is the narrowest reading, and OI-075 keeps the question open), N-04 (proved independently by the cross-version replay above), N-05/N-06/N-08/N-09 (RC-092), N-07, N-10 (OI-064), N-11, N-12 (but see PR-S3PLAN-002). Each is a faithful narrowest reading and each departure from the text is recorded. Planner 1.0.0 runs not replayable (N-04) is the S2-ST state, unchanged | — | None | — | NEW |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 | MET | Chain order independent of key order: author's two key sets plus my diamond / random-graph probes and the cross-revision hash probe |
| 2 | MET | 409 DEPENDENCY_CYCLE, members named, zero rows in six tables, P1 freeze finding (planted P16 caught) |
| 3 | MET (with the two stated forms) | All named vectors through kernel, load and an API run; TV-G01-004 as P at PF 1 (N-09) and TV-G01-N3 refused at entry (N-12) are recorded departures. Values re-derived independently |
| 4 | MET | 146.44 A, 0.9036, 82.75 A, 102.7 W re-derived from G formulas and my own oracle |
| 5 | MET | UNKNOWN PF never 1.0 down the chain; m > 1 → MODEL_NOT_APPLICABLE, passed on with its origin; error propagation probed per operating point |
| 6 | MET | Replay REPRODUCED; tamper of output rows caught; real S2-ST-frozen revision replays after the S3 packages are published. Tamper of the stored plan version is not reported as an integrity failure (PR-S3PLAN-001) |
| 7 | MET for the parts I ran | 369 new/changed tests pass, ruff clean, OpenAPI test passes; full suite not rerun by instruction (author: 2,479 passed, 267 skipped on c5ca1cb) |
| 8 | MET | Report with checklist and self-check present; this is the independent review |

## The three edited existing tests

- `tests/contracts/test_shipped_packages.py`: count 10 → 18 matches the eight new package files; the newest-`params.core`
  assertion moves to 1.3.0 and is **strengthened** (operating variables equal to 1.2.0, every 1.2.0 definition
  unchanged — confirmed by my own comparison: 15 of 15 definitions identical, 31 added). Justified.
- `tests/db/api_support.py`: every test stack now also publishes the eight S3 packages, so all S2 tests run with them
  present — a broader regression check, not a weaker one. Justified.
- `tests/db/test_s2st_api.py`: 1.2.0 → 1.3.0 in `rows()` follows from the newest definition version being chosen on
  write; the headroom definition is unchanged in 1.3.0, and the lock behaviour asserted is the same. Justified; no
  regression hidden.

## Validation-claims check

No simulation or physical validation is claimed. Spot-checked claims hold: nine kernels byte-identical to the drafts
(`cmp`), 60 package vectors, 31 new definitions, 8 + 2 analysis bindings, no migration, no route or response model
change, kernels use the standard library only, all methods DRAFT and FIXTURE-labelled, no manufacturer data (ESR,
L_c, stage efficiencies entered by tests and labelled FIXTURE), registers regenerate identically. The author's
"S2_GOLDEN from commit 7eb14de" is confirmed by my own run of that commit.

## Items the reviewer could not verify

- The full suite (`PEEP_REQUIRE_DB=1 pytest -q`) on the head commit: not rerun by instruction.
- Tenant isolation: nothing new to isolate (no new table, route or query outside existing tenant-scoped connections);
  not probed with two tenants.
- CI status on GitHub for the branch.

## Decisions the reviewer believes need the owner

- OI-075 / N-03: may a design be FEASIBLE when a HARD rule rests on an OUT_OF_MODEL_RANGE value? The build answers yes
  (warning only), the narrowest reading of D.11.3.
- N-01 / RC-090: running every planned analysis instead of planning back from requested outputs, and accepting an
  ASSUMED entered value for a DERIVED quantity no method produces.
- PR-S3PLAN-005: whether a duplicate producer should be refused before anything is written, like a cycle.
