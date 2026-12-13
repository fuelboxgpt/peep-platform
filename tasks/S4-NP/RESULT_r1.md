# S4-NP — result, round 1

Built on `task/S4-NP` (stacked on the PR #49 records commit ee4692e) to the owner answers Q1–Q6 (a) of 2026-12-12, the
N1 source confirmed on 2026-12-13, and the pre-build answers 1a–5a of 2026-12-14. DR-078, PROPOSED.

## What was built

| File | What |
|---|---|
| `packages/fixtures/params.core@1.8.0.json` | 1.7.0 unchanged plus 12 definitions: NPC stage modulation, carrier arrangement, headroom, k_v_block, v_overshoot, v_dc_min, v_block_req, np_ripple_pp; `port.dc_bus.dv_np_max`, `port.dc_bus.c_np`, `port.ac_3ph.f`; `pos.clamp.v_block_rated` (read-through) |
| `packages/fixtures/methods.npc@1.0.0.json` | DRAFT methods `dc.min_voltage_3l`, `stress.blocking_npc`, `np.balance_3l`, each with vectors |
| `packages/fixtures/topo.inverters@2.16.0.json` | inv.npc3l/diode_clamped 1.1.0: structure as 1.0.0; TC-04 (switches), npc.tc04_clamp (clamps), TC-05, TC-08; method bindings DC_LINK_MIN_VOLTAGE, DEVICE_VOLTAGE_STRESS, NP_BALANCE |
| `src/peep/analysis/methods/kernels/{dc_min_voltage_3l,stress_blocking_npc,np_balance_3l}_v1_0_0.py` | three new frozen kernels (new files only, Q5 a) |
| `worksheets/np_balance_3l_check.py` | independent check: numeric integration of the NP current, not the closed form |
| `tools/packages/build_s4np_packages.py` | builder; the contract test checks it reproduces the three files |
| `tests/contracts/test_s4np_packages.py`, `test_s4np_vectors.py` | loader, rule binding, 2L untouched, vectors through the kernels and against the worksheet, kernel freeze and the core guard |
| `tests/db/test_s4np_api.py` | AC-6 and KB-1, KB-2, KB-3, KB-4, KB-6 through the API, plus S4NP-N-05 |
| `tests/db/api_support.py` and four older tests | the new versions in the package set; `newest()` replaces hardcoded params.core versions (answer 5a) |

## Worked numbers (by hand / worksheet)

- TC-04 on an 800 V bus, ΔV_np,max 40 V, V_os 50 V: required 470 V. A 650 V class switch at k_v 0.8 gives 520 V, margin
  +50 V (the 2-level form, 850 V, would fail). The 1200 V clamp diode: margin +490 V.
- TC-08 at 100 kW, 415 V, pf 0.9, 50 Hz, V_dc,lo 700 V, C_np 4 mF: ripple 64.206 V peak to peak, half is 32.103 V, margin
  +7.897 V against 40 V. With 2 mF it fails.

## Test runs here (DR-087: targeted only)

`tests/contracts tests/golden` plus `tests/db/test_s4np_api.py test_s4topo_api.py test_s2st_api.py test_s3comp_api.py
test_s4ldr_loader.py test_ui01b_api.py`: **681 passed, 1 skipped** (the core guard skips until the `S4-NP:` commit
exists; it runs in CI). Ruff clean. The full suite runs in CI on the PR.

## Open

OI-157 (S4 exit), OI-158 (S4 exit), OI-159 (S4-NPCW). S4NP-N-01…N-05 go on the end-of-task card.
