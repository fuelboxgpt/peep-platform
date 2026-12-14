# S4-VAR — active NPC and common-emitter T-type legs (DR-081)

Stage S4, task after S4-REC in `tasks/S4-entry/S4_PLAN.md` §3 (row 7). Depends on S4-REC (merged, PR #55). Reserved
IDs: DR-081, OI-177…181, RC-177…181; no migration.

## Goal

The two other three-level legs of the T2 drawing (`tasks/S4-entry/T2_N1_PROPOSAL.md` T2-A, T2-B; owner-approved
2026-12-13) as packages: the active NPC as a new variant of `inv.npc3l`, and the common-emitter T-type as its own
topology, each with its switching table, interlocks, the DC-link rules and the 3L DC-link methods.

## Scope (pre-build card Q1–Q8, all (a), owner 2026-12-14 13:59 IST)

1. Structure plus the DC-link checks (TC-04, TC-05, TC-08); losses and thermal of the two legs later (OI-177).
2. S5/S6 are `pos.switch` with role CONTROLLED_SWITCH; ACTIVE_SWITCH and the clamp position stated in the label.
3. Two new stage types `inv.npc3l.anpc_stage`, `inv.ttype3l.stage` in one new `topo.inverters` 2.18.0.
4. `methods.npc` 1.2.0: `dc.min_voltage_3l` and `np.balance_3l` on both stages, `stress.blocking_npc` on the active
   NPC, frozen kernels unchanged.
5. `stress.blocking_ttype` 1.0.0 with one new frozen kernel (outer V_dc,hi + V_os, inner V_dc,hi/2 + ΔV_np,max + V_os).
   No TC-04 on the T-type: owner answer to S4VAR-N-02, option 1, 2026-12-14 15:22 IST (rules select by role only; OI-178).
6. New stage definitions in `params.core` 1.11.0 (existing definitions cannot widen `applies_to`).
7. TC-08 on the T-type with the N1 formula unchanged.
8. Build and review in this chat one after the other (review not independent); full suite in CI only.

## Files

- `tools/packages/build_s4var_packages.py` → `topo.cells@1.6.0`, `params.core@1.11.0`, `methods.npc@1.2.0`,
  `topo.inverters@2.18.0`
- `src/peep/analysis/methods/kernels/stress_blocking_ttype_v1_0_0.py` (new frozen kernel, the only `src/` file)
- `tests/contracts/test_s4var_packages.py`, `tests/db/test_s4var_api.py`
- `tests/db/api_support.py` (PACKAGES), `tests/contracts/test_shipped_packages.py` (count 51),
  `tests/contracts/test_s4np_packages.py` (the 2L check skips the T-type)
- No file under `migrations/` or `contracts/` (guard test on commits with subject `S4-VAR:`).
