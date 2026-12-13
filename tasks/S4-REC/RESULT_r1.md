# S4-REC result r1

Built in the Duet channel "peep-platform" on `task/S4-REC` (on the PR #53 records commit `b60abc5`, main `4713d19`),
to the pre-build answers Q1–Q7 (a) of 2026-12-14 03:28 IST. No Claude Code or Cowork session, no sub-agents, no local
full suite (DR-087): CI runs `tools/ci/run_tests.sh auto` on the pull request.

## What was built

- **params.core 1.10.0** = 1.9.0 + 5 definitions: `port.ac_3ph.l_c` (commutation inductance), `rec.afe.modulation`,
  `rec.afe.headroom`, `rec.afe.v_ll_in`, `rec.afe.v_dc_min`. No existing definition changed.
- **methods.rectifier 1.1.0**: `rec.six_pulse_diode` and `rec.six_pulse_with_overlap` 1.1.0 on `rec.b6.stage`
  (AC_IN → DC_OUT), same kernels and vectors as 1.0.0; `rec.afe_boost` 1.0.0 (unbound; the `dc.min_voltage_2l` kernel;
  456.5 V input → 745.46 V SPWM, 645.59 V SVPWM). `methods.rectifier` 1.0.0 is unchanged.
- **topo.rectifiers 1.0.0**: `cell.diode_leg` (D_hi, D_lo), `rec.b6.stage` (3 legs, AC_IN AC_3PH_3W, DC_OUT
  DC_BUS_2W, AC terminals not required), topology `rec.b6/diode` 1.0.0 (AC_DC, RECTIFIER), HARD rule
  `rec.tc01_dc_out`, bindings DC_SOURCE_VOLTAGE (required) and DC_SOURCE_RECTIFIER_IDEAL (optional).
- No `src/`, `migrations/` or `contracts/` change.

## Evidence

- DB tests on PostgreSQL (`tests/db/test_s4rec_api.py`, 6): six diode positions on the right nets, structure clean;
  415 V, 50 µH, 150 A → V_d 558.2 V ≥ 500 V, PASS, FEASIBLE; 373.5 V with L_c 0 → 504.40 V < 586.9 V, FAIL, not
  FEASIBLE; two operating points give two rows and the lowest input governs; missing L_c never FEASIBLE; the bridge
  feeds a `dcl/2w` link through DC_OUT.
- Contract tests (`tests/contracts/test_s4rec_packages.py`): builder reproduces the files, loader checks, definitions
  added only, methods and placement, every vector through its kernel, structure, rule and bindings, change-set guard.
- Targeted tests run here: `tests/contracts`, `tests/golden`, `tests/db/test_s4rec_api.py`, `test_s3env_api.py`,
  `test_s3imp_api.py`, `test_s4lout_api.py`, `test_s3st_api.py`, `test_s2st_api.py`, `test_ui01b_api.py`,
  `test_s3plan_api.py`: **900+ passed** (the one failure on the first run, the shipped validity check, fixed by
  N-03); ruff clean.

## Changed older tests

- `tests/db/api_support.py` PACKAGES lists the three new versions; `tests/contracts/test_shipped_packages.py` counts 47.
- FIXTURE `params.core` copies published by tests moved from 1.9.x to 1.99.x (same patch numbers), so they stay
  above the shipped 1.10.0 (Q7 a).

## Open

OI-172 (diode positions take no component), OI-173 (root has no AC input), OI-174 (no value passes across a port
binding to the inverter's TC-05), OI-175 (bridge losses and thermal); S4REC-N-01…04 on the end-of-task card.

## CI fix 1 (14 Dec ~04:10 IST)

CI `ci / stack` on PR #55 failed in `tools/install/smoke_stack.py:60`: every installed package must show
`fixture: true`, which `peep.knowledge.shipped.is_fixture` reads from the package label, and the label of
`methods.rectifier` 1.1.0 did not contain the word FIXTURE. The label now says which field values are FIXTURE, as
`methods.rectifier` 1.0.0 does (label only; methods, vectors and kernels unchanged). New contract check: every
manifest in `packages/fixtures/` is labelled FIXTURE (fails on the old file). The shipped count in the smoke script
is read from the folder, so it needed no change. Local: contracts and golden 672 passed.
