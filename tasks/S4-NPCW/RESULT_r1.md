# S4-NPCW result r1

Built in the Duet channel "peep-platform" on `task/S4-NPCW` (on the PR #51 records commit `78d39d4`, main `2cf1211`),
to the pre-build answers Q1–Q7 (a) of 2026-12-14 01:49 IST. No Claude Code or Cowork session, no sub-agents, no local
full suite (DR-087): CI runs `tools/ci/run_tests.sh auto` on the pull request.

## What was built

- **params.core 1.9.0** = 1.8.0 + 21 definitions: `inv.npc3l.stage` f_sw, t_amb, r_th_ha, t_heatsink, t_j_margin,
  p_semis; `pos.clamp` t_j, t_case, n_parallel, i_avg, i_rms, p_cond, p_rr, p_d, p_loss, k_v_err, r_th_jc, r_th_ch,
  t_j_max; `port.dc_bus` i_ripple_top_rms, i_ripple_bot_rms. No existing definition changed.
- **methods.npc 1.1.0** (DRAFT): `wave.npc3l_carrier_based`, `loss.conduction_npc3l`, `loss.switching_npc3l`
  (V_dc/2 per commutation: T1/Dc1, T3/D1, T4/Dc2, T2/D4), `loss.position_total_npc3l`, `thermal.foster_network_npc3l`
  (owner of SG-ET, 30 unknowns, the same group settings as `thermal.foster_network`), `ripple.dc_current_3l`
  (upper and lower capacitor RMS, PD on-times nested). The three 1.0.0 methods stay in `methods.npc` 1.0.0.
- **topo.inverters 2.17.0** holds `inv.npc3l/diode_clamped` 1.2.0: the structure, rules and bindings of 1.1.0 plus
  `thermal.tj_limit_t`, `thermal.tj_limit_d` (12 switch positions), `npc.tj_limit_clamp` (6 clamp positions), TC-06,
  and the six F.12 3L bindings.
- Six new frozen kernels (sha256):
  - `wave_npc3l_carrier_based_v1_0_0.py` 928724a6181828c1d46e041bfa8ba246c48c8ab71c4b3cfc683f049d609eb5c4
  - `loss_conduction_npc3l_v1_0_0.py` a992cfb8a31dd6a9a37360d6a584ea9614da73048ef35f43c08280f22f69c893
  - `loss_switching_npc3l_v1_0_0.py` d9bfe4af1249e3fa169065dc69920f7726a2b4684fa23a0e1c6d5652c3eaca11
  - `loss_position_total_npc3l_v1_0_0.py` bbfaa98957140b94cc803160b84281f9afa87a45978c72ba035de79c44af3f27
  - `thermal_foster_network_npc3l_v1_0_0.py` be785247f723d1758fb3d91442b4d0845c394ffd0c0a6a642cde69a35ffe0eeb
  - `ripple_dc_current_3l_v1_0_0.py` cd264678ee56bf4e8c9c1e2a211f8c5927c3e0ffd324a8413740404a3de83373
- No other `src/`, `migrations/` or `contracts/` change (guard test on commits with subject `S4-NPCW:`).

## Evidence

- Independent worksheet `worksheets/npc3l_losses_check.py`: a time-domain PWM simulation (carrier ratio 200, 400
  steps per carrier period, switch states P/O/N, json and math only). Five points TV-S4NPCW-01…05. Kernel against
  simulation: conduction loss, device currents and capacitor RMS within 0.1 %; switching loss within 0.76 W (finite
  carrier ratio). Vector tolerances: 0.02 A, 0.05 W, 0.75 W, 0.05 A.
- Hand-derived vectors: V_dc/2 switching closed form (82.632 W at 750 V), position totals, the thermal network,
  every error status.
- DB test on PostgreSQL: the NPC reference design on 1.2.0 with the 1200 V FIXTURE IGBT and a test-local clamp diode
  converges in SG-ET, T_j passes on all 18 positions, FEASIBLE; outer < inner conduction at pf 0.99; a clamp diode
  without R_th,ch is never FEASIBLE; SVPWM is MODEL_NOT_APPLICABLE; a 1.1.0 design is unchanged.
- Targeted tests run here: `tests/contracts`, `tests/golden`, `tests/db/test_s4npcw_api.py`, `test_s4np_api.py`,
  `test_s4topo_api.py`, `test_ui01b_api.py`, `test_s3therm_api.py`, `test_s2st_api.py`, `test_s3comp_api.py`:
  **766 passed, 1 skipped**; ruff clean.

## Changed older tests

- `tests/db/api_support.py` PACKAGES lists the three new versions; `tests/contracts/test_shipped_packages.py` counts
  44 packages.
- `tests/contracts/test_s4np_packages.py`: the kernel folder must contain the older and S4-NP kernels (superset), not
  exactly them, since later tasks add kernels as new files (Q3 a).
- `tests/db/test_s4np_api.py` `npc()` takes the topology revision as `npc_ref` (default 1.1.0, unchanged).

## Open

OI-167 (discrete reverse path), OI-168 (type-scoped structural rules not instantiable; TC-06); S4NPCW-N-01…05 on the
end-of-task card.

## CI fix 1 (14 Dec ~03:10 IST)

CI on the pushed branch: 3,374 passed, 1 failed. `tests/db/test_s3imp_api.py::test_an_in_review_revision_is_stale_when_a_newer_definition_brings_a_range`
published a FIXTURE `params.core@1.9.0`, which S4-NPCW now ships (`PACKAGE_IMMUTABLE`). The FIXTURE version is now the
next unused minor after the newest shipped `params.core` (`api_support.newest`), so 1.10.0 today. A grep of `tests/`
found no other test that publishes `params.core` 1.9.0 (the other FIXTURE copies use 1.9.1, 1.9.9 and 1.9.4x/1.9.76,
which no shipped package uses). Local: `tests/db/test_s3imp_api.py`, contracts and golden 678 passed. Test change only.
