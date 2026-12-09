# Review — S3-LOSS (G-07 device losses) — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Opus 5.5), no part in the authoring; task review, 2026-12-09 |
| Reviewed branch / commit | `task/S3-LOSS`, head 5bdede3, stacked on `task/S3-COMP` 33636a5; task diff `33636a5..5bdede3` (2 commits) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-LOSS/TASK_PACKET.md` (13 criteria), `RESULT_r1.md`, `DECISIONS.md` (L-01…L-12); `docs/adr/DR-068.md`; register rows DR-068, RC-098…RC-100, OI-084…OI-087, OD-08 (diff of `register_data.py`); `tasks/S3-entry/S3_PLAN_AND_PACKET.md` row 4; Rev 3.0 `G_methods.md` G-07 (all), `D_methods_framework.md` D.2, D.3.1, D.8, D.11.3, `F_topology.md` F.12; `worksheets/run_worksheets.py` (G-07 block), `worksheets/peep_methods.py` (`SwitchModel`, closed forms, `device_losses_waveform`), `worksheets/results.md`; `packages/components/fixture_devices.json` (FIXTURE IGBT facts and curves); the four kernels; `methods/curve_input.py`; `methods/catalogue.py` and `base.py` (diff); `analysis/read_through.py`, `planner.py`, `allocations.py`, `runs.py` (diff, `_kernel_value`, replay); `components/curves.py` (`normalise`, `evaluate`); `packages/fixtures/methods.losses@1.0.0.json`, `params.core@1.5.0.json` (against 1.4.0), `topo.inverters@2.7.0.json` (against 2.5.0, 2.6.0); `contracts/fixtures/examples/topology_package/valid/topo_inverters.json`; `tests/analysis/methods/test_s3loss_methods.py`, `tests/db/test_s3loss_api.py` |
| Outcome | **REWORK_REQUIRED** — one MAJOR finding: a design that selects SVPWM, SPWM with third harmonic or DPWM60 (all offered by the topology the methods are bound to) gets SPWM losses marked OK, with nothing flagged (PR-S3LOSS-001). The mathematics is otherwise right: every loss and current agrees with my own G-07 closed forms within 0.003 % at four operating points and n = 1, 2, 3, through the kernels and through HTTP runs; curve handling, status rules, record, replay and tamper detection hold |

## Validation runs (by the reviewer)

PostgreSQL 16 at `/tmp/pg5556`, `PEEP_REQUIRE_DB=1`, on scratch copies of 5bdede3 under `/tmp/rev-loss-imp/`
(`loss_copy` for probes, `loss_mut` for planted defects). The full suite was not rerun (instruction; author: 2,699
passed, 267 skipped).

1. New and changed test files plus the replay files of the earlier tasks:
   `pytest -q tests/analysis/methods/test_s3loss_methods.py tests/db/test_s3loss_api.py tests/db/test_s2st_api.py tests/db/test_s3comp_api.py tests/contracts/test_shipped_packages.py tests/api/test_api_contract.py tests/db/test_s3plan_api.py`
   → **420 passed in 527 s** (includes every S3-PLAN chain replay test, the format-1 replay with evaluator 1.0.0, and the
   S3-COMP section D replay tests).
2. `ruff check` → **All checks passed!**; `python -m peep.api.openapi --check` → **up to date**; registers rebuilt →
   byte-identical; `worksheets/run_worksheets.py` → **36/36 checks passed**, `results.md` byte-identical.
3. **Independent re-derivation** (`/tmp/rev-loss-imp/calc/g07_indep.py`, my own code from the G-07 text: I_L from
   G-01, m = 2√2·V_LL/(√3·V_dc), Î = √2·I_L/n per device, the G-07 conduction closed forms, the G-07 switching formula
   with (V_dc/V_ref)^k_v and (1 + α_E(T_j − T_ref)), I_avg = Î(1/(2π) ± m cos φ/8), I_rms² = Î²(1/8 ± m cos φ/(3π));
   device data only from the FIXTURE facts v₀(T) = v₀,25 + tc·(T − 25), r(T) = r₂₅(1 + tc·(T − 25)), E_ref at
   300 A / 600 V / 125 °C), compared with the four kernels called on the FIXTURE curves:

   | Case | Î, m | P_cond,T / P_sw,T / P_cond,D / P_rr,D per device (kernel) | Deviation from my closed form |
   |---|---|---|---|
   | G-07 example (100 kW, 415 V, PF 0.95, 750 V, 16 kHz, 125 °C) | 207.10 A, 0.9036 | **67.17 / 263.69 / 11.08 / 79.11 W**; I_rms,T/I_avg,T 96.27/55.18 A, I_rms,D/I_avg,D 38.14/10.74 A | ≤ 0.001 % |
   | 140 kW, 480 V, PF 1.0, 800 V, 20 kHz, T_j 140/110 °C | 238.14 A, 0.9798 | 87.650 / 422.477 / 9.144 / 114.008 W | ≤ 0.003 % |
   | 30 kW, 380 V, PF 0.5, 700 V, 12 kHz, T_j 25/150 °C, k_v 1.4/0.7 | 128.92 A, 0.8865 | 28.419 / 85.547 / 12.381 / 36.204 W | ≤ 0.001 % |
   | 140 kW case, n = 2 / n = 3 | Î/2, Î/3 per device | 33.398 / 211.239 / 3.973 / 57.004 W; 19.948 / 140.826 / 2.515 / 38.003 W | ≤ 0.003 % |
   | 250 kW, n = 2 (518 A → 259 A per device) | 517.75 A | 92.887 / 329.610 / 14.796 / 98.883 W | ≤ 0.001 % |

   At every position and case: P_pos = n·(P_T + P_D) exactly; P_semis equals 6·n·(sum of my four closed forms) within
   0.001 % (2526.29 W for the example); TV-G07-004 I_avg,T + I_avg,D = Î/π within 1e-5. Worst deviation over all
   outputs and cases: **0.0028 %**. A curved (non-linear) FIXTURE V_CE characteristic on a coarse grid, checked against my
   own bilinear interpolation and my own 720-sample average (n = 2, T_j 117 °C, upper and lower positions): equal to
   1e-16 (`calc/curved.py`).
4. **Through HTTP runs** (`test_zz_review_loss.py`, FIXTURE IGBT assigned at the six positions): two operating points of
   my choice (140 kW / 480 V / PF 1.0 / 800 V / T_j 140, 110 °C and 30 kW / 380 V / PF 0.5 / 700 V / T_j 25, 150 °C,
   20 kHz) with n = 1 and n = 3: every status OK, I_L and m equal mine to 1e-9, every loss and current within
   **0.0028 %** of my closed forms, P_pos = n × device to 1e-12, P_semis 3799.675 / 1428.291 W (n = 1) and 3623.260 /
   1391.725 W (n = 3) against my 3799.698 / 1428.299 and 3623.282 / 1391.734 W.
5. **Curve input**:
   - Interpolation: exact against my own bilinear interpolation (above); a curve entered in mJ over kA is stored in
     canonical units and gives the same loss as the J over A curve.
   - Extrapolation policy: FORBIDDEN at T_j = 160 °C → no value, OUT_OF_MODEL_RANGE (author test); exactly 150 °C and
     25 °C → OK (boundaries inside); a curve declaring LINEAR at 160 °C → value kept and flagged, 88.594 W against my
     linear model's 88.594 W; CLAMP (author test) kept at 150 °C and flagged; the totals inherit the flag with their value.
   - Exactly one curve: TYP + MAX of the same key → the TYP one is bound (OK); MAX only → MISSING_COMPONENT_DATA "has no
     curve e_sw_vs_ic_tj TYP (it has: e_sw_vs_ic_tj MAX)"; two TYP (author test) → MISSING.
   - Record: 24 `component_curves` rows with revision, key, designator, digest and section D content hash (author test,
     reproduced); the evidence carries the curve documents.
   - Replay and tamper after freeze (each case alone, as superuser with replication role replica): curve value, policy
     (author), **test-condition value V_CE 600 → 800, deleted curve, changed axis grid, changed designator, assignment
     swapped to another revision, section D pin swapped** → every case 409 LOCKFILE_INTEGRITY_FAILURE with a section D or
     content/lockfile hash mismatch, exactly **one SECURITY:LOCKFILE_INTEGRITY_FAILURE audit event**, and the next replay
     refused (quarantine). Before the tamper the replay is REPRODUCED. A curve changed in a DRAFT before the freeze → the
     freeze is refused (409 FREEZE_POLICY_UNMET).
6. **T_j and UNKNOWN**: T_j not entered in one of two points → UNKNOWN_INPUT for conduction, switching and totals in
   that point only, OK in the other; T_j saved with the status UNKNOWN → UNKNOWN_INPUT; one position without an
   assignment → UNKNOWN_INPUT for all six (L-11, OI-087), waveform still OK. No default temperature anywhere (kernels,
   `read_through`, `runs`).
7. **Status kinds**: no curve, two curves, no V_ref, other axes, no k_v fact → MISSING_COMPONENT_DATA (author); no
   assignment, no T_j → UNKNOWN_INPUT; current or T_j outside the curve → OUT_OF_MODEL_RANGE. Mixed: a missing curve at
   one position with T_j outside the curve elsewhere → MISSING_COMPONENT_DATA (no evaluation without the curve); a
   missing curve with an unentered T_j elsewhere → MISSING_COMPONENT_DATA. D.11.3 gives no precedence between the two;
   acceptable.
8. **Existing behaviour**:
   - Cross-version, real software: the S2 reference design built, run, frozen and replayed by **S3-COMP 33636a5**,
     then replayed by 5bdede3 (no migration in this task) before and after publishing every package including the new
     ones → **REPRODUCED**, output hash d3ee97649aba, all integrity flags true. The same for an S3-COMP TC-03 design with
     the FIXTURE IGBT assigned at six positions → **REPRODUCED** 13c014c90628, `component_hashes_ok` true.
   - A design on topology 1.5.0 (`topo.inverters` 2.6.0) keeps `DEVICE_CURRENT_WAVEFORMS → wave.2l_carrier_based ^2.0`
     unresolved and `CONDUCTION_LOSS → capability loss.conduction`; publishing 1.0.0 does not bind it. `topo.inverters`
     2.7.0 differs from 2.6.0 only in the revision and the method bindings; `params.core` 1.5.0 equals 1.4.0 plus new
     definitions (none changed).
   - CL-S3LOSS-001: the `else` of the format-1 manifest is attached to `if fmt != 1` again (`runs.py` start); the other
     four insertions in `runs.py` are free-standing `if` blocks; the format-1 replay test (`test_s3plan_api.py`) passes.
9. **Modulation scheme** (probe): `inv.vsi2l.stage.modulation` saved as DPWM60 (accepted, 200) on the loss design →
   every analysis **OK**, `p_sw_t_a_hi` = 263.69 W — the SPWM value — and no finding names the modulation. See
   PR-S3LOSS-001.
10. **Planted defects**, one at a time (kernel hashes re-pinned in the package for kernel mutations), against
    `test_s3loss_methods.py` + `test_s3loss_api.py` (`/tmp/rev-loss-imp/mut_loss.py`): **18 planted, 12 caught,
    6 missed**:

    | # | Defect | Result |
    |---|---|---|
    | K01 | conduction: lower position uses d instead of 1 − d | caught |
    | K02 | conduction: diode reads the transistor T_j | caught |
    | K03 | conduction: CLAMP/LINEAR value not flagged | caught |
    | K04 | switching: device current not divided by n | caught |
    | K05 | switching: diode uses the transistor k_v | caught |
    | K06 | switching: V_ref ≤ 0 accepted | **missed** |
    | K07 | switching: diode reads the transistor T_j | caught |
    | K08 | waveform: m > 1 accepted | caught |
    | K09 | totals: position not multiplied by n | caught |
    | K10 | totals: negative loss accepted | caught |
    | F01 | curve conditions not checked against the input | caught |
    | F02 | designator ignored when matching curves | **missed** |
    | F03 | replay does not list a changed curve interpolator | **missed** |
    | F04 | curve digest includes the datasheet row id (no longer tenant-independent) | **missed** |
    | F05 | stale list ignores curve changes | **missed** |
    | F06 | curve value quantity not checked against the input | **missed** |
    | F07 | no assignment binds MISSING instead of UNKNOWN | caught |
    | F08 | section D content hash not recorded in the curve source | caught |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 | MET | four manifests, frozen kernels with pinned hashes, 39 vectors (SRC TV-G07-001…004 and the example; DERIVED negatives and boundaries); the loader runs them (K01, K04, K05, K07–K10 caught by it) |
| 2 | MET | N = 720; TV-G07-004 within 1e-5; closed forms within 0.003 % (my derivation) |
| 3 | MET | curve inputs bound from the assigned revision; k_v read through; load checks (author tests) |
| 4 | MET | my closed forms at four points of my own, kernel and HTTP; the example 67.17 / 263.69 / 11.08 / 79.11 W |
| 5 | MET | FORBIDDEN withheld; CLAMP and LINEAR kept and flagged; boundaries inside |
| 6 | MET | all MISSING and UNKNOWN cases reproduced; nothing defaulted |
| 7 | MET | record in plan and evidence; replay reproduces; eight tamper cases detected with quarantine and one security event; a changed assignment makes the run stale |
| 8 | MET | n = 2, 3 per device and position, by my closed forms; definitions say "per device" / "per position (all parallel devices together)" |
| 9 | MET | `pos.switch.t_j`, `pos.switch.t_j_diode` DERIVED, entered ASSUMED per point; unentered → UNKNOWN_INPUT |
| 10 | MET | HTTP chain in dependency order, worksheet values per device, totals |
| 11 | MET | cross-version replays of S2 and S3-COMP designs by the new software; older topology unchanged |
| 12 | MET for what I ran | 420 tests, ruff, OpenAPI; full suite not rerun |
| 13 | PARTIAL | report present with checklist, self-check and mutation table; it contains a wrong count (PR-S3LOSS-004) |

Beyond the criteria: F.12 says `wave.2l_carrier_based` covers SPWM, SPWM_3H, SVPWM and DPWM; the build covers SPWM only
and does not refuse the others (PR-S3LOSS-001).

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3LOSS-001 | **MAJOR** | `packages/fixtures/methods.losses@1.0.0.json` (manifests of `wave.2l_carrier_based`, `loss.conduction_generic`, `loss.switching_generic`); the three kernels; `topo.inverters@2.7.0.json` (stage parameter `modulation`: SPWM, SPWM_3H, SVPWM, DPWM60, SELECTABLE) | **A wrong loss is given as OK.** The G-07 waveform model is SPWM (d(θ) = ½(1 + m cos θ), one switching event in every carrier period). The design object these methods apply to offers the modulation as a selectable parameter with three other values, and F.12 lists them for `wave.2l_carrier_based`. The methods never read it: a design with DPWM60 (each leg clamped for a third of the period, so far fewer switching events) or SVPWM / SPWM_3H (a zero-sequence term in the duty, which changes conduction) gets the SPWM numbers with status OK and no finding. CLAUDE.md: "out-of-validity results are reported, never extrapolated silently". The packet puts SVPWM, third harmonic and DPWM out of scope, which is a reason to refuse them, not to compute them as SPWM | Probe: `inv.vsi2l.stage.modulation` = DPWM60 saved (200); run: every analysis OK, `p_sw_t_a_hi` 263.69 W (the SPWM value), no finding mentions the modulation | Make the three methods read `inv.vsi2l.stage.modulation` (bind `self`) as a required input: SPWM → as now; any other value → MODEL_NOT_APPLICABLE with a note naming the value; not entered → UNKNOWN_INPUT (no default). The framework passes only SCALAR quantities to kernels today (`runs._kernel_value` turns anything else into INVALID_INPUT), so either add the ENUM form there (the string value) or make the run refuse the method before the kernel with a finding, as PR-S3PLAN-004 does for applicability. The package is unpublished DRAFT 1.0.0, so a pre-publication change is allowed by the DR-065 precedent; record it. Vectors: SPWM OK, SVPWM and DPWM60 MODEL_NOT_APPLICABLE, missing UNKNOWN_INPUT; an HTTP test with DPWM60. Add an RC row (F.12 coverage: SPWM only) and an owner card. Sweep: `ripple.dc_current_2l` (S3-PLAN, the G-03 closed form for 2L SPWM) has the same gap — list it in the sweep and fix it the same way or open an item | — | NEW |
| PR-S3LOSS-002 | MINOR | `docs/architecture/registers/register_data.py` (RC rows); `docs/adr/DR-068.md` item 1; `tasks/S3-LOSS/DECISIONS.md` L-01, L-04, L-12 | **Departures without a register row.** (a) L-01: the methods apply at `inv.vsi2l.stage` and bind six positions, where the normative D.3.1 structure applies `loss.conduction_generic` to `object_type: pos.switch` with `bind: self`. (b) L-04: D.8 says typed test conditions exist "so a method can select the right curve"; the run never selects — several curves of one key and designator are MISSING_COMPONENT_DATA (real datasheets give E_sw at several V_CE or R_g). (c) L-12 / G-07 item 4: the methods use the curve as it is, not the piecewise-linear on-state model and linear current scaling that G-07 item 4 assumes; the G-07 oracles therefore verify only linear data. (d) DR-068 item 1 and the 2.7.0 label say `^2.0` is "a version no package defines"; `contracts/fixtures/examples/topology_package/valid/topo_inverters.json` (implementation authority) binds `wave.2l_carrier_based ^2.0` and the capability `loss.conduction`, so 2.7.0 departs from the contract example — CLAUDE.md asks for such a conflict to be recorded. Each is a reasonable, narrow choice and is in DECISIONS, but only RC-098…100 are registered | Register diff (three RC rows only); D.3.1, D.8, G-07 item 4 text; contract example (`"version": "^2.0"` at line 219, capability `loss.conduction` next to it) | Add RC rows (next free numbers) for (a)–(d), CONFLICT/ADDITION, open, each pointing to its L-card; in DR-068 item 1 replace "a version nobody defines" by "the contract example's `^2.0`; no package defines it" | — | NEW |
| PR-S3LOSS-003 | MINOR | `tests/db/test_s3loss_api.py`, `tests/analysis/methods/test_s3loss_methods.py` | **Six planted defects pass every test** (F02, F03, F04, F05, F06, K06). F02 is the one that matters: if the designator filter is lost, a part with a TYP and a MAX curve of one key gives MISSING instead of the TYP curve; F04 makes the digest tenant-dependent (the test compares two digests made by the same function); F03, F05 lose a replay difference or a stale-list line only. Also the author's tamper test covers curve value and policy and does not assert the security event | Planted-defect table; my probes (designator, eight tamper cases) | Add: (a) a part with TYP and MAX curves of one key binds TYP (F02); (b) the curve digest of the same FIXTURE curve is equal in two tenants, or equals a digest computed in the test from the document without `source.datasheet` (F04); (c) replay of a run whose manifest names another `curve_interpolator` lists the difference (F03); (d) the stale list of a run after a curve change names the curve (F05); (e) a curve with the right key and axes but another value quantity → MISSING (F06); (f) a vector with V_ref = 0 → MISSING_COMPONENT_DATA (K06); (g) the tamper test asserts one SECURITY:LOCKFILE_INTEGRITY_FAILURE event and adds the deleted-curve and condition cases | — | NEW |
| PR-S3LOSS-004 | MINOR | `tasks/S3-LOSS/RESULT_r1.md` §1 ("17 new definitions"), §4 point 2 ("17 definitions checked against the files") | The report's count is wrong: `params.core` 1.5.0 adds **15** definitions to 1.4.0 (`t_j_diode`, four device currents, four loss parts, `p_t`, `p_d`, `p_loss`, `p_semis`, `k_v_esw`, `k_v_err`). The self-check says the counts were checked | Script over both package files: 15 new, none removed or changed | Correct the number in the next result report | — | NEW |
| PR-S3LOSS-005 | OBSERVATION | `src/peep/analysis/impact.py` on `task/S3-IMP` (`fingerprint_rows`: inputs without a definition are skipped) | **Merge risk with S3-IMP.** Curve inputs have no definition, so after the merge they get no fingerprint row: a curve content change that leaves the facts unchanged would leave the loss outputs current per result while the run is not current. Same as PR-S3IMP-010 | Code read of both branches | At the merge, fingerprint `source: component_curve` inputs (the `curve:…` source already carries `curve_sha256`); test with a curve changed in a DRAFT | — | NEW |
| PR-S3LOSS-006 | OBSERVATION | conduction and switching kernels (`_loss`: the curve is evaluated only at conducting samples) | When a device carries no current in a context (I_L = 0, or a position that never commutates), its T_j is never checked against the curve temperatures, so a T_j outside them gives 0 W with OK instead of OUT_OF_MODEL_RANGE (G-07 item 9). No wrong loss follows (0 W is right) | Code read | Optional: check T_j against the curve's temperature axis once per device before the sample loop | — | NEW |

### Faithfulness of L-01…L-12 and RC-098…RC-100

| Item | Reading | Departure recorded? |
|---|---|---|
| L-01 methods at the stage, six positions | Workable with the per-stage planner; departs from the D.3.1 example (`object_type: pos.switch`) | DECISIONS only — PR-S3LOSS-002 (a) |
| L-02 T_j entered, UNKNOWN if not | Faithful: G-07 item 7 "T_j from SG-ET", no default anywhere | n/a |
| L-03 / RC-098 statistics, no waveform artefact | Narrow; D.2 departure stated | Yes |
| L-04 curve input, exactly one curve | Faithful to D.3.1 `source: component_curve`; no selection by typed conditions (D.8) | Partly — PR-S3LOSS-002 (b) |
| L-05 / RC-099 no voltage range | Reasonable: a literal (i, V) range would flag the G-07 example itself | Yes (OI-084) |
| L-06 / RC-100 fourth method for totals | Addition, D.14.2 sums | Yes |
| L-07 plan format 2 with an optional key | Narrow; old runs hash as before (verified by cross-version replays) | Yes |
| L-08 OD-08 (a) | As recommended; verified n = 1, 2, 3 | Yes (OD-08 note) |
| L-09 / OI-086 co-packed diode only | Narrow; discrete diodes give MISSING, not a guess | Yes |
| L-10 / OI-085 `eff.stage` not wired | Faithful: G-12 gives no form | Yes |
| L-11 / OI-087 one status per context | D.4 as built | Yes |
| L-12 curve rather than the D.8 default formula | More general than G-07 item 4's linear model; the oracles cover linear data only | DECISIONS only — PR-S3LOSS-002 (c) |
| Modulation scheme | Not addressed; F.12 coverage missing | **No** — PR-S3LOSS-001 |

### Other checks (no finding)

- FIXTURE labelling intact: the device file, `methods.losses`, `params.core` 1.5.0 and `topo.inverters` 2.7.0 labels
  say FIXTURE where the sources say nothing; device values are the worksheet `SwitchModel` data (re-derived: v₀(125) =
  0.70 V, r(125) = 3.08 mΩ, curve points equal the model at every grid point, so bilinear interpolation is exact); no
  manufacturer or standard value is invented; DERIVED vectors name their source.
- Module ownership: curves reach WP5 through WP6's port (`comp_port.revision`), assignments through WP4A's port, pins
  through WP2's lockfile port.
- Kernels import only the standard library; the interpolator is platform code, its version in the run manifest.

## Validation-claims check

No simulation or physical validation is claimed; the report says no loss number is validated (S3-Q1). The closed-form
agreement is now confirmed by an independent derivation (my code, the G-07 text and the FIXTURE facts), not only by the
worksheet. The author's mutation table matches mine where they overlap (M6 ↔ K04, M8 ↔ k_v vectors, M1/M2 ↔ F01).
One count in the report is wrong (PR-S3LOSS-004).

## Items the reviewer could not verify

- The full suite on 5bdede3 (not rerun by instruction) and CI on GitHub.
- Real datasheet curves (S3-Q2: FIXTURE only) and calibration against measured losses (S3-Q1, VC-LOSS-001/002).
- The combined behaviour after the merge with S3-IMP (PR-S3LOSS-005), which is not on this branch.

## Decisions the reviewer believes need the owner

Plain language:

1. **Modulation schemes (PR-S3LOSS-001).** The loss calculation only knows the basic sine-triangle modulation (SPWM).
   The inverter model lets a designer choose three other schemes, and today the calculation silently uses SPWM for them.
   Options: (a) refuse the other schemes with a clear "not applicable" result until methods for them exist (recommended);
   (b) build the SVPWM / third-harmonic / DPWM variants now (more S3 work).
2. **Several datasheet curves of one kind (PR-S3LOSS-002 b).** When a part has, for example, switching-energy curves at
   two test voltages, the calculation stops with "missing component data" instead of picking one. Options: (a) keep it
   (safe; the user enters one curve); (b) pick the curve whose test conditions are closest to the operating point, and
   record which one was used.
3. The author's L-01…L-12 remain open as listed in `tasks/S3-LOSS/DECISIONS.md`.
