# S4-NPCW — NPC device currents, losses, junction temperatures and DC-link ripple (DR-079)

Stage S4, task 5 of `tasks/S4-entry/S4_PLAN.md` §3. Depends on S4-NP (merged, PR #51). Reserved IDs: DR-079,
OI-167…171, RC-167…171; migration 0027 reserved, not used.

## Goal

The diode-clamped NPC stage `inv.npc3l.stage` gets the F.12 3L analyses DEVICE_CURRENT_WAVEFORMS, CONDUCTION_LOSS,
SWITCHING_LOSS (V_dc/2 per commutation loop), DEVICE_LOSS_TOTALS, JUNCTION_TEMPERATURE (solver group SG-ET) and
DC_LINK_RIPPLE_CURRENT, and the junction-temperature limits on its 12 switch and 6 clamp positions.

## Scope (pre-build card Q1–Q7, all (a), owner 2026-12-14 01:49 IST)

1. Six methods: `wave.npc3l_carrier_based`, `loss.conduction_npc3l`, `loss.switching_npc3l`,
   `loss.position_total_npc3l`, `thermal.foster_network_npc3l`, `ripple.dc_current_3l`.
2. OI-159 (position class) closed: the methods bind each position by its slot path.
3. New NPC kernels as new files; the frozen 2-level kernels are not generalised.
4. SPWM with phase-disposition carriers only; others MODEL_NOT_APPLICABLE.
5. Co-packed reverse diodes only; a discrete reverse path is an open issue.
6. T_j limits on the switch positions (transistor and diode) and the clamp positions, and TC-06, in topology
   revision 1.2.0.
7. Build and review in this chat one after the other (review not independent); full suite in CI only.

## Files

- `tools/packages/build_s4npcw_packages.py` → `params.core@1.9.0`, `methods.npc@1.1.0`, `topo.inverters@2.17.0`
- `src/peep/analysis/methods/kernels/{wave_npc3l_carrier_based,loss_conduction_npc3l,loss_switching_npc3l,
  loss_position_total_npc3l,thermal_foster_network_npc3l,ripple_dc_current_3l}_v1_0_0.py` (new files only)
- `worksheets/npc3l_losses_check.py` (independent time-domain simulation, json and math only)
- `tests/contracts/test_s4npcw_packages.py`, `tests/contracts/test_s4npcw_vectors.py`, `tests/db/test_s4npcw_api.py`
