# S3-LOSS — task packet (device losses: G-07 waveform, conduction and switching methods)

| Field | Value |
|---|---|
| Task | S3-LOSS: method packages for G-07 `wave.2l_carrier_based`, `loss.conduction_generic`, `loss.switching_generic` reading device curves and facts from the component assigned at each switch position (lockfile section D); the kernel-level component-curve input of the method framework; `OUT_OF_MODEL_RANGE` and `MISSING_COMPONENT_DATA`; closed-form oracles within 0.5 %; the chain currents → waveform → losses through a real API run |
| Packet status | Revision 0.1 **PROPOSED** (Claude, 2026-12-09). Not approved. Row 4 of `tasks/S3-entry/S3_PLAN_AND_PACKET.md`; built on the owner's instruction of 9 Dec to continue and collect all questions. Every open choice is built to the recommended option and stays PROPOSED (`DECISIONS.md` L-01…L-12, DR-068) |
| Branch | `task/S3-LOSS`, stacked on `task/S3-COMP` (33636a5, which merges S3-PLAN and the S2-ST fixes) |
| Author / reviewer / approver | Claude / independent Claude agent (DR-061) / Owner |
| Sources | Rev 3.0 G_methods G-07 (items 1–13, waveform model, closed forms, switching formula, example table, data requirements), G-08 item 5 and D.14.2 (what the thermal solver needs), G-12 (efficiency); D_methods_framework D.2 (waveform-based model), D.3.1/D.3.2 (manifest, `source: component_curve`), D.4 (status per context), D.8 (curves, extrapolation FORBIDDEN by default, switching-energy scaling rule), D.11.3 (status propagation); S_roadmap S.3 "S3"; T_governance OD-08 (a); S3 plan Q7 ("N = 720 samples", a source value); worksheets TV-G07-001…004 (`worksheets/run_worksheets.py`, `worksheets/results.md`); tasks/S3-COMP RESULT_r1, RESPONSE_r1, DECISIONS (FIXTURE devices, read-through, `child:` bind, `ports.curve`); tasks/S3-PLAN RESULT_r1 §6 (extension points) |

## 0. Review contract

As `tasks/README.md` (EWO §8.3). Independent review findings `PR-S3LOSS-nnn`; author self-findings `CL-S3LOSS-nnn`.

## 1. Scope

| In | Out (and where it goes) |
|---|---|
| `wave.2l_carrier_based` 1.0.0: device currents I_avg, I_rms of transistor and diode at each of the six switch positions, switching-cycle averaged, N = 720 samples (G-07 item 8) | Storing the sampled waveforms i(θ), d(θ) as an artefact (D.2) — RC-098; the loss kernels rebuild the same grid |
| `loss.conduction_generic` 1.0.0: P_cond,T and P_cond,D per device and position from the curves V_CE(I_C, T_j), V_F(I_F, T_j) | min/typ/max corners (D.3.1 uncertainty CORNERS); gate-resistance correction; Z_th (G-08/G-13) |
| `loss.switching_generic` 1.0.0: P_sw,T and P_rr,D per device and position from E_sw(I_C, T_j), E_rr(I_F, T_j) with the D.8 voltage scaling (V/V_ref)^k_v, k_v read through from the facts k_v_esw, k_v_err | E_on/E_off as separate curves; R_g scaling |
| `loss.position_total` 1.0.0: P_T, P_D per device, n·(P_T + P_D) per position, Σ per stage (D.14.2 sums) — the outputs S3-THERM and the efficiency methods need | Wiring `eff.stage` to device losses: G-12 gives no method form for it (OI-085) |
| Framework: a method input may read a component curve (D.3.1 `source: component_curve`): manifest fields, load checks, the run binds exactly one curve of the assigned component revision, kernels evaluate it through the platform's D.8 interpolator; the plan document, the input snapshot and the evidence record component revision, curve key, designator, curve digest and section D content hash; replay re-checks them (section D integrity path of S3-COMP) | A plan format 3 (the plan stays format 2; the record is an optional key — L-07) |
| Status rules: current above a curve's maximum or T_j outside its temperatures → OUT_OF_MODEL_RANGE (no value with FORBIDDEN; kept and flagged with a declared CLAMP/LINEAR); no or ambiguous curve or fact → MISSING_COMPONENT_DATA; no assignment, no T_j → UNKNOWN_INPUT; never defaulted | The electro-thermal loop (SG-ET, solver groups): S3-THERM. T_j is an input here |
| Parallel devices (OD-08 a): n equal devices share the current; outputs per device; position totals n × device | Unequal sharing, per-device objects (OD-08 b) |
| Packages: `params.core` 1.5.0 (new definitions only), `methods.losses` 1.0.0, `topo.inverters` 2.7.0 (topology `inv.vsi2l/3w` 1.6.0 binding the four analyses) | Discrete diode positions (DISCRETE reverse path; the diode curves are read from the switch position's co-packed component — OI-086); SVPWM / third harmonic / DPWM; regeneration (PF < 0); dead-time correction |
| Chain through a real API run on the reference inverter with FIXTURE devices assigned | Calibration against measured losses (S3-Q1, OD-13); UI screens |

## 2. Acceptance criteria

1. Each of the three G-07 methods (and `loss.position_total`) is a package method with a D.3 manifest, a frozen standard-library kernel with its pinned SHA-256, SRC vectors from the worksheets (TV-G07-001…004 and the G-07 example table) and DERIVED negative and boundary vectors with their sources; the package loader runs every vector through the kernel and refuses a wrong vector or a changed kernel hash.
2. The waveform method uses N = 720 samples over 2π (G-07 item 8); TV-G07-004: I_avg,T + I_avg,D = Î/π at every position within 1e-3; I_avg and I_rms equal the G-07 closed forms within 0.5 %.
3. The loss methods read V_CE(I_C, T_j), V_F(I_F, T_j), E_sw(I_C, T_j), E_rr(I_F, T_j) of the component revision assigned at each switch position through a kernel-level component-curve input, and k_v through read-through facts; a curve input is checked at package load (no definition, CURVE form, a component position bind, typed axes in canonical units, never an output).
4. For the linear FIXTURE models the conduction and switching losses agree with closed forms derived independently from G-07 (from the scalar facts v0, r_on, tc_*, e_sw_ref with its test conditions, tc_esw, k_v) within 0.5 % at several operating points, through the kernel and through an API run; the G-07 example gives 67.17 / 263.69 / 11.08 / 79.11 W.
5. OUT_OF_MODEL_RANGE (G-07 item 9, D.8, D.11.3): a device current above the curve maximum or a T_j outside the curve temperatures gives no value with the default FORBIDDEN policy (the finding names position and axis) and a kept, flagged value with a declared CLAMP; through the kernel and through an API run.
6. MISSING_COMPONENT_DATA (G-07 item 10): an assigned revision without the curve, with several matching curves, with a curve of other axes or without the reference-voltage condition, or without the k_v fact gives MISSING_COMPONENT_DATA with a finding; a position without an assignment and an unentered T_j give UNKNOWN_INPUT; nothing is defaulted.
7. The plan document and the evidence of a run record, for every curve input, the component revision, curve key, designator, curve digest and section D content hash; a replay of the frozen revision reproduces the output hash; a curve changed in the database after the freeze gives INTEGRITY_FAILURE and quarantine; a changed assignment makes the run stale.
8. Parallel devices (OD-08 a): with multiplicity n each device carries 1/n of the current; the loss outputs are per device; the position total is n × the device total; the definitions say "per device" / "per position".
9. T_j is an input: `pos.switch.t_j` (transistor) and `pos.switch.t_j_diode` (diode), DERIVED definitions entered as ASSUMED values per operating point, so S3-THERM can produce them from SG-ET without a definition change (G-07 item 7). G-07 prescribes no default temperature: none is used.
10. A real API run on the reference inverter (`inv.vsi2l/3w` 1.6.0) with the FIXTURE IGBT module assigned at the six switch positions chains `ac.three_phase_current` → `mod.index` → `wave.2l_carrier_based` → `loss.conduction_generic`, `loss.switching_generic` → `loss.position_total` in dependency order and gives the worksheet values per device, the totals per position and the stage total.
11. New package versions (`params.core` 1.5.0, `methods.losses` 1.0.0, `topo.inverters` 2.7.0) do not change any existing definition or binding of older versions; a revision pinned to older versions and runs stored before this task replay with identical hashes (runs without curve inputs hash their input snapshot exactly as before).
12. `PEEP_REQUIRE_DB=1 pytest -q` and `ruff check src tests migrations tools spikes` pass; the OpenAPI file equals the served schema.
13. RESULT report with the requirement checklist, the 5-point self-check and a mutation check of key tests; independent review until ACCEPT (not the author's step).

## 3. Risks

| Risk | Mitigation |
|---|---|
| The input snapshot format changes and old runs stop replaying | The curve documents enter the snapshot only when a resolved method reads a curve; the plan document gains `component_curves` only then; S2/S3-PLAN replay tests stay green |
| A kernel receives a platform object (the curve) whose code is outside the kernel hash | The interpolator is one platform function (D.8 policy enforced centrally); its version is recorded in the runtime manifest of every run that reads a curve and replay lists a difference (DR-062 item 2) |
| Per-position manifests are long (six positions × inputs) | Generated deterministically by `tools/packages/build_s3loss_packages.py`; checked by the loader |
| One status per context for all outputs of a method (D.4) | A missing device at one position withholds the losses of all six; stated, consistent with D.4 |
| The plan's "S3 acceptance: loss within the validation-matrix tolerance against calibration data" cannot be met | S3-Q1 (a): FIXTURE only; no loss number is called validated |
| Package-version churn breaks tests that name "the newest params.core" | Constants updated with a comment; no existing package file changed |
