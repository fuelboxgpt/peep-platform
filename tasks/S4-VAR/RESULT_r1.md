# S4-VAR result r1

Built in the Duet channel "peep-platform" on `task/S4-VAR` (on the PR #55 records commit `4e687b5`, main `45a67f4`),
to the pre-build answers Q1–Q8 (a) of 2026-12-14 13:59 IST. No Claude Code or Cowork session, no sub-agents, no local
full suite (DR-087): CI runs `tools/ci/run_tests.sh auto` on the pull request.

## What was built

- **topo.cells 1.6.0** = 1.5.0 + `cell.anpc3l` (S1…S6 `pos.switch` CONTROLLED_SWITCH, optional D1…D6; nets P, X1,
  MID, X2, N, NP; 5 VALID, 5 TRANSITIONAL, 44 PROHIBITED states; 6 interlocks; 18 transitions) and `cell.ttype3l`
  (S1…S4, optional D1…D4; nets P, MID, X, N, NP; 3 VALID, 3 TRANSITIONAL, 8 PROHIBITED; 3 interlocks; 10 transitions).
- **topo.inverters 2.18.0**: stages `inv.npc3l.anpc_stage` and `inv.ttype3l.stage` (DC_IN, AC_OUT, one gate port per
  switch and phase); `inv.npc3l/active_npc` 1.0.0 (TC-04 on the 18 switch positions at V_dc,hi/2 + ΔV_np,max + V_os,
  TC-05, TC-08) and `inv.ttype3l/common_emitter` 1.0.0 (TC-05, TC-08); bindings DC_LINK_MIN_VOLTAGE,
  DEVICE_VOLTAGE_STRESS, NP_BALANCE, OUTPUT_FILTER. No loss or thermal binding (OI-177).
- **params.core 1.11.0** = 1.10.0 + 16 stage definitions (8 per stage; the T-type has `v_block_req_outer` and
  `v_block_req_inner` and no `k_v_block` while it carries no TC-04).
- **methods.npc 1.2.0**: `dc.min_voltage_3l`, `stress.blocking_npc`, `np.balance_3l` 1.1.0 (active NPC) and
  `dc.min_voltage_3l`, `np.balance_3l` 1.2.0 (T-type) with the 1.0.0 kernels and vectors; `stress.blocking_ttype`
  1.0.0 on the new kernel `stress_blocking_ttype_v1_0_0.py` (800 V, 40 V, 100 V → outer 900 V, inner 540 V).
- The only `src/` file is the new frozen kernel; nothing under `migrations/` or `contracts/`.

## Evidence

- Contract tests (`tests/contracts/test_s4var_packages.py`, 61): older bytes, builder reproduces the files, loader
  checks and FIXTURE labels, additions only, T2-A and T2-B counts by hand, wiring, switching tables through the
  production check, rules and bindings, reused kernels and vectors, every vector through its kernel, the new kernel
  frozen, change-set guard.
- DB tests on PostgreSQL (`tests/db/test_s4var_api.py`, 7): both legs instantiate with the T2 counts; the switching
  route checks both cells; both reference designs validate with no ERROR or BLOCKER; active NPC TC-04 PASS on 18
  positions with 650 V parts (margin 30 V); T-type `stress.blocking_ttype` gives 850 V outer and 490 V inner.
- Targeted tests run here: `tests/contracts`, `tests/golden` (733 passed before the commit; the change-set guard
  passes once the `S4-VAR:` commit exists), `tests/db/test_s4var_api.py` (7), `test_shipped.py`, `test_s4topo_api.py`,
  `test_s4np_api.py`, `test_s4npcw_api.py`, `test_s4rec_api.py`, `test_s4lout_api.py`, `test_s4ldr_loader.py`,
  `test_s4qc_api.py` (73), `test_ui01b_api.py` (11); ruff clean.

## Changed older tests

- `tests/db/api_support.py` PACKAGES lists the four new versions; `tests/contracts/test_shipped_packages.py` counts 51.
- `tests/contracts/test_s4np_packages.py`: the "no 3L rule on a 2L topology" check skips `inv.ttype3l` as it skips
  `inv.npc3l`.

## Open

OI-177 (losses and thermal of the two legs), OI-178 (rules select by role only), OI-179 (active clamps by label),
OI-180 (unlisted safe vectors undeclared); S4VAR-N-01…05 on the end-of-task card, N-02 (T-type TC-04) answered
option 1 by the owner on 2026-12-14 15:22 IST, as built.
