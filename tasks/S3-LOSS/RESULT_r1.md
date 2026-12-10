# S3-LOSS — result report, round 1

| Field | Value |
|---|---|
| Task | S3-LOSS: G-07 `wave.2l_carrier_based`, `loss.conduction_generic`, `loss.switching_generic` (+ `loss.position_total`) reading device curves and facts from lockfile section D; kernel-level component-curve input; OUT_OF_MODEL_RANGE / MISSING_COMPONENT_DATA; closed-form oracles; API chain |
| Packet | `tasks/S3-LOSS/TASK_PACKET.md` revision 0.1, **PROPOSED** (not approved; built on the owner's instruction of 9 Dec to continue and collect all questions) |
| Branch / base | `task/S3-LOSS` on `task/S3-COMP` (33636a5) |
| Author | Claude, 2026-12-09 |
| Status of this report | Claims of the author. Nothing here is approved. Every decision is PROPOSED (`DECISIONS.md` L-01…L-12, DR-068) |
| Test result | Full `PEEP_REQUIRE_DB=1 python3 -m pytest -q` (PostgreSQL 16) on 135f18b: **2699 passed, 267 skipped, 0 failed**. `ruff check src tests migrations tools spikes`: All checks passed. `python -m peep.api.openapi --check`: up to date (no route or response model changed) |

## 1. What was built

| Area | Files |
|---|---|
| Kernels (frozen, standard library only) | `src/peep/analysis/methods/kernels/{wave_2l_carrier_based,loss_conduction_generic,loss_switching_generic,loss_position_total}_v1_0_0.py` |
| Component-curve input (D.3.1 `source: component_curve`) | `src/peep/analysis/methods/curve_input.py` (CurveInput, `curve_digest`, `mismatch`, `INTERPOLATOR`); load checks and vector curves `methods/catalogue.py`; optional kernel notes `methods/base.py`; binding `analysis/read_through.py::bind_component_curves`; keys `planner.binding` (`curve:<key>:<designator>@<path>`) |
| Run | `src/peep/analysis/runs.py`: `_Inputs.curves`, `input_document` (curves only when read), `_curve_entry`, curve kernel values, kernel notes in findings, plan-document key `component_curves`, runtime manifest `curve_interpolator`, replay from evidence curves, stale list; `allocations.py` tolerates definition-less inputs |
| Packages | `params.core@1.5.0` (17 new definitions, none changed), `methods.losses@1.0.0`, `topo.inverters@2.7.0` (topology `inv.vsi2l/3w@1.6.0`); generator `tools/packages/build_s3loss_packages.py` |
| Contract | `contracts/schemas/domain/method_package.schema.json`: io `source`, `curve`, `axes`, `value`, `conditions`, `designator`, form CURVE; method `vector_curves` |
| Tests | `tests/analysis/methods/test_s3loss_methods.py` (69), `tests/db/test_s3loss_api.py` (13, HTTP + PostgreSQL); constants updated in `tests/db/api_support.py`, `test_s2st_api.py`, `test_s3comp_api.py`, `tests/contracts/test_shipped_packages.py` |
| Records | `tasks/S3-LOSS/{TASK_PACKET,DECISIONS,RESULT_r1}.md`, `docs/adr/DR-068.md`, register rows DR-068, RC-098…RC-100, OI-084…OI-087, OD-08 note (registers rebuilt) |

No migration (none needed). No API route changed.

## 2. Acceptance criteria → proving tests

| # | Criterion | Status | Proving test |
|---|---|---|---|
| 1 | Manifests, frozen kernels, SRC + DERIVED vectors; wrong vector / changed hash refused | MET | `test_s3loss_methods.py::test_the_package_ships_the_three_g07_methods_and_the_totals`, `::test_every_package_vector_passes_through_the_kernel` (39 vectors), `::test_a_wrong_vector_or_a_changed_kernel_hash_is_refused_at_load`; every API test publishes the package through the loader |
| 2 | N = 720; TV-G07-004; I_avg, I_rms closed forms | MET | `::test_the_worksheet_example_values_and_n_720`, `::test_tv_g07_004_average_currents_add_up_to_i_peak_over_pi_at_every_position` (5 points); API: chain test (96.27/55.18/38.14/10.74 A) |
| 3 | Curves of the assigned component through a curve input; facts k_v by read-through; load checks | MET | `test_s3loss_api.py::test_the_loss_chain_runs_on_the_reference_inverter_and_records_the_curves_it_used`; `test_s3loss_methods.py::test_component_curve_inputs_are_checked_at_load` (8 cases), `::test_a_component_curve_cannot_be_an_output_and_a_malformed_vector_curve_is_refused` |
| 4 | Closed forms within 0.5 % (independent: scalar facts) ; example 67.17/263.69/11.08/79.11 W | MET | `::test_conduction_and_switching_agree_with_the_closed_forms_within_half_a_percent` (5 points, also within 2e-4); `::test_conduction_with_the_waveform_statistics_is_v0_i_avg_plus_r_i_rms_squared`; API chain test (two operating points, worksheet closed forms) |
| 5 | OUT_OF_MODEL_RANGE withheld (FORBIDDEN) / kept and flagged (CLAMP) | MET | `::test_out_of_curve_range_is_withheld_with_forbidden_and_flagged_with_a_declared_clamp`, `::test_the_lowest_curve_temperature_is_inside_and_just_below_is_outside`; API `::test_out_of_curve_range_is_withheld_and_parallel_devices_bring_the_current_back_into_range`, `::test_a_junction_temperature_outside_the_curve_is_withheld_and_a_declared_clamp_is_kept_and_flagged` |
| 6 | MISSING_COMPONENT_DATA (no / two curves, no V_ref, other axes, no k_v fact); UNKNOWN without assignment or T_j | MET | API `::test_a_missing_or_ambiguous_curve_or_fact_is_missing_component_data` (5 cases), `::test_no_assignment_or_no_junction_temperature_is_unknown_input`; kernel `::test_a_curve_without_its_reference_voltage_or_with_other_axes_is_missing_component_data` |
| 7 | Curve record in plan and evidence; replay identical; tampered curve quarantines; changed assignment stale | MET | API chain test (24 `component_curves` rows: revision, key, designator, digest = library digest, content hash = section D); `::test_replay_reproduces_the_losses_and_a_changed_curve_quarantines_the_revision` (value and policy tamper; an older run replayed from its evidence curves); `::test_another_part_at_one_position_makes_the_run_stale` |
| 8 | Parallel devices: 1/n current, per-device outputs, position n × device | MET | `::test_parallel_devices_share_the_current_and_losses_are_per_device` (n = 2, 3); API out-of-range/parallel test (n = 2 brings 518 A to 259 A; worksheet closed form at Î/2; position = 2 × device; multiplicity in evidence) |
| 9 | T_j an input (t_j, t_j_diode, DERIVED, ASSUMED); no default | MET | API `::test_no_assignment_or_no_junction_temperature_is_unknown_input`; vectors TV-G07-S3L-C07 |
| 10 | Chain through a real API run in dependency order, worksheet values, totals | MET | API chain test (order asserted; per device at all six positions; p_semis ≈ 2526 W = 6 × 421.05) |
| 11 | Older versions undisturbed; old runs replay | MET | API `::test_a_design_on_the_older_topology_is_unchanged_and_its_run_carries_no_curve_record`; existing `test_s3plan_api.py::test_a_run_stored_in_the_s2_plan_format_still_replays_with_identical_hashes`, `::test_publishing_the_s3_packages_does_not_disturb_a_revision_pinned_to_the_old_versions`, `test_shipped_packages.py` (no existing definition changed) |
| 12 | pytest, ruff, OpenAPI | MET (§6) | full suite; `tests/api/test_api_contract.py::test_openapi_file_equals_the_served_schema` |
| 13 | RESULT; independent review | Report: this file. Review: **not done** (not the author's step) | — |

## 3. Requirement checklist (source rule → code → test)

| Source rule (quoted) | Code | Test | Status |
|---|---|---|---|
| G-07 item 2 "each carrier period contributes conduction weighted by duty and one switching event per commutation" | conduction / switching kernels | closed-form tests | MET |
| G-07 item 4 "piecewise-linear on-state v = v₀(T_j) + r(T_j)·i; switching energy scaled linearly in current with voltage exponent k_v (D.8); dead time neglected" | curves used as given (exact for the linear FIXTURE); (V/V_ref)^k_v | `::test_conduction_with_the_waveform_statistics…`; vector S06 (k_v 1.3/0.6) | MET |
| G-07 item 5 "Î, m, φ, V_dc, f_sw, device curves (lockfile D), T_j → i(θ), d(θ), I_avg, I_rms, P_cond, P_sw per position (T, D)" | four manifests | chain test | MET except i(θ), d(θ) as outputs — RC-098 |
| G-07 item 7 "Per context; T_j from SG-ET" | T_j inputs per device per operating point | UNKNOWN test | MET; SG-ET is S3-THERM |
| G-07 item 8 "N = 720 samples over 2π (≥ 360 required); closed forms are used as verification oracles" | `N = 720` in three kernels | `::test_the_worksheet_example_values_and_n_720`; oracle tests | MET |
| G-07 item 9 "current ≤ curve maximum, T_j within curve temperatures (otherwise OUT_OF_MODEL_RANGE)" | CurveInput / `curves.evaluate` | range tests | MET (voltage: RC-099) |
| G-07 item 10 "`MISSING_COMPONENT_DATA` (no curve), `OUT_OF_MODEL_RANGE`" | `bind_component_curves`, `_curve_entry`, kernels | MISSING tests | MET |
| G-07 item 11 "TV-G07-001…004: waveform equals closed form within 0.5 %; I_avg,T + I_avg,D = Î/π" | vectors TV-G07-001…004 | vector test, TV-G07-004 test | MET |
| G-07 item 12 "validation case against PLECS … before PUBLISHED" | methods DRAFT | package test | Not applicable before PUBLISHED (S3-Q1, Gate 2) |
| G-07 data requirements "min/typ/max … E_on, E_off and E_rr versus (I, V, T_j, R_g); a gate-resistance correction; and Z_th,jc. All must come from the assigned component revision" | TYP curves of the assigned revision; E_sw = E_on + E_off | chain test | PARTLY: no corners, no R_g correction, Z_th is G-08/G-13 (packet out of scope) |
| D.3.1 input `source: component_curve, curve: vce_vs_ic_tj, axes: {I: A, T_j: degC}` | `curve_input`, schema, catalogue | load-check tests | MET (field set extended: form CURVE, value, conditions, designator) |
| D.3.2 "Test vectors: Normal, boundary, negative, dimensional-mutant and singular cases" | vectors | vector test | PARTLY: no dimensional-mutant vectors (as S3-METH-A) |
| D.4 "Outputs carry a per-context status vector" | run `_combine` | vectorisation test | MET (one status per method, OI-087) |
| D.8 "extrapolation policy: FORBIDDEN by default, CLAMP or LINEAR only by declaration" | `curves.evaluate` through CurveInput | CLAMP / FORBIDDEN tests | MET |
| D.8 "E_sw(i, V, T_j) = E_sw,ref (i/I_ref)(V/V_ref)^k_v (1 + α_E(T_j − T_ref)) … k_v and α_E … must come from data … marks contexts outside the curve's (i, V) range" | switching kernel; k_v read-through | oracle tests | MET with RC-099 |
| D.11.3 "OUT_OF_MODEL_RANGE … the value is kept, and the flag propagates to dependents as a warning" | run_plan (kept + flag); totals inherit | CLAMP API test (totals flagged with value) | MET |
| OD-08 (a) "multiplicity on assignment" | kernels i/n; totals n× | parallel tests | MET |
| CLAUDE.md "Never invent manufacturer data … FIXTURE"; "UNKNOWN is never defaulted" | FIXTURE device and vector curves from S3-COMP fixtures; no default T_j | UNKNOWN tests | MET |
| Lead: "record exactly which curve and content hash … replay reproduces … tampering is detected; reuse the S3-COMP section D integrity path" | input snapshot, plan, evidence; section D verify | chain and replay tests | MET |
| Lead: "If eff.stage can now take device losses, wire it only if G-12 says so" | not wired | — | G-12 gives no form → OI-085 |

## 4. Author self-check (tasks/README.md, mandatory)

1. **Requirements vs sources.** Every row of §3 quotes its clause. Where the build differs from the text it is a
   register row and an owner card, not a gap: RC-098 (waveform artefact, L-03), RC-099 (voltage range, L-05), RC-100
   (totals method, L-06); open items OI-084…087. T_j: G-07 item 7 says "T_j from SG-ET" and prescribes no reference
   temperature, so none is used (L-02).
2. **Claims vs code.** Each file in §1 and each test name in §2 was checked against the tree; counts (69 kernel tests,
   13 API tests, 39 vectors, 17 definitions, 24 curve rows) checked against the files.
3. **Tests through the real public path.** All acceptance tests at DB level go through HTTP and PostgreSQL with the
   packages published by the loader and devices entered through the component API. Exceptions, stated: kernel and
   load tests call the kernel and the loader's checks directly (as S3-METH-A); tamper cases write SQL as superuser with
   replication role replica (S3-COMP pattern). Mutation check §7: every key rule has a test that fails without it.
4. **Owner decisions word for word.** No owner answer exists for S3-Q1/Q2/Q3; built to the recommended options
   (FIXTURE only; multiplicity, equal sharing) and marked PROPOSED. Approved decisions applied: DR-055 item 2 (methods
   DRAFT), DR-062 item 2 (replay on other software lists the difference: `curve_interpolator`), DR-061 (review not by
   the author), CLAUDE.md FIXTURE / UNKNOWN rules. S3-Q7: N = 720 used as the source value.
5. **Defect classes swept.**
   - *Manifest inputs assumed to have a definition* (curve inputs have none): `grep -rn '\["definition"\]'` over `src`:
     fixed in `allocations.py` (two places); the remaining one is `runs.run_methods_v1` (plan format 1 only, which
     predates curve inputs and is reached only for runs stored in that format).
   - *Input snapshot computed in several places* (`{"bindings", "sources"}` in `snapshot`, `start`, `stale_list`,
     `replay_run` twice): all five replaced by `input_document`.
   - *Row ids inside a hash* (S3-COMP class): the stored curve document drops `source.datasheet`; `curve_digest`
     drops it as the component content hash does.
   - *Inserted lines splitting an if/else* (CL-S3LOSS-001, found by the S3-PLAN suite: the format-1 `else` of the
     runtime manifest attached to the new curve check, so every run recorded evaluator 1.0.0): fixed; swept every
     insertion of this task in `runs.py` (5 places) for the same pattern — no other.

## 5. Interface for S3-THERM

- Inputs to produce: `pos.switch.t_j` and `pos.switch.t_j_diode` (DERIVED, per position `sys/inverter[1]/leg[X]/S_y`,
  per operating point). Today they are entered as ASSUMED values.
- Outputs to read: `pos.switch.p_t`, `pos.switch.p_d` (per device), `pos.switch.p_loss` (position, n devices),
  `inv.vsi2l.stage.p_semis` (stage); per-device parts `p_cond_t`, `p_cond_d`, `p_sw_t`, `p_rr_d`; `pos.switch.n_parallel`,
  `pos.switch.r_th_jc` read-through exist from S3-COMP.
- Once a thermal method outputs the T_j definitions, the planner sees the cycle thermal ↔ conduction/switching/totals;
  `planner.declared_group` must return SG-ET for it.

## 6. Test runs

- Targeted (after the fixes): S3-LOSS kernel + API suites 82 passed; S3-PLAN, S3-COMP, S2-ST, shipped, contracts, API,
  analysis suites: first run 1489 passed, 5 failed (CL-S3LOSS-001 and three test constants naming the newest params.core
  or the package count) — fixed and re-run green.
- Full suite on commit 135f18b (the code of this report; this commit adds only the report): **2699 passed, 267 skipped, 0 failed** in 1049 s (base 33636a5: about 2616 passed, 267 skipped; the skips are the same).

## 7. Mutation check of key tests

Each mutation applied alone in a copy of the tree (`/tmp/s3loss_mut.py`), the named tests run, the source restored.
All ten were killed.

| Mutation | Killed by |
|---|---|
| M1 two matching curves: the first is taken | API MISSING test (two curves) |
| M2 curve axes / conditions not checked against the input | API MISSING test (other axes, no V_ref) |
| M3 curves left out of the input snapshot | API replay test, chain test |
| M4 plan document without `component_curves` | API chain test |
| M5 replay from evidence without its curves | API replay test (older run) |
| M6 conduction: current not divided by n | kernel parallel test |
| M7 conduction: out-of-range sample skipped instead of withheld | kernel range test |
| M8 switching: k_v ignored | vector TV-G07-S3L-S06 |
| M9 run gives the kernel no curve | API chain test |
| M10 CL-S3LOSS-001 re-introduced | `test_s3plan_api.py::test_replay_of_a_frozen_revision_with_the_chain_gives_identical_hashes` |

## 8. Not done, and why

- Independent review (step 6a): not the author's step.
- Electro-thermal loop SG-ET, Foster thermal: S3-THERM (packet out of scope); seam in §5.
- Waveform series as an artefact (RC-098); voltage validity range (OI-084, needs data); `eff.stage` from losses
  (OI-085, G-12 has no form); discrete diode positions (OI-086); per-output status (OI-087).
- min/typ/max corners, R_g correction, Z_th, SVPWM/3rd harmonic, regeneration, dead-time correction: outside the packet.
- Calibration against measured losses (S3-Q1, OD-13): no PEEP loss number is validated.
